"""The scorer must notice every kind of wrong answer. Each test feeds it a deliberately wrong one."""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import measure  # noqa: E402

T = measure.Truth()
ZINC, STEEL = "IT-10001", "IT-10002"
PRICE = str(T.price[("PL-A", STEEL)])


def key():
    return {"id": "x", "customer_id": "C0001", "is_request": True, "flags": [], "lines": [
        {"n": 1, "buyer_text": "100 pcs hex blt m6x20 SS", "qty": "100", "uom": "EA", "decision": "auto", "item_id": STEEL, "ask_for": [], "case": "a"},
        {"n": 2, "buyer_text": "washers m10 zinc 50", "qty": "50", "uom": None, "decision": "choose", "item_id": "IT-10029", "ask_for": [], "case": "b"},
        {"n": 3, "buyer_text": "nitrile coated gloves 12 pair", "qty": "12", "uom": "PR", "decision": "ask", "item_id": None, "ask_for": ["glove_size"], "case": "c"},
        {"n": 4, "buyer_text": "hex bolt m6 x 25 zinc 10 pcs", "qty": "10", "uom": "EA", "decision": "not_found", "item_id": None, "ask_for": [], "case": "d"}]}


def good():
    def line(n, text, qty, uom, decision, **kw):
        return dict({"n": n, "source_text": text, "item_text": text, "qty": qty, "uom": uom, "decision": decision,
                     "item_id": None, "options": [], "ask_for": [], "unit_price": None, "line_total": None}, **kw)
    return {"is_request": True, "customer_id": "C0001", "flag_codes": [], "lines": [
        line(1, "100 pcs hex blt m6x20 SS", "100", "EA", "auto", item_id=STEEL, unit_price=PRICE, line_total="92.00"),
        line(2, "washers m10 zinc 50", "50", "EA", "choose", options=[{"item_id": "IT-10029"}, {"item_id": "IT-10035"}]),
        line(3, "nitrile coated gloves 12 pair", "12", "PR", "ask", ask_for=["glove_size"]),
        line(4, "hex bolt m6 x 25 zinc 10 pcs", "10", "EA", "not_found")]}


def run(change=None):
    r = copy.deepcopy(good())
    if change:
        change(r)
    c, _ = measure.score_request(key(), r, T)
    return measure.summarise(c, {"attempts": 1, "succeeded": 0}, []), c


def test_right_answers_score_full():
    s, _ = run()
    assert s["all_targets_met"], s
    assert s["metrics"]["wrong_quantities_unflagged"] == 0
    assert s["also_measured"]["not_in_catalogue_marked_pct"] == 100


def test_wrong_item_is_counted():
    s, _ = run(lambda r: r["lines"][0].update(item_id=ZINC, unit_price="0.17", line_total="17.00"))
    assert s["metrics"]["wrong_items_unflagged"] == 1 and s["metrics"]["matched_automatically_pct"] == 0


def test_guess_on_an_ask_line_is_counted_even_if_plausible():
    s, _ = run(lambda r: r["lines"][2].update(decision="auto", item_id="IT-10151"))
    assert s["metrics"]["wrong_items_unflagged"] == 1 and s["metrics"]["asked_right_pct"] == 0


def test_auto_on_a_choose_line_is_counted_even_if_right():
    s, _ = run(lambda r: r["lines"][1].update(decision="auto", item_id="IT-10029"))
    assert s["metrics"]["wrong_items_unflagged"] == 1 and s["metrics"]["right_item_in_options_pct"] == 0


def test_invented_line_is_counted():
    s, _ = run(lambda r: r["lines"].append(dict(r["lines"][0], n=5, source_text="ladder 3 m tall", item_text="ladder", unit_price=None)))
    assert s["metrics"]["wrong_items_unflagged"] == 1 and s["also_measured"]["lines_extra"] == 1


def test_missed_line_is_counted():
    s, _ = run(lambda r: r["lines"].pop(1))
    assert s["also_measured"]["lines_missed"] == 1 and s["metrics"]["right_item_in_options_pct"] == 0


def test_wrong_quantity_and_unit_are_counted():
    for change in ({"qty": "10", "line_total": "9.20"}, {"uom": "BX", "line_total": "9200.00"}):
        s, _ = run(lambda r: r["lines"][0].update(change))
        assert s["metrics"]["wrong_quantities_unflagged"] == 1, change
        assert s["metrics"]["matched_automatically_pct"] == 0 and not s["all_targets_met"]


def test_wrong_price_wrong_total_and_wrong_list_are_counted():
    assert run(lambda r: r["lines"][0].update(unit_price="0.91"))[0]["metrics"]["prices_not_from_list"] == 1
    assert run(lambda r: r["lines"][0].update(line_total="92.01"))[0]["metrics"]["prices_not_from_list"] == 1
    other = next(str(T.price[(p, STEEL)]) for p in ("PL-B", "PL-C") if T.price[(p, STEEL)] != T.price[("PL-A", STEEL)])
    assert run(lambda r: r["lines"][0].update(unit_price=other, line_total=None))[0]["metrics"]["prices_not_from_list"] == 1


def test_option_price_is_checked_too():
    s, _ = run(lambda r: r["lines"][1]["options"][1].update(unit_price="99", line_total=None))
    assert s["metrics"]["prices_not_from_list"] == 1


def test_right_item_missing_from_options_and_too_many_options():
    assert run(lambda r: r["lines"][1].update(options=[{"item_id": "IT-10035"}]))[0]["metrics"]["right_item_in_options_pct"] == 0
    many = [{"item_id": i} for i in ("IT-10035", "IT-10030", "IT-10027", "IT-10029")]
    assert run(lambda r: r["lines"][1].update(options=many))[0]["metrics"]["right_item_in_options_pct"] == 0


def test_asking_for_the_wrong_thing_or_too_much():
    for ask in (["finish"], ["glove_size", "unit"], []):
        assert run(lambda r: r["lines"][2].update(ask_for=ask))[0]["metrics"]["asked_right_pct"] == 0


def test_doubtful_line_that_should_be_auto_must_still_offer_the_right_item():
    s, _ = run(lambda r: r["lines"][0].update(decision="choose", item_id=None, unit_price=None, line_total=None, options=[{"item_id": ZINC}]))
    assert s["metrics"]["right_item_in_options_pct"] == 50 and s["metrics"]["matched_automatically_pct"] == 0


def test_a_quote_without_approval_fails_the_target():
    _, c = run()
    assert not measure.summarise(c, {"attempts": 1, "succeeded": 1}, [])["all_targets_met"]


def test_swapped_near_twins_are_not_paired_away():
    k = {"id": "y", "customer_id": "C0001", "is_request": True, "flags": [], "lines": [
        {"n": 1, "buyer_text": "hex bolt M6 x 20 zinc 100", "qty": "100", "uom": None, "decision": "auto", "item_id": ZINC, "ask_for": [], "case": "t"},
        {"n": 2, "buyer_text": "hex bolt M6 x 20 stainless 100", "qty": "100", "uom": None, "decision": "auto", "item_id": STEEL, "ask_for": [], "case": "t"}]}
    r = {"is_request": True, "customer_id": "C0001", "flag_codes": [], "lines": [
        {"n": 1, "source_text": "hex bolt M6 x 20 zinc 100", "item_text": "hex bolt M6 x 20 zinc", "qty": "100", "uom": "EA", "decision": "auto", "item_id": STEEL, "options": [], "ask_for": []},
        {"n": 2, "source_text": "hex bolt M6 x 20 stainless 100", "item_text": "hex bolt M6 x 20 stainless", "qty": "100", "uom": "EA", "decision": "auto", "item_id": ZINC, "options": [], "ask_for": []}]}
    c, _ = measure.score_request(k, r, T)
    assert c["wrong_item_unflagged"] == 2


def test_a_remark_flag_is_reported_but_excuses_nothing():
    s, _ = run(lambda r: (r["flag_codes"].append("remark_to_read"), r["lines"][0].update(item_id=ZINC, unit_price="0.17", line_total="17.00")))
    assert s["metrics"]["wrong_items_unflagged"] == 1 and s["also_measured"]["requests_with_remark_to_read"] == "1 of 1"
    assert s["also_measured"]["request_flags_right"] == "1 of 1"


def test_the_pack_word_of_the_description_is_one_unit():
    """Contract section 5. Exam 3 showed that the scorer did not know 'bag' for the 40 lb bag."""
    from decimal import Decimal

    assert T.units_per("IT-10295", "BG") == 1                      # Oil-dry absorbent 40 lb bag
    assert T.units_per("IT-10241", "BG") == 1                      # Cable tie (bag of 100)
    assert T.units_per("IT-10283", "BX") == 1                      # Roller chain 10 ft box
    assert T.units_per("IT-10295", "BX") is None                   # not every container is accepted
    assert T.units_per(ZINC, "BG") is None
    price = T.price[("PL-A", "IT-10295")]
    line = {"item_id": "IT-10295", "qty": "2", "uom": "BG", "unit_price": str(price), "options": []}
    from collections import Counter
    for total, wrong in ((str(2 * price), 0), (str(2 * price + Decimal("0.01")), 1)):
        c = Counter()
        measure.check_prices(dict(line, line_total=total), "PL-A", T, c, lambda kind: None)
        assert c["prices_not_from_list"] == wrong
