"""A wrong item must never be matched automatically. Every item, many ways to write it, one thing changed."""
import re

import pytest
from engine_helpers import CATALOG, HARLOW, chosen, decide

from rfq_agent.match import Line, Matcher

MATCHER = Matcher(CATALOG)
ACTIVE = [i for i in CATALOG.items.values() if i.active]
BY_TEXT = {i.description.lower(): i for i in CATALOG.items.values()}
UNIT = {"EA": "ea", "RL": "rolls", "FT": "ft", "LB": "lbs", "PR": "pairs"}
# values we do not stock, for each attribute that can be changed
FOREIGN = {
    "finish": ["hot dip galvanized", "stainless A4", "brass", "plain", "yellow zinc"], "thread": ["M7", "M14", "M20", "3/8-16", "#10-32"],
    "length": ["7", "33", "19"], "size": ["7/16", "9/16", "11"], "color": ["purple", "yellow", "white", "pink"], "grit": ["36", "220"],
    "glove_size": ["XS", "3XL"], "vest_size": ["S", "4XL"], "seal": ["ZZ", "open"], "number": ["7", "6207", "6305", "UCP206"], "material": ["bronze", "copper"],
    "dash": ["4", "5", "16", "999"], "width": ["5", "7"], "chain": ["35", "60"], "belt": ["A55", "B48"], "shape": ["cone"], "lens": ["blue"],
    "strength": ["green"], "electrode": ["E6013"], "awg": ["22-18"], "tpi": ["14"], "cords": ["foam"], "for_material": ["concrete"], "wire": [".052", ".023"],
    "inner": ["5/8", "1"], "outer": ["1/2"], "cut_level": ["A5", "A2"], "shade": ["11"], "barb": ["3/4"], "bore": ["1/2"], "volume": ["5 gal", "3 oz"],
    "npt": ["1/2"], "angle": ["30 deg"], "roll_length": ["30", "55"], "thickness": ["3/16"], "flutes": ["2"], "pitch": ["0.75"], "grade": ["70", "43"],
    "wire_type": ["ER70S-3"], "rod_type": ["ER70S-6"], "spool": ["11 lb"], "head": ["pan head"], "port": ["standard port"], "stud": ["#8", "3/8 in"],
}


def decide_text(text, item):
    return MATCHER.decide(Line(text, text, qty_text="2", uom_text=UNIT[item.base_uom]), HARLOW)


def replaced(text, value, new):
    """The description with one value changed, or None when the value stands there in another form."""
    pattern = rf"(?<![\w./-]){re.escape(value)}(?![\w/]|-\d)"
    return re.sub(pattern, new, text, count=1) if re.search(pattern, text) else None


def styles(text):
    yield text
    yield text.upper().replace(" X ", "X")
    yield re.sub(r"(?<=\d) in\b", '"', text).lower()
    head, _, tail = text.partition(" ")
    yield f"{tail}, {head}"


def allowed(text):
    found = BY_TEXT.get(text.lower())
    return {found.item_id} if found and found.active else set()


def test_one_changed_attribute_never_matches_another_item():
    wrong, tried = [], 0
    for item in CATALOG.items.values():
        for attribute, value in item.attributes.items():
            if attribute == "pack":
                continue
            others = [x for x in CATALOG.families[item.family]["attributes"][attribute]["values"] if x != value] + FOREIGN.get(attribute, [])
            for new in others:
                text = replaced(item.description, value, new)
                if not text:
                    continue
                for written in styles(text):
                    tried += 1
                    got = chosen(decide_text(written, item))
                    if got and got not in allowed(text):
                        wrong.append((written, CATALOG.items[got].description))
    assert tried > 9000
    assert wrong == []


def test_a_dropped_attribute_never_gives_an_item_that_was_not_the_only_one():
    wrong = []
    for item in ACTIVE:
        spec = CATALOG.families[item.family]["attributes"]
        for attribute, value in item.attributes.items():
            text = replaced(item.description, value, "")
            if not text or attribute == "pack":
                continue
            for written in styles(text):
                got = chosen(decide_text(written, item))
                if got and (spec[attribute]["must_be_written"] or got != item.item_id):
                    wrong.append((written, CATALOG.items[got].description))
    assert wrong == []


UNKNOWN = ["kevlar", "not", "grade 8.8", "or equivalent", "left hand", "food grade", "7.5", "Acmebrand", "without", "metric fine", "reinforced", "²", "xq7", "same as last time",
           "heat treated", "non", "99"]


def test_one_unknown_word_always_stops_auto():
    wrong = []
    for n, item in enumerate(ACTIVE):
        for k, word in enumerate(UNKNOWN):
            words = item.description.split()
            at = (n + k) % (len(words) + 1)
            for text in (f"{item.description} {word}", f"{word} {item.description}", " ".join(words[:at] + [word] + words[at:])):
                got = chosen(decide_text(text, item))
                if got:
                    wrong.append((text, got))
    assert wrong == []


def test_the_right_words_do_match():
    """The other tests are worthless if nothing ever matches."""
    missed = []
    for item in ACTIVE:
        pack = re.search(r"\((box|bag|pack|dispenser) of|\b(box|bag)$", item.description)
        unit = (pack[1] or pack[2]) if pack else UNIT[item.base_uom]
        for text in list(styles(item.description))[:3]:
            d = MATCHER.decide(Line(text, text, qty_text="2", uom_text=unit), HARLOW)
            if chosen(d) != item.item_id:
                missed.append((text, d.decision, d.sentence))
    assert missed == []


LOOK_ALIKES = [("hex bolt M6 x 20 zinc", "hеx bоlt М6 х 20 zinс"), ("hex bolt M6 x 20 zinc", "hex\u200bbolt M6 x 20 zinc"), ("hex bolt M6 x 20 zinc", "ｈｅｘ ｂｏｌｔ Ｍ６ｘ２０ ｚｉｎｃ")]


@pytest.mark.parametrize("plain, odd", LOOK_ALIKES)
def test_look_alike_letters_never_give_another_item(plain, odd):
    assert chosen(decide(odd)) in (None, chosen(decide(plain)))


@pytest.mark.parametrize("text", ["", " ", "-", "???", "x", "M", "20", "1/2", "in", "zinc", "stainless", "M6 x 20", "M6 x 20 zinc", "large", "box", "100", "\x00", "hex", "²", "\U0001f529",
                                  "1/0 hex bolt zinc", "hex bolt M6 x 20/0 zinc", "9" * 400, "a " * 3000])
def test_too_little_or_strange_text_is_never_auto(text):
    assert decide(text).decision != "auto"
