"""CLI entrypoint.

    python -m src.main ingest [patient_id ...]   # render + OCR + segment

With no patient id, every folder under data/ is processed. The agent `run`
command is added in a later phase.
"""
from __future__ import annotations

import argparse
import json
import sys

from .config import DATA_DIR, OUTPUT_DIR, MAX_STEPS
from .ingestion.pipeline import ingest_patient


def _all_patients() -> list[str]:
    if not DATA_DIR.is_dir():
        return []
    return sorted(p.name for p in DATA_DIR.iterdir() if p.is_dir())


def cmd_ingest(args: argparse.Namespace) -> int:
    patients = args.patient_ids or _all_patients()
    if not patients:
        print(f"No patient folders found under {DATA_DIR}.", file=sys.stderr)
        return 1
    for pid in patients:
        print(f"\n=== Ingesting {pid} ===")
        try:
            ingest_patient(pid, verbose=not args.quiet)
        except (RuntimeError, FileNotFoundError) as e:
            print(f"ERROR: {e}", file=sys.stderr)
            return 1
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    from .agent.loop import run_agent
    patients = args.patient_ids or _all_patients()
    if not patients:
        print(f"No patient folders found under {DATA_DIR}.", file=sys.stderr)
        return 1
    for pid in patients:
        corpus_path = OUTPUT_DIR / pid / "ocr_corpus.json"
        if not corpus_path.exists():
            print(f"[run] no corpus for {pid}; ingesting first ...")
            try:
                ingest_patient(pid, verbose=not args.quiet)
            except (RuntimeError, FileNotFoundError) as e:
                print(f"ERROR: {e}", file=sys.stderr)
                return 1
        corpus = json.loads(corpus_path.read_text(encoding="utf-8"))
        print(f"\n=== Running agent on {pid} ===")
        try:
            run_agent(corpus, verbose=not args.quiet,
                      fail_tools=args.fail_tool, max_steps=args.max_steps)
        except (RuntimeError, FileNotFoundError) as e:
            print(f"ERROR: {e}", file=sys.stderr)
            return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="discharge-agent")
    sub = parser.add_subparsers(dest="command", required=True)

    p_ing = sub.add_parser("ingest", help="render + OCR + segment a patient's PDFs")
    p_ing.add_argument("patient_ids", nargs="*", help="e.g. patient_2 (default: all)")
    p_ing.add_argument("-q", "--quiet", action="store_true", help="suppress per-page log")
    p_ing.set_defaults(func=cmd_ingest)

    p_run = sub.add_parser("run", help="run the discharge-summary agent on a patient")
    p_run.add_argument("patient_ids", nargs="*", help="e.g. patient_2 (default: all)")
    p_run.add_argument("-q", "--quiet", action="store_true", help="suppress live trace")
    p_run.add_argument("--max-steps", type=int, default=MAX_STEPS,
                       help=f"hard reasoning-turn cap (default {MAX_STEPS})")
    p_run.add_argument("--fail-tool", action="append", metavar="TOOL",
                       help="inject a forced failure for a tool (robustness testing)")
    p_run.set_defaults(func=cmd_run)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
