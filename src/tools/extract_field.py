"""extract_field — focused, grounded extraction of one field from given pages.

The agent decides WHICH field and WHICH pages; this tool does the careful reading:
it makes one constrained LLM call (gpt-5-mini, forced function output) over only
the supplied page text and proposes {value, status, citations, candidates}. Every
citation must be a verbatim quote with its page number.

This is a *proposal* — the registry commits it via `validate_and_set`, which
re-verifies each quote against the page. So even if this extractor were to
hallucinate a quote, the guardrail would reject it and keep the field MISSING.
Two layers, one guarantee.
"""
from __future__ import annotations

import json

from ..config import BRAIN_MODEL
from ..agent.state import AgentState
from .parse_doc import parse_page_spec

# Per-field guidance: what the value should contain.
FIELD_HINTS: dict[str, str] = {
    "patient_demographics": "Patient name, age, sex, MRN/ID, ward/bed. Many fields may be redacted — capture only what is shown.",
    "admission_date": "The date the patient was admitted.",
    "discharge_date": "The date the patient was discharged.",
    "principal_diagnosis": "The single main diagnosis treated this admission.",
    "secondary_diagnoses": "Other diagnoses / comorbidities (e.g. known thyroid disorder).",
    "hospital_course": "A concise narrative of the hospital stay: presentation, key findings, treatment, response.",
    "procedures": "Procedures/investigations performed (e.g. USG abdomen, CT KUB, catheter insertion, echo).",
    "discharge_medications": "Medications to take after discharge, with dose/route/frequency. If no explicit discharge prescription exists, use the most recent inpatient DRUG CHART / medication chart as the list and note it is from the drug chart (not a formal discharge Rx).",
    "allergies": "Known drug allergies. 'Not known'/'No' counts as a documented value.",
    "follow_up_instructions": "Advice/instructions given on discharge and any follow-up plan.",
    "pending_results": "Tests/results explicitly documented as awaited or pending (e.g. 'culture report awaited').",
    "discharge_condition": "The patient's condition/status at discharge.",
}

_PROPOSE_TOOL = {
    "type": "function",
    "function": {
        "name": "propose_field",
        "description": "Propose a value for one discharge-summary field, grounded in the provided pages.",
        "parameters": {
            "type": "object",
            "properties": {
                "status": {
                    "type": "string",
                    "enum": ["present", "missing", "pending", "conflict"],
                    "description": "present=found & quotable; missing=not in text; pending=documented as awaited; conflict=2+ contradictory values.",
                },
                "value": {"type": "string", "description": "The ACTUAL field content for the discharge summary (real names/dates/diagnoses/med lines/narrative in the source's wording) — NOT a description of where it came from. Empty if missing."},
                "citations": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "page": {"type": "integer"},
                            "quote": {"type": "string", "description": "VERBATIM text copied from that page."},
                        },
                        "required": ["page", "quote"],
                    },
                },
                "candidates": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "If status=conflict, the 2+ contradictory values found.",
                },
                "notes": {"type": "string", "description": "Why pending/conflict/missing, if applicable."},
            },
            "required": ["status", "value", "citations"],
        },
    },
}

_SYSTEM = (
    "You extract a SINGLE discharge-summary field from scanned clinical pages. "
    "Rules you MUST follow:\n"
    "1. Use ONLY the provided page text. Never use outside knowledge or guess.\n"
    "2. 'value' MUST be the ACTUAL field content that a clinician would read in the "
    "discharge summary — the real names, dates, diagnosis text, medication lines, or "
    "the hospital-course narrative — using the source's own wording (lightly cleaned). "
    "NEVER write a meta-description such as 'summary from page 1' or 'details present "
    "on page X'. If you cannot state the real content, the field is 'missing'.\n"
    "3. Every citation quote must be copied VERBATIM from the page and tagged with "
    "that page's number (shown as 'PAGE n'); the quote is the EVIDENCE for 'value'.\n"
    "4. If the field is not present, return status='missing' with empty value.\n"
    "5. If it is documented as awaited/pending, return status='pending'.\n"
    "6. status='conflict' ONLY when sources DISAGREE about the SAME fact (e.g. two "
    "different admission dates). A list of co-existing diagnoses is NOT a conflict — "
    "the first is principal, the rest are secondary. Put real candidates in "
    "'candidates' with a citation for each; never pick one.\n"
    "7. Call propose_field exactly once."
)

_MAX_PAGE_CHARS = 6000  # cap per page to control cost on a runaway page


def _build_context(state: AgentState, pages: list[int]) -> str:
    blocks = []
    for p in pages:
        meta = state.ocr_index.get(p)
        if not meta:
            continue
        text = (meta.get("text") or "")[:_MAX_PAGE_CHARS]
        warn = f" [WARNING: {meta['warning']}]" if meta.get("warning") else ""
        blocks.append(f"=== PAGE {p} ({meta.get('doc_type')}){warn} ===\n{text}")
    return "\n\n".join(blocks)


def extract_field(client, state: AgentState, field_name: str, pages) -> dict:
    """Propose a value for `field_name` from `pages`. Returns a proposal dict."""
    max_page = max(state.ocr_index) if state.ocr_index else 0
    nums = parse_page_spec(pages, max_page)
    if not nums:
        return {"status": "missing", "value": "", "citations": [], "candidates": [],
                "notes": f"no valid pages in {pages!r}", "pages_used": []}

    context = _build_context(state, nums)
    hint = FIELD_HINTS.get(field_name, "")
    user = (f"FIELD: {field_name}\nWHAT TO FIND: {hint}\n\n"
            f"PAGES:\n{context}\n\nCall propose_field for this field only.")

    resp = client.chat.completions.create(
        model=BRAIN_MODEL,
        messages=[{"role": "system", "content": _SYSTEM}, {"role": "user", "content": user}],
        tools=[_PROPOSE_TOOL],
        tool_choice={"type": "function", "function": {"name": "propose_field"}},
    )
    msg = resp.choices[0].message
    if not msg.tool_calls:
        return {"status": "missing", "value": "", "citations": [], "candidates": [],
                "notes": "extractor returned no proposal", "pages_used": nums}
    try:
        args = json.loads(msg.tool_calls[0].function.arguments)
    except (json.JSONDecodeError, TypeError):
        return {"status": "missing", "value": "", "citations": [], "candidates": [],
                "notes": "extractor returned unparseable proposal", "pages_used": nums}

    args.setdefault("citations", [])
    args.setdefault("candidates", [])
    args.setdefault("notes", "")
    args["pages_used"] = nums
    return args
