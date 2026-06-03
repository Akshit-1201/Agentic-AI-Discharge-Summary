# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status: greenfield

There is **no application code yet**. The repo currently holds only:

- `Discharge_Summary_Agent_TakeHome_Task_Dscribe.pdf` — the assignment spec (the source of truth for requirements).
- `discharge_agent_loop.svg` — diagram of the agent's five-phase loop.
- `discharge_agent_system_architecture.svg` — diagram of the full system (ingestion, agent core, tools, outputs).
- `patient 2 (1).pdf` — synthetic patient source notes (the input data).
- `README.md` — a stub.

The architecture below is the **intended design** captured in those two SVGs and the task PDF. Treat it as the plan to build against, not as existing code. When you implement, keep the diagrams and code in sync.

Environment: Python 3.12.10 is available. No dependencies are installed yet — expected stack is the OpenAI SDK (`openai`) and `pdfplumber` (used only to render pages to images — see Ingestion). There is no build/lint/test tooling, `requirements.txt`, or entrypoint yet; create them as part of the build.

**LLM provider: OpenAI only.** Brain/planner = `gpt-5-mini`. Vision OCR = `gpt-4.1-mini`. (No Anthropic, no Gemini — earlier diagrams referencing Claude Sonnet / Gemini Flash are superseded by this note. Free-tier Gemini was rejected because it retains/trains on inputs, which conflicts with the task's "do not upload to a service that would retain it" rule; paid OpenAI API does not train on data by default.) `OPENAI_API_KEY` comes from the environment / a gitignored `.env` — never commit it.

## What this is

An **agentic AI system** that reads a patient's messy, incomplete source-note PDFs and produces a **structured discharge-summary draft for clinician review**. The hard part is judgment under uncertainty: the documents are verbose, incomplete, have pending labs, undocumented medication changes, and notes that contradict each other.

The single most important property — above feature completeness, above polish — is **no fabrication**. See the guardrail section below.

## The inviolable rule: no fabrication

The agent must **never invent or guess a clinical fact.** This is the core evaluation criterion.

- Every field in the output must be either (a) sourced from a document with a citation/provenance, or (b) explicitly marked `MISSING` / `PENDING` and flagged for clinician review. There is no third option — no plausible-sounding fill-ins.
- The output is **always a draft for review**, never an auto-finalized clinical document.
- Pending lab → say "pending", do not impute a value. Absent note → say "absent".
- Conflicting notes (e.g. two different discharge diagnoses) → **surface both and flag the conflict**; never silently pick one.
- Medication change with no documented reason → **flag for reconciliation**; never invent a rationale.
- Drug-interaction / safety concern found → **surface and escalate**, never bury.

In the intended design this is centralized in a `validate_and_set()` function (the "no-fab guardrail" node) — route every field write through it rather than setting state fields ad hoc, so the guarantee holds in one place.

## Intended architecture

### Ingestion (PDF → text)
**The provided data is image-only.** `patient 2 (1).pdf` is 71 pages, every page a full-page scanned image with **zero embedded text layer**. The content is mixed: most pages are *typed text rendered as an image* (clean printed admission/progress notes, labs), and some pages are *forms with genuine handwriting* (e.g. a "BED SORES" body diagram with handwritten annotations, vitals charts, nurse signatures).

Consequences for the build:
- **`pdfplumber` extracts no text here — do not use it as a text extractor.** Use it (or an equivalent) only to **render each page to a PNG**, then send that image to vision OCR.
- **Every page goes through vision OCR (`gpt-4.1-mini`)** — there is no typed-vs-handwritten routing for this dataset; the typed pages have no text layer either.
- Handwriting that the model cannot read confidently must be left `MISSING` / flagged, never guessed (see guardrail). Most required discharge fields live in the typed pages anyway; the handwritten nursing charts are largely supporting data.

### Agent core
- **Brain / planner:** OpenAI `gpt-5-mini` (chosen over `gpt-5-nano` — nano is too weak for the planning, conflict-detection, and reconciliation reasoning this task grades).
- **Loop:** a from-scratch **ReAct engine** — Think → Act → Observe. This must be a *real* agent loop that plans and **re-plans** from what it reads and what tools return, **not a fixed hardcoded pipeline**. (The task slightly prefers a clear from-scratch loop over frameworks like LangGraph/CrewAI, and you must be able to justify every decision the agent makes.)
- **AgentState:** ~12 fields, each carrying citations/provenance.
- **Control:** hard iteration cap (`MAX = 25` in the diagram) so the agent cannot run forever; plus a readable trace log.

### Tool registry (6 callable tools)
The agent decides *when* to call each:
- `parse_doc` — ingest/extract a source document.
- `extract_field` — pull a specific field from parsed content.
- `flag_review` — escalate / "flag for clinician review" (mockable).
- `reconcile` — medication reconciliation (admission vs. discharge).
- `validate_set` — the guardrail write path (`validate_and_set()`).
- `drug_interaction` — drug-interaction lookup (mockable).

`flag_review` and `drug_interaction` are side tools that branch off the conflict/gap and reconcile/draft phases.

### The five-phase loop (`discharge_agent_loop.svg`)
1. **Ingest & plan** — read PDFs, build the agenda.
2. **Extract loop** — per document, per section.
3. **Conflict & gap analysis** — find missing fields and contradictions.
4. **Reconcile & draft** — medications, procedures, hospital-course summary.
5. **Validate & output** — cap check, emit trace.

A **re-plan arrow loops from Validate back into the Extract loop** — that feedback edge is what makes this an agent rather than a pipeline.

### Outputs (produce these for every patient)
- `discharge_summary.md` — the structured draft for review.
- `trace.json` — step-by-step agent log.

The trace must be readable and, for each step, show: **reasoning → tool/action chosen → inputs → result → next decision** (Observability requirement).

## Required output sections

The discharge summary must contain: patient demographics · admission & discharge dates · principal and secondary diagnoses · hospital course · procedures · **discharge medications with changes from admission clearly noted** · allergies · follow-up instructions · **pending results** · discharge condition.

## Robustness requirements (build these in, don't bolt on)

- Tool calls and document reads can fail, time out, or return empty. The agent must **retry, fall back, or report — never crash, and never behave as if a failed call succeeded.**
- Enforce the step cap as a hard stop, not a suggestion.

## Part 2 — Learning from doctor edits (required)

**Both Part 1 and Part 2 are committed, required deliverables for this project** — both are needed to advance in the hiring process, so Part 2 is not optional here. Build it as:
- **Simulated reviewer:** a stand-in "doctor" applying a consistent editing policy that is *hidden from the agent*, producing `(draft, edited)` pairs.
- **Reward signal:** derived from edits — e.g. section-level match rate or normalized edit distance (less editing = higher reward).
- **Learning mechanism:** choose and justify (contextual bandit over prompt/template strategies, DPO/SFT on pairs, learned reward model + best-of-N, or structured correction-memory injected into prompts).
- **Must show** before/after on a **held-out** set, with an improvement curve over iterations.
- **Safety caveat:** optimizing to reduce edits can be gamed (an agent gets vaguer or mimics style instead of getting the medicine right). The learning loop must **not degrade the Part 1 no-fabrication guarantees**.

## Hard constraints

- **Keep API keys out of the repo.** `OPENAI_API_KEY` via environment variable / a gitignored `.env`. The task permits any provider; this project commits to OpenAI only (see the LLM provider note above).
- **Synthetic data only.** Do not upload the patient PDFs to any third-party service that would retain them, and never introduce real patient data.
- The task nominally suggests ~one working day, but **both Part 1 and Part 2 must be completed** for this project — treat neither as optional. The README must still state clearly what is done and any known limitations.
