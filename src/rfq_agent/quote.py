"""What a person does with a result: settle the lines, approve, make the quote. Nothing is ever sent."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from decimal import Decimal
from typing import Callable

from .catalog import Catalog, load
from .memory import Choice, Memory
from .amounts import amounts_in, codes_of, is_our_measure
from .match import read_amount
from .pricing import CONTAINER_CODES, Unit, price_line, read_quantity, read_unit
from .words import parse

SYSTEM = "system"
_SETTLED = {"accepted", "chosen", "asked", "removed"}


class NotAllowed(Exception):
    """The action is refused. The text says why, for the person."""


class NotApproved(NotAllowed):
    """Nobody has approved this quote."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class QuoteDesk:
    """The state of one request while a person works on it."""

    def __init__(self, result: dict, catalog: Catalog, memory: Memory | None = None, now: Callable[[], str] = _now):
        self.result, self.catalog, self.now = result, catalog, now
        self.memory = memory if memory is not None else Memory()
        self.log: list[dict] = []
        self.approved_by: str | None = None
        self.quote: dict | None = None
        self.closed = False
        self.open_flags = [f["code"] for f in result["flags"]] + (["problems"] if result["problems"] else [])
        self.lines = {l["n"]: self._start(l) for l in result["lines"]}

    def _start(self, line: dict) -> dict:
        state = {"n": line["n"], "state": "open", "item_id": None, "description": None, "qty": line["qty"], "uom": line["uom"],
                 "unit_price": None, "factor": None, "line_total": None}
        if line["decision"] == "auto":
            option = line["options"][0]
            state.update(state="accepted", item_id=option["item_id"], description=option["description"], uom=option["uom"],
                         unit_price=option["unit_price"], factor=option["factor"], line_total=option["line_total"])
            self._write(line["n"], SYSTEM, f"accepted {option['item_id']}", line["sentence"])
        return state

    def _write(self, line: int | None, who: str, what: str, why: str = "") -> None:
        self.log.append({"at": self.now(), "line": line, "who": who, "what": what, "why": why})

    def _change(self, by: str) -> None:
        if self.closed:
            raise NotAllowed("The customer was changed. This page is closed. Please use the new one.")
        if not re.search(r"[^\W\d_]", by or "") or by.strip().lower() == SYSTEM:
            raise NotAllowed("A person's name is needed.")
        if self.quote:
            raise NotAllowed("The quote is made. It cannot be changed.")
        if self.approved_by:
            self.approved_by = None
            self._write(None, by, "approval removed", "Something was changed after the approval.")

    def _line(self, n: int) -> tuple[dict, dict]:
        if n not in self.lines:
            raise NotAllowed(f"There is no line {n}.")
        return self.lines[n], next(l for l in self.result["lines"] if l["n"] == n)

    # -- lines ----------------------------------------------------------------------------------

    def choose(self, n: int, item_id: str, by: str, qty: str | None = None, uom: str | None = None, why: str = "") -> dict:
        """A person picks the item. The words are remembered for this customer."""
        state, line = self._line(n)
        item = self.catalog.items.get(item_id)
        if not item or not item.active:
            raise NotAllowed("This item is not in the active catalogue.")
        quantity, unit = self._amount(line, item.family, qty, uom)
        priced = price_line(self.catalog, item, self.result["customer"]["price_list"], qty, quantity, unit)
        if priced.problems:
            raise NotAllowed(" ".join(priced.messages))
        self._change(by)
        state.update(state="chosen", item_id=item_id, description=item.description, qty=str(quantity), uom=priced.uom or item.base_uom,
                     factor=priced.factor, unit_price=_text(priced.unit_price), line_total=_text(priced.line_total))
        self._write(n, by, f"chose {item_id}", why)
        customer = self.result["customer"]["customer_id"]
        if customer and "customer_unclear" not in self.open_flags:
            words = " ".join(filter(None, [line["item_text"], line["context_text"]]))
            self.memory.add(Choice(customer, line["memory_key"], words, item_id, by, self.now()))
        return state

    def _amount(self, line: dict, family: str, qty: str | None, uom: str | None) -> tuple[Decimal | None, Unit]:
        """What the buyer wrote, checked again with everything the line says about packing. A person's own
        quantity or unit counts only when it is really another one: a click is not an answer."""
        quantity, unit = read_amount(self.catalog, line["qty_text"], line["uom_text"], parse(line["item_text"], line["context_text"]))
        quantity = quantity if qty is None else read_quantity(qty)[0]
        given = read_unit(self.catalog, uom)
        said = f"{line['source_text']} {line['item_text']} {line['uom_text'] or ''}"
        own_number = any(m.size or m.number not in (None, quantity) for m in amounts_in(said) if m.size or not is_our_measure(m, [family]))
        if unit.code is None and own_number and not given.size and given.code in CONTAINER_CODES & codes_of(said):
            return quantity, unit                             # "50 lb box" is not our box: the person must say which size
        return quantity, given if given.text and (given.size or given.code != line["uom"]) else unit

    def ask(self, n: int, by: str, why: str = "") -> dict:
        """The line waits for the customer's answer. It goes into the question draft."""
        return self._set(n, "asked", by, why)

    def remove(self, n: int, by: str, why: str = "") -> dict:
        return self._set(n, "removed", by, why)

    def _set(self, n: int, new: str, by: str, why: str) -> dict:
        state, _ = self._line(n)
        self._change(by)
        state.update(state=new, item_id=None, description=None, unit_price=None, factor=None, line_total=None)
        self._write(n, by, new, why)
        return state

    def reopen(self, n: int, by: str) -> dict:
        """Back to the start for one line."""
        _, line = self._line(n)
        self._change(by)
        self._write(n, by, "reopened")
        self.lines[n] = self._start(line)
        return self.lines[n]

    def deal_with_flag(self, code: str, by: str, why: str) -> None:
        if code not in self.open_flags:
            raise NotAllowed("There is no such open warning.")
        self._change(by)
        self.open_flags = [c for c in self.open_flags if c != code]
        self._write(None, by, f"dealt with {code}", why)

    def change_customer(self, result: dict, by: str) -> "QuoteDesk":
        """`result` is the same request decided for the other customer. All work starts again on the new desk."""
        self._change(by)
        new = QuoteDesk(result, self.catalog, self.memory, self.now)
        self._write(None, by, f"changed the customer to {result['customer_id']}")
        new.log = self.log + new.log
        self.closed, self.approved_by = True, None
        return new

    # -- approval -------------------------------------------------------------------------------

    def what_is_missing(self) -> list[str]:
        out = [f"Warning not dealt with: {c}." for c in self.open_flags]
        out += [f"Line {n} is still open." for n, l in self.lines.items() if l["state"] not in _SETTLED]
        out += [f"Line {n} has no price on file." for n, l in self.lines.items() if l["state"] in ("accepted", "chosen") and not l["line_total"]]
        return out if any(l["line_total"] for l in self.lines.values()) else out + ["No line has a price."]

    def approve(self, by: str) -> None:
        missing = self.what_is_missing()
        if missing:
            raise NotAllowed(" ".join(missing))
        self._change(by)
        self.approved_by = by
        self._write(None, by, "approved")

    def undo_approval(self, by: str) -> None:
        if not self.approved_by:
            raise NotAllowed("There is no approval to undo.")
        self._change(by)

    def make_quote(self, by: str | None = None) -> dict:
        """Refused without an approval. The quote is data for the PDF; it is not sent."""
        if self.quote:
            raise NotAllowed("The quote is already made.")
        if self.closed or not self.approved_by or self.what_is_missing():
            raise NotApproved("A person must approve first.")
        self._write(None, by or self.approved_by, "quote made")
        priced = [l for l in self.lines.values() if l["state"] in ("accepted", "chosen")]
        self.quote = {
            "request_id": self.result["id"], "customer": self.result["customer"], "reference": self.result["reference"], "currency": "USD",
            "lines": [dict(l) for l in priced], "total": str(sum((Decimal(l["line_total"]) for l in priced), Decimal("0.00"))),
            "waiting": [{"n": n, "text": self._line(n)[1]["source_text"], "note": "waiting for your answer"}
                        for n, l in self.lines.items() if l["state"] == "asked"],
            "approved_by": self.approved_by, "made_at": self.log[-1]["at"],
        }
        return self.quote

    # -- drafts ---------------------------------------------------------------------------------

    def reply_draft(self) -> str:
        """The mail that goes with the quote. A person copies and sends it."""
        if not self.quote:
            raise NotAllowed("Make the quote first.")
        count = len(self.quote["lines"])
        rows = [self._greeting(), "", "Thank you for your request. Our quote is attached.", "",
                f"It has {count} line{'s' if count != 1 else ''} with a total of USD {Decimal(self.quote['total']):,.2f}."]
        questions = self._questions()
        if questions:
            rows += ["", "These lines still wait for your answer:", *questions]
        return "\n".join(rows + ["", "Kind regards,", self.quote["approved_by"]])

    def question_draft(self) -> str | None:
        """Questions for the customer about every line marked 'asked'. None when there is nothing to ask."""
        questions = self._questions()
        if not questions:
            return None
        return "\n".join([self._greeting(), "", "Thank you for your request. Before we can finish your quote, please help us with this:", "",
                          *questions, "", "Kind regards,"])

    def _greeting(self) -> str:
        return f"Hello {self.result['buyer_person']}," if self.result["buyer_person"] else "Hello,"

    def _questions(self) -> list[str]:
        asked = [self._line(n)[1] for n, l in self.lines.items() if l["state"] == "asked"]
        return [f'{i}. "{line["source_text"]}": {" ".join(_question(line, what, self.catalog) for what in line["ask_for"]) or _open_question(line)}'
                for i, line in enumerate(asked, start=1)]


def _question(line: dict, what: str, catalog: Catalog) -> str:
    if what == "quantity":
        return "How many do you need?"
    if what == "unit":
        base = line["options"][0]["base_uom"] if line["options"] else "EA"
        return {"FT": "How many feet do you need?", "LB": "How many pounds do you need?", "PR": "How many pairs do you need?"}.get(
            base, "Is the quantity in pieces, packs or cases, and how many are in one pack?")
    values = line["ask_values"].get(what, [])
    choice = f" We stock {', '.join(values[:6])}." if 1 < len(values) <= 6 else ""
    if what == "type":
        return "Which type do you need?" + choice
    family = catalog.items[line["options"][0]["item_id"]].family
    return f"Which {catalog.attribute_label(family, what)} do you need?" + choice


def _open_question(line: dict) -> str:
    if line["decision"] == "not_found":
        return "We do not stock this item as written. Can we offer something close to it?"
    options = [o["description"] for o in line["options"] if not o["not_the_same"]]
    if len(options) > 1:
        return f"Which one do you mean: {'; '.join(options)}?"
    if options:
        return f"Do you mean {options[0]}?"
    return "Can you tell us more about this item, for example the size, the material or a part number?"


def _text(value: Decimal | None) -> str | None:
    return None if value is None else format(value, "f")


def open_quote(result: dict, catalog: Catalog | None = None, memory: Memory | None = None) -> QuoteDesk:
    return QuoteDesk(result, catalog or load(), memory)


def make_quote(quote: QuoteDesk) -> dict:
    """Raises NotApproved unless a person approved this quote."""
    return quote.make_quote()
