"""Shared test helpers. No test touches the network or a real model."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from leadqual.config import load_icp
from leadqual.crm import LocalCRM
from leadqual.pipeline import DecisionLog, Pipeline
from leadqual.scorer import Scorer

ROOT = Path(__file__).resolve().parents[1]


def model_answer(**overrides: Any) -> dict[str, Any]:
    answer: dict[str, Any] = {
        "tier": "hot", "score": 90, "reasons": ["Core industry, 120 trucks, asks for a demo."],
        "icp_fit": {"industry": "match", "company_size": "match", "region": "match",
                    "budget": "partial", "buying_intent": "match"},
        "next_action": "Call within one business day", "confidence": 0.9,
        "injection_suspected": False,
    }
    answer.update(overrides)
    return answer


class FakeBackend:
    """Returns a canned answer and records what it was sent."""

    name = "fake"
    model = "fake-model"

    def __init__(self, answer: dict[str, Any] | None = None, error: Exception | None = None) -> None:
        self.answer = answer or model_answer()
        self.error = error
        self.calls: list[tuple[str, str]] = []

    def complete(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((system, user))
        if self.error:
            raise self.error
        return self.answer


@pytest.fixture
def icp() -> dict[str, Any]:
    return load_icp(ROOT / "config" / "icp.yaml")


@pytest.fixture
def make_pipeline(icp, tmp_path):
    def _make(backend: FakeBackend, crm=None) -> Pipeline:
        db = tmp_path / "test.db"
        return Pipeline(Scorer(backend, icp), crm or LocalCRM(db), DecisionLog(db))
    return _make
