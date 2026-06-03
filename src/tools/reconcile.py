"""reconcile — medication reconciliation: admission meds vs discharge meds.

Deterministic diff (the agent extracts the two med lists first, then calls this).
Classifies each drug as added / stopped / changed / continued, and surfaces any
change that lacks a documented reason — which the agent must then flag for
reconciliation rather than invent a rationale for.
"""
from __future__ import annotations


def _key(med) -> str:
    """Normalized drug name (first alpha token) used to match across lists."""
    if isinstance(med, dict):
        name = med.get("name", "")
    else:
        name = str(med)
    toks = "".join(c.lower() if (c.isalpha() or c == " ") else " " for c in name).split()
    return toks[0] if toks else ""


def _detail(med) -> dict:
    if isinstance(med, dict):
        return {k: med.get(k) for k in ("name", "dose", "route", "freq", "reason") if med.get(k)}
    return {"name": str(med)}


def _changed(a: dict, b: dict) -> bool:
    return any((a.get(k) or "") != (b.get(k) or "") for k in ("dose", "route", "freq"))


def reconcile(adm_meds, dis_meds) -> dict:
    """Return a structured reconciliation of admission vs discharge medications."""
    adm = {_key(m): _detail(m) for m in (adm_meds or []) if _key(m)}
    dis = {_key(m): _detail(m) for m in (dis_meds or []) if _key(m)}

    added, stopped, changed, continued = [], [], [], []
    for k, d in dis.items():
        if k not in adm:
            added.append(d)
        elif _changed(adm[k], d):
            changed.append({"from": adm[k], "to": d})
        else:
            continued.append(d)
    for k, a in adm.items():
        if k not in dis:
            stopped.append(a)

    # Changes (added/stopped/dose-changed) that carry no documented reason.
    def _no_reason(item: dict) -> bool:
        target = item.get("to", item)
        return not (target.get("reason"))

    needs_reason = (
        [{"change": "added", **m} for m in added if _no_reason(m)]
        + [{"change": "stopped", **m} for m in stopped if _no_reason(m)]
        + [{"change": "changed", **c} for c in changed if _no_reason(c)]
    )

    return {
        "ok": True,
        "added": added,
        "stopped": stopped,
        "changed": changed,
        "continued": continued,
        "changes_without_documented_reason": needs_reason,
        "note": ("Flag each undocumented change for reconciliation; do NOT invent a reason."
                 if needs_reason else "All changes have a documented reason or none detected."),
    }
