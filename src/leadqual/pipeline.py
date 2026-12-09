"""The whole flow for one lead: pre-checks, score, route, then act."""

from __future__ import annotations

import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .crm import CRM
from .models import Decision, Lead
from .prechecks import run_prechecks
from .routing import REVIEW_THRESHOLD, route
from .scorer import Scorer


class DecisionLog:
    """Every decision is stored. Rows with route = human_review form the review queue."""

    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS decisions (
                lead_id TEXT PRIMARY KEY, created_at TEXT, route TEXT, tier TEXT,
                reason TEXT, lead_json TEXT, decision_json TEXT)""")

    def record(self, lead: Lead, decision: Decision) -> None:
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute(
                "INSERT OR REPLACE INTO decisions VALUES (?, ?, ?, ?, ?, ?, ?)",
                (decision.lead_id, datetime.now(timezone.utc).isoformat(), decision.route,
                 decision.tier, decision.route_reason, lead.model_dump_json(),
                 decision.model_dump_json()),
            )

    def review_queue(self) -> list[str]:
        with closing(sqlite3.connect(self.path)) as conn:
            rows = conn.execute("SELECT lead_id FROM decisions WHERE route = 'human_review'")
            return [row[0] for row in rows]


class Pipeline:
    def __init__(self, scorer: Scorer, crm: CRM, log: DecisionLog | None = None,
                 threshold: float = REVIEW_THRESHOLD) -> None:
        self.scorer = scorer
        self.crm = crm
        self.log = log
        self.threshold = threshold

    def decide(self, lead: Lead) -> Decision:
        """Pure decision, no side effects. The eval calls this directly."""
        start = time.perf_counter()
        check = run_prechecks(lead)
        if check.drop_reason:  # obvious junk: no model call needed
            return Decision(lead_id=lead.lead_id, tier="not_a_lead", score=0, confidence=1.0,
                            route="drop", route_reason=f"pre-check: {check.drop_reason}",
                            flags=check.flags)
        try:
            result = self.scorer.score(lead, check.flags)
        except Exception as exc:  # any failure (network, refusal, bad JSON) goes to a person
            return Decision(lead_id=lead.lead_id, tier=None, score=None, confidence=None,
                            route="human_review", route_reason="scoring failed",
                            flags=check.flags, error=f"{type(exc).__name__}: {exc}"[:300],
                            latency_ms=int((time.perf_counter() - start) * 1000))
        action, reason = route(result, check.flags, self.threshold)
        return Decision(lead_id=lead.lead_id, tier=result.tier, score=result.score,
                        confidence=result.confidence, route=action, route_reason=reason,
                        flags=check.flags, result=result,
                        latency_ms=int((time.perf_counter() - start) * 1000))

    def process(self, lead: Lead) -> Decision:
        """Decide, then act: only the "crm" route touches the CRM."""
        decision = self.decide(lead)
        if decision.route == "crm":
            try:
                decision.crm_id = self.crm.push(lead, decision)
            except Exception as exc:  # the CRM is down: keep the lead, let a person retry
                decision.route, decision.route_reason = "human_review", "CRM push failed"
                decision.error = f"{type(exc).__name__}: {exc}"[:300]
        if self.log is not None:
            self.log.record(lead, decision)
        return decision
