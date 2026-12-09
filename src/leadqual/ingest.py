"""Turn raw inputs (a web-form JSON payload or an RFC 822 email) into a clean Lead."""

from __future__ import annotations

import email
import email.policy
import html
import re
import uuid
from email.utils import parseaddr, parsedate_to_datetime
from typing import Any

from .models import Lead

MAX_MESSAGE_CHARS = 4000  # enough for any real enquiry, caps cost and injection surface
MAX_SIGNATURE_CHARS = 300

# Form builders name their fields differently. Map the common variants to one name.
FORM_ALIASES: dict[str, tuple[str, ...]] = {
    "name": ("name", "full_name", "fullname", "your_name"),
    "email": ("email", "email_address", "work_email"),
    "company": ("company", "company_name", "organisation", "organization"),
    "job_title": ("job_title", "title", "role", "position"),
    "country": ("country", "country_region"),
    "fleet_size": ("fleet_size", "vehicles", "number_of_vehicles", "fleet"),
    "message": ("message", "comments", "how_can_we_help", "details"),
    "form_page": ("form_page", "page", "form"),
}

# A line that starts a quoted reply. Everything from there down is an older message.
QUOTE_START = re.compile(
    r"^\s*(On .+ wrote:|Le .+ a écrit ?:|Am .+ schrieb .+:|El .+ escribió:"
    r"|-{2,} ?(Original Message|Message d'origine|Ursprüngliche Nachricht) ?-{2,}"
    r"|(From|De|Von) ?: .+)\s*$",
    re.IGNORECASE,
)
SIGNATURE_START = re.compile(r"^--\s*$")  # the standard "-- " signature delimiter
MOBILE_FOOTER = re.compile(
    r"^\s*(Sent from my \w+|Envoyé de mon \w+|Von meinem \w+ gesendet|Enviado desde mi \w+)", re.IGNORECASE
)
DISCLAIMER_START = re.compile(
    r"^\s*(CONFIDENTIALITY NOTICE|DISCLAIMER|This (e-?mail|message) (and any attachments )?"
    r"(is|are|may be) confidential)",
    re.IGNORECASE,
)


def new_lead_id() -> str:
    return "lead_" + uuid.uuid4().hex[:12]


def _clip(text: str, limit: int) -> tuple[str, bool]:
    text = text.strip()
    if len(text) <= limit:
        return text, False
    return text[:limit].rstrip() + " [...]", True


def _first(payload: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    for key in keys:
        value = payload.get(key)
        if value not in (None, ""):
            return str(value).strip()
    return None


def ingest_form(payload: dict[str, Any], lead_id: str | None = None) -> Lead:
    """Normalise a web-form submission. Unknown fields are ignored on purpose."""
    payload = {str(k).lower().strip(): v for k, v in payload.items()}
    fields = {name: _first(payload, keys) for name, keys in FORM_ALIASES.items()}
    if not fields["name"]:
        parts = [_first(payload, ("first_name", "firstname")), _first(payload, ("last_name", "lastname"))]
        fields["name"] = " ".join(p for p in parts if p) or None
    message, truncated = _clip(fields.pop("message") or "", MAX_MESSAGE_CHARS)
    return Lead(lead_id=lead_id or new_lead_id(), channel="form", message=message,
                truncated=truncated, **fields)


def clean_email_body(body: str) -> tuple[str, str | None]:
    """Remove quoted replies, mobile footers and disclaimers. Return (message, signature).

    The signature is kept apart, and short, because it often holds the sender's job title
    and company, which matter for scoring.
    """
    kept: list[str] = []
    signature: list[str] = []
    in_signature = False
    for line in body.replace("\r\n", "\n").split("\n"):
        if line.lstrip().startswith(">") or QUOTE_START.match(line) or DISCLAIMER_START.match(line):
            break  # the rest is an older message or legal boilerplate
        if MOBILE_FOOTER.match(line):
            continue
        if SIGNATURE_START.match(line):
            in_signature = True
            continue
        (signature if in_signature else kept).append(line.rstrip())
    message = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()
    sig_text = " | ".join(s.strip() for s in signature if s.strip())
    return message, (_clip(sig_text, MAX_SIGNATURE_CHARS)[0] or None)


def _html_to_text(markup: str) -> str:
    markup = re.sub(r"(?is)<(script|style).*?</\1>", "", markup)
    markup = re.sub(r"(?i)<br\s*/?>|</p>|</div>", "\n", markup)
    return html.unescape(re.sub(r"<[^>]+>", "", markup))


def ingest_email(raw: str | bytes, lead_id: str | None = None) -> Lead:
    """Parse a raw RFC 822 email with the standard library and normalise it."""
    # Parse bytes, not str: with a str, 8-bit body text ("São", "société") is decoded wrongly.
    data = raw.encode("utf-8") if isinstance(raw, str) else raw
    msg = email.message_from_bytes(data, policy=email.policy.default)
    name, address = parseaddr(str(msg.get("From", "")))
    part = msg.get_body(preferencelist=("plain", "html"))
    body = part.get_content() if part is not None else ""
    if part is not None and part.get_content_type() == "text/html":
        body = _html_to_text(body)
    message, signature = clean_email_body(body)
    message, truncated = _clip(message, MAX_MESSAGE_CHARS)
    extra: dict[str, Any] = {}
    if msg.get("Date"):
        try:
            extra["received_at"] = parsedate_to_datetime(str(msg["Date"]))
        except (TypeError, ValueError):
            pass  # a broken Date header is not worth rejecting the lead
    return Lead(
        lead_id=lead_id or new_lead_id(), channel="email", name=name or None,
        email=address or None, subject=str(msg.get("Subject", "")).strip() or None,
        message=message, signature=signature, truncated=truncated, **extra,
    )
