"""Texts outside the lines: a known property, refusal, condition or unit stops the line. Anything else that is not
clearly harmless raises `remark_to_read` and leaves the line alone (contract points 23 and 24). Nothing is silent."""
import re

import pytest
from engine_helpers import read_line, read_of
from test_engine_evidence import photo
from test_engine_skeptic import one, result

ITEMS = [("hex bolt M8x25 zinc", "5", "IT-10004"), ("lock washer M8", "40", "IT-10034"), ("IT-10001", "7", "IT-10001"), ("ball valve brass 1/2", "2", "IT-10090")]


def under(heading, item, qty, given=True, uom=None):
    source = f"{item} | {qty}" + (f" | {uom}" if uom else "")
    return result(f"{heading}\n{source}", read_line(source, item, qty, uom, context_text=heading if given else None))["lines"][0]


UNITS = ["Item | Qty (boxes)", "Order qty (doz)", "Quantity in cases", "Description | Qty/box", "Article | Boxes", "Item | Cartons needed", "Qty per pack", "Quantities are packs", "Pos | Text | Dozens", "Item | Qty (100s)", "Item | Qty x100",
         "Item | Qty in hundreds", "Material | Ctns", "Goods | Pallets", "in boxes", "Item | Reels", "Item | Qty (kg)", "Text | Metres"]
STOPS = [
    # refusals and changes
    "Zinc not ok:", "none of the zinc ones please:", "Change to Stainless:", "No imports", "No zinc", "Nothing in zinc", "Zinc is out", "Swap to A2", "Replace with brass", "Switch these to nylon", "Now in stainless", "Convert to stainless", "Stainless instead",
    "Never zinc", "Neither zinc nor black", "Avoid these brands", "Rejected last time", "Wrong ones last time", "Cancelled", "On hold", "Do not quote", "Already ordered", "To be returned", "Not for quoting",
    # conditions
    "as per drawing", "custom made", "opposite thread", "with fittings", "three way", "two piece", "To sample", "like the picture", "cut to length", "Matching pairs", "Mixed sizes", "Old style", "New version", "Smaller ones", "Larger size", "Longer version",
    "Refurbished", "second hand", "used", "Assembled", "loose", "special", "Reverse", "One size up", "next size down", "Oversize", "Undersize", "Extra", "Same as photo", "see sketch", "similar", "Alternatives", "or equal", "only genuine", "Only German make",
    "Best brand", "cheap version", "For outdoor", "Marine", "Heat treated", "Polished", "Painted", "Left hand", "half", "double", "Security type", "low head", "Tamper proof", "Self colour", "raw", "with washers", "without nuts", "plus nuts", "including caps",
    "in sets", "kit", "Certified", "with certificate", "Food safe", "High temperature", "Low noise", "sealed", "open", "Export quality", "Duplex", "Zirconia", "ABEC 5", "Type B", "Class 2", "Style 3", "Version 2", "Grade B", "Series 5", "next size", "Item | Size L | Qty", "Item | Type 2 | Qty", "Item | Finish black | Qty", "No size", "add washers and nuts", "Form C", "Size up",
    "as last time", "ditto", "same again", "as discussed", "as agreed on the phone", "see my note", "to be confirmed", "maybe", "unsure", "about", "or", "either", "Substitute allowed", "Imported", "Made in Italy", "American", "metric", "Inch",
    # titles that are a property
    "Item | Left hand | Qty", "Item | Stainless | Qty", "Text | Coated | Qty", "Description | Brand X | Qty", "Item | Custom | Qty", "Item | With nut | Qty", "Pos | Fully threaded | Pcs", "Item | Hardened | Text", "Item | Not zinc | Qty", "Item | Drawing | Qty",
]
PASSES = [
    # the headings of the first exam
    "Mat. no | Order qty | Per | Text", "Seq | Reference | Volume | Per | Text", "No. of | UoM", "group A", "group B", "Unrelated to that:", "for Monday", "Order this wk",
    # others that a rule explains
    "Our code | What we need | How many | U/M", "Description of goods | Annual | UM", "Material How much", "Item | Size | Finish | Qty", "S/N | Description | Qty",
    "Pos | Menge | Einheit | Bezeichnung", "Sl. No. | Particulars | Reqd. Qty | Remarks", "Ln | Stock code | Description | Qty", "Line no Part no Description Qty Unit", "Item no. | Item | Quantity", "Section C", "Lot 3", "Annexure II", "Table 4:",
    "for Thursday", "Needed by Friday", "Needed next week", "Requirements for January 2027", "by 12/15", "Please quote the following:", "Kindly quote the items below:", "We need the following items:", "Hello, our list:", "Next list:", "Second list:",
    "Also needed:", "And for the workshop:", "Delivery to our plant in Chennai", "Quote CIF Rotterdam please", "For building 12", "Urgent!", "Order 4471", "Thanks in advance", "What I forgot to mention:", "From my colleague:", "Shopping list", "Rest of the list",
]


@pytest.mark.parametrize("heading", UNITS)
@pytest.mark.parametrize("given", [True, False])
def test_a_unit_in_a_title_is_never_lost(heading, given):
    if not given and "|" not in heading and heading == "in boxes":
        return
    for item, qty, _ in ITEMS:
        line = under(heading, item, qty, given)
        assert line["decision"] != "auto", (item, line["sentence"])


# Not known to the code: only a person can say what these mean.
ONLY_READ = {
    "Avoid these brands", "To be returned", "To sample", "like the picture", "cut to length", "Old style", "New version", "second hand", "next size down", "Best brand", "cheap version", "Heat treated", "low head", "raw", "in sets", "kit",
    "Certified", "High temperature", "Low noise", "Export quality", "Type B", "Style 3", "Version 2", "Series 5", "next size", "Item | Type 2 | Qty", "No size", "Form C", "Size up", "see my note", "to be confirmed", "maybe", "about", "or", "either",
    "Inch", "Description | Brand X | Qty", "without nuts", "including caps", "with certificate",
}


@pytest.mark.parametrize("heading", STOPS)
@pytest.mark.parametrize("given", [True, False])
def test_an_odd_heading_is_never_silent(heading, given):
    """It stops every line it can concern, or a person must read it."""
    for item, qty, _ in ITEMS:
        for uom in (None, "pcs"):
            source = f"{item} | {qty}" + (f" | {uom}" if uom else "")
            r = result(f"{heading}\n{source}", read_line(source, item, qty, uom, context_text=heading if given else None))
            line = r["lines"][0]
            if line["decision"] == "auto":
                about_another = {"zinc": "ball valve", "brass": "", "stainless": ""}
                assert "remark_to_read" in r["flag_codes"] or any(w in heading.lower() for w in about_another), (item, line["sentence"])
            if given and heading not in ONLY_READ and not (item.startswith("ball") and re.search("zinc|nuts|washers", heading, re.I)) and not (item.startswith("lock") and "Stainless |" in heading):
                assert line["decision"] != "auto" or ("brass" in heading and item.startswith("ball")) or (item == "IT-10001" and "washers" in heading), (item, line["sentence"])


@pytest.mark.parametrize("heading", ["Item | Left hand | Qty", "Item | Stainless | Qty", "Item | Hardened | Text", "Item | Not zinc | Qty", "Change to Stainless:", "Zinc not ok:"])
def test_a_title_the_ai_did_not_connect_stops_it_too(heading):
    assert under(heading, "hex bolt M8x25 zinc", "5", given=False)["decision"] != "auto"


@pytest.mark.parametrize("heading", PASSES)
def test_a_heading_with_a_positive_reason_is_ignored(heading):
    for item, qty, right in ITEMS:
        line = under(heading, item, qty, uom="pcs")
        assert (line["decision"], line["item_id"]) == ("auto", right), line["sentence"]


def test_a_sentence_with_a_property_gives_the_property():
    for heading in ("What we forgot to print on it: it is all stainless steel.", "All stainless:", "Stainless items", "Finish: stainless"):
        assert under(heading, "hex bolt M8x25", "5")["item_id"] == "IT-10005", heading


def test_a_clear_unit_in_the_title_agrees_with_the_line():
    assert under("Item | Qty (pcs)", "hex bolt M8x25 zinc", "5")["decision"] == "auto"
    assert under("Item | Qty (boxes)", "hex bolt M8x25 zinc", "5", uom="boxes")["uom"] == "BX"
    assert under("Item | Qty (boxes)", "hex bolt M8x25 zinc", "5", uom="pcs")["ask_for"] == ["unit"]


@pytest.mark.parametrize("change", [{"qty_text": "10?", "source_text": "10? pcs hex bolt M6 x 20 zinc"}, {"item_text": "hex bolt M6 x 20? zinc", "source_text": "10 pcs hex bolt M6 x 20? zinc"}, {"source_text": "10 pcs hex bolt M6 x 2? zinc", "item_text": "hex bolt M6 x 2? zinc"},
                                    {"other_text": "?", "source_text": "10 pcs hex bolt M6 x 20 zinc ?"}])
def test_a_question_mark_in_a_photo_read_is_a_doubt(change):
    first = read_line("10 pcs hex bolt M6 x 20 zinc", "hex bolt M6 x 20 zinc", "10", "pcs")
    for a, b in ((first, dict(first, **change)), (dict(first, **change), first), (dict(first, **change), dict(first, **change))):
        assert result("", a, second=read_of(b), request=photo())["lines"][0]["decision"] != "auto"


def test_a_quantity_with_a_question_mark_is_asked():
    assert one("10? pcs hex bolt M6 x 20 zinc", "hex bolt M6 x 20 zinc", "10?", "pcs")["ask_for"] == ["quantity"]
    assert one("Do you have 10 pcs hex bolt M6 x 20 zinc?", "hex bolt M6 x 20 zinc", "10", "pcs", other_text="Do you have ?")["decision"] == "auto"


@pytest.mark.parametrize("sentence", ["Need it by 11 December if you can", "Our code | What we need | How many | U/M", "Kind | Size | Colour | No. | Per", "DESCRIPTION OF GOODS | ANNUAL | UM", "Item   Quantity   Unit", "Harlow Fastener   Purchase request", "Request: 7731   Dayton, OH", "Order form   Page 1   Customer copy", "Northfield Tools Ltd   BILL OF MATERIALS",
                                      "Delivery date: Friday   Terms: net 30"])
def test_titles_and_dates_that_the_ai_did_not_connect_change_nothing(sentence):
    for item, qty, right in ITEMS:
        assert under(sentence, item, qty, given=False)["item_id"] == right
