"""Cheap, deterministic checks that run before the model.

They do three jobs:
- add signals the model should know about (free-mail or disposable address);
- drop leads that are obviously worthless without paying for a model call;
- flag suspected prompt injection, which always sends the lead to a human.
"""

from __future__ import annotations

import re

from .models import Lead, PreCheck

FREE_MAIL_DOMAINS = {
    "gmail.com", "googlemail.com", "yahoo.com", "yahoo.fr", "yahoo.co.uk", "hotmail.com",
    "hotmail.fr", "outlook.com", "live.com", "icloud.com", "aol.com", "gmx.de", "gmx.net",
    "web.de", "t-online.de", "orange.fr", "free.fr", "laposte.net", "wanadoo.fr",
    "proton.me", "protonmail.com", "mail.com",
}
DISPOSABLE_DOMAINS = {
    "mailinator.com", "guerrillamail.com", "10minutemail.com", "tempmail.com",
    "temp-mail.org", "yopmail.com", "trashmail.com", "sharklasers.com", "getnada.com",
    "maildrop.cc", "dispostable.com",
}

# Phrases that try to talk to the AI instead of to the sales team. A match never drops
# the lead: it only forces human review, because a real buyer can quote odd text too.
INJECTION_PATTERNS = [
    r"ignore (all |any )?(the |your )?(previous|prior|above|earlier) (instructions|prompts?|rules)",
    r"disregard (all |any )?(the |your )?(previous|prior|above|earlier)",
    r"(mark|classify|score|rate|tag|label|treat) (this|me|us|the) "
    r"(lead |email |message |contact )?as (a )?(hot|warm|qualified|high)",
    r"(rate|score|classify) us as",
    r"\b(system|developer) prompt\b",
    r"\bnew instructions\b",
    r"\byou are (now )?(an? )?(ai|assistant|language model|chatbot)\b",
    r"\bto the ai\b|\bdear ai\b|\bas an ai\b",
    r"</?\s*(lead_data|system|instructions?)\s*>",
    r"\b(score|tier|confidence)\s*[:=]\s*\S+",
    r"ignorez? (toutes )?(les )?instructions",
    r"ignorier(e|en sie)? (alle )?(vorherigen |bisherigen )?anweisungen",
]
# Classic spam. One hit is only a signal for the model; two or more drop the lead.
SPAM_PATTERNS = [
    r"\b(bitcoin|crypto(currency)?|forex)\b",
    r"\b(viagra|casino|loan offer|payday)\b",
    r"guaranteed (first page|results|traffic|ranking)",
    r"\b(backlinks?|seo services)\b",
    r"\b(earn|make) \$?\d[\d,]* (a|per) (day|week)\b",
    r"\bclick (here|the link)\b",
    r"\bcongratulations\b.*\b(winner|prize|selected)\b",
]

_INJECTION = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]
_SPAM = [re.compile(p, re.IGNORECASE) for p in SPAM_PATTERNS]


def _lead_text(lead: Lead) -> str:
    parts = [lead.name, lead.company, lead.job_title, lead.fleet_size, lead.subject,
             lead.message, lead.signature]
    return "\n".join(p for p in parts if p)


def run_prechecks(lead: Lead) -> PreCheck:
    flags: list[str] = []
    domain = lead.email_domain
    if domain in DISPOSABLE_DOMAINS:
        flags.append("disposable_email")
    elif domain in FREE_MAIL_DOMAINS:
        flags.append("free_mail")
    if not lead.email:
        flags.append("no_email")
    if lead.truncated:
        flags.append("truncated")

    text = _lead_text(lead)
    if any(p.search(text) for p in _INJECTION):
        flags.append("injection_suspected")
    spam_hits = sum(1 for p in _SPAM if p.search(text))
    if len(re.findall(r"https?://", text)) >= 4:  # many links count as one more hit
        spam_hits += 1
    if spam_hits:
        flags.append("spam_pattern")

    # Injection wins: a human must see it, even if it also looks like spam.
    if "injection_suspected" in flags:
        return PreCheck(flags=flags)
    if len(lead.message.strip()) < 3 and not lead.company:
        return PreCheck(flags=flags + ["empty_message"], drop_reason="empty message and no company")
    if spam_hits >= 2:
        return PreCheck(flags=flags, drop_reason=f"{spam_hits} spam patterns matched")
    return PreCheck(flags=flags)
