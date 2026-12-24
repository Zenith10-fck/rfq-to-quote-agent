"""Quantity, unit, price and customer: docs/CONTRACT.md sections 5 and 6."""
from decimal import Decimal

import pytest
from engine_helpers import CATALOG, chosen, decide

from rfq_agent.customers import find_customer
from rfq_agent.pricing import read_quantity, read_unit


@pytest.mark.parametrize("text, value", [("100", "100"), ("1,000", "1000"), ("2.5", "2.5"), ("100.00", "100.00"), ("qty 25", "25"), ("(12)", "12"),
                                         ("x 40", "40"), ("2x", "2"), ("100 pcs", "100"), ("five", "5"), ("12,500", "12500")])
def test_plain_quantities(text, value):
    assert read_quantity(text)[0] == Decimal(value)


@pytest.mark.parametrize("text", [None, "", "a few", "some", "10-20", "10 to 20", "100 or 200", "0", "-5", "~100", "about 100", "1.000", "2,5", "1/2",
                                  "3 x 50", "1k", "TBD", "1000000000000", "100+", "²", "10 000"])
def test_quantities_that_are_not_one_plain_number(text):
    assert read_quantity(text)[0] is None


@pytest.mark.parametrize("text, code, size", [("pcs", "EA", None), ("ea.", "EA", None), ("Nos", "EA", None), ("off", "EA", None), ("boxes", "BX", None),
                                              ("box of 100", "BX", 100), ("ft", "FT", None), ("'", "FT", None), ("metres", "M", None), ("mtr", "M", None),
                                              ("doz", "DZ", None), ("dozen pairs", None, None), ("rolls", "RL", None), ("bags", "BG", None),
                                              ("pallets", None, None), ("box or case", None, None)])
def test_units(text, code, size):
    unit = read_unit(CATALOG, text)
    assert (unit.code, unit.size) == (code, size)


@pytest.mark.parametrize("item, qty, uom, total", [
    ("hex bolt M6x20 stainless", "100", "pcs", "92.00"), ("hex bolt M6x20 stainless", "1,000", None, "920.00"), ("hex nut M8 stainless", "2", "boxes", "48.00"),
    ("hex nut M8 stainless", "2", "boxes of 200", "48.00"), ("hex bolt M6x20 stainless", "2", "doz", "22.08"), ("leather gloves L", "2", "dozen", "294.24"),
    ('clear hose 3/4"', "50", "ft", "151.50"), ('clear hose 3/4"', "2.5", "ft", "7.58"), ('clear hose 3/4"', "2", "rolls", "606.00"),
    ("disposable nitrile gloves M", "5", "boxes", "43.40"), ("disposable nitrile gloves M", "5", "box of 100", "43.40"),
    ("disposable nitrile gloves M", "2", "cases", "173.60"),
    ("duct tape silver", "4", None, "37.80"),
])
def test_prices(item, qty, uom, total):
    d = decide(item, qty, uom)
    assert d.decision == "auto", (d.reasons, d.sentence)
    assert d.options[0]["line_total"] == total


@pytest.mark.parametrize("item, qty, uom", [
    ('clear hose 3/4"', "50", None), ('clear hose 3/4"', "50", "pcs"), ('clear hose 3/4"', "50", "m"), ("leather gloves L", "10", None),
    ("leather gloves L", "10", "ea"), ("stick electrode E6011 1/8", "50", None), ("duct tape silver", "4", "pcs"), ("disposable nitrile gloves M", "500", "pcs"),
    ("disposable nitrile gloves M", "5", None), ("disposable nitrile gloves M", "5", "box of 50"), ("disposable nitrile gloves M", "5", "dozen"),
    ("hex nut M8 stainless", "2", "box of 50"), ("hex nut M8 stainless box of 100", "5", None), ("hex bolt M6x20 zinc", "5", "pallets"),
    ("hex bolt M6x20 zinc", "5", "ft"),
])
def test_the_unit_is_asked(item, qty, uom):
    d = decide(item, qty, uom)
    assert (d.decision, d.ask_for) == ("ask", ["unit"]), d.sentence


@pytest.mark.parametrize("item, qty, uom", [("hex bolt M6x20 zinc", "2.5", "pcs"), ("hex nut M8 stainless", "2.5", "boxes"), ("hex bolt M6x20 zinc", "10-20", "pcs"),
                                            ("hex bolt M6x20 zinc", "0", "pcs"), ("hex bolt M6x20 zinc", "-5", "pcs")])
def test_the_quantity_is_asked(item, qty, uom):
    assert decide(item, qty, uom).ask_for == ["quantity"]


def test_a_unit_in_the_quantity_text_is_not_lost():
    assert decide("hex nut M8 stainless", "2 boxes", None).options[0]["factor"] == 200
    assert decide("hex nut M8 stainless", "2 boxes", "pcs").ask_for == ["unit"]


def test_a_unit_word_in_the_item_text_is_not_lost():
    assert decide("box hex nuts M8 stainless", "2", None).ask_for == ["unit"]
    assert decide("disposable nitrile gloves M (box of 100)", "5", None).ask_for == ["unit"]


def test_every_price_is_the_exact_list_price():
    for item in CATALOG.items.values():
        if item.active:
            d = decide(item.item_id, "3", CATALOG.items[item.item_id].base_uom.lower())
            assert d.options[0]["unit_price"] == str(CATALOG.prices[("PL-A", item.item_id)])
            assert d.decision == "auto" or d.ask_for == ["unit"]


def test_no_price_on_file_leaves_the_line_open():
    from rfq_agent.customers import CustomerMatch
    d = decide("hex bolt M6x20 zinc", customer=CustomerMatch(None, "PL-NONE"))
    assert d.options[0]["line_total"] is None and "No price on file." in d.options[0]["price_messages"]
    assert chosen(d) == "IT-10001"


# -- customers ------------------------------------------------------------------------------------

@pytest.mark.parametrize("sender, company, customer, flag", [
    ("a@harlow-fastener-supply.example", None, "C0001", None), ("A <a@HARLOW-fastener-supply.example>", "Harlow Fastener", "C0001", None),
    ("a@gmail.example", "HARLOW FASTENER SUPPLY, INC", "C0001", None), ("a@gmail.example", "KMW", "C0004", None),
    ("a@gmail.example", "Kessler Machine Works East", "C0005", None), ("a@gmail.example", "Harlow Fasteners", None, "new_customer"),
    ("a@sub.harlow-fastener-supply.example", None, None, "new_customer"), ("a@harlow-fastener-supply.example", "Pinecrest Hydraulics", None, "customer_unclear"),
    ("", None, None, "new_customer"), ("a@harlow-fastener-supply.example", "Somebody Else", "C0001", None),
])
def test_customer(sender, company, customer, flag):
    m = find_customer(CATALOG, sender, company)
    assert (m.customer_id, m.flag) == (customer, flag)
    assert m.price_list == (CATALOG.customers[customer].price_list if customer else "PL-A")


def test_a_quantity_that_starts_with_a_point_is_not_ten_times_too_much():
    from rfq_agent.pricing import read_quantity

    assert read_quantity(".5 lb") == (Decimal("0.5"), "lb")
    assert read_quantity("qty .25 lb") == (Decimal("0.25"), "lb")
    assert read_quantity("qty. 5 lb") == (Decimal("5"), "lb")
    assert read_quantity("Qty: 5") == (Decimal("5"), "")
