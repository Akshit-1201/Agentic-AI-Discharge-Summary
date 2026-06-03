"""drug_interaction — MOCK interaction lookup.

This is a deliberately small, offline stand-in for a real interaction service —
enough to demonstrate that the agent *checks* for and *escalates* safety concerns
rather than ignoring them. It is NOT a clinical knowledge base.

Safety contract (matches the real-tool requirement): on failure we never assume
"no interaction" — the registry's retry/report wrapper turns a failure into an
explicit error the agent must observe. A clean "none found" result is always
qualified as a mock-DB limitation, not a clinical all-clear.
"""
from __future__ import annotations

# Known pairwise interactions, keyed by a frozenset of normalized drug names.
_INTERACTIONS: dict[frozenset, tuple[str, str]] = {
    frozenset({"warfarin", "aspirin"}): ("major", "Increased bleeding risk."),
    frozenset({"warfarin", "ibuprofen"}): ("major", "Increased GI bleeding risk."),
    frozenset({"levothyroxine", "pantoprazole"}): (
        "moderate", "PPIs can reduce levothyroxine absorption; separate dosing/monitor TSH."),
    frozenset({"levothyroxine", "calcium"}): (
        "moderate", "Calcium reduces levothyroxine absorption; separate by >=4h."),
    frozenset({"ciprofloxacin", "ondansetron"}): (
        "moderate", "Additive QT prolongation risk."),
    frozenset({"ondansetron", "metoclopramide"}): (
        "moderate", "Additive QT/extrapyramidal risk."),
    frozenset({"metformin", "contrast"}): (
        "major", "Risk of lactate acidosis around iodinated contrast; hold metformin."),
    frozenset({"spironolactone", "potassium"}): (
        "major", "Hyperkalemia risk."),
}

# Map common brand/synonyms -> normalized generic used as keys above.
_SYNONYMS = {
    "pan": "pantoprazole", "pantodac": "pantoprazole", "pantop": "pantoprazole",
    "thyronorm": "levothyroxine", "eltroxin": "levothyroxine", "thyroxine": "levothyroxine",
    "emeset": "ondansetron", "ondem": "ondansetron", "zofran": "ondansetron",
    "perinorm": "metoclopramide", "reglan": "metoclopramide",
    "cifran": "ciprofloxacin", "cipro": "ciprofloxacin",
    "ecosprin": "aspirin", "asa": "aspirin",
}


def _normalize(name: str) -> str:
    n = "".join(ch for ch in (name or "").lower() if ch.isalpha() or ch == " ").strip()
    n = n.split()[0] if n.split() else n  # first token (drop dose/form words)
    return _SYNONYMS.get(n, n)


def drug_interaction(meds) -> dict:
    """Check a list of drug names/strings for known pairwise interactions (mock)."""
    if isinstance(meds, str):
        meds = [m for m in meds.replace(";", ",").split(",") if m.strip()]
    names = sorted({_normalize(m) for m in (meds or []) if _normalize(m)})

    found = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            sev_msg = _INTERACTIONS.get(frozenset({names[i], names[j]}))
            if sev_msg:
                found.append({
                    "pair": [names[i], names[j]],
                    "severity": sev_msg[0],
                    "description": sev_msg[1],
                })
    return {
        "ok": True,
        "checked": names,
        "interactions": found,
        "source": "MOCK interaction DB — not for clinical use",
        "note": ("No interaction in the mock DB does NOT mean none exist."
                 if not found else "Surface and escalate to the reviewer."),
    }
