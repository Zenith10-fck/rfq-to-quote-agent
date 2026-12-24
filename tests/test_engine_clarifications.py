"""docs/CONTRACT.md section 10, one test per point."""
import pytest
from engine_helpers import CATALOG, chosen, decide, read_line, read_of, request_of, saved

from rfq_agent.customers import find_customer
from rfq_agent.pipeline import decide_request


def ids(d):
    return [o["item_id"] for o in d.options]


def flags(body, *lines, **read):
    r = decide_request(request_of(body), [saved(read_of(*lines, **read))], CATALOG)
    return r["flag_codes"]


BOLT = "100 pcs hex bolt M6x20 zinc"
BOLT_LINE = read_line(BOLT, "hex bolt M6x20 zinc", "100", "pcs")


@pytest.mark.parametrize("extra, flagged", [
    ("50 hex nuts M8 stainless", True), ("and 20 x M10 x 30", True), ("3/4 in x 50", True),
    ("Call 555-0147 or 330-555-0147", False), ("410 Mill Road, Dayton, OH 45402", False), ("We need it by 12/15 or the 20th", False),
    ("We have 14 trucks", False), ("RFQ-4471 rev 2", False), ("Pat Lee\nPurchasing, floor 3", False),
    ("On Mon, Dec 7, 2026 Sam wrote:\n> 50 hex nuts M8 stainless", False),
])
def test_1_text_not_used_needs_a_number_and_a_product_word(extra, flagged):
    assert ("text_not_used" in flags(f"Hi,\n{BOLT}\n{extra}\n", BOLT_LINE)) is flagged


def test_2_customer_unclear_has_no_customer_and_the_standard_list():
    m = find_customer(CATALOG, "a@pinecrest-hydraulics.example", "Harlow Fastener")
    assert (m.customer_id, m.price_list, m.flag, m.possible) == (None, "PL-A", "customer_unclear", ("C0001", "C0002"))


def test_3_a_number_settles_the_item():
    assert chosen(decide("IT-10005", "50", "pcs")) == "IT-10005"
    assert chosen(decide("IT-10005 bolt", "50", "pcs")) == "IT-10005"


def test_4_number_conflict_offers_both_items():
    assert ids(decide("IT-10005 hex bolt M6 x 20 zinc")) == ["IT-10005", "IT-10001"]


@pytest.mark.parametrize("item, qty, uom, code", [
    ("cable tie 11 in black", "2", "bags", "BG"), ("utility knife blades", "2", "dispensers", "DP"), ('clear hose 3/4"', "50'", None, "FT"),
    ("brake cleaner", "6", "cans", "EA"), ("silicone sealant clear", "6", "tubes", "EA"), ("lithium grease", "6", "cartridges", "EA"),
])
def test_5_units(item, qty, uom, code):
    d = decide(item, qty, uom)
    assert d.decision == "auto" and d.options[0]["uom"] == code == d.unit


@pytest.mark.parametrize("item, uom", [('clear hose 3/4"', "reels"), ('clear hose 3/4"', "coil"), ("hex bolt M6x20 zinc", "cans"), ("way oil", "tubes"),
                                       ("brake cleaner", "drums")])
def test_5_other_units_are_asked(item, uom):
    assert decide(item, "2", uom).ask_for == ["unit"]


def test_6_a_different_pack_size_is_asked():
    assert decide("disposable nitrile gloves M", "2", "boxes of 50").ask_for == ["unit"]
    assert decide("disposable nitrile gloves M (box of 50)", "2", "boxes").ask_for == ["unit"]
    assert decide("hex nut M8 stainless", "2", "box of 100").ask_for == ["unit"]


def test_7_options_with_different_units_stay_choose():
    for uom in (None, "pairs", "boxes", "pcs"):
        d = decide("nitrile gloves M", "10", uom)
        assert (d.decision, d.ask_for) == ("choose", []), uom


def test_8_a_property_the_family_does_not_record_is_an_unknown_word():
    d = decide("masking tape 2 in black", "4", "rolls")
    assert (d.decision, d.reasons, d.unknown_words) == ("choose", ["unknown_word"], ["black"])
    assert decide("stainless compression elbow 1/4").reasons == ["unknown_word"]
    assert decide("foil tape 2 in black", "4", "rolls").reasons == ["unknown_word"]


@pytest.mark.parametrize("text, other", [
    ("wire cup brush 3 in knotted", "wire wheel 6 in knotted"), ("wire wheel 6 in crimped", "wire cup brush 3 in crimped"),
    ("hard hat white ratchet", "safety glasses clear ratchet"), ("penetrating oil 12 oz aerosol", "way oil 1 gal aerosol"),
])
def test_9_words_of_our_own_description(text, other):
    assert decide(text).decision == "auto"
    assert decide(other).reasons == ["unknown_word"]


def test_10_product_unclear_needs_a_real_clue():
    assert decide("hexy thing 5").decision == "not_found"
    assert decide("blot thingy", plain_words="some kind of blot").decision == "not_found"
    d = decide("those plastic straps 11", plain_words="cable tie 11", uom="bags")
    assert (d.decision, d.reasons) == ("choose", ["product_unclear"]) and "IT-10242" in ids(d)


@pytest.mark.parametrize("text, uom, offered", [
    ("M12 nut zinc", "pcs", "IT-10038"), ("washer M6 zinc", "pcs", "IT-10033"), ("washer M16 stainless", "pcs", "IT-10032"),
    ("nitrile gloves L", "pairs", "IT-10152"), ("bolt M8x25 zinc", "pcs", "IT-10004"), ("air coupler 1/4", "pcs", "IT-10087"), ("chain #40", "boxes", "IT-10283"),
])
def test_11_a_general_word_narrowed_only_by_our_stock_is_choose(text, uom, offered):
    d = decide(text, uom=uom)
    assert (d.decision, d.reasons, ids(d)) == ("choose", ["several_products"], [offered])


@pytest.mark.parametrize("text, item", [("bearing 6206 sealed", "IT-10274"), ("bearing UCP204", "IT-10281"), ("JIC adapter 90 deg -6", "IT-10084"),
                                        ("cobalt drill 1/4", "IT-10184"), ("drill bit 1/4 cobalt", "IT-10184"), ("cut-off wheel 5 in", "IT-10116")])
def test_11_words_that_say_the_type_still_match(text, item):
    assert chosen(decide(text)) == item
