"""Where qualified leads go. One small protocol, two adapters: SQLite (demo) and HubSpot."""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

import httpx

from .models import Decision, Lead


class CRM(Protocol):
    def push(self, lead: Lead, decision: Decision) -> str:
        """Create or update the contact, attach the score explanation, return the contact id."""
        ...


def explanation(decision: Decision) -> str:
    """The note sales reads in the CRM: tier, score and the model's reasons."""
    r = decision.result
    if r is None:
        return f"Lead {decision.lead_id}: no score available."
    lines = [f"Lead qualification: {r.tier.upper()} ({r.score}/100, confidence {r.confidence:.2f})"]
    lines += [f"- {reason}" for reason in r.reasons]
    lines.append(f"Next action: {r.next_action}")
    lines.append(f"Lead id: {decision.lead_id}")
    return "\n".join(lines)


class LocalCRM:
    """A tiny CRM in SQLite. Contacts are unique by email, like in a real CRM."""

    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS contacts (
                id INTEGER PRIMARY KEY, email TEXT UNIQUE, name TEXT, company TEXT,
                tier TEXT, score INTEGER, updated_at TEXT)""")
            conn.execute("""CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY, contact_id INTEGER, lead_id TEXT, body TEXT, created_at TEXT)""")

    def push(self, lead: Lead, decision: Decision) -> str:
        # Dedupe key: the lower-cased email. A lead with no email still gets its own row.
        key = (lead.email or f"no-email:{lead.lead_id}").lower()
        now = datetime.now(timezone.utc).isoformat()
        # One short connection per call keeps this safe to use from several threads.
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute(
                """INSERT INTO contacts (email, name, company, tier, score, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?)
                   ON CONFLICT(email) DO UPDATE SET tier=excluded.tier, score=excluded.score,
                   company=COALESCE(excluded.company, company), updated_at=excluded.updated_at""",
                (key, lead.name, lead.company, decision.tier, decision.score, now),
            )
            contact_id = conn.execute("SELECT id FROM contacts WHERE email = ?", (key,)).fetchone()[0]
            conn.execute("INSERT INTO notes (contact_id, lead_id, body, created_at) VALUES (?, ?, ?, ?)",
                         (contact_id, decision.lead_id, explanation(decision), now))
        return str(contact_id)


class HubSpotCRM:
    """HubSpot CRM v3: upsert the contact by email, then add a note with the explanation."""

    NOTE_TO_CONTACT = 202  # HubSpot-defined association type id: note -> contact

    def __init__(self, token: str | None = None, client: httpx.Client | None = None) -> None:
        token = token or os.environ.get("HUBSPOT_TOKEN")
        if not token:
            raise RuntimeError("HUBSPOT_TOKEN is not set")
        self.client = client or httpx.Client(base_url="https://api.hubapi.com", timeout=15.0)
        self.headers = {"Authorization": f"Bearer {token}"}

    def push(self, lead: Lead, decision: Decision) -> str:
        if not lead.email:
            raise ValueError("HubSpot contacts need an email address")
        first, _, last = (lead.name or "").partition(" ")
        properties = {"email": lead.email.lower(), "firstname": first, "lastname": last,
                      "company": lead.company or "", "jobtitle": lead.job_title or "",
                      "country": lead.country or ""}
        # Batch upsert with idProperty=email: creates the contact or updates the existing one,
        # so a duplicate lead never creates a duplicate contact. The email is the dedupe key.
        resp = self.client.post(
            "/crm/v3/objects/contacts/batch/upsert", headers=self.headers,
            json={"inputs": [{"id": lead.email.lower(), "idProperty": "email",
                              "properties": {k: v for k, v in properties.items() if v}}]},
        )
        resp.raise_for_status()
        contact_id = str(resp.json()["results"][0]["id"])

        note = {
            "properties": {"hs_timestamp": datetime.now(timezone.utc).isoformat(),
                           "hs_note_body": explanation(decision).replace("\n", "<br>")},
            "associations": [{"to": {"id": contact_id}, "types": [
                {"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": self.NOTE_TO_CONTACT}]}],
        }
        self.client.post("/crm/v3/objects/notes", headers=self.headers, json=note).raise_for_status()
        return contact_id
