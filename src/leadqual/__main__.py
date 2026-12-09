"""Command line.

  uv run python -m leadqual score examples/form_hot.json
  uv run python -m leadqual score examples/email_support.eml
  uv run python -m leadqual eval --set dev --backend claude-code
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from .config import ROOT, Settings, build_pipeline, load_icp, make_backend
from .crm import LocalCRM
from .evaluation import evaluate
from .ingest import ingest_email, ingest_form
from .pipeline import Pipeline
from .scorer import Scorer


def cmd_score(args: argparse.Namespace) -> int:
    path = Path(args.file)
    text = path.read_text(encoding="utf-8")
    lead = ingest_form(json.loads(text)) if path.suffix == ".json" else ingest_email(text)
    settings = Settings(backend=args.backend) if args.backend else Settings()
    decision = build_pipeline(settings).process(lead)
    print(decision.model_dump_json(indent=2))
    return 0


def cmd_eval(args: argparse.Namespace) -> int:
    settings = Settings(backend=args.backend) if args.backend else Settings()
    scorer = Scorer(make_backend(settings), load_icp(settings.icp_path))
    with tempfile.TemporaryDirectory() as tmp:
        # decide() never pushes, but the pipeline needs a CRM object: give it a throwaway one.
        pipeline = Pipeline(scorer, LocalCRM(Path(tmp) / "eval.db"))
        dataset = ROOT / "eval" / f"{args.set}_leads.jsonl"
        summary, report = evaluate(pipeline, dataset, args.set, ROOT / "eval" / "results",
                                   args.concurrency, args.tag)
    print(f"{args.set}: agreement {summary['agree_count']}/{summary['n']} = {summary['agreement']:.1%}, "
          f"critical errors {len(summary['critical_errors'])}, report {report}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="leadqual")
    sub = parser.add_subparsers(dest="command", required=True)
    score = sub.add_parser("score", help="score one lead (.json form payload or raw email file)")
    score.add_argument("file")
    score.add_argument("--backend", choices=["anthropic", "claude-code"])
    ev = sub.add_parser("eval", help="run the labelled evaluation set")
    ev.add_argument("--set", choices=["dev", "test"], default="test")
    ev.add_argument("--backend", choices=["anthropic", "claude-code"])
    ev.add_argument("--concurrency", type=int, default=4)
    ev.add_argument("--tag", default="", help="suffix for the result files, e.g. run2")
    args = parser.parse_args(argv)
    return cmd_score(args) if args.command == "score" else cmd_eval(args)


if __name__ == "__main__":
    sys.exit(main())
