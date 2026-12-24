"""Settling lines, approval, the quote, drafts and the log: docs/CONTRACT.md section 7."""
import itertools

import pytest
from engine_helpers import CATALOG, read_line, read_of, request_of, saved

from rfq_agent.memory import Memory
from rfq_agent.pipeline import decide_request
from rfq_agent.quote import NotAllowed, NotApproved, QuoteDesk, make_quote, open_quote

LINES = [read_line("100 pcs hex bolt M6 x 20 zinc", "hex bolt M6 x 20 zinc", "100", "pcs"), read_line("50 pcs nut M10 zinc", "nut M10 zinc", "50", "pcs"),
         read_line("hex bolt M8 x 25", "hex bolt M8 x 25"), read_line("10 pcs wing nut M8", "wing nut M8", "10", "pcs")]


def desk(lines=LINES, memory=None, **more):
    body = "\n".join(l["source_text"] for l in lines)
    result = decide_request(request_of(body, **more), [saved(read_of(*lines, buyer_person="Pat Lee"))], CATALOG, memory)
    clock = itertools.count(1)
    return QuoteDesk(result, CATALOG, memory if memory is not None else Memory(), now=lambda: f"2026-12-24T10:00:{next(clock):02d}+00:00")


def settled(**more):
    d = desk(**more)
    d.choose(2, "IT-10018", "Rina", why="plain nut")
    d.ask(3, "Rina")
    d.remove(4, "Rina", "we do not sell it")
    return d


def test_the_decisions_are_as_expected():
    assert [l["decision"] for l in desk().result["lines"]] == ["auto", "choose", "ask", "not_found"]


def test_no_quote_without_approval():
    with pytest.raises(NotApproved):
        settled().make_quote("Rina")
    with pytest.raises(NotApproved):
        make_quote(open_quote(desk(LINES[:1]).result))


def test_no_approval_while_something_is_open():
    d = desk()
    with pytest.raises(NotAllowed, match="Line 2 is still open"):
        d.approve("Rina")
    with pytest.raises(NotAllowed, match="No line has a price"):
        e = desk(LINES[2:3])
        e.ask(3 - 2, "Rina")
        e.approve("Rina")
    flagged = settled(sender="x@new.example")
    with pytest.raises(NotAllowed, match="new_customer"):
        flagged.approve("Rina")
    flagged.deal_with_flag("new_customer", "Rina", "called them")
    flagged.approve("Rina")


@pytest.mark.parametrize("name", ["", "system"])
def test_only_a_named_person_can_approve(name):
    with pytest.raises(NotAllowed):
        settled().approve(name)


def test_the_quote():
    d = settled()
    d.approve("Rina")
    q = make_quote(d)
    assert [(l["n"], l["item_id"], l["qty"], l["uom"], l["line_total"]) for l in q["lines"]] == [(1, "IT-10001", "100", "EA", "17.00"), (2, "IT-10018", "50", "EA", "19.00")]
    assert q["total"] == "36.00" and q["approved_by"] == "Rina"
    assert q["waiting"] == [{"n": 3, "text": "hex bolt M8 x 25", "note": "waiting for your answer"}]


def test_a_change_after_approval_needs_a_new_approval():
    d = settled()
    d.approve("Rina")
    d.remove(1, "Rina")
    with pytest.raises(NotApproved):
        d.make_quote("Rina")
    assert "approval removed" in [e["what"] for e in d.log]


def test_approval_can_be_undone_until_the_quote_is_made():
    d = settled()
    d.approve("Rina")
    d.undo_approval("Rina")
    with pytest.raises(NotApproved):
        d.make_quote("Rina")
    d.approve("Rina")
    d.make_quote("Rina")
    for change in (lambda: d.undo_approval("Rina"), lambda: d.remove(1, "Rina"), lambda: d.make_quote("Rina"), lambda: d.reopen(1, "Rina")):
        with pytest.raises(NotAllowed):
            change()


def test_the_log_says_who_did_what_and_why():
    d = settled()
    first, second = d.log[:2]
    assert (first["line"], first["who"], first["what"]) == (1, "system", "accepted IT-10001") and first["why"]
    assert (second["line"], second["who"], second["what"], second["why"]) == (2, "Rina", "chose IT-10018", "plain nut")
    assert all(set(e) == {"at", "line", "who", "what", "why"} for e in d.log)


def test_a_choice_is_remembered_for_the_next_request_and_can_be_removed():
    memory = Memory()
    desk(memory=memory).choose(2, "IT-10018", "Rina")
    again = desk(memory=memory).result["lines"][1]
    assert (again["decision"], again["item_id"], again["reasons"]) == ("auto", "IT-10018", ["remembered"])
    choice = memory.list("C0001")[0]
    assert choice.words == "nut M10 zinc" and choice.chosen_by == "Rina"
    memory.remove("C0001", choice.key)
    assert desk(memory=memory).result["lines"][1]["decision"] == "choose"


def test_nothing_is_remembered_without_a_known_customer():
    memory = Memory()
    desk(memory=memory, sender="x@new.example").choose(2, "IT-10018", "Rina")
    assert memory.list() == []


def test_memory_file(tmp_path):
    memory = Memory()
    desk(memory=memory).choose(2, "IT-10018", "Rina")
    memory.save(tmp_path / "m.json")
    assert Memory.load(tmp_path / "m.json").list() == memory.list() and Memory.load(tmp_path / "none.json").list() == []


def test_a_person_can_give_the_missing_quantity_and_unit():
    d = desk([read_line('clear hose 3/4"', 'clear hose 3/4"')])
    with pytest.raises(NotAllowed):
        d.choose(1, "IT-10254", "Rina")
    assert d.choose(1, "IT-10254", "Rina", qty="50", uom="ft")["line_total"] == "151.50"
    with pytest.raises(NotAllowed):
        d.choose(1, "IT-10020", "Rina")


def test_the_unit_is_checked_again_after_a_choice():
    d = desk([read_line("10 nitrile gloves M", "nitrile gloves M", "10")])
    assert d.result["lines"][0]["decision"] == "choose"
    with pytest.raises(NotAllowed, match="No unit"):
        d.choose(1, "IT-10151", "Rina")
    assert d.choose(1, "IT-10151", "Rina", uom="pairs")["line_total"] == "29.30"


def test_question_draft():
    draft = settled().question_draft()
    assert draft.startswith("Hello Pat Lee,") and '1. "hex bolt M8 x 25": Which finish or material do you need? We stock zinc, stainless A2. How many do you need?' in draft
    assert desk(LINES[:1]).question_draft() is None


def test_reply_draft_needs_the_quote():
    d = settled()
    with pytest.raises(NotAllowed):
        d.reply_draft()
    d.approve("Rina")
    d.make_quote("Rina")
    text = d.reply_draft()
    assert "2 lines with a total of USD 36.00" in text and "hex bolt M8 x 25" in text and text.endswith("Rina")


def test_reopen():
    d = settled()
    assert d.reopen(4, "Rina")["state"] == "open" and d.reopen(1, "Rina")["state"] == "accepted"
