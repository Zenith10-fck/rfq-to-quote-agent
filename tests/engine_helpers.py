"""Small builders for the engine tests. All text here is invented for these tests."""
from __future__ import annotations

from email.message import EmailMessage

from rfq_agent import catalog
from rfq_agent.customers import CustomerMatch
from rfq_agent.intake import Request, Source
from rfq_agent.match import Line, Matcher

CATALOG = catalog.load()
HARLOW = CustomerMatch("C0001", "PL-A")


def decide(item, qty="100", uom="pcs", customer=HARLOW, memory=None, **more):
    return Matcher(CATALOG, memory).decide(Line(item, item, qty_text=qty, uom_text=uom, **more), customer)


def chosen(decision):
    return decision.options[0]["item_id"] if decision.decision == "auto" else None


def read_line(source, item=None, qty=None, uom=None, **more):
    return {"source_text": source, "item_text": source if item is None else item, "qty_text": qty, "uom_text": uom, "context_text": None, "part_no": None,
            "other_text": None, "plain_words": None, "word_meanings": [], **more}


def read_of(*lines, **more):
    return {"is_request": True, "buyer_company": None, "buyer_person": None, "reference": None, "reply_by": None, "lines": list(lines),
            "remarks": [], "instructions_quote": None, "legibility": "clear", **more}


def request_of(body, sender="Pat <pat@harlow-fastener-supply.example>", subject="Prices please", **more):
    return Request("t-1", sender, subject, sources=[Source("body", "email", body)], sha256="x", **more)


def saved(output):
    return {"output": output, "meta": {"ok": True, "error": None, "seconds": 1.0, "cost_usd": 0.01, "model": ["fake"], "attempts": 1}}


def eml(body="", attachments=(), sender="Pat <pat@harlow-fastener-supply.example>", subject="Prices please", html=None) -> bytes:
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = sender, "sales@northgate-supply.example", subject
    m.set_content(body)
    if html is not None:
        m.set_content(html, subtype="html")
    for name, data, maintype, subtype in attachments:
        m.add_attachment(data, maintype=maintype, subtype=subtype, filename=name)
    return m.as_bytes()
