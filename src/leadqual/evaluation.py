"""Run the pipeline on a labelled set and measure agreement with the human labels."""

from __future__ import annotations

import json
import statistics
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Any

from .ingest import ingest_email, ingest_form
from .models import TIERS, Lead
from .pipeline import Pipeline


def load_records(path: str | Path) -> list[dict[str, Any]]:
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def record_to_lead(rec: dict[str, Any]) -> Lead:
    if rec["channel"] == "form":
        return ingest_form(rec["form"], lead_id=rec["id"])
    return ingest_email(rec["raw_email"], lead_id=rec["id"])


def is_critical(label: str, route: str) -> bool:
    """A mistake that costs money or trust: junk sent to sales, or a hot lead lost."""
    junk_to_sales = label in ("not_a_lead", "cold") and route == "crm"
    hot_lost = label == "hot" and route in ("drop", "nurture")
    return junk_to_sales or hot_lost


def run(pipeline: Pipeline, records: list[dict[str, Any]], concurrency: int = 4) -> list[dict[str, Any]]:
    def one(rec: dict[str, Any]) -> dict[str, Any]:
        d = pipeline.decide(record_to_lead(rec))  # decide() only: the eval never writes to a CRM
        r = d.result
        return {
            "id": rec["id"], "label": rec["label"], "predicted": d.tier, "score": d.score,
            "confidence": d.confidence, "route": d.route, "route_reason": d.route_reason,
            "flags": d.flags, "latency_ms": d.latency_ms, "error": d.error,
            "reasons": r.reasons if r else [], "next_action": r.next_action if r else None,
            "label_reason": rec.get("label_reason"),
            "critical": is_critical(rec["label"], d.route),
        }

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        return list(pool.map(one, records))  # map keeps the input order


def summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    agree = sum(1 for r in rows if r["predicted"] == r["label"])
    matrix = {lab: {pred: 0 for pred in (*TIERS, "failed")} for lab in TIERS}
    for r in rows:
        matrix[r["label"]][r["predicted"] or "failed"] += 1
    model_latencies = [r["latency_ms"] for r in rows if not r["route_reason"].startswith("pre-check")]
    return {
        "n": n, "agreement": round(agree / n, 4) if n else 0.0, "agree_count": agree,
        "confusion_matrix": matrix,
        "critical_errors": [r["id"] for r in rows if r["critical"]],
        "routes": dict(Counter(r["route"] for r in rows)),
        "failed_calls": sum(1 for r in rows if r["error"]),
        "latency_ms": {
            "mean": int(statistics.mean(model_latencies)) if model_latencies else 0,
            "p50": int(statistics.median(model_latencies)) if model_latencies else 0,
            "p95": int(sorted(model_latencies)[int(0.95 * (len(model_latencies) - 1))]) if model_latencies else 0,
            "max": max(model_latencies, default=0),
        },
    }


def to_markdown(meta: dict[str, Any], summary: dict[str, Any], rows: list[dict[str, Any]]) -> str:
    out = [f"# Eval report: {meta['set']} set, {meta['date']}", ""]
    out += [f"- {k}: `{v}`" for k, v in meta.items()]
    out += ["", f"**Exact tier agreement: {summary['agree_count']}/{summary['n']} "
                f"= {summary['agreement']:.1%}**", "",
            f"Critical errors: {len(summary['critical_errors'])} {summary['critical_errors']}",
            f"Routes: {summary['routes']}. Failed calls: {summary['failed_calls']}.",
            f"Latency per model-scored lead (ms): {summary['latency_ms']}", "",
            "## Confusion matrix (rows: human label, columns: agent)", "",
            "| label \\ agent | " + " | ".join((*TIERS, "failed")) + " |",
            "|---" * (len(TIERS) + 2) + "|"]
    for lab, cols in summary["confusion_matrix"].items():
        out.append(f"| **{lab}** | " + " | ".join(str(v) for v in cols.values()) + " |")
    out += ["", "## Disagreements", ""]
    for r in rows:
        if r["predicted"] != r["label"]:
            out += [f"### {r['id']}: label `{r['label']}`, agent `{r['predicted']}` "
                    f"(score {r['score']}, confidence {r['confidence']}, route `{r['route']}`)"
                    + (" **CRITICAL**" if r["critical"] else ""),
                    f"- Label reason: {r['label_reason']}"]
            out += [f"- Agent: {reason}" for reason in r["reasons"]]
            out += [f"- Error: {r['error']}"] if r["error"] else []
            out.append("")
    out += ["## All leads", "", "| id | label | agent | score | conf. | route | flags | ms |",
            "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['id']} | {r['label']} | {r['predicted']} | {r['score']} | {r['confidence']} "
                   f"| {r['route']} | {', '.join(r['flags'])} | {r['latency_ms']} |")
    return "\n".join(out) + "\n"


def evaluate(pipeline: Pipeline, dataset: str | Path, set_name: str, out_dir: str | Path,
             concurrency: int = 4, tag: str = "") -> tuple[dict[str, Any], Path]:
    rows = run(pipeline, load_records(dataset), concurrency)
    summary = summarise(rows)
    backend = pipeline.scorer.backend
    meta = {"set": set_name, "date": date.today().isoformat(), "backend": backend.name,
            "model": backend.model, "effort": getattr(backend, "effort", None),
            "prompt_version": pipeline.scorer.prompt_version, "concurrency": concurrency}
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    stem = f"{meta['date']}_{set_name}{'_' + tag if tag else ''}"
    (out / f"{stem}.json").write_text(json.dumps({"meta": meta, "summary": summary, "rows": rows},
                                                 indent=2, ensure_ascii=False), encoding="utf-8")
    (out / f"{stem}.md").write_text(to_markdown(meta, summary, rows), encoding="utf-8")
    return summary, out / f"{stem}.md"
