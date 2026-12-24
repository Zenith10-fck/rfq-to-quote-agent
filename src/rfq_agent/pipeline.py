"""From an email file to one result per request. Everything after the read can run again without AI."""
from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from threading import Event
from typing import Callable

from .catalog import Catalog
from .customers import STANDARD_LIST, CustomerMatch, find_customer
from .evidence import RequestText, check_read, find_instructions, remark_to_read, with_new_fields
from .intake import Request, read_request
from .last_check import sentences_to_read
from .match import Decision, Line, Matcher
from .memory import Memory
from .model_client import ModelClient, StopRun, check_schema
from .normalize import squash, words_of
from .reader import SCHEMA, read

_WORDS_OF_A_SENTENCE = 5
FLAG_SENTENCES = {
    "new_customer": "This sender is not in the customer list. Standard prices are used.",
    "customer_unclear": "The sender and the company name point to different customers.",
    "instructions_found": "The request has text that tries to give orders to a reader or a system. Nothing in it was followed.",
    "not_a_request": "This email does not ask for a price.",
}


def _flag(code: str, quote: str | None = None) -> dict:
    return {"code": code, "quote": quote, "sentence": FLAG_SENTENCES[code]}


def decide_request(request: Request, reads: list[dict], catalog: Catalog, memory: Memory | None = None,
                   customer_id: str | None = None) -> dict:
    """The result of one request. `customer_id` is set when a person has said who the customer is."""
    reads = [dict(r, output=with_new_fields(r["output"])) for r in reads]
    if request.problems and not request.sources or not reads or not all(r["meta"]["ok"] for r in reads) or check_schema(reads[0]["output"], SCHEMA):
        return _unreadable(request, reads, catalog)
    first = reads[0]["output"]
    company, customer = _customer(catalog, request, reads, customer_id)
    flags = [_flag(customer.flag, company or request.sender)] if customer.flag else []
    instructions = find_instructions(first, request) or (find_instructions(reads[1]["output"], request) if len(reads) > 1 else None)
    hidden = _hidden_flag(request, reads)
    if hidden:
        flags.append(hidden if not instructions or instructions in hidden["quote"] else dict(hidden, quote=f"{instructions} / {hidden['quote']}"))
    elif instructions:
        flags.append(_flag("instructions_found", instructions))
    if not first["is_request"] and not first["lines"]:
        return _result(request, reads, catalog, customer, company, flags + [_flag("not_a_request")], [], "not_a_request")
    evidence = check_read(first, request, reads[1]["output"] if len(reads) > 1 else None)
    matcher = Matcher(catalog, memory)
    decided = [(line, matcher.decide(line, customer)) for line in evidence.lines]
    lines = [_line_json(n, line, d) for n, (line, d) in enumerate(decided, start=1)]
    flags += _with_quotes(evidence.flags, sentences_to_read(catalog, evidence.sentences, [d for _, d in decided]))
    return _result(request, reads, catalog, customer, company, flags, lines, "needs_person" if _needs_person(flags, lines, request) else "ready")


def _with_quotes(flags: list[dict], more: list[str]) -> list[dict]:
    """One flag `remark_to_read` per request, also with the sentences that the last check does not trust."""
    quotes = list(dict.fromkeys([q for f in flags for q in f.get("quotes", [])] + more))
    others = [f for f in flags if f["code"] != "remark_to_read"]
    return others + [remark_to_read(quotes)] if quotes else others


def _hidden_flag(request: Request, reads: list[dict]) -> dict | None:
    """White, tiny or covered text in a PDF is always a reason to look, whatever it says. In a spreadsheet or a mail
    only a whole sentence is: a hidden column with a cost price is normal."""
    pieces = request.hidden_text
    pages = [s for s in request.sources if s.kind == "pdf" or (s.kind == "image" and s.page)]
    if pages and all(s.kind == "image" for s in pages):
        read = {w for r in reads for l in r["output"]["lines"] for w in words_of(l["source_text"])}
        pieces = [] if _mostly(words_of(" ".join(pieces)), read) else pieces             # the text layer of a scanner
    elif not pages:
        pieces = [p for p in pieces if len(re.findall(r"[^\W\d_]{2,}", p)) >= _WORDS_OF_A_SENTENCE]
    if not pieces:
        return None
    return {"code": "instructions_found", "quote": " / ".join(pieces)[:500],
            "sentence": "The file has text that a person cannot see on the page. Nothing in it was used."}


def _mostly(words: list[str], known: set[str]) -> bool:
    return sum(w in known for w in words) >= 0.7 * len(words)


def _customer(catalog: Catalog, request: Request, reads: list[dict], customer_id: str | None) -> tuple[str | None, CustomerMatch]:
    """(company name, customer). Two reads of a photo that lead to different customers settle nothing."""
    text = RequestText(request)
    names = [n if text.proves_name(n) else None for n in (r["output"]["buyer_company"] for r in reads)]
    if customer_id:
        return names[0], CustomerMatch(customer_id, catalog.customers[customer_id].price_list)
    found = [find_customer(catalog, request.sender, n) for n in names]
    if len({f.customer_id for f in found}) > 1:
        possible = {c for f in found for c in (f.customer_id, *f.possible) if c}
        return names[0], CustomerMatch(None, STANDARD_LIST, "customer_unclear", tuple(sorted(possible)))
    return names[0], found[0]


def _needs_person(flags, lines, request: Request) -> bool:
    return bool(flags or request.problems or not lines or any(l["decision"] != "auto" for l in lines))


def _line_json(n: int, line: Line, d: Decision) -> dict:
    chosen = d.options[0] if d.decision == "auto" else {}
    return {
        "n": n, "source_text": line.source_text, "item_text": line.item_text, "context_text": line.context, "part_no": line.part_no,
        "qty_text": line.qty_text, "uom_text": line.uom_text, "qty": None if d.quantity is None else _plain(d.quantity), "uom": chosen.get("uom") or d.unit,
        "decision": d.decision, "item_id": chosen.get("item_id"), "unit_price": chosen.get("unit_price"), "line_total": chosen.get("line_total"), "reasons": d.reasons, "sentence": d.sentence, "notes": d.notes,
        "unknown_words": d.unknown_words, "ask_for": d.ask_for, "ask_values": d.ask_values, "options": d.options, "memory_key": d.memory_key,
    }


def _plain(value: Decimal) -> str:
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _result(request, reads, catalog, customer: CustomerMatch, company, flags, lines, status) -> dict:
    first = reads[0]["output"] if reads and reads[0]["output"] else {}
    totals = [Decimal(l["line_total"]) for l in lines if l["line_total"]]
    known = catalog.customers.get(customer.customer_id)
    return {
        "id": request.id, "status": status, "error": " ".join(request.problems) if status == "error" else None,
        "is_request": status != "not_a_request", "customer_id": customer.customer_id, "flag_codes": [f["code"] for f in flags], "format": request.format, "sender": request.sender, "subject": request.subject, "date": request.date,
        "buyer_company": company, "buyer_person": first.get("buyer_person"), "reference": first.get("reference"),
        "reply_by": first.get("reply_by"),
        "customer": {"customer_id": customer.customer_id, "name": known.name if known else None, "price_list": customer.price_list,
                     "possible": [{"customer_id": c, "name": catalog.customers[c].name} for c in customer.possible]},
        "flags": flags, "problems": request.problems,
        "notes": _notes(request, first, flags),
        "lines": lines,
        "totals": {"currency": "USD", "auto_total": str(sum(totals, Decimal("0.00"))),
                   **{k: sum(l["decision"] == k for l in lines) for k in ("auto", "choose", "ask", "not_found")}},
        "sources": [{"kind": s.kind, "name": s.name, "page": s.page, "text": s.text} for s in request.sources],
        "read_meta": {"calls": len(reads), "seconds": round(sum(r["meta"]["seconds"] for r in reads), 1),
                 "cost_usd": round(sum(r["meta"]["cost_usd"] or 0 for r in reads), 6), "models": sorted({m for r in reads for m in r["meta"]["model"]})},
    }


def _notes(request: Request, first: dict, flags: list[dict]) -> list[str]:
    out = ["Parts of the request were hard to read."] if first.get("legibility") == "partly_unclear" else []
    if request.hidden_text and not any(f["code"] == "instructions_found" for f in flags):
        out.append(f"Hidden in the file and not used: {' / '.join(request.hidden_text)[:300]}")
    return out


def _unreadable(request: Request, reads: list[dict], catalog: Catalog) -> dict:
    problems = list(request.problems)
    if not problems:
        problems.append("The AI could not read this request. Please read it yourself.")
    broken = replace(request, problems=problems)
    return _result(broken, [], catalog, find_customer(catalog, request.sender, None), None, [], [], "error")


# -- running a folder ---------------------------------------------------------------------------

def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    unfinished = path.with_suffix(".tmp")
    unfinished.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    unfinished.replace(path)


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _has_good_read(path: Path, sha256: str) -> bool:
    if not path.exists():
        return False
    saved = _load(path)
    return saved["request"]["sha256"] == sha256 and bool(saved["reads"]) and all(r["meta"]["ok"] for r in saved["reads"])


def read_folder(inbox: Path, out: Path, client: ModelClient, workers: int = 4, progress: Callable[[str], None] = lambda text: None) -> dict:
    """Reads every .eml that has no good read yet. Raises StopRun when the login or the usage limit fails."""
    todo, skipped = [], 0
    for path in sorted(inbox.glob("*.eml")):
        request = read_request(path)
        target = out / "reads" / f"{request.id}.json"
        if _has_good_read(target, request.sha256):
            skipped += 1
        else:
            todo.append((request, target))

    stopped = Event()

    def one(request: Request, target: Path) -> str:
        if stopped.is_set():
            return f"{request.id} not started"
        try:
            results = read(request, client) if request.sources else []
        except StopRun:
            stopped.set()
            raise
        _write(target, {"request": request.to_json(), "reads": [{"output": r.output, "meta": r.meta()} for r in results]})
        state = "ok" if results and all(r.ok for r in results) else "failed: " + squash("; ".join(filter(None, (r.error for r in results))) or
                                                                                      "; ".join(request.problems))
        return f"{request.id} {state} ({sum(r.seconds for r in results):.0f}s)"

    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = [pool.submit(one, *t) for t in todo]
        try:
            for job in as_completed(jobs):
                progress(job.result())
        finally:
            pool.shutdown(wait=True, cancel_futures=True)
    return {"read": len(todo), "skipped": skipped}


def decide_folder(out: Path, catalog: Catalog, memory: Memory | None = None) -> list[dict]:
    """Decides again from the saved reads. No AI."""
    results = []
    for path in sorted((out / "reads").glob("*.json")):
        saved = _load(path)
        result = decide_request(Request.from_json(saved["request"]), saved["reads"], catalog, memory)
        _write(out / path.name, result)
        results.append(result)
    return results
