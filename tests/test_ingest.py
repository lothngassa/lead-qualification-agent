from leadqual.ingest import MAX_MESSAGE_CHARS, clean_email_body, ingest_email, ingest_form


def test_form_aliases_and_name_parts():
    lead = ingest_form({"First_Name": "Ana", "last_name": "Silva", "Work_Email": "ana@x.pt",
                        "Company_Name": "X Lda", "vehicles": 40, "comments": " Demo please "})
    assert lead.name == "Ana Silva"
    assert lead.email == "ana@x.pt" and lead.email_domain == "x.pt"
    assert lead.company == "X Lda" and lead.fleet_size == "40"
    assert lead.message == "Demo please" and lead.channel == "form"


def test_form_message_is_capped():
    lead = ingest_form({"email": "a@b.com", "message": "x" * (MAX_MESSAGE_CHARS + 500)})
    assert lead.truncated
    assert len(lead.message) <= MAX_MESSAGE_CHARS + 10


def test_email_strips_quoted_reply_signature_and_footer():
    raw = (
        "From: Jane Roe <Jane.Roe@acme-haulage.co.uk>\nSubject: Quote for 50 trucks\n"
        "Date: Mon, 07 Dec 2026 09:00:00 +0000\nContent-Type: text/plain; charset=utf-8\n\n"
        "Hi,\nPlease send a quote for 50 trucks.\n\n-- \nJane Roe\nTransport Manager\n\n"
        "Sent from my iPhone\n\nOn Fri, 4 Dec 2026, Bob wrote:\n> old text\n> more old text\n"
    )
    lead = ingest_email(raw, lead_id="L1")
    assert lead.lead_id == "L1" and lead.channel == "email"
    assert lead.name == "Jane Roe" and lead.email == "Jane.Roe@acme-haulage.co.uk"
    assert lead.subject == "Quote for 50 trucks"
    assert lead.message == "Hi,\nPlease send a quote for 50 trucks."
    assert lead.signature == "Jane Roe | Transport Manager"
    assert "old text" not in lead.message and "iPhone" not in lead.message
    assert lead.received_at.year == 2026


def test_email_non_ascii_and_disclaimer():
    raw = ("From: a@transports.fr\nSubject: Démo\nContent-Type: text/plain; charset=utf-8\n\n"
           "Nous sommes une société à São Paulo.\nCONFIDENTIALITY NOTICE: secret stuff\n")
    lead = ingest_email(raw.encode("utf-8"))
    assert lead.message == "Nous sommes une société à São Paulo."
    assert lead.subject == "Démo"


def test_html_email_is_converted_to_text():
    raw = ("From: a@b.pl\nSubject: Hi\nContent-Type: text/html; charset=utf-8\n\n"
           "<html><body><p>Pozna&#324; office</p><script>x()</script><p>95 trucks</p></body></html>")
    lead = ingest_email(raw)
    assert "Poznań office" in lead.message and "95 trucks" in lead.message
    assert "<p>" not in lead.message and "x()" not in lead.message


def test_french_and_german_quote_headers():
    for header in ("Le lun. 7 déc. 2026, Paul a écrit :", "Am 07.12.2026 schrieb Paul <p@x.de>:"):
        message, _ = clean_email_body(f"Bonjour\n{header}\n> ancien")
        assert message == "Bonjour"
