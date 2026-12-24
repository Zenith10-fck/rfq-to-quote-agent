"""The page has its own copy of the price, approval and memory rules. Here both copies get the same work."""
import json
import random
import re
import sys
from decimal import Decimal
from pathlib import Path

import pymupdf
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "web"))
import build  # noqa: E402
import testkit  # noqa: E402

from rfq_agent import catalog as catalog_module  # noqa: E402
from rfq_agent.intake import Request  # noqa: E402
from rfq_agent.memory import Choice, Memory  # noqa: E402
from rfq_agent.pipeline import decide_request  # noqa: E402
from rfq_agent.pricing import UNIT_NAMES, Unit, our_pack, price_line, read_quantity  # noqa: E402
from rfq_agent.quote import NotAllowed, NotApproved, open_quote  # noqa: E402

CATALOG = catalog_module.load()
PAGE_CATALOG = json.loads(json.dumps(build.catalog_json(CATALOG)))
LISTS = PAGE_CATALOG["priceLists"]
needs_results = pytest.mark.skipif(not testkit.HAS_RESULTS, reason="no engine results in web/demo-data")


def money(value):
    return None if value is None else format(value, "f")


def test_every_price_is_the_same_as_in_the_engine():
    units = [Unit(c, c.lower()) for c in UNIT_NAMES] + [Unit(), Unit(None, "metric ton"), Unit("EA", "pcs", also=frozenset({"RL"})), Unit("BX", "box", also=frozenset({"EA"}))]
    units += [Unit(c, "sized", Decimal(s), f) for c in ("BX", "CS", "PK", "RL", "BG", "DP") for s in (12, 50, 60, 100) for f in (False, True)]
    quantities = ["1", "7", "250", "2.5", "1000000", None]
    out = testkit.node("prices", catalog=PAGE_CATALOG, items=list(CATALOG.items), lists=LISTS, quantities=quantities,
                       units=[[u.code, u.text, None if u.size is None else str(u.size), u.from_item_text, sorted(u.also)] for u in units])
    expected = []
    for item in CATALOG.items.values():
        for unit in units:
            for qty in quantities:
                for price_list in LISTS:
                    p = price_line(CATALOG, item, price_list, qty, None if qty is None else Decimal(qty), unit)
                    expected.append([p.uom, p.factor, money(p.unit_price), money(p.line_total), ",".join(p.problems), " ".join(p.messages)])
    assert len(LISTS) == 3 and len(expected) == len(out) == 300 * len(units) * len(quantities) * 3
    assert sum(1 for e in expected if e[3]) > 10_000
    assert [(a, b) for a, b in zip(expected, out) if a != b][:3] == []


def test_totals_are_exact():
    rng = random.Random(7)
    lists = [[f"{rng.randrange(0, 10**9)}.{rng.randrange(100):02d}" for _ in range(rng.randrange(0, 70))] for _ in range(200)] + [["0.10"] * 3, ["99999999999999.99", "0.01"]]
    assert testkit.node("sums", catalog=PAGE_CATALOG, sums=lists) == [format(sum(map(Decimal, x), Decimal("0.00")), "f") for x in lists]


def test_typed_quantities_are_read_like_the_engine():
    texts = ["1", "1,000", "2.5", "0", "0.0", "", " 12 ", "1.000", "1,00", "12a", "-3", "1e3", "3-4", "1/2", "999999999", "1000000000", "١٢", "1,234,567.8", "00", "007", "NaN"]
    ours = testkit.node("quantities", catalog=PAGE_CATALOG, texts=texts)
    for text, got in zip(texts, ours):
        value, rest = read_quantity(text)
        value = None if rest else value
        assert (None if got is None else Decimal(got)) == value, text
    assert testkit.node("quantities", catalog=PAGE_CATALOG, texts=[".5"]) == ["0.5"]


# -- the practice requests ----------------------------------------------------------------------------

def results(folder):
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))]


def saved_read(folder, request_id):
    saved = json.loads((folder / "reads" / f"{request_id}.json").read_text(encoding="utf-8"))
    return Request.from_json(saved["request"]), saved["reads"]


@pytest.fixture(scope="module", params=["demo", "states"])
def both(request):
    """(page data, engine results, folder) for the practice requests and for the edge cases."""
    if request.param == "demo" and not testkit.HAS_RESULTS:
        pytest.skip("no engine results in web/demo-data")
    data = getattr(testkit, request.param)()[1]
    folder = testkit.RESULTS if request.param == "demo" else testkit.WORK / "states" / "results"
    return json.loads(json.dumps(data)), results(folder), folder


def test_every_option_has_the_price_of_the_engine(both):
    data, engine, _ = both
    ours = testkit.node("options", catalog=data["catalog"], requests=data["requests"])
    theirs = [[[[o["unit_price"], o["line_total"], o["factor"], o["problems"]] for o in l["options"]] for l in r["lines"]] for r in engine]
    assert ours == theirs


def plan_for(result):
    plan = []
    for line in result["lines"]:
        if line["decision"] == "auto":
            continue
        good = [o for o in line["options"] if o["active"] and not o["problems"] and o["unit_price"]]
        what = "choose" if good and line["n"] % 4 else "ask" if line["n"] % 2 else "remove"
        plan.append([line["n"], what, good[-1]["item_id"] if what == "choose" else None])
    return plan


def test_the_same_decisions_make_the_same_quote(both):
    data, engine, _ = both
    plans = [plan_for(r) for r in engine]
    ours = testkit.node("desks", catalog=data["catalog"], requests=data["requests"], plans=plans)
    made = 0
    for result, plan, page in zip(engine, plans, ours):
        desk = open_quote(result, CATALOG)
        for n, what, item in plan:
            desk.choose(n, item, "Rina") if what == "choose" else desk.ask(n, "Rina") if what == "ask" else desk.remove(n, "Rina")
        for code in list(desk.open_flags):
            desk.deal_with_flag(code, "Rina", "ok")
        assert page["errors"] == [None] * len(plan)
        assert [re.sub(r'^\d+\. ".*?": ', "", q, flags=re.S) for q in page["questions"]] == [re.sub(r'^\d+\. ".*?": ', "", q, flags=re.S) for q in desk._questions()]
        try:
            desk.approve("Rina")
        except NotAllowed:
            assert page["approve"] == "NotAllowed" and page["quote"] is None, result["id"]
            continue
        quote = desk.make_quote()
        assert page["approve"] is None
        assert [(l["n"], l["item"], Decimal(l["qty"]), l["uom"], l["unitPrice"], l["lineTotal"]) for l in page["quote"]["lines"]] == \
            [(l["n"], l["item_id"], Decimal(l["qty"]), l["uom"], l["unit_price"], l["line_total"]) for l in quote["lines"]]
        assert page["quote"]["total"] == quote["total"]
        assert [w["n"] for w in page["quote"]["waiting"]] == [w["n"] for w in quote["waiting"]]
        assert page["reply"].split("\n")[:5] == desk.reply_draft().split("\n")[:4] + [f"It has {len(quote['lines'])} line{'s' if len(quote['lines']) != 1 else ''} with a total of USD {quote['total']}."]
        made += 1
    assert made >= 5


def test_no_quote_without_an_approval(both):
    """Every way around the approval is refused, like in quote.py."""
    data, engine, _ = both
    ours = testkit.node("desks", catalog=data["catalog"], requests=data["requests"], plans=[plan_for(r) for r in engine])
    for result, page in zip(engine, ours):
        with pytest.raises(NotApproved):
            open_quote(result, CATALOG).make_quote()
        assert page["early"][0] == "NotApproved"                              # nobody approved
        assert page["early"][1] in ("NotApproved", "Error")                   # a forged approval while something is open
        assert page["nobody"] == "NotAllowed"                                 # an approval without a name
        if page["quote"]:
            assert page["before"] == "NotApproved"                            # the approval was undone
            assert page["again"] == page["late"] == "NotAllowed"              # a finished quote never changes
        else:
            assert page["approve"] == "NotAllowed"


@needs_results
def test_a_remembered_choice_works_like_in_the_engine():
    data = json.loads(json.dumps(testkit.demo()[1]))
    trials, expected, likely = [], [], []
    data_family = {i["id"]: i["family"] for i in data["catalog"]["items"]}
    everything = [i.item_id for i in CATALOG.items.values() if i.active]
    rng = random.Random(3)
    for index, request in enumerate(data["requests"]):
        if not request["customer"] or not request["lines"]:
            continue
        source, reads = saved_read(testkit.RESULTS, request["id"])
        for line in request["lines"]:
            if line["decision"] == "auto" and line["n"] % 5:
                continue
            for item in {*(o["item"] for o in line["options"]), rng.choice(everything)}:
                trials.append({"request": index, "n": line["n"], "item": item})
                memory = Memory([Choice(request["customer"], line["key"], "words", item, "Rina", "2026-12-24")])
                again = next(l for l in decide_request(source, reads, CATALOG, memory)["lines"] if l["n"] == line["n"])
                expected.append(again["line_total"] if again["decision"] == "auto" and again["item_id"] == item else None)
                likely.append(item in {o["item"] for o in line["options"]} or data_family[item] in line["all"]["families"])
    ours = testkit.node("memory", catalog=data["catalog"], requests=data["requests"], trials=trials)
    assert len(trials) > 80 and sum(1 for e in expected if e) > 20
    # For an item of another kind the page may be more careful than the engine, never less.
    assert [(t, e, o) for t, e, o, same in zip(trials, expected, ours, likely) if e != o and (same or o)] == []


@needs_results
def test_the_same_words_in_two_practice_requests_share_one_key():
    lines = {(r["id"], l["n"]): l for r in testkit.demo()[1]["requests"] for l in r["lines"]}
    keys = {k for k in (l["key"] for (i, _), l in lines.items() if i == "dev-001")} & {l["key"] for (i, _), l in lines.items() if i == "dev-010"}
    assert keys == {"m10 washers zinc"}


@needs_results
def test_picking_a_customer_gives_the_prices_of_the_engine():
    data = json.loads(json.dumps(testkit.demo()[1]))
    flagged = [r for r in data["requests"] if {f["code"] for f in r["flags"]} & {"new_customer", "customer_unclear"}]
    customers = [c["id"] for c in data["catalog"]["customers"]]
    ours = testkit.node("customers", catalog=data["catalog"], requests=flagged, customers=customers)
    assert len(flagged) == 2
    for request, by_customer in zip(flagged, ours):
        source, reads = saved_read(testkit.RESULTS, request["id"])
        for customer, page in zip(customers, by_customer):
            lines = page["lines"]
            engine = decide_request(source, reads, CATALOG, None, customer_id=customer)
            fresh = open_quote(source_result(request["id"]), CATALOG).change_customer(engine, "Rina")
            assert sorted(page["flags"]) == sorted(fresh.open_flags)
            assert [x[1] for x in lines] == [l["state"] for l in fresh.lines.values()]
            assert [[x[0], *x[2:]] for x in lines] == [[l["decision"], l["line_total"], [o["line_total"] for o in l["options"]]] for l in engine["lines"]], (request["id"], customer)


def source_result(request_id):
    return json.loads((testkit.RESULTS / f"{request_id}.json").read_text(encoding="utf-8"))


def test_a_unit_picked_by_a_person_is_checked_like_in_the_engine(both):
    """'box' is no answer to '50 lb box'. The person must say 'box of 10', or pick another unit."""
    data, engine, _ = both
    trials, expected = [], []
    for index, result in enumerate(engine):
        desk = open_quote(result, CATALOG)
        for line in result["lines"]:
            for option in line["options"][:2]:
                item = CATALOG.items[option["item_id"]]
                sizes = {code: CATALOG.conversions.get((item.item_id, code)) for code in ("BX", "CS", "PK", "RL", "BG", "DP")}
                pack = our_pack(CATALOG, item)
                if pack:
                    sizes[pack[0]] = pack[1]
                for qty in (None, "5"):
                    for code, size in [(None, None), ("EA", None), ("FT", None), ("LB", None), ("PR", None), ("DZ", None), *((c, None) for c in sizes), *sizes.items(), ("BX", 50), ("CS", 50)]:
                        words = code and UNIT_NAMES[code] + (f" of {size}" if size else "")
                        trials.append({"request": index, "n": line["n"], "item": item.item_id, "qty": qty, "uom": code and code + (f" of {size}" if size else "")})
                        try:
                            state = desk.choose(line["n"], item.item_id, "Rina", qty=qty, uom=words)
                            expected.append([state["uom"], state["line_total"]])
                        except NotAllowed:
                            expected.append("NotAllowed")
    ours = testkit.node("choices", catalog=data["catalog"], requests=data["requests"], trials=trials)
    assert sum(e == "NotAllowed" for e in expected) > 100 and sum(e != "NotAllowed" for e in expected) > 100
    assert [(t, e, o) for t, e, o in zip(trials, expected, ours) if e != o] == []


def test_a_bare_box_never_gets_our_price_when_the_buyer_wrote_another_box():
    data = json.loads(json.dumps(testkit.states()[1]))
    index = next(i for i, r in enumerate(data["requests"]) if r["id"] == "packs")
    lines = data["requests"][index]["lines"]
    trials = [{"request": index, "n": n, "item": lines[n - 1]["options"][0]["item"], "qty": "5", "uom": uom}
              for n, uom in ((1, "BX"), (1, "BX of 10"), (1, "LB"), (2, "BX"), (2, "BX of 50"), (2, "BX of 100"), (2, "EA"))]
    assert testkit.node("choices", catalog=data["catalog"], requests=data["requests"], trials=trials) == \
        ["NotAllowed", ["BX", "115.00"], ["LB", "11.50"], "NotAllowed", "NotAllowed", ["BX", "85.00"], ["EA", "0.85"]]


def test_unread_remarks_block_the_approval_like_in_the_engine():
    data = json.loads(json.dumps(testkit.states()[1]))
    request = next(r for r in data["requests"] if r["id"] == "notes")
    [flag] = request["flags"]
    assert flag["code"] == "remark_to_read" and len(flag["quotes"]) == 2
    assert [l["decision"] for l in request["lines"]] == ["auto", "auto"] and 'Read "hv" as "hi-vis".' in request["lines"][0]["notes"]
    result = json.loads((testkit.WORK / "states" / "results" / "notes.json").read_text(encoding="utf-8"))
    desk = open_quote(result, CATALOG)
    with pytest.raises(NotAllowed):
        desk.approve("Rina")
    desk.deal_with_flag("remark_to_read", "Rina", "read")
    desk.approve("Rina")
    page = testkit.node("gate", catalog=data["catalog"], request=request)
    assert page == {"unread": "NotAllowed", "forged": "NotApproved", "read": None, "unreadAgain": "NotApproved", "total": desk.make_quote()["total"]}


def test_words_that_mean_something_else_next_time_are_not_remembered(both):
    data, engine, _ = both
    refused = 0
    for request, result in zip(data["requests"], engine):
        for line, row in zip(request["lines"], result["lines"]):
            words = " ".join(filter(None, [row["item_text"], row["context_text"]]))
            if not Memory().add(Choice("C0001", row["memory_key"], words, "IT-10001", "Rina", "2026-12-24")):
                assert line["remember"] == [], row["source_text"]
                refused += 1
    assert refused >= 1


# -- the PDF writer ---------------------------------------------------------------------------------------

def quote(count=3, **more):
    line = {"written": 'M6 (zinc) \\ "50%"', "item": "IT-1", "description": "Hex bolt M6 x 20 zinc", "qty": "1000", "uom": "BX", "unit": "boxes of 100", "per": "piece",
            "unitPrice": "0.17", "lineTotal": "17000.00", "notes": ["Finish not written. We stock zinc only."]}
    return {"number": "Q-2001", "madeAt": "2026-12-24T10:00:00.000Z", "preparedBy": "Rina Cole", "currency": "USD", "reference": "RFQ 7", "subject": "x",
            "customer": {"name": "Acme Co.", "address": "1 Road", "person": "Zoë Müller"}, "lines": [{**line, "n": i + 1} for i in range(count)],
            "waiting": [{"n": 90, "written": "gloves", "question": "Which size do you need?"}], "notQuoted": [{"n": 91, "written": "V-belt", "note": "We no longer sell this item."}],
            "total": "51000.00", **more}


def text_of(path):
    with pymupdf.open(path) as pdf:
        assert not pdf.is_repaired
        return [" ".join(p.get_text().split()) for p in pdf]


def test_pdf_has_the_words_and_the_sums():
    [page] = text_of(testkit.make_pdf(quote()))
    for words in ("Quote Q-2001", "Zoë Müller", 'You wrote: M6 (zinc) \\ "50%"', "1,000 boxes of 100", "17,000.00", "USD 51,000.00", "Finish not written. We stock zinc only.",
                  "Waiting for your answer", "Which size do you need?", "Not quoted", "We no longer sell this item.", "valid for 30 days, until 23 January 2027", "Synthetic data", "Page 1 of 1"):
        assert words in page, words


def test_pdf_with_sixty_lines_repeats_the_header():
    pages = text_of(testkit.make_pdf(quote(60), "sixty"))
    assert len(pages) >= 4
    for i, page in enumerate(pages, start=1):
        assert "Northgate Supply" in page and f"Page {i} of {len(pages)}" in page
        assert ("Unit price" in page) == ("You wrote:" in page)
    assert sum("USD 51,000.00" in p for p in pages) == 1


def test_pdf_keeps_very_long_text_on_the_page():
    long = quote(2, customer={"name": "W" * 300, "address": "Long street " * 60, "person": "P" * 200}, reference="R" * 200)
    long["lines"][0] |= {"written": "x" * 3000, "description": "W" * 200, "notes": ["n" * 900]}
    long["waiting"][0]["written"] = "<script>alert(1)</script> 日本 " * 50
    path = testkit.make_pdf(long, "long")
    with pymupdf.open(path) as pdf:
        for page in pdf:
            for x0, y0, x1, y1, *_ in page.get_text("words"):
                assert 40 <= x0 and x1 <= 572 and y0 >= 20 and y1 <= 780


def test_the_search_compares_items_like_the_engine(both):
    data, _, _ = both
    start, at = {}, 0
    for item in data["catalog"]["items"]:
        start[item["id"]] = (at, item)
        at += len(item["facts"])
    checked = 0
    for request in data["requests"]:
        for line in request["lines"]:
            assert len(line["all"]["marks"]) == at
            for option in (o for o in line["options"] if not o["notSame"]):
                first, item = start[option["item"]]
                written = line["all"]["written"].get(item["family"], {"words": {}, "clash": []})
                rows = [[label, words, ours, "d"] for label, words, ours in written["clash"]]
                rows += [[data["catalog"]["families"][item["family"]]["facts"][f]["label"], written["words"].get(f), ours, line["all"]["marks"][first + i]]
                         for i, (f, ours) in enumerate(item["facts"].items())]
                assert rows == [r[1:] for r in option["rows"]], (request["id"], line["n"])
                checked += 1
    assert checked > 5
