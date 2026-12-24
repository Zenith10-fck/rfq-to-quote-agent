"""Words, sizes and synonyms: docs/CONTRACT.md section 3."""
from fractions import Fraction

import pytest
from engine_helpers import CATALOG, chosen, decide

from rfq_agent.lexer import number, tokens
from rfq_agent.words import compare_item, one_edit_apart, parse, read_as, understand_word


def fitting(text, context=None):
    """Every item of the catalogue, active or not, that fits, and the words nobody understood."""
    parsed = parse(text, context)
    items, unknown = [], []
    for family in parsed.families:
        reading = read_as(CATALOG, parsed, family)
        fits = [] if reading.conflicts else [i for i in CATALOG.by_family[family] if "disagree" not in compare_item(CATALOG, reading, i).values()]
        items += [i.item_id for i in fits]
        unknown += reading.unknown if fits else []
    return items, unknown


def decimals(text):
    import re

    def one(m):
        value = number(m[0])
        return str(float(value)).rstrip("0") if value.denominator > 1 else m[0]
    return re.sub(r"(?<![\w-])(?:\d+-)?\d+/\d+(?!-\d)", one, text)


STYLES = {
    "as written": lambda t: t,
    "upper case": str.upper,
    "inch marks": lambda t: __import__("re").sub(r"(?<=\d) in\b", '"', t),
    "no spaces around x": lambda t: t.replace(" x ", "x"),
    "decimals": decimals,
}


@pytest.mark.parametrize("style", STYLES)
def test_every_description_reads_back_to_its_own_item(style):
    wrong = {}
    for item in CATALOG.items.values():
        text = STYLES[style](item.description)
        found, unknown = fitting(text)
        if found != [item.item_id] or unknown:
            wrong[text] = (found, unknown)
    assert wrong == {}


def test_every_family_has_several_trade_names():
    from rfq_agent.vocabulary import FAMILY_NAMES
    assert set(FAMILY_NAMES) == set(CATALOG.families)
    assert {f for f, names in FAMILY_NAMES.items() if len(names.split("|")) < 2} == set()


@pytest.mark.parametrize("a, b", [
    ('3/4"', "3/4 in"), ("3/4 inch", '.75"'), ("0.75 in", "3/4 in"), ("1-1/2 in", "1 1/2 in"), ('1½"', "1.5 in"), ("1 - 1/2 in", "1.5 inch"),
])
def test_equal_sizes(a, b):
    assert [t.value for t in tokens(a)] == [t.value for t in tokens(b)]


@pytest.mark.parametrize("text", ["M6x20", "M6 x 20", "M6 X 20mm", "6mm x 20mm", "m6×20", "M6*20", "М6 x 20", "Ｍ６x20", "M6x1.0x20", "M6-1.0 x 20"])
def test_equal_metric_threads(text):
    assert fitting(f"hex bolt {text} zinc") == (["IT-10001"], [])


@pytest.mark.parametrize("text", [
    "hex blt m6x20 ss", "bolts, hex, M6x20, stainless steel", "hex cap screw M6 x 20 A2", "HHCS M6x20 18-8", "hex head bolt 304 M6x20", "stainles hex bolt M6 x 20",
    "Hx Blts M6x20 s/s", "hexagon bolts M6 x 20 inox",
])
def test_stainless_bolt_names(text):
    assert fitting(text) == (["IT-10002"], [])


@pytest.mark.parametrize("text, item", [
    ("bzp hex bolt M8x25", "IT-10004"), ("hex bolt M8x25 zinc pl", "IT-10004"), ("hex bolt M8 x 25 ZP", "IT-10004"),
    ("SHCS M8x25", "IT-10042"), ("allen bolt M8 x 25 blk ox", "IT-10042"), ("cap head screws M8x25 blackened", "IT-10042"),
    ("nyloc M10", "IT-10037"), ("nylock nut M10 zinc", "IT-10037"), ("lock nuts M12", "IT-10038"), ("spring washers M8", "IT-10034"),
    ("tek screws #10 x 3/4", "IT-10048"), ("all thread M10 x 1m", "IT-10055"), ("allthread M10 1000mm zinc", "IT-10055"),
    ('split pin 1/8 x 1-1/2"', "IT-10062"), ("zerk 1/8 NPT 45 deg", "IT-10106"), ("jubilee clip #16", "IT-10097"),
    ("clear hose 3/4\"", "IT-10254"), ("vinyl tube 3/8", "IT-10252"), ("PU tube 1/4 OD blue", "IT-10255"),
    ("bearing 6206 sealed", "IT-10274"), ("6206-2RS1 bearing", "IT-10274"), ("bearing 6206 rubber sealed", "IT-10274"),
    ("bearing 6206 RS both sides", "IT-10274"), ("bearing 6206 2 rubber seals", "IT-10274"), ("UCP 204", "IT-10281"),
    ("gloves cut lvl A4, large", "IT-10158"), ("cut resistant gloves A4 X-Large", "IT-10159"), ("welders gloves 14\" L", "IT-10160"),
    ("hi-viz vest XXL", "IT-10175"), ("cutoff disc 4.5\"", "IT-10115"), ("chop saw blade 14\"", "IT-10118"), ("duck tape silver", "IT-10134"),
    ("teflon tape 1/2\"", "IT-10143"), ("zip ties 11\" black", "IT-10242"), ("wire nuts yellow", "IT-10247"), ("7018 rod 3/32", "IT-10230"),
    ("TIG wire ER70S-2 .094", "IT-10234"), ("mig wire .035", "IT-10227"), ("master link #40", "IT-10285"), ("oring nbr 222", "IT-10288"),
    ("blue threadlocker", "IT-10211"), ("RTV silicone clear", "IT-10214"), ("sawzall blade 9\" for metal", "IT-10198"), ("unibit 1/8-1/2", "IT-10201"),
    ("shaft collar 1\"", "IT-10291"), ("trash bags 55 gallon", "IT-10296"), ("P80 sandpaper", "IT-10126"), ("sanding belt 21 x 3 60 grit", "IT-10121"),
    ("chain #40", "IT-10283"), ("G30 chain 3/8", "IT-10264"), ("compression elbow brass 3/8", "IT-10067"), ("wahser flat M8 zinc", "IT-10027"),
])
def test_trade_names(text, item):
    assert fitting(text) == ([item], [])


@pytest.mark.parametrize("text", [
    "hex bolt M6 x 20 galvanised", "hex bolt M6x20 hot dip", "hex bolt M6x20 HDG", "hex bolt M6x20 yellow zinc", "hex bolt M6x20 plain", "hex bolt M6x20 black",
    "hex bolt M6x20 A4", "hex bolt M6x20 316", "hex bolt M6x20 marine grade", "hex bolt M6x20 brass", "hex bolt 1/4 x 20 mm zinc",
    "socket screw M8x25 zinc", "socket screw M8x25 stainless", "bearing 6206 open", "bearing 6206 ZZ", "bearing 6206-2Z", "bearing 6206 shielded",
    "bearing 6206 one seal", "bearing 6207 2RS", "ball valve 1/2 brass standard port",
    "clear tubing 6 mm", "hex bolt M8 x 1 in zinc", "carriage bolt 1/4-28 x 2 in",
])
def test_not_the_same_thing(text):
    assert fitting(text)[0] == []


@pytest.mark.parametrize("text, word", [
    ("hex bolt M8x25 zinc 8.8", "8.8"), ("hex bolt M8x25 zinc grade 8.8", "grade 8.8"), ("hex bolt M8x25 zinc fully threaded", "fully"),
    ("Hilti hex bolt M8x25 zinc", "hilti"), ("hex bolt M8x25 zinc kevlar", "kevlar"), ("hex bolt M8x25 not zinc", "not"),
    ("hex bolt M8x1.0x25 zinc", "1.0"), ("hex bolt M8x25 zinc²", "²"), ("hex bolt M8x25 zinc and nut", "nut"),
    ("bearing 6206-2RS C3", "c3"), ("hex bolt M8x25 zinc DIN 933", "933"), ("cut-off wheel 4-1/2 x .045 x 5/8", "5/8"),
    ("tape black 2 in similar to duct tape", "similar"), ("spring washer M8 steel", "steel"), ("316 ball valve 1/2", "316"),
])
def test_unknown_word_is_reported(text, word):
    assert word in fitting(text)[1]


def test_words_on_the_harmless_list_are_accepted():
    assert fitting("please standard hex bolt, size M8 x 25, zinc") == (["IT-10004"], [])


def test_contradiction_is_never_one_item():
    items, unknown = fitting("hex bolt M6x20 zinc stainless")
    assert items == ["IT-10001", "IT-10002"] and unknown


@pytest.mark.parametrize("wrong, right", [("wahser", "washer"), ("stainles", "stainless"), ("bearring", "bearing"), ("electical", "electrical")])
def test_one_typing_mistake_is_repaired(wrong, right):
    assert understand_word(wrong) == (right, True)


@pytest.mark.parametrize("word", ["bering", "blot", "zinx", "wsaherr", "weather", "clean", "hearing", "backing"])
def test_short_or_doubtful_words_are_not_repaired(word):
    assert understand_word(word)[1] is False


def test_numbers_are_never_repaired():
    assert fitting("ball bearing 6207-2RS")[0] == []
    assert fitting("v-belt A55")[0] == []


def test_one_edit_apart():
    assert one_edit_apart("washer", "wahser") and one_edit_apart("bolt", "bolts") and not one_edit_apart("bolt", "bolt")
    assert not one_edit_apart("washer", "wasehrs")


def test_context_gives_the_missing_words():
    assert fitting("M6 x 20", "Hex bolts, all stainless please") == (["IT-10002"], [])
    assert fitting("hex bolt M6 x 20 stainless", "all zinc unless noted")[1] != []


def test_number_reads_exact_fractions():
    assert number("1-1/2") == Fraction(3, 2) and number(".045") == Fraction(9, 200) and number("1,000") == 1000


def test_same_text_gives_the_same_answer():
    assert decide("hex bolt M6x20").__dict__ == decide("hex bolt M6x20").__dict__
    assert chosen(decide("hex bolt M6x20 zinc")) == "IT-10001"


@pytest.mark.parametrize("text", ["painters tape 2 in", "loctite 242 blue", "scotch brite disc 2 in medium", "3/8 OD poly tubing black", "wire brush 6 in",
                                  "anchor bolt 1/2 x 4", "hacksaw 12 in 18 tpi", "chop saw 14 in", "nipple 1/2 x 2", "lithium 14 oz",
                                  "electrode E6011 1/8 or", "roloc disc 2 in coarse", "wire tie 11 in black", "pneumatic tubing 1/4 blue"])
def test_names_that_may_mean_something_else_go_to_a_person(text):
    assert decide(text, uom=None).decision in ("choose", "ask") and decide(text, uom="ft").decision != "auto"


@pytest.mark.parametrize("text, item", [("6011 rod 1/8", "IT-10229"), ("shaft collar 3/4 bore, set screw", "IT-10290"), ("rags, mixed coloured", "IT-10293")])
def test_more_trade_names(text, item):
    assert fitting(text) == ([item], [])
