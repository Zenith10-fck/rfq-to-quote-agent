"""The safety net: a sentence outside the lines that names a finish, material or colour is silent only when every matched
item has exactly that value. The table below is written by hand, so the test does not trust the engine's own reading."""
import pytest
from engine_helpers import read_line
from test_engine_section11 import with_text
from test_engine_skeptic import result

FRAMES = """
{v} please.|All {v} please.|Everything in {v}.|{v} finish on all of these|Please send {v}.|We want {v}.|Washers in {v}, bolts in stainless.|Bolts {v}, washers zinc.|Bolts in {v}, everything else as listed.|Had trouble with rust so please send {v}.
Make it {v} this time.|{v} throughout|They should be {v}|It has to be {v}, the inspector said so.|{v} is a bad idea.|{v} is an issue here|{v} is a non starter|No {v}.|Anything but {v}.|We do not want {v}.
Not {v} please|{v} instead of what we had|{v} was a mistake last time.|The last {v} ones broke.|I have doubts about {v}.|Is {v} possible?|{v}, that is what the boss wants.|{v}. That is a bad idea.|Boss says {v}.|The customer insists on {v}
We switched to {v} last year.|Our drawings call for {v}.|{v} or better|Preferably {v}|{v} for the outdoor ones|If you have it, {v}.|{v} as always|Standard here is {v}.|Zinc will do, but {v} is nicer.|{v}:
Thanks for yesterday. Washers in {v}, bolts in zinc.|the {v} kind
""".strip().replace("\n", "|").split("|")

# What a buyer may write -> the group of values that mean the same.
VALUES = {
    "zinc": "zinc", "stainless": "stainless", "stainless steel": "stainless", "brass": "brass", "black oxide": "black oxide", "galvanized": "galvanized", "steel": "steel", "copper": "copper", "aluminum": "aluminum", "nylon": "nylon",
    "chrome plated": "chrome", "leather": "leather", "cotton": "cotton", "carbide": "carbide", "black": "black", "red": "red", "clear": "clear", "white": "white",
}
COLOURS = {"black", "red", "clear", "white"}
ITEMS = {                                                    # text, quantity, unit -> what the item is made of, its colour
    ("hex bolt M8x25 zinc", "100", "pcs"): {"zinc"}, ("hex nut M8 stainless", "9", "pcs"): {"stainless"}, ("lock washer M8", "100", None): {"zinc"}, ("socket head cap screw M8x25", "50", "pcs"): {"black oxide", "black"},
    ('brass pipe nipple 1/2" x 2"', "5", "pcs"): {"brass"}, ("1/2 pipe plug", "5", "pcs"): {"steel"}, ("duct tape black", "4", "rolls"): {"black"}, ("hose clamp #6", "10", "pcs"): {"stainless"}, ("safety glasses clear", "12", "pcs"): {"clear"},
    ("leather gloves L", "4", "pairs"): {"leather"}, ("carbide end mill 1/2 4 flute", "2", "pcs"): {"carbide"}, ("wire rope 1/4", "50", "ft"): {"galvanized"}, ("tek screws #12 x 1", "250", "pcs"): set(),
}
NO_COLOUR_RECORDED = {i for i, own in ITEMS.items() if not own & COLOURS and "black oxide" not in own}


def differs(value: str, item: tuple, own: set[str]) -> bool:
    """A colour says nothing about an item without one, except black: that is a finish on metal."""
    group = VALUES[value]
    if group in COLOURS and item in NO_COLOUR_RECORDED:
        return group == "black" and bool(own & {"zinc", "stainless"})
    if group not in COLOURS and own <= COLOURS and own:
        return False                                          # tape and glasses: no material is recorded
    return group not in own


def named_values(sentence: str) -> set[str]:
    text = sentence.lower()
    return {v for v in ("zinc", "stainless") if v in text}


@pytest.mark.parametrize("frame", FRAMES)
def test_no_matched_item_differs_silently_from_a_named_value(frame):
    silent = []
    for value in VALUES:
        sentence = frame.replace("{v}", value)
        for k, (item, own) in enumerate(ITEMS.items()):
            text, qty, uom = item
            line = read_line(" ".join(filter(None, [qty, uom, text])), text, qty, uom)
            if not any(differs(v, item, own) for v in {value} | named_values(sentence)):
                continue
            for about in (True, False, None):
                r = with_text(sentence, about, line=line)
                if r["lines"][0]["decision"] == "auto" and "remark_to_read" not in r["flag_codes"]:
                    silent.append((sentence, text, about))
    assert silent == []


@pytest.mark.parametrize("sentence", ["Washers in stainless, bolts in zinc.", "Bolts stainless, washers zinc.", "Had trouble with rust so please send stainless."])
def test_a_stopped_line_does_not_hide_another_line_that_differs(sentence):
    """The tapes are stopped for another reason, the nut agrees, the washer does not."""
    rows = [read_line("9 pcs hex nut M8 stainless", "hex nut M8 stainless", "9", "pcs"), read_line("100 lock washers M8", "lock washers M8", "100"), read_line("4 tape", "tape", "4")]
    r = result(f"Hi,\n{sentence}\n9 pcs hex nut M8 stainless\n100 lock washers M8\n4 tape\nThanks", *rows, remarks=[{"text": sentence, "about_items": False}])
    assert "remark_to_read" in r["flag_codes"] or r["lines"][1]["decision"] != "auto"


@pytest.mark.parametrize("sentence, text, qty, uom", [("All zinc please.", "hex bolt M8x25 zinc", "100", "pcs"), ("stainless steel for everything", "hex nut M8 stainless", "9", "pcs"), ("Black please", "duct tape black", "4", "rolls"), ("zinc plated:", "lock washer M8", "100", None)])
def test_a_plain_wish_that_every_item_meets_is_silent(sentence, text, qty, uom):
    r = with_text(sentence, False, line=read_line(" ".join(filter(None, [qty, uom, text])), text, qty, uom))
    assert r["flag_codes"] == [] and r["lines"][0]["decision"] == "auto"


def test_a_company_name_or_a_signature_names_no_finish():
    line = read_line("100 lock washer M8", "lock washer M8", "100")
    r = result("Hi,\n100 lock washer M8\n\nThanks,\nPat Lee\nHarlow Steel & Brass Works", line, buyer_company="Harlow Steel & Brass Works", buyer_person="Pat Lee")
    assert "remark_to_read" not in r["flag_codes"]


def test_a_price_or_an_address_does_not_hide_a_finish():
    line = read_line("100 lock washer M8", "lock washer M8", "100")
    for sentence in ("Price for stainless 12.50 please", "Need stainless by 12/4", "Total in stainless 100"):
        r = with_text(sentence, False, line=line)
        assert "remark_to_read" in r["flag_codes"] or r["lines"][0]["decision"] != "auto", sentence


def test_the_sentence_is_shown_once():
    r = with_text("Bolts stainless, washers zinc.", True, line=read_line("100 lock washer M8", "lock washer M8", "100"))
    assert [f["quotes"] for f in r["flags"]] in ([["Bolts stainless, washers zinc"]], [["Bolts stainless, washers zinc."]])
