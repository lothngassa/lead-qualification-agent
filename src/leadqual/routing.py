"""Turn a score into an action. Plain rules, no model: easy to read, test and audit."""

from __future__ import annotations

from .models import Route, ScoreResult

REVIEW_THRESHOLD = 0.6  # below this confidence, a person decides


def route(result: ScoreResult, flags: list[str], threshold: float = REVIEW_THRESHOLD) -> tuple[Route, str]:
    """Return (route, reason). The order matters: safety rules come before the tier."""
    if "injection_suspected" in flags or result.injection_suspected:
        return "human_review", "suspected prompt injection"
    if result.confidence < threshold:
        return "human_review", f"low confidence ({result.confidence:.2f} < {threshold})"
    if result.tier in ("hot", "warm"):
        return "crm", f"{result.tier} lead"
    if result.tier == "cold":
        return "nurture", "cold lead, kept for the nurture list"
    return "drop", "not a lead: " + (result.reasons[0] if result.reasons else "no reason given")
