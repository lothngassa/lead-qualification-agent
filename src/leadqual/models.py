"""Data shapes shared by every module. Pydantic validates them at the edges."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

Tier = Literal["hot", "warm", "cold", "not_a_lead"]
Fit = Literal["match", "partial", "mismatch", "unknown"]
Route = Literal["crm", "nurture", "drop", "human_review"]
TIERS: tuple[Tier, ...] = ("hot", "warm", "cold", "not_a_lead")


class Lead(BaseModel):
    """One inbound lead, normalised from a web form or an email."""

    lead_id: str
    channel: Literal["form", "email"]
    received_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    name: str | None = None
    email: str | None = None
    company: str | None = None
    job_title: str | None = None
    country: str | None = None
    fleet_size: str | None = None  # kept as free text: "about 40", "40-60", "120 trucks"
    form_page: str | None = None  # which form was used: demo-request, pricing, whitepaper...
    subject: str | None = None
    message: str = ""
    signature: str | None = None  # short email signature, it often holds the job title
    truncated: bool = False

    @property
    def email_domain(self) -> str | None:
        if not self.email or "@" not in self.email:
            return None
        return self.email.rsplit("@", 1)[1].lower()


class IcpFit(BaseModel):
    industry: Fit
    company_size: Fit
    region: Fit
    budget: Fit
    buying_intent: Fit


class ScoreResult(BaseModel):
    """What the model returns. Field order and names match SCORE_SCHEMA in scorer.py."""

    tier: Tier
    score: int = Field(ge=0, le=100)
    reasons: list[str]
    icp_fit: IcpFit
    next_action: str
    confidence: float = Field(ge=0, le=1)
    injection_suspected: bool


class PreCheck(BaseModel):
    """Result of the cheap deterministic checks that run before the model."""

    flags: list[str] = []
    drop_reason: str | None = None  # set when the lead is dropped without calling the model


class Decision(BaseModel):
    """The final outcome for one lead: what the agent decided and why."""

    lead_id: str
    tier: Tier | None  # None only when scoring failed
    score: int | None
    confidence: float | None
    route: Route
    route_reason: str
    flags: list[str]
    result: ScoreResult | None = None
    latency_ms: int = 0
    error: str | None = None
    crm_id: str | None = None
