"""The second attack of the skeptic: units anywhere in the line, second ends, remarks, memory, speed."""
import time

import pytest
from engine_helpers import CATALOG, chosen, decide, read_line, read_of
from test_engine_evidence import photo
from test_engine_skeptic import BOLT, NUMBER, VALVE, one, result

from rfq_agent.memory import Choice, Memory, memory_key
from rfq_agent.quote import NotAllowed, open_quote

# -- 1. units ---------------------------------------------------------------------------------------

G = "nitrile exam gloves M"
WRONG_UNITS = [
    # source, item, qty, uom, other
    (f"{G} 100/box | 1000", f"{G} 100/box", "1000", None, None), (f"{G} 100/box | 1000", G, "1000", "box", None), (f"{G} 100/box | 1000", G, "1000", "/box", "100"),
    (f"{G} 100/box | 1000", G, "1000", None, "100/box"), ("14 in black cable ties 100/bag | 500", "14 in black cable ties 100/bag", "500", None, None),
    ("14 in black cable ties 100/bag | 500", "14 in black cable ties", "500", "bag", "100"), ("1/2 air hose 250' roll", "1/2 air hose", "250", "' roll", None),
    ("1/2 air hose 250' roll", "1/2 air hose", "250", "'", "roll"), ("1/2 air hose 250' roll", "1/2 air hose roll", "250", "ft", "'"), ("1/2 air hose 250' roll", "1/2 air hose", "250", "roll", None),
    ("1/2 air hose 250' roll", "1/2 air hose 250'", "250", "roll", None), ("M8x25 hex bolt zinc 100/box", "M8x25 hex bolt zinc", "100", "box", None),
    ("M8x25 hex bolt zinc 100/box", "M8x25 hex bolt zinc", "100", None, "/box"), ("M8x25 hex bolt zinc 100 per box", "M8x25 hex bolt zinc", "100", "box", "per"),
    ("50# box 7018 1/8", "7018 1/8", "50", "box", "#"), ("50# box 7018 1/8", "7018 1/8", "50", "#", "box"), ("50# box 7018 1/8", "# 7018 1/8", "50", "box", None),
    ("50 lb box 7018 1/8", "7018 1/8", "50", "lb", "box"), ("10 bx hex bolt M6x20 zinc", "hex bolt M6x20 zinc", "10", None, "bx"),
    ("10 bx hex bolt M6x20 zinc", "bx hex bolt M6x20 zinc", "10", None, None), ("10 cases duct tape silver", "duct tape silver", "10", "rolls", "cases"),
    ("10 dozen leather gloves L", "leather gloves L", "10", "pair", "dozen"), ("4 rolls 3/4 clear hose", "3/4 clear hose", "4", "ft", "rolls"),
    ("hex bolt M6x20 zinc 5 bags", "hex bolt M6x20 zinc", "5", "pcs", "bags"), ("hex bolt M6x20 zinc | 5 | CS", "hex bolt M6x20 zinc", "5", None, "CS"),
    ("disposable nitrile gloves M (box of 100) | 5", "disposable nitrile gloves M (box of 100)", "5", None, None), ("oil dry 40 lb bag | 2", "oil dry 40 lb bag", "2", None, None),
    ("roller chain #40 10 ft box | 3", "roller chain #40 10 ft box", "3", None, None), ("box hex nuts M8 stainless | 2", "box hex nuts M8 stainless", "2", None, None),
    ("2 | 7018 1/8 50 lb box", "7018 1/8 50 lb box", "2", None, None), ("2 | 7018 1/8 50 lb box", "7018 1/8", "2", "box", "50 lb"), ("2 | 7018 1/8 50 lb box", "7018 1/8 50 lb", "2", "box", None),
    ("hex bolt M6x20 zinc 50 pcs/bag, 4 bags", "hex bolt M6x20 zinc", "4", "pcs", "50 /bag, bags"),
]


@pytest.mark.parametrize("source, item, qty, uom, other", WRONG_UNITS)
def test_1_every_unit_in_the_line_must_be_explained(source, item, qty, uom, other):
    line = one(source, item, qty, uom, other_text=other)
    assert line["decision"] == "ask" and "unit" in line["ask_for"], (line["decision"], line["uom_text"], line["sentence"])
    desk = open_quote(result(source, read_line(source, item, qty, uom, other_text=other)), CATALOG)
    with pytest.raises(NotAllowed):
        desk.choose(1, line["options"][0]["item_id"], "Rina")


@pytest.mark.parametrize("source, item, qty, other", [
    ("PO 4500 hex bolt M6x20 zinc 100 pcs", "hex bolt M6x20 zinc", "4500", "PO 100 pcs"), ("PO 4500 hex bolt M6x20 zinc 100 pcs", "hex bolt M6x20 zinc", "4500", "100 pcs"),
    ("job 77 hex bolt M6x20 zinc", "hex bolt M6x20 zinc", "77", "job"), ("hex bolt M6x20 zinc by 12/15", "hex bolt M6x20 zinc", "12", "by 15"),
    ("hex bolt M6x20 zinc 100 pcs @ $15", "hex bolt M6x20 zinc", "15", "100 pcs @ $"), ("hex bolt M6x20 zinc 20 pcs in 3 weeks", "hex bolt M6x20 zinc", "3", "20 pcs in weeks"),
])
@pytest.mark.parametrize("uom", [None, "pcs"])
def test_1_the_quantity_is_the_number_next_to_the_unit(source, item, qty, other, uom):
    if uom and "pcs" not in source:
        return
    assert one(source, item, qty, uom, other_text=other.replace("pcs", "") if uom else other)["decision"] != "auto"


@pytest.mark.parametrize("source, item, qty, uom, other", [
    (f"{G} 100/box | 10 | boxes", f"{G} 100/box", "10", "boxes", None), (f"5 boxes of 100 {G}", G, "5", "boxes of 100", None),
    ("3 boxes hex bolt M6x20 zinc, 100/box", "hex bolt M6x20 zinc, 100/box", "3", "boxes", None), ("2 bags oil dry 40 lb", "oil dry 40 lb", "2", "bags", None), ("oil dry 40 lb bag | 2 | bags", "oil dry 40 lb bag", "2", "bags", None),
    ("roller chain #40 10 ft box | 3 | box", "roller chain #40 10 ft box", "3", "box", None), ("3 spools mig wire .035 33 lb spool", "mig wire .035 33 lb spool", "3", "spools", None),
    ("heat shrink 1/2 x 4 ft | 10 | EA", "heat shrink 1/2 x 4 ft", "10", "EA", None), ("50' of 3/4 clear hose", "3/4 clear hose", "50", "'", "of"), ("6 rolls electrical tape red", "electrical tape red", "6", None, "rolls"),
    ("duct tape silver rolls | 2 | cs", "duct tape silver rolls", "2", "cs", None), ("PO 4500: 100 pcs hex bolt M6x20 zinc", "hex bolt M6x20 zinc", "100", "pcs", "PO 4500:"),
    ("Please order 100 hex bolt M6x20 zinc", "hex bolt M6x20 zinc", "100", None, "Please order"), ("box tape 2 in clear 6 rolls", "box tape 2 in clear", "6", "rolls", None), ("shaft collar set screw 1 in, 4 ea", "shaft collar set screw 1 in", "4", "ea", None),
    ("4 cans of brake cleaner 14 oz", "brake cleaner 14 oz", "4", "cans", "of"), ("100 pcs hex bolt M6x20 zinc @ 0.15 per piece", "hex bolt M6x20 zinc", "100", "pcs", "@ 0.15 per piece"), ("50 lb E6011 1/8", "E6011 1/8", "50", "lb", None),
    ("12 pr nitrile coated work gloves M", "nitrile coated work gloves M", "12", "pr", None),
])
def test_1_right_units_stay_auto(source, item, qty, uom, other):
    line = one(source, item, qty, uom, other_text=other)
    assert line["decision"] == "auto", (line["uom_text"], line["sentence"])


# -- 2. choose --------------------------------------------------------------------------------------

def test_2_a_person_must_name_the_size_of_a_box_that_has_its_own_number():
    source = "2 | 7018 1/8 50 lb box"
    desk = open_quote(result(source, read_line(source, "7018 1/8 50 lb box", "2")), CATALOG)
    for given in ({}, {"uom": "box"}, {"qty": "2", "uom": "boxes"}):
        with pytest.raises(NotAllowed):
            desk.choose(1, "IT-10231", "Rina", **given)
    assert desk.choose(1, "IT-10231", "Rina", qty="100", uom="lb")["qty"] == "100"


# -- 3. fittings ------------------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "JIC male straight -12 x 3/4 MNPT", "JIC 90 elbow male -8 x 1/2 npt", "jic union -10", "JIC male straight -6 x 3/8", "JIC straight -6 x -6", "jic elbow -8 to 1/2 pipe", "JIC straight -6 3/8 NPT", "JIC straight 3/4 x -12",
    "compression union 1/2 x 1/2", "compression elbow 1/2 x 1/2 NPT", "compression connector 1/2 x 1/2 MNPT", "ball valve brass 1/2 x 1/2", "pipe plug 1/2 x 1/2", "quick coupler plug 1/4 x 1/4 NPT", "hose barb 1/4 x 1/4 x 1/4 NPT",
    "compression tee 1/2 x 1/2 x 1/2", "JIC straight -6 bulkhead", "JIC straight -6 swivel", "jic straight -6 to -8",
])
def test_3_a_second_size_or_end_is_never_dropped(text):
    assert decide(text).decision != "auto"


def test_3_the_tube_size_next_to_the_dash_is_the_same_size():
    assert chosen(decide("JIC elbow 90 3/8 JIC (-6)")) == "IT-10084" and chosen(decide("male JIC elbow 3/8 (-6)")) == "IT-10084"


# -- 4. remarks -------------------------------------------------------------------------------------

def with_remark(remark, line=BOLT):
    return result(f"Hi,\n{remark}\n{line['source_text']}\nThanks, Pat", line)["lines"][0]


@pytest.mark.parametrize("remark", ["Can't take zinc.", "We can't use zinc.", "Nothing but stainless.", "Stainless instead of zinc please.", "Cancel the bolts.", "Please cancel the hex bolts", "We don't need the bolts any more.",
                                    "Forget the bolts.", "Leave out the bolts.", "Quantities are in boxes.", "All quantities in dozens", "Qty is in boxes", "All per 100.", "Quantities x100", "Prices per box please.", "No bolts please.",
                                    "The bolts are no longer needed.", "Skip the bolts", "All in boxes of 50.", "Cancel everything.", "Please do not quote the bolts", "The bolts can wait.", "We found the bolts elsewhere.",
                                    "Hold the bolts for now.", "Ignore the bolts.", "Bolts already ordered.", "We have enough bolts.", "Please take the bolts off the list.", "No need to quote bolts.", "Prices per 100 pcs",
                                    "Please quote per C", "Multiply all quantities by 10.", "Double all quantities.", "Everything x 2 please", "I'd rather have stainless.", "Stainless would be better than zinc.",
                                    "Swap zinc for stainless.", "Change zinc to stainless.", "No plated parts.", "Need RoHS compliant parts", "Must be metric fine thread", "Grade 10.9 please", "left hand thread please",
                                    "Same finish as last time please", "Food grade please.", "Must be made in USA."])
@pytest.mark.parametrize("line", [BOLT, NUMBER])
def test_4_every_sentence_that_can_concern_a_line_stops_it(remark, line):
    got = with_remark(remark, line)
    assert got["decision"] != "auto", got


@pytest.mark.parametrize("remark, line", [("Cancel the washers.", BOLT), ("Quantities are in pieces.", BOLT), ("Prices each please.", BOLT), ("Nothing but zinc.", BOLT), ("Zinc instead of stainless please.", BOLT),
                                          ("Please don't hesitate to call.", BOLT), ("We cannot open the last file you sent.", BOLT), ("No rush.", BOLT), ("Don't forget the quote number.", BOLT), ("All good here.", BOLT), ("Issued: 12/07/2026", BOLT), ("Order 4471/2026 all correct?", BOLT), ("Change stainless to zinc.", BOLT), ("I'd rather have zinc.", BOLT), ("We are ISO 9001 certified.", BOLT), ("Please double check your prices.", BOLT)])
def test_4_other_sentences_do_not(remark, line):
    assert with_remark(remark, line)["decision"] == "auto", with_remark(remark, line)["sentence"]


# -- 5. memory --------------------------------------------------------------------------------------

@pytest.mark.parametrize("words", ["these in zinc too", "the zinc ones", "see drawing", "M6x20 zinc", "that one", "bolts like those", "bolt per drawing", "the other washer", "thing", "as attached", "washer (see photo)", "zinc"])
def test_5_only_words_that_name_a_product_are_remembered(words):
    choice = Choice("C0001", memory_key(words), words, "IT-10033", "Rina", "2026-12-01")
    memory = Memory()
    assert memory.add(choice) is False
    assert decide(words, memory=Memory([choice])).reasons != ["remembered"]


def test_5_a_named_product_is_remembered():
    words = "special kevlar washer M6"
    memory = Memory()
    assert memory.add(Choice("C0001", memory_key(words), words, "IT-10033", "Rina", "2026-12-01"))
    assert decide(words, memory=memory).reasons == ["remembered"]


# -- 6. numbers and photo reads ---------------------------------------------------------------------

@pytest.mark.parametrize("number", ["IT-10002 (A)", "IT-10002*", "IT-10002 [B]", 'IT-10002 "A"', "IT-10002(b2)", "85-9545*", "85-9545 (A)", "IT-10002+", "IT-10002~", "MRO-4685*", "MRO-4685 (A)"])
def test_6_a_mark_on_the_number_makes_it_another_number(number):
    plain = number.split("*")[0].split(" ")[0].rstrip("+~").split("(")[0]
    source = f"50 lb {number}" if "MRO" in number else f"50 pcs {number}"
    qty, uom = source.split()[:2]
    for d in (decide(number), decide("", part_no=number)):
        assert d.decision != "auto"
    for line in (read_line(source, number, qty, uom), read_line(source, "", qty, uom, part_no=number), read_line(source, "", qty, uom, part_no=plain), read_line(source, plain, qty, uom)):
        assert result(source, line)["lines"][0]["decision"] != "auto", line


P = read_line("100 pcs hex bolt M6 x 20 zinc", "hex bolt M6 x 20 zinc", "100", "pcs")


@pytest.mark.parametrize("word", ["no", "cancel", "not", "cancelled", "none", "skip", "void", "x-out", "or"])
def test_6_a_refusal_in_only_one_photo_read(word):
    other = dict(P, source_text=f"{P['source_text']} {word}", other_text=word)
    for a, b in ((P, other), (other, P)):
        assert result("", a, second=read_of(b), request=photo())["lines"][0]["decision"] != "auto"


def test_6_a_lone_no_at_the_end():
    assert one("100 pcs hex bolt M6x20 zinc - no", "hex bolt M6x20 zinc", "100", "pcs", other_text="- no")["decision"] != "auto"


# -- 7. needless doubt ------------------------------------------------------------------------------

GLOVES = read_line("12 pr leather driver gloves L", "leather driver gloves L", "12", "pr")
VEST = read_line("4 hi vis vests XL", "hi vis vests XL", "4")
GLASSES = read_line("6 safety glasses clear", "safety glasses clear", "6")
TAPE = read_line("6 rolls electrical tape red", "electrical tape red", "6", "rolls")


@pytest.mark.parametrize("remark", ["Here's what we need please:", "I'm the new buyer, please add me.", "It's urgent please.", "That's all we need.", "Let's do this please.", "Please deliver to the green gate.", "Ask for Gray at the dock please.",
                                    "Please call Dorian Gray.", "Deliver to Green Bay please.", "Please use the blue door."])
@pytest.mark.parametrize("line", [GLOVES, VEST, GLASSES, TAPE])
def test_7_small_words_and_places_are_not_properties(remark, line):
    assert with_remark(remark, line)["decision"] == "auto", with_remark(remark, line)["sentence"]


@pytest.mark.parametrize("remark", ["We make stainless tanks.", "We are a stainless shop.", "We make stainless steel tanks for the dairy industry.", "Our company builds brass instruments."])
def test_7_what_a_company_does_is_not_a_property_of_the_line(remark):
    assert with_remark(remark)["decision"] == "auto", with_remark(remark)["sentence"]


@pytest.mark.parametrize("remark", ["We are a stainless shop, so stainless please.", "We need stainless for the tanks.", "Stainless tanks need stainless bolts.", "This is for stainless tanks, must match.", "It's all stainless please", "We use only stainless."])
def test_7_doubt_stays_when_it_can_be_about_the_order(remark):
    assert with_remark(remark)["decision"] == "choose"


def test_7_colour_and_size_remarks_still_count():
    assert with_remark("All black please.", TAPE)["decision"] == "choose"
    assert with_remark("Size M please.", GLOVES)["decision"] == "choose"
    assert with_remark("Tape must be Black.", TAPE)["decision"] == "choose"


@pytest.mark.parametrize("text", ['carriage bolt 5/16"-18 x 2"', '5/16" - 18 x 2 in carriage bolt zinc', '5/16"-18 x 2" carriage bolts'])
def test_7_a_thread_with_an_inch_mark(text):
    assert chosen(decide(text)) == "IT-10053"


# -- 8. speed ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("count", [60, 200])
def test_8_many_items_in_one_text(count):
    sizes = [("hex bolt M6x20 zinc", "IT-10001"), ("hex nut M8 stainless", "IT-10017"), ("flat washer M10 zinc", "IT-10029"), ("lock washer M8", "IT-10034")]
    parts = [(f"{i + 101} pcs {sizes[i % 4][0]}", sizes[i % 4][0], str(i + 101)) for i in range(count)]
    source = ", ".join(p[0] for p in parts)
    started = time.time()
    lines = result(source, *[read_line(source, item, qty, "pcs") for _, item, qty in parts])["lines"]
    assert time.time() - started < 4 and len(lines) == count
    assert all(l["item_id"] in (None, sizes[i % 4][1]) for i, l in enumerate(lines))


def test_the_valve_is_not_a_fastener():
    assert with_remark("Cancel the bolts.", VALVE)["decision"] == "auto"


# -- every way to split a line ----------------------------------------------------------------------

# source, words of the item, the only right (quantity, unit), or None when a person must be asked
TRUTH = [
    ("50 lb box 7018 1/8", "7018 1/8", None), ("250 ft roll 1/2 rubber air hose", "1/2 rubber air hose", None), ("nitrile exam gloves M 100/box | 1000", "nitrile exam gloves M", None),
    ("hex bolt M6x20 zinc 100 pcs", "hex bolt M6x20 zinc", ("100", "EA")), ("10 bx hex bolt M6x20 zinc", "hex bolt M6x20 zinc", ("10", "BX")), ("3 | hex nut M8 stainless | 200 | pcs", "hex nut M8 stainless", ("200", "EA")),
    ("PO 4500 hex bolt M6x20 zinc 100 pcs", "hex bolt M6x20 zinc", ("100", "EA")), ("2 cases of 500 hex bolt M6x20 zinc", "hex bolt M6x20 zinc", ("2", "CS")), ("2 dozen boxes disposable nitrile gloves M", "disposable nitrile gloves M", None),
    ("5 boxes hex bolt M6x20 zinc 50/box", "hex bolt M6x20 zinc", None), ("4 rolls 100 ft 3/4 clear hose", "3/4 clear hose", None), ("12 pr leather driver gloves L 6/pack", "leather driver gloves L", ("12", "PR")),
    ("2 bags 40 lb oil dry", "oil dry", ("2", "BG")), ("6 reels 3/4 clear hose 50 ft", "3/4 clear hose", None), ("20 pcs in 4 boxes hex bolt M6x20 zinc", "hex bolt M6x20 zinc", None),
]
UNIT_WORD = r"\b(?:lb|box|boxes|ft|rolls?|pcs|bx|cases|dozen|pr|pack|bags|reels)\b"


def splits(source, item):
    import re
    from itertools import product
    rest = source.replace(item, " ")
    tokens = re.findall(r"[\w/']+", rest)
    numbers = [t for t in dict.fromkeys(re.findall(r"\d+", rest))]
    units = list(dict.fromkeys(re.findall(UNIT_WORD, rest)))
    for qty in numbers:
        for uom in [None, *units, " ".join(units)]:
            taken = [qty, *(uom or "").split()]
            left = [t for t in tokens if t not in taken]
            for place in product("io", repeat=1) if left else [("o",)]:
                extra = " ".join(left)
                yield (f"{item} {extra}" if place[0] == "i" else item), qty, uom, (extra if place[0] == "o" else None)


@pytest.mark.parametrize("source, item, truth", TRUTH)
def test_1_no_split_of_the_words_gives_a_wrong_quantity(source, item, truth):
    wrong = []
    for text, qty, uom, other in splits(source, item):
        line = one(source, text, qty, uom, other_text=other)
        if line["decision"] == "auto" and (line["qty"], line["uom"]) != truth:
            wrong.append((text, qty, uom, other, line["qty"], line["uom"], line["line_total"]))
    assert wrong == []


def test_1_price_for_a_quantity():
    source = "we would like your best price for 50 lb of E6011 stick electrodes in 1/8"
    assert one(source, "of E6011 stick electrodes in 1/8", "50", "lb", other_text="we would like your best price for")["decision"] == "auto"
