"""Settings from environment variables, and the factory that wires the pipeline together."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .backends import AnthropicBackend, Backend, ClaudeCodeBackend
from .crm import CRM, HubSpotCRM, LocalCRM
from .pipeline import DecisionLog, Pipeline
from .scorer import Scorer

ROOT = Path(__file__).resolve().parents[2]
ICP_KEYS = ("company", "product", "industries", "company_size", "regions",
            "budget_signals", "buying_intent_signals", "disqualifiers")


@dataclass
class Settings:
    model: str = field(default_factory=lambda: os.environ.get("LEADQUAL_MODEL", "claude-opus-5-5"))
    effort: str = field(default_factory=lambda: os.environ.get("LEADQUAL_EFFORT", "low"))
    backend: str = field(default_factory=lambda: os.environ.get("LEADQUAL_BACKEND", "anthropic"))
    crm: str = field(default_factory=lambda: os.environ.get("LEADQUAL_CRM", "local"))
    db_path: str = field(default_factory=lambda: os.environ.get("LEADQUAL_DB", str(ROOT / "data" / "leadqual.db")))
    icp_path: str = field(default_factory=lambda: os.environ.get("LEADQUAL_ICP", str(ROOT / "config" / "icp.yaml")))


def load_icp(path: str | Path) -> dict[str, Any]:
    icp = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    missing = [k for k in ICP_KEYS if k not in icp]
    if missing:
        raise ValueError(f"{path} is missing keys: {', '.join(missing)}")
    return icp


def make_backend(settings: Settings) -> Backend:
    if settings.backend == "anthropic":
        return AnthropicBackend(settings.model, settings.effort)
    if settings.backend == "claude-code":
        return ClaudeCodeBackend(settings.model, settings.effort)
    raise ValueError(f"unknown backend: {settings.backend}")


def make_crm(settings: Settings) -> CRM:
    if settings.crm == "local":
        return LocalCRM(settings.db_path)
    if settings.crm == "hubspot":
        return HubSpotCRM()
    raise ValueError(f"unknown CRM: {settings.crm}")


def build_pipeline(settings: Settings | None = None) -> Pipeline:
    settings = settings or Settings()
    scorer = Scorer(make_backend(settings), load_icp(settings.icp_path))
    return Pipeline(scorer, make_crm(settings), DecisionLog(settings.db_path))
