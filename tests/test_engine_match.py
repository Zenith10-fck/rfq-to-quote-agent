"""The decision steps: docs/CONTRACT.md section 4."""
import pytest
from engine_helpers import CATALOG, HARLOW, chosen, decide

from rfq_agent.customers import CustomerMatch
from rfq_agent.memory import Choice, Memory, memory_key


def ids(decision):
    return [o["item_id"] for o in decision.options]


# -- 1. number ----------------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["IT-10002", "it 10002", "IT10002", "item no. IT-10002", "85-9545", "old no 85-9545 hex bolt M6x20 SS", "IT-10002 stainless"])
def test_our_number_or_the_old_number_is_enough(text):
    assert chosen(decide(text)) == "IT-10002"


def test_the_customers_own_number_only_counts_for_that_customer():
    assert chosen(decide("bearing", part_no="MRO-8772")) == "IT-10268"
    assert chosen(decide("MRO 8772 bearing")) == "IT-10268" or decide("MRO 8772 bearing").decision != "auto"
    other = decide("bearing", part_no="MRO-8772", customer=CustomerMatch("C0002", "PL-B"))
    assert other.decision != "auto" and any("not on file" in n for n in other.notes)
    assert decide("bearing", part_no="MRO-8772", customer=CustomerMatch(None, "PL-A", "customer_unclear")).decision != "auto"


@pytest.mark.parametrize("text, first", [
    ("IT-10002 hex bolt M6x20 zinc", "IT-10002"), ("85-9545 M6 x 30", "IT-10002"), ("IT-10002 hex nut M6 stainless", "IT-10002"),
    ("IT-10002 IT-10004", "IT-10002"), ("IT-10002 lag bolt", "IT-10002"),
])
def test_number_and_words_disagree(text, first):
    d = decide(text)
    assert (d.decision, d.reasons, ids(d)[0]) == ("choose", ["number_conflict"], first)


def test_number_conflict_offers_the_item_of_the_words_too():
    assert ids(decide("IT-10002 hex bolt M6x20 zinc")) == ["IT-10002", "IT-10001"]


def test_number_of_an_item_we_no_longer_sell():
    d = decide("IT-10020")
    assert (d.decision, d.reasons) == ("not_found", ["discontinued"])
    assert d.options and all(o["not_the_same"] and o["active"] for o in d.options)


def test_number_in_our_format_that_is_not_on_file():
    d = decide("IT-99999 hex bolt M6x20 zinc")
    assert (d.decision, d.reasons, ids(d)) == ("choose", ["number_unknown"], ["IT-10001"])
    assert decide("12-3456 hex bolt M6x20").reasons == ["number_unknown"]
    assert decide("12-3456 hex bolt").decision == "ask"


def test_buyers_number_not_on_file_goes_on_with_the_words():
    d = decide("hex bolt M6x20 zinc", part_no="ZX-7781")
    assert chosen(d) == "IT-10001" and "ZX-7781" in " ".join(d.notes)


@pytest.mark.parametrize("part_no", ["DIN 933", "8.8", "A4-80", "M8", "kevlar", "ISO 4017"])
def test_a_property_in_the_part_number_field_is_not_ignored(part_no):
    assert decide("hex bolt M6x20 zinc", part_no=part_no).decision != "auto"


def test_a_bearing_number_in_the_part_number_field_is_read_as_words():
    assert chosen(decide("ball bearing", part_no="6206-2RS")) == "IT-10274"


def test_a_number_does_not_hide_an_unknown_word():
    assert decide("IT-10002 kevlar").reasons == ["unknown_word"]


# -- 2. remembered choice -------------------------------------------------------------------------

def remembering(text, item_id, customer="C0001"):
    return Memory([Choice(customer, memory_key(text), text, item_id, "Rina", "2026-12-01T09:00:00+00:00")])


def test_a_remembered_choice_is_used_for_the_same_words():
    text = "special kevlar bolts M6x20"
    d = decide(text, memory=remembering(text, "IT-10002"))
    assert chosen(d) == "IT-10002" and d.reasons == ["remembered"]
    assert decide(text.upper(), memory=remembering(text, "IT-10002")).decision == "auto"


def test_a_remembered_choice_never_beats_a_written_attribute():
    text = "hex bolt M6x20 zinc"
    d = decide(text, memory=remembering(text, "IT-10002"))
    assert chosen(d) == "IT-10001" and "remembered" not in d.reasons


def test_a_remembered_choice_is_not_used_for_other_words_customers_or_dead_items():
    memory = remembering("bolts M6x20", "IT-10002")
    assert decide("bolts M6x20 ", memory=memory).decision == "auto"
    assert decide("bolts M6x20 or similar", memory=memory).decision != "auto"
    assert decide("bolts M6x20", memory=memory, customer=CustomerMatch("C0002", "PL-B")).decision != "auto"
    assert decide("hex nut M12", memory=remembering("hex nut M12", "IT-10020")).decision != "auto"


def test_a_remembered_choice_does_not_hide_an_unclear_read_or_quantity():
    memory = remembering("bolts M6x20", "IT-10002")
    assert decide("bolts M6x20", memory=memory, unclear=["Two reads differ."]).decision == "choose"
    assert decide("bolts M6x20", qty=None, memory=memory).ask_for == ["quantity"]


def test_memory_can_be_listed_and_removed():
    memory = remembering("bolts M6x20", "IT-10002")
    key = memory.list("C0001")[0].key
    assert memory.remove("C0001", key) and not memory.remove("C0001", key) and memory.list() == []


# -- 3. nothing fits ------------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["hex bolt M8x28 zinc", "hex bolt M8x25 hdg", "lag bolt 3/8 x 3", "wing nut M8", "latex gloves L", "FHCS M6 x 20 black", "pallet jack"])
def test_not_in_the_catalogue(text):
    d = decide(text)
    assert (d.decision, d.reasons) == ("not_found", ["not_in_catalogue"])
    assert all(o["not_the_same"] for o in d.options)


def test_closest_items_come_nearest_size_first():
    assert ids(decide("hex bolt M8x28 zinc"))[:2] == ["IT-10004", "IT-10006"]


@pytest.mark.parametrize("text", ["hex nut M12 zinc", 'hole saw 2"', "hacksaw blade 32 tpi", "jic straight -8", "v-belt A48"])
def test_discontinued(text):
    assert (decide(text).decision, decide(text).reasons) == ("not_found", ["discontinued"])


def test_words_we_do_not_know_use_the_plain_words_only_to_search():
    d = decide("thingies blk 11", plain_words="cable tie 11 in black", uom="bags")
    assert d.decision == "choose" and d.reasons == ["product_unclear"] and "IT-10242" in ids(d)
    assert decide("thingies").decision == "not_found"


# -- 4. one family, something missing -------------------------------------------------------------

@pytest.mark.parametrize("text, missing", [
    ("hex bolt M6x20", ["finish"]), ("hex bolt stainless", ["thread", "length"]), ("bearing 6206", ["seal"]), ("ball valve 1/2", ["material"]),
    ("hex nut M5", ["finish"]), ("welding gloves", ["glove_size"]), ("disposable nitrile gloves", ["glove_size"]), ("grease fitting 1/4-28", ["angle"]),
])
def test_missing_attributes_are_asked_even_if_one_item_would_fit(text, missing):
    d = decide(text)
    assert d.decision == "ask" and [a for a in d.ask_for if a not in ("unit", "quantity")] == missing and "missing_attribute" in d.reasons


def test_what_a_buyer_need_not_write_becomes_a_note():
    d = decide("lock washer M8")
    assert chosen(d) == "IT-10034" and "Finish or material not written. We stock zinc only." in d.notes


def test_the_material_of_our_brass_fittings_is_pointed_out():
    assert "Material not written. Ours is brass." in decide("compression elbow 1/4").notes
    assert decide("brass pipe nipple 1/2 x 2").notes == [] == decide("brass compression elbow 1/4").notes


# -- 5. several families --------------------------------------------------------------------------

@pytest.mark.parametrize("text, items", [
    ("nut M10 zinc", {"IT-10018", "IT-10037"}), ("washer M8", {"IT-10027", "IT-10028", "IT-10034"}), ('drill 1/4"', {"IT-10179", "IT-10184"}),
    ("JIC fitting -6", {"IT-10080", "IT-10084"}), ("grease cartridge", {"IT-10208", "IT-10209"}), ("compression fitting 3/8", {"IT-10067", "IT-10073"}),
])
def test_up_to_three_items_are_offered(text, items):
    d = decide(text)
    assert d.decision == "choose" and d.reasons == ["several_products"] and set(ids(d)) == items


def test_more_than_three_items_ask_for_the_type():
    d = decide("compression fitting 1/2")
    assert d.decision == "ask" and d.ask_for == ["type"] and len(d.options) == 3
    assert decide("compression fitting").ask_for == ["type", "size"]
    assert decide("gloves", uom="pair").ask_for == ["type", "glove_size"]
    assert decide("tape 2 in black", uom=None).ask_for == ["type"]


# -- 6 and 7 --------------------------------------------------------------------------------------

def test_an_unknown_word_or_an_unclear_read_stops_auto():
    assert decide("hex bolt M6x20 zinc kevlar").reasons == ["unknown_word"]
    d = decide("hex bolt M6x20 zinc", unclear=["Two reads differ."])
    assert (d.decision, d.reasons, ids(d)) == ("choose", ["reading_unclear"], ["IT-10001"])
    assert decide("hex bolt M6x28 zinc", unclear=["Two reads differ."]).decision == "choose"


def test_quantity_and_unit_are_asked():
    assert decide("hex bolt M6x20 zinc", qty=None).ask_for == ["quantity"]
    assert decide('clear hose 3/4"', qty=None, uom=None).ask_for == ["quantity", "unit"]
    d = decide("nut M10 zinc", qty="a few")
    assert d.decision == "ask" and d.ask_for == ["quantity"] and len(d.options) == 2
    assert decide("hex bolt M6x20", qty=None).ask_for == ["finish", "quantity"]


def test_words_elsewhere_that_would_change_the_item_stop_auto():
    assert decide("lock washer M8", nearby=["All stainless please"]).reasons == ["reading_unclear"]
    assert decide("lock washer M8", nearby=["All zinc please"]).decision == "auto"
    assert decide("hex bolt M6x20 zinc", nearby=["nuts in stainless"]).decision == "auto"


# -- options --------------------------------------------------------------------------------------

def test_an_option_says_what_agrees_differs_and_is_missing():
    option = decide("hex bolt M8x28").options[0]
    status = {r["attribute"]: r["status"] for r in option["comparison"]}
    assert status == {"thread": "agree", "length": "disagree", "finish": "not_written"}
    assert "buyer wrote" in option["sentence"] and "Not written: finish or material" in option["sentence"]


def test_options_are_at_most_three_active_and_not_repeated():
    for text in ["bolt", "gloves", "tape", "hex bolt", "drill", "washer", "IT-10002 hex nut", "hex bolt M99", "lag bolt", "valve", "rod", "wheel"]:
        d = decide(text)
        assert len(d.options) <= 3 and len(set(ids(d))) == len(d.options) and all(CATALOG.items[i].active for i in ids(d))


def test_vague_words_need_a_person():
    assert decide("valve 1/2 brass").decision == "choose"
    assert chosen(decide("valve, ball, 1/2 brass")) == "IT-10090"


def test_customer_is_part_of_the_price():
    a = decide("hex bolt M6x20 zinc", customer=HARLOW).options[0]["unit_price"]
    b = decide("hex bolt M6x20 zinc", customer=CustomerMatch("C0002", "PL-B")).options[0]["unit_price"]
    assert a == str(CATALOG.prices[("PL-A", "IT-10001")]) and b == str(CATALOG.prices[("PL-B", "IT-10001")])


@pytest.mark.parametrize("text, offered", [("washer M6 zinc", "IT-10033"), ("nut M12 zinc", "IT-10038")])
def test_an_old_item_of_another_type_that_fits_as_well_stops_auto(text, offered):
    """'washer M6 zinc' may mean the flat washer we no longer sell, not the lock washer we do sell."""
    d = decide(text)
    assert (d.decision, d.reasons, ids(d)) == ("choose", ["several_products"], [offered])
    assert "no longer sell" in d.sentence
