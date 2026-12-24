"""Contract points 12 to 22. Every case here once ended in a wrong automatic match, or could have."""
import copy
from decimal import Decimal

import pytest
from engine_helpers import CATALOG, chosen, decide, read_line, read_of, request_of, saved
from test_engine_evidence import photo

from rfq_agent.memory import Choice, Memory, memory_key
from rfq_agent.pipeline import decide_request
from rfq_agent.quote import NotAllowed, NotApproved, open_quote


def result(body, *lines, second=None, request=None, memory=None, **read):
    reads = [saved(read_of(*lines, **read))] + ([saved(second)] if second else [])
    return decide_request(request or request_of(body), reads, CATALOG, memory)


def ids(r):
    return [l["item_id"] for l in r["lines"]]


# -- 12 -------------------------------------------------------------------------------------------

def test_12_the_type_is_not_asked_when_the_size_decides_it():
    assert decide("cut-off wheels").ask_for == ["size"]
    assert decide("compression fitting").ask_for == ["type", "size"]


# -- 13 -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("item, qty, uom", [
    ("1/2 rubber air hose", "250", "ft roll"), ("roll 1/2 rubber air hose", "250", "ft"), ("1/2 rubber air hose", "250 ft", "roll"),
    ("7018 1/8 electrodes", "50", "lb box"), ("box 7018 1/8 electrodes", "50", "lb"), ("7018 1/8 electrodes", "2", "50 lb boxes"),
    ("hex bolt M6x20 zinc", "100", "pcs/bx"), ("hex bolt M6x20 zinc", "5", "100/box"), ("hex bolt M6x20 zinc", "100", "pcs per box"),
    ("oil dry", "40", "lb bag"), ("bag oil dry", "40", "lb"), ("disposable nitrile gloves M", "2", "dozen boxes"), ("disposable nitrile gloves M", "2 dozen", "boxes"),
    ("leather gloves L", "2", "dozen pairs"), ('clear hose 3/4"', "2", "100 ft rolls"), ("hex bolt M6x20 zinc", "2", "boxes 100"),
])
def test_13_a_unit_with_two_units_or_its_own_number_is_asked(item, qty, uom):
    d = decide(item, qty, uom)
    assert (d.decision, d.ask_for) == ("ask", ["unit"]), (d.reasons, d.sentence)


@pytest.mark.parametrize("item, uom", [("disposable nitrile gloves M", "boxes of 100"), ("hex bolt M6x20 zinc", "box of 100"), ("hex bolt M6x20 zinc", "boxes of 100 pcs"),
                                       ("oil dry 40 lb bag", "bags"), ("roller chain #40 10 ft box", "boxes"), ("duct tape silver rolls", "rolls")])
def test_13_a_clear_unit_is_accepted(item, uom):
    assert decide(item, "2", uom).decision == "auto"


# -- 14 -------------------------------------------------------------------------------------------

POINTING = ["same as above in zinc", "ditto zinc", "as last time", "same M8", "like last order", "the usual bolts", "as before", '" zinc']


@pytest.mark.parametrize("words", POINTING)
def test_14_words_that_point_elsewhere_are_not_remembered(words):
    memory = Memory()
    assert memory.add(Choice("C0001", memory_key(words), words, "IT-10033", "Rina", "2026-12-01")) is False and memory.list() == []
    old = Memory([Choice("C0001", memory_key(words), words, "IT-10033", "Rina", "2026-12-01")])
    assert decide(words, memory=old).decision != "auto"


def test_14_choosing_still_works_for_such_a_line():
    source = "same as above in zinc, 50 pcs"
    r = result(source, read_line(source, "same as above in zinc", "50", "pcs"))
    desk = open_quote(r, CATALOG)
    assert desk.choose(1, "IT-10033", "Rina")["state"] == "chosen" and desk.memory.list() == []


# -- 15 -------------------------------------------------------------------------------------------

BOLT = read_line("100 pcs hex bolt M6x20 zinc", "hex bolt M6x20 zinc", "100", "pcs")
LOCK = read_line("100 pcs lock washer M8", "lock washer M8", "100", "pcs")
NUMBER = read_line("50 pcs IT-10001", "", "50", "pcs", part_no="IT-10001")
VALVE = read_line("2 ball valves brass 1/2", "ball valves brass 1/2", "2")
TAPE = read_line("4 rolls duct tape silver", "duct tape silver", "4", "rolls")


@pytest.mark.parametrize("remark", ["Stainless please.", "We need stainless on this order.", "All stainless please.", "No zinc.", "Everything in SS.", "Stainless",
                                    "The bolts and washers must be stainless.", "PS all stainless please", "Zinc is not acceptable.", "We cannot use zinc.", "Zinc won't work for us.", "Not zinc!", "please make sure nothing is zinc plated"])
@pytest.mark.parametrize("line", [LOCK, BOLT, NUMBER])
def test_15_a_loose_remark_reaches_every_line_it_would_change(remark, line):
    for body in (f"Hi,\n{remark}\n{line['source_text']}\nThanks, Pat", f"Hi,\n{line['source_text']}\n{remark}\n", f"Hi,\n{line['source_text']}\nThanks,\nPat\n{remark}"):
        if "Stainless" == remark and "Pat\n" in body:
            continue
        got = result(body, line)["lines"][0]
        assert (got["decision"], got["reasons"]) == ("choose", ["reading_unclear"]), body


def test_15_it_also_stops_a_remembered_choice():
    memory = Memory([Choice("C0001", memory_key("my special washer"), "my special washer", "IT-10034", "Rina", "2026-12-01")])
    line = read_line("10 pcs my special washer", "my special washer", "10", "pcs")
    assert result("10 pcs my special washer", line, memory=memory)["lines"][0]["decision"] == "auto"
    assert result("10 pcs my special washer\nStainless please.", line, memory=memory)["lines"][0]["decision"] == "choose"


@pytest.mark.parametrize("remark, line", [
    ("All zinc please.", BOLT), ("All zinc please.", LOCK), ("No stainless.", BOLT), ("The washers must be stainless.", BOLT), ("All stainless please.", TAPE),
    ("Stainless for all fasteners please.", VALVE), ("Zinc, not stainless.", BOLT), ("Zinc or stainless, both fine.", BOLT), ("All stainless unless noted.", BOLT), ("Please call me if anything is not clear.", TAPE),
    ("Thornbury Steel, Green Bay", BOLT), ("Large order, more to come.", BOLT), ("Black Friday is over, so best price please.", TAPE),
])
def test_15_a_remark_that_changes_nothing_does_not_stop_auto(remark, line):
    assert result(f"Hi,\n{remark}\n{line['source_text']}\nThanks", line)["lines"][0]["decision"] == "auto"


def test_15_headings_hold_until_the_next_heading():
    body = "All stainless:\nhex bolts M10 x 30 - 150\n\nAll zinc:\nhex bolts M10 x 30 - 100\nsplit lock washers M10 - 100"
    one = read_line("hex bolts M10 x 30 - 150", "hex bolts M10 x 30", "150", context_text="All stainless:")
    two = read_line("hex bolts M10 x 30 - 100", "hex bolts M10 x 30", "100", context_text="All zinc:")
    three = read_line("split lock washers M10 - 100", "split lock washers M10", "100", context_text="All zinc:")
    assert ids(result(body, one, two, three)) == ["IT-10008", "IT-10007", "IT-10035"]
    body = body.replace("All zinc", "All stainless A4")
    assert result(body, one, two, dict(three, context_text=None))["lines"][2]["decision"] == "choose"


def test_15_a_heading_the_ai_gave_to_only_one_line():
    body = "All stainless please:\n100 pcs hex nut M8\n100 pcs lock washer M8"
    nut = read_line("100 pcs hex nut M8", "hex nut M8", "100", "pcs", context_text="All stainless please:")
    assert [l["decision"] for l in result(body, nut, LOCK)["lines"]] == ["auto", "choose"]


# -- 16 -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("number", ["IT-10002A", "IT-10002X", "85-9545A", "IT-10002-A", "IT-10002/1", "IT-100021", "IT-10002 A", "XIT-10002", "185-9545", "IT-10002.5"])
def test_16_a_number_must_match_completely(number):
    for d in (decide(number), decide(f"{number} hex bolt M6x20 stainless"), decide("hex bolt M6x20", part_no=number), decide("", part_no=number)):
        assert d.decision != "auto", number
    if number not in ("XIT-10002", "185-9545", "IT-100021"):
        assert decide(f"{number} hex bolt M6x20 stainless").reasons == ["number_unknown"]


def test_16_the_ai_may_not_shorten_a_number():
    for source, part in (("50 pcs IT-10002A", "IT-10002"), ("50 pcs 85-9545A", "85-9545"), ("50 pcs MRO-46851", "MRO-4685")):
        assert result(source, read_line(source, "", "50", "pcs", part_no=part))["lines"][0]["decision"] != "auto"
        assert result(source, read_line(source, part, "50", "pcs"))["lines"][0]["decision"] != "auto"


# -- 17 -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("source, item, qty, uom", [
    ("5 boxes hex bolt M6x20 zinc (50/box)", "hex bolt M6x20 zinc (50/box)", "5", "boxes"), ("5 boxes of 50 hex bolt M6x20 zinc", "hex bolt M6x20 zinc", "5", "boxes of 50"),
    ("250 ft roll 1/2 rubber air hose", "1/2 rubber air hose", "250", "ft roll"), ("5 hex bolt M6x20 zinc box of 100", "hex bolt M6x20 zinc box of 100", "5", None),
])
def test_17_a_click_on_the_option_does_not_repair_the_unit(source, item, qty, uom):
    r = result(source, read_line(source, item, qty, uom))
    line = r["lines"][0]
    assert line["ask_for"] == ["unit"] and line["options"][0]["line_total"] is None
    desk = open_quote(r, CATALOG)
    for given in ({}, {"qty": line["qty"]}, {"uom": line["uom"]}, {"qty": line["qty"], "uom": line["uom"]}):
        with pytest.raises(NotAllowed):
            desk.choose(1, line["options"][0]["item_id"], "Rina", **given)
    assert desk.lines[1]["state"] == "open"
    assert desk.choose(1, line["options"][0]["item_id"], "Rina", qty="3", uom=line["options"][0]["base_uom"].lower())["line_total"]


# -- 18 -------------------------------------------------------------------------------------------

def one(source, item, qty, uom=None, **more):
    return result(source, read_line(source, item, qty, uom, **more))["lines"][0]


@pytest.mark.parametrize("source, item, qty, other", [
    ("25 hex bolts M8 x 40 zinc", "hex bolts M8 x 25 zinc", "40", None), ("40 hex bolts M8 x 25 zinc", "hex bolts M8 x 40 zinc", "25", None),
    ("6 sanding belts 3 x 21 60 grit", "sanding belts 6 x 21 60 grit", "3", None), ("4 wire wheels 6 in", "wire wheels 4 in", "6", None),
    ("hose barb 1/4 x 3/8 NPT 10", "hose barb 3/8 x 1/4 NPT", "10", None), ("20 M6 hex bolts zinc", "M20 hex bolts zinc", "6", None),
])
def test_18_a_size_keeps_its_parts_and_a_quantity_is_not_part_of_a_size(source, item, qty, other):
    line = one(source, item, qty, other_text=other)
    assert line["decision"] != "auto" and "reading_unclear" in line["reasons"]


@pytest.mark.parametrize("source, item, qty", [
    ("25 hex bolts M8 x 40 zinc", "hex bolts M8 x 40 zinc", "25"), ("25 x hex bolts M8 x 40 zinc", "hex bolts M8 x 40 zinc", "25"), ("hex bolts M8x40 zinc x 25", "hex bolts M8x40 zinc", "25"),
    ("10 1/4 HSS drill bits", "1/4 HSS drill bits", "10"), ("4 6204-2RS bearings", "6204-2RS bearings", "4"), ("hole saw 1 in 4", "hole saw 1 in", "4"), ("M8x40 zinc hex bolts-25", "M8x40 zinc hex bolts", "25"),
])
def test_18_a_right_read_stays_auto(source, item, qty):
    assert one(source, item, qty)["decision"] == "auto", one(source, item, qty)["sentence"]


def test_18_a_length_in_feet_after_x_is_a_quantity():
    assert one("clear hose 3/4 x 50 ft", "clear hose 3/4", "50", "ft")["decision"] == "auto"
    assert one("heat shrink 1/2 x 4 ft", "heat shrink 1/2", "4", "ft")["decision"] != "auto"


def shared(source, *lines):
    return result(source, *[read_line(source, *l) for l in lines])["lines"]


def test_18_two_items_in_one_sentence_read_right():
    source = "100 M10 hex nuts zinc and 50 M8 flat washers stainless"
    assert [l["item_id"] for l in shared(source, ("M10 hex nuts zinc", "100"), ("M8 flat washers stainless", "50"))] == ["IT-10018", "IT-10028"]


@pytest.mark.parametrize("source, first, second", [
    ("100 M10 hex nuts zinc and 50 M10 flat washers stainless", ("M10 hex nuts stainless", "100"), ("M10 flat washers zinc", "50")),
    ("100 M10 hex nuts zinc and 50 M10 flat washers stainless", ("M10 hex nuts zinc", "50"), ("M10 flat washers stainless", "100")),
    ("zinc M10 hex nuts, stainless M10 flat washers, 100 each", ("M10 hex nuts stainless", "100"), ("M10 flat washers zinc", "100")),
    ("hex bolts M8x25 zinc 100 and M8x40 zinc 200", ("hex bolts M8x25 zinc", "200"), ("hex bolts M8x40 zinc", "100")),
    ("6204-2RS bearings 10, 6205-2RS bearings 20", ("6204-2RS bearings", "20"), ("6205-2RS bearings", "10")),
])
def test_18_properties_swapped_between_two_items(source, first, second):
    assert all(l["decision"] != "auto" for l in shared(source, first, second))


def test_18_context_may_not_come_from_another_item():
    body = "100 pcs flat washer M8 stainless\n100 pcs hex nut M10"
    washer = read_line("100 pcs flat washer M8 stainless", "flat washer M8 stainless", "100", "pcs")
    nut = read_line("100 pcs hex nut M10", "hex nut M10", "100", "pcs", context_text="stainless")
    line = result(body, washer, nut)["lines"][1]
    assert line["decision"] == "choose" and "reading_unclear" in line["reasons"]


@pytest.mark.parametrize("source, item, other", [
    ("100 pcs jam hex nuts M8 stainless", "hex nuts M8 stainless", "jam"), ("100 pcs hex nuts M8 stainless wing", "hex nuts M8 stainless", "wing"),
    ("100 pcs flat washers M8 stainless fender", "flat washers M8 stainless", "fender"), ("100 pcs lock washers M8 star", "lock washers M8", "star"),
    ("100 pcs hex bolts M6x20 zinc left hand", "hex bolts M6x20 zinc", "left hand"), ("100 pcs hex bolts M6x20 zinc - do not quote", "hex bolts M6x20 zinc", "- do not quote"),
    ("100 pcs hex bolts M6x20 zinc (cancelled)", "hex bolts M6x20 zinc", "(cancelled)"), ("100 pcs hex bolts M6x20 zinc - we don't need these any more", "hex bolts M6x20 zinc", "- we don't need these any more"),
    ("100 pcs hex bolts M6x20 zinc flange", "hex bolts M6x20 zinc", "flange"),
])
def test_18_product_words_and_refusals_put_aside(source, item, other):
    assert one(source, item, "100", "pcs", other_text=other)["decision"] != "auto"


# -- 19 -------------------------------------------------------------------------------------------

P = read_line("100 pcs hex bolt M6 x 20 zinc", "hex bolt M6 x 20 zinc", "100", "pcs")
BARB = read_line("10 hose barb 1/4 x 1/4 NPT", "hose barb 1/4 x 1/4 NPT", "10")


@pytest.mark.parametrize("first, change", [
    (P, {"source_text": "100 pcs hex bolt M6 x 20 zinc or stainless", "other_text": "or stainless"}), (P, {"source_text": "100 pcs hex bolt M6 x 20 not zinc", "other_text": "not"}),
    (P, {"source_text": "100 pcs hex bolt M6 x 20 zinc 8.8"}), (P, {"context_text": "all stainless"}), (P, {"qty_text": None}),
    (read_line("10 hose barb 3/8 x 1/4 NPT", "hose barb 3/8 x 1/4 NPT", "10"), {"source_text": "10 hose barb 1/4 x 3/8 NPT", "item_text": "hose barb 1/4 x 3/8 NPT"}),
    (read_line("6 sanding belt 3 x 21 60 grit", "sanding belt 3 x 21 60 grit", "6"), {"source_text": "6 sanding belt 21 x 3 60 grit", "item_text": "sanding belt 21 x 3 60 grit"}),
])
def test_19_two_reads_must_agree_on_every_word(first, change):
    line = result("", first, second=read_of(dict(first, **change)), request=photo())["lines"][0]
    assert line["decision"] != "auto" and "reading_unclear" in line["reasons"]


def test_19_a_size_repeated_in_the_number_field_is_not_a_difference():
    ring = read_line("o-rings dash 222 - 50 pcs", "o-rings dash 222", "50", "pcs")
    assert result("", ring, second=read_of(dict(ring, part_no="dash 222")), request=photo())["lines"][0]["decision"] == "auto"


def test_19_two_reads_must_agree_on_the_company():
    request = photo()
    request.sender = "x@mail.example"
    r = result("", P, second=read_of(P, buyer_company="Kessler Machine Works East"), request=request, buyer_company="Kessler Machine Works")
    assert (r["customer_id"], r["flag_codes"]) == (None, ["customer_unclear"]) and len(r["customer"]["possible"]) == 2
    same = result("", P, second=read_of(P, buyer_company="KMW"), request=request, buyer_company="Kessler Machine Works")
    assert same["customer_id"] == "C0004" and same["lines"][0]["decision"] == "auto"


# -- 20 and 21 ------------------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["heavy hex bolts M12x40 zinc", "heavy duty 14 black cable ties", "heavy duty duct tape silver"])
def test_20_heavy_is_an_unknown_word(text):
    d = decide(text, uom="bags" if "ties" in text else None)
    assert d.decision == "choose" and "heavy" in " ".join(d.unknown_words)


def desk():
    return open_quote(result(P["source_text"], P), CATALOG)


@pytest.mark.parametrize("name", ["", " ", "\t", "System", "SYSTEM ", " system", "-", "123", None])
def test_21_the_approver_is_a_real_name(name):
    with pytest.raises(NotAllowed):
        desk().approve(name)


def test_21_after_a_customer_change_the_old_desk_is_closed():
    old = desk()
    old.approve("Rina")
    new_result = copy.deepcopy(old.result)
    new_result.update(customer_id="C0002", customer={"customer_id": "C0002", "name": "Pinecrest", "price_list": "PL-B", "possible": []})
    new = old.change_customer(new_result, "Rina")
    for action in (lambda: old.make_quote("Rina"), lambda: old.approve("Rina"), lambda: old.remove(1, "Rina")):
        with pytest.raises(NotAllowed):
            action()
    with pytest.raises(NotApproved):
        old.make_quote()
    with pytest.raises(NotApproved):
        new.make_quote()
    assert any("customer" in e["what"] for e in new.log) and new.approved_by is None


# -- rounding and the memory key ------------------------------------------------------------------

def test_cents_are_rounded_half_up():
    found = 0
    for item in CATALOG.items.values():
        if item.active and item.base_uom == "LB":
            price = CATALOG.prices[("PL-A", item.item_id)]
            exact = Decimal("2.5") * price
            if exact * 1000 % 10 == 5:
                found += 1
                up = (exact + Decimal("0.005")).quantize(Decimal("0.01"), "ROUND_DOWN")
                assert decide(item.item_id, "2.5", "lb").options[0]["line_total"] == str(up)
    assert found


def test_the_heading_is_part_of_the_memory_key():
    key = memory_key("M6 x 20 thing", "All stainless")
    memory = Memory([Choice("C0001", key, "M6 x 20 thing", "IT-10002", "Rina", "2026-12-01")])
    assert decide("M6 x 20 thing", memory=memory).decision != "auto"
    assert key != memory_key("M6 x 20 thing", "All zinc") != memory_key("M6 x 20 thing")


# -- needless doubt -------------------------------------------------------------------------------

def test_the_quantity_of_the_other_item_is_not_an_unknown_word():
    source = "We are rebuilding two pumps and will need 40 bearings 6206 sealed as well as 20 pcs of the 6200-2RS bearing."
    a = read_line(source, "bearings 6206 sealed", "40", other_text="We are rebuilding two pumps and will need as well as 20 pcs of the 6200-2RS bearing.")
    b = read_line(source, "6200-2RS bearing", "20", "pcs", other_text="We are rebuilding two pumps and will need 40 bearings 6206 sealed as well as of the")
    assert ids(result(source, a, b)) == ["IT-10274", "IT-10268"]


@pytest.mark.parametrize("intro", ["We are out of:", "Running low on:", "We are almost out of these:", "Need the following please:", "Can you quote us on:", "Shopping list", "To be delivered next week:"])
def test_an_intro_is_not_a_property(intro):
    line = read_line("6 rolls electrical tape red", "electrical tape red", "6", "rolls", context_text=intro)
    assert result(f"{intro}\n6 rolls electrical tape red", line)["lines"][0]["item_id"] == "IT-10139"


def test_whatever_you_have_is_small_talk():
    assert chosen(decide("tip cleaner sets, whatever you usually have on the shelf")) == "IT-10239"
    assert decide("whatever you sent last time").decision != "auto"
