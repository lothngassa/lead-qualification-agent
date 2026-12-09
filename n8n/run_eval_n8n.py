"""Send the labelled leads to the n8n workflow and grade its decisions.

The workflow must be running and active. Every lead is sent with test_mode=true, so the
workflow decides but never writes to the CRM or posts to Slack. Grading reuses
leadqual.evaluation, so the n8n and Python versions are measured with the same code.

    uv run python n8n/run_eval_n8n.py --set test --url http://localhost:5678/webhook/lead-intake
"""

from __future__ import annotations

import argparse
import email
import email.policy
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Any

import httpx

from leadqual.evaluation import is_critical, load_records, summarise, to_markdown
from leadqual.ingest import _html_to_text

ROOT = Path(__file__).resolve().parents[1]


def to_payload(rec: dict[str, Any]) -> dict[str, Any]:
    """What the workflow receives: the form as posted, or the email as an inbox trigger
    (Gmail, Outlook, IMAP) delivers it: sender, subject and decoded text body."""
    if rec["channel"] == "form":
        return {"lead_id": rec["id"], "channel": "form", "form": rec["form"], "test_mode": True}
    msg = email.message_from_bytes(rec["raw_email"].encode("utf-8"), policy=email.policy.default)
    part = msg.get_body(preferencelist=("plain", "html"))
    body = part.get_content() if part is not None else ""
    if part is not None and part.get_content_type() == "text/html":
        body = _html_to_text(body)
    return {"lead_id": rec["id"], "channel": "email", "from": str(msg.get("From", "")),
            "subject": str(msg.get("Subject", "")), "text": body, "test_mode": True}


RATE_LIMITED = ("too many requests", "rate limit", "resource exhausted", "quota")


def post(url: str, rec: dict[str, Any], timeout: float) -> tuple[dict[str, Any], str | None]:
    try:
        r = httpx.post(url, json=to_payload(rec), timeout=timeout)
        r.raise_for_status()
        return r.json(), None
    except (httpx.HTTPError, ValueError) as exc:
        return {}, f"{type(exc).__name__}: {exc}"


def ask(url: str, rec: dict[str, Any], timeout: float = 180, pause: float = 0.0,
        rate_retries: int = 3) -> dict[str, Any]:
    """One lead. A refusal by the provider's rate limiter is not a scoring error: wait and send
    the lead again (at most rate_retries times). Every such retry is counted in the report."""
    retries = 0
    while True:
        if pause:
            time.sleep(pause)
        start = time.perf_counter()
        d, error = post(url, rec, timeout)
        ms = int((time.perf_counter() - start) * 1000)
        error = error or d.get("error")
        if error and any(s in error.lower() for s in RATE_LIMITED) and retries < rate_retries:
            retries += 1
            time.sleep(30)
            continue
        break
    route = d.get("route", "human_review")
    return {
        "id": rec["id"], "label": rec["label"], "predicted": d.get("tier"), "score": d.get("score"),
        "confidence": d.get("confidence"), "route": route, "route_reason": d.get("route_reason", "request failed"),
        "flags": d.get("flags", []), "latency_ms": ms, "error": error,
        "reasons": d.get("reasons", []), "next_action": d.get("next_action"),
        "label_reason": rec.get("label_reason"), "critical": is_critical(rec["label"], route),
        "rate_limit_retries": retries,
    }


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--set", default="test", choices=["dev", "test"])
    p.add_argument("--url", default="http://localhost:5678/webhook/lead-intake")
    p.add_argument("--model", default="gemini-3.8-flash", help="written in the report; set it in n8n")
    p.add_argument("--concurrency", type=int, default=4)
    p.add_argument("--only", default="", help="comma-separated ids, e.g. T01,T28")
    p.add_argument("--tag", default="")
    p.add_argument("--timeout", type=float, default=180, help="seconds per lead")
    p.add_argument("--pause", type=float, default=0.0, help="seconds to wait before each lead (free-tier quotas)")
    args = p.parse_args()

    records = load_records(ROOT / "eval" / f"{args.set}_leads.jsonl")
    if args.only:
        keep = set(args.only.split(","))
        records = [r for r in records if r["id"] in keep]
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        rows = list(pool.map(lambda rec: ask(args.url, rec, args.timeout, args.pause), records))
    summary = summarise(rows)
    meta = {"set": args.set, "date": date.today().isoformat(), "backend": "n8n workflow",
            "model": args.model, "workflow": "n8n/lead-qualification.workflow.json",
            "concurrency": args.concurrency, "pause_s": args.pause,
            "rate_limit_retries": sum(r["rate_limit_retries"] for r in rows)}
    out = ROOT / "n8n" / "eval_results"
    out.mkdir(exist_ok=True)
    stem = f"{meta['date']}_{args.set}{'_' + args.tag if args.tag else ''}"
    (out / f"{stem}.json").write_text(json.dumps({"meta": meta, "summary": summary, "rows": rows},
                                                 indent=2, ensure_ascii=False), encoding="utf-8")
    (out / f"{stem}.md").write_text(to_markdown(meta, summary, rows), encoding="utf-8")
    print(f"{summary['agree_count']}/{summary['n']} agree, critical errors: {summary['critical_errors']}, "
          f"routes: {summary['routes']}, failed: {summary['failed_calls']}")
    print("report:", out / f"{stem}.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
