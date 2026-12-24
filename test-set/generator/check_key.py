"""Checks an answer key a second time, from the catalogue and docs/CONTRACT.md section 4.

It works from the record of what was written (families the words can mean, attributes, number,
quantity, unit), derives the decision itself, and compares it with the key. It shares no code
with the generator or the engine. It prints counts and error codes, never the content of a request.

  python test-set/generator/check_key.py test-set/dev [test-set/other]
"""
from __future__ import annotations

import csv
import email
import io
import json
import re
import sys
from collections import Counter
from email.policy import default
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[2] / "catalog"


def table(name):
    with (CATALOG / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


ITEMS = {r["item_id"]: {**r, "attrs": {}} for r in table("items.csv")}
for _r in table("item_attributes.csv"):
    ITEMS[_r["item_id"]]["family"] = _r["family"]
    if _r["attribute"]:
        ITEMS[_r["item_id"]]["attrs"][_r["attribute"]] = _r["value"]
FAMILIES = json.loads((CATALOG / "families.json").read_text(encoding="utf-8"))
CUSTOMERS = {r["customer_id"]: r for r in table("customers.csv")}
PARTS = {(r["customer_id"], re.sub(r"[\s-]", "", r["customer_part_no"]).upper()): r["item_id"]
         for r in table("customer_parts.csv")}
OLD = {re.sub(r"[\s-]", "", r["legacy_item_no"]): i for i, r in ITEMS.items() if r["legacy_item_no"]}
UNITS = {r["alias"].rstrip("."): r["uom"] for r in table("uom_aliases.csv")}
UNITS |= {"nos": "EA", "off": "EA", "cans": "EA"}
NOT_SOLD_BY = {"metre", "metres", "meter", "meters", "m", "mtr"}
FACTOR = {(r["item_id"], r["from_uom"]): int(r["factor"]) for r in table("uom_conversions.csv")}
PRICED = {(r["price_list_id"], r["item_id"]) for r in table("price_lists.csv")}

# Contract section 3: words that fit several families.
MEANS = {
    "nut": "hex_nut nylon_lock_nut", "lock nut": "nylon_lock_nut", "locknut": "nylon_lock_nut",
    "nyloc": "nylon_lock_nut", "nylock": "nylon_lock_nut", "nylock nut": "nylon_lock_nut",
    "nyloc nut": "nylon_lock_nut", "washer": "flat_washer split_lock_washer",
    "lock washer": "split_lock_washer", "spring washer": "split_lock_washer",
    "hex cap screw": "hex_bolt", "hex head bolt": "hex_bolt", "hhcs": "hex_bolt",
    "bolt": "hex_bolt carriage_bolt", "socket screw": "socket_cap_screw", "shcs": "socket_cap_screw",
    "allen bolt": "socket_cap_screw", "cap head": "socket_cap_screw", "drill": "hss_drill cobalt_drill",
    "drill bit": "hss_drill cobalt_drill", "twist drill": "hss_drill cobalt_drill",
    "compression fitting": "compression_elbow compression_tee compression_union compression_connector",
    "compression": "compression_elbow compression_tee compression_union compression_connector",
    "jic adapter": "jic_straight jic_elbow", "jic fitting": "jic_straight jic_elbow",
    "quick coupler": "coupler_plug coupler_socket", "air coupler": "coupler_plug coupler_socket",
    "glove": "nitrile_coated_gloves leather_gloves cut_gloves welding_gloves disposable_gloves",
    "nitrile glove": "nitrile_coated_gloves disposable_gloves",
    "tape": "duct_tape masking_tape electrical_tape ptfe_tape packing_tape foil_tape foam_tape antislip_tape",
    "tubing": "pvc_tubing pu_tubing", "tube": "pvc_tubing pu_tubing", "clear hose": "pvc_tubing",
    "clear tube": "pvc_tubing", "vinyl tube": "pvc_tubing", "bearing": "ball_bearing pillow_block",
    "grease": "lithium_grease moly_grease", "grease cartridge": "lithium_grease moly_grease",
    "chain": "roller_chain proof_chain",
}
# Contract section 3: names for the same finish, material or seal.
SAME = {
    ("finish", "zinc"): "zinc|zinc plated|zinc-plated|zinc pltd|zinc plt.|zinc finish|zn plated|bright zinc plated|zp|zinc pl|zinc pl.|bzp|bright zinc|zn",
    ("finish", "stainless A2"): "stainless|ss|s/s|inox|a2|304|18-8|stainless a2|stainless steel|s/steel|st/st|aisi 304|304 ss|304 stainless|18-8 stainless|stnls|ss a2|a2 stainless|inox a2|stainl. steel",
    ("finish", "black oxide"): "black|blk ox|black ox.|blk oxide|blk. oxide|blackened|black oxide",
    ("finish", "galvanised"): "galvanised|galvanized|hot dip|hdg|hot dip galv|hot dip galvanized|hot dip galvanised|hot dipped galv|hot-dip galvanised|galv.",
    ("finish", "stainless A4"): "a4|316|a4 stainless|316 stainless|aisi 316|316 ss|marine grade",
    ("finish", "plain"): "plain|plain steel|self colour|self color",
    ("finish", "yellow zinc"): "yellow zinc",
    ("material", "stainless"): "stainless|ss|s/s|s/steel|stainless steel|stainless stl|stainl. steel",
    ("material", "brass"): "brass|brs",
    ("material", "aluminum"): "aluminum|alum|aluminium",
    ("seal", "2RS"): "2rs|sealed|rubber sealed|2rs1|rs both sides|2 rubber seals|sealed both sides|rubber seals both sides",
    ("seal", "open"): "open|open type", ("seal", "2Z"): "2z|zz|shielded",
    ("glove_size", "S"): "s|small|sm|sml", ("glove_size", "M"): "m|medium|med",
    ("glove_size", "L"): "l|large|lg|lge|lrg", ("glove_size", "XL"): "xl|x-large|extra large|extra-large|xlarge|x-lg", ("glove_size", "2XL"): "2xl|xxl",
    ("vest_size", "M"): "m|medium|med",
    ("vest_size", "L"): "l|large|lg|lge|lrg", ("vest_size", "XL"): "xl|x-large|extra large|xlarge|x-lg",
    ("vest_size", "2XL"): "2xl|xxl|xx-large|2x-large", ("cut_level", "A4"): "a4|lvl a4|level a4|cut level a4",
    ("angle", "90 deg"): "90 deg|90|90 degree|90 degrees|90deg|90 deg.|90 degr.", ("angle", "45 deg"): "45 deg|45|45 degree|45 degrees|45deg|45 deg.|45 degr.",
    ("angle", "straight"): "straight|str|str.|strt|strgt", ("color", "grey"): "grey|gray",
    ("color", "black"): "black|blk|blk.", ("color", "white"): "white|wht|wht.", ("color", "yellow"): "yellow|yel|yel.|yllw|yellw",
    ("color", "clear"): "clear|clr", ("color", "green"): "green|grn|grn.",
    ("color", "natural"): "natural|nat|nat.", ("port", "full port"): "full port|fp|full bore|full-port",
    ("grade", "30"): "30|grade 30|gr 30|g30", ("grade", "100R2"): "100r2|r2|sae 100r2|sae100r2|sae r2|100 r2",
    ("cords", "uncorded"): "uncorded|no cord|without cord|no cords|without cords|w/o cord|non-corded", ("cords", "corded"): "corded|with cord",
    ("shape", "cylinder"): "cylinder|cylindrical|cylinder shape|cyl. shape|cylinder form", ("shape", "ball"): "ball|ball shape|ball nose shape|ball form",
    ("shape", "tree"): "tree|tree shape|tree style|tree form", ("for_material", "metal"): "metal|for metal|metal cutting|for cutting metal|for metal cutting|metal sawing",
    ("for_material", "wood"): "wood|for wood|wood cutting|for cutting wood|for wood cutting|for timber", ("electrode", "E7018"): "7018|e7018|e-7018",
    ("electrode", "E6013"): "6013|e6013", ("electrode", "E6010"): "6010|e6010",
    ("electrode", "E7014"): "7014|e7014", ("electrode", "E7016"): "7016|e7016", ("electrode", "E7024"): "7024|e7024", ("electrode", "E6012"): "6012|e6012",
}
HARMLESS = set("""of the same in please x size dash and for a qty quantity need also our your item part no
 number we pls each ref art by p n catalogue cat required""".split())


PROPERTY_WORDS = set("""zinc stainless inox galvanised galvanized galv brass aluminum aluminium oxide black white red blue
 green yellow grey gray orange clear amber smoke natural tan silver sealed shielded corded uncorded small medium large
 straight nitrile leather cobalt metal wood coarse""".split())


class Unfair(Exception):
    """The contract gives no clear answer, so the case must not be in the set."""


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def number_in(text: str) -> Fraction | None:
    """'1-1/2 in', '1 1/2"', '1.5', '#10', 'M8', '-6', '120 grit' as one exact number."""
    t = text.lower().strip().replace("”", '"')
    t = re.sub(r"\b[io]\.d\.|\bt\.p\.i\.|\bteeth( per |/)inch\b|^size ", " ", t)
    t = re.sub(r'"|\b(inches|inch|in|mm|ft|feet|foot|metre|meter|mtr|m|oz|ounce|gal|gallon|ml|lb|lbs|grit|flute|flutes|fl|'
               r'tpi|t|yd|yds|id|od|npt|shade|qt|unc|unf|ga|awg|stud|bore|spool|ansi|shade|dash|metres|meters|tooth|gauge|grt|pounds?)\b\.?', " ", re.sub(r"(?<=\d)(?=[a-z])", " ", t))
    t = re.sub(r"(?<=\d)-\s*$", "", t.strip())                 # what is left of "80-grit"
    t = re.sub(r"^\s*(#|no\.\s*|no\s|nr\.\s*|m(?=\d)|a(?=\d)|p(?=\d)|-(?=\d))", "", t).strip()
    m = re.fullmatch(r"(?:(\d+)[- ])?(\d+)/(\d+)", t)
    if m:
        return Fraction(int(m[1] or 0)) + Fraction(int(m[2]), int(m[3]))
    if re.fullmatch(r"\d*\.?\d+", t):
        return Fraction(t if t[0] != "." else "0" + t)
    return None


UNIT_WORDS = {
    "in": r"(?<![a-z])(?:in|ins|inch|inches)(?![a-z])|\"", "ft": r"(?<![a-z])(?:ft|foot|feet)(?![a-z])",
    "yd": r"(?<![a-z])(?:yd|yds|yards?)(?![a-z])", "mm": r"(?<![a-z])mm(?![a-z])",
    "m": r"(?<![a-z])(?:m|mtr|met(?:re|er)s?)(?![a-z0-9])", "oz": r"(?<![a-z])(?:oz|ounces?)(?![a-z])",
    "gal": r"(?<![a-z])(?:gal|gallons?)(?![a-z])", "ml": r"(?<![a-z])ml(?![a-z])",
    "lb": r"(?<![a-z])(?:lb|lbs|pounds?)(?![a-z])", "qt": r"(?<![a-z])(?:qt|quarts?)(?![a-z])",
}


def units_in(text: str) -> set[str]:
    t = re.sub(r"teeth( per |/)inch", " ", text.lower())
    return {u for u, pattern in UNIT_WORDS.items() if re.search(pattern, t)}


def unit_of(item: dict, name: str) -> str | None:
    """The unit this attribute has in our own description: 'x 10 ft box' is ft, '3 x 21 in' is in for both."""
    own = next((n for n in name.split("/") if n in item["attrs"]), None)
    if own is None:
        return None
    value, text = item["attrs"][own], item["description"]
    if own == "npt":
        return "in"                                        # pipe thread sizes are inch sizes
    if units_in(value):
        return units_in(value).pop()
    if own == "length" and re.fullmatch(r"M\d+", item["attrs"].get("thread", "")) and "1 m" not in text:
        return "mm"                                        # "M8 x 25" is the metric habit
    m = re.search(rf"(?<![\d/.-]){re.escape(value)}(?![\d/.-])((?: x [\d/.-]+)*) (in|ft|yd|mm|m|oz|gal|ml|lb|qt)\b", text)
    return m[2] if m else None


def unit_error(item: dict, name: str, a: dict) -> bool:
    """A written unit must be the unit of our description. A size we do not stock may be metric on purpose."""
    written = units_in(a["as"])
    if not written or units_in(a["value"]) == written:
        return False
    return written != {unit_of(item, name)}


def surface_ok(name: str, value: str, text: str) -> bool:
    """Do the buyer's words really mean the value in the record?"""
    t = re.sub(r"^(size|sz|type) |( type|-shaped| colour| color| size)$", "", norm(text).lower())
    if any(t in SAME.get((n, value), "").split("|") for n in name.split("/")):
        return True
    if t == value.lower():
        return True
    a, b = number_in(value), number_in(text)
    if a is not None and b is not None:
        # a value with a metric thread or another unit keeps that unit
        metric = bool(re.fullmatch(r"M\d+", value)) or value.endswith(" mm")
        written_metric = bool(re.match(r"(?i)\s*m\d|.*\d\s*mm\b", text))
        return a == b and (metric or not written_metric or name == "length")
    squash = lambda s: re.sub(r"""[\s\-/.#"]|awg|stud size|stud|hole|gauge|npt|\bga\b|up to|thru|to|deg(ree)?|in\b""", "", s.lower())  # noqa: E731
    return squash(value) == squash(t)


def agrees(item: dict, attrs: dict) -> bool:
    missing = False
    for name, a in attrs.items():
        own = [n for n in name.split("/") if n in item["attrs"]]
        if not own:
            missing = True
        elif item["attrs"][own[0]] != a["value"]:
            return False
    if missing:
        raise Unfair("attribute_not_recorded_in_family")
    return True


def fitting(families, attrs, active="Y") -> list[str]:
    return [i for i, it in ITEMS.items()
            if it["family"] in families and it["active"] == active and agrees(it, attrs)]


def must_write(family: str) -> list[str]:
    return [n for n, a in FAMILIES[family]["attributes"].items() if a["must_be_written"]]


def is_pack(item: dict) -> bool:
    return "pack" in FAMILIES[item["family"]]["attributes"] or bool(
        re.search(r"\b(box|bag|pack|dispenser)\b", item["description"]))


def unit_usable(iid: str, uom_text: str | None, pack: str | None) -> bool:
    item = ITEMS[iid]
    base, packed = item["base_uom"], is_pack(item)
    if not uom_text:
        return base in ("EA", "RL") and not packed
    word = uom_text.lower().strip().rstrip(".")
    if word in NOT_SOLD_BY:
        return False
    if word == "cans":                                     # contract section 10, point 5
        if "aerosol" not in item["description"]:
            raise Unfair("cans_of_something_else")
        word = "ea"
    unit = UNITS.get(word)
    if unit is None:
        raise Unfair("unit_word_not_in_contract")
    if unit == base:
        return not (unit == "EA" and packed)
    if unit == "EA":
        return False
    if unit == "DZ":
        return (base == "EA" and not packed) or base == "PR"
    if packed and unit in ("BX", "PK", "BG", "DP"):
        if {"BX": "box", "PK": "pack", "BG": "bag", "DP": "dispenser"}[unit] not in re.findall(r"[a-z]+", item["description"]):
            raise Unfair("other_pack_word")
        size = item["attrs"].get("pack")
        if pack and pack != size:
            raise Unfair("pack_size_of_a_pack_item")
        return True
    factor = FACTOR.get((iid, unit))
    return factor is not None and (pack is None or int(pack) == factor)


def quantity_usable(iid: str, qty_text: str | None) -> bool:
    if not qty_text or not re.fullmatch(r"\d{1,3}(,\d{3})+|\d+(\.\d+)?", qty_text):
        return False
    q = Fraction(qty_text.replace(",", ""))
    return q > 0 and (q.denominator == 1 or ITEMS[iid]["base_uom"] in ("FT", "LB"))


def amounts(cands: list[str], rec: dict) -> set[str]:
    verdicts = {(quantity_usable(i, rec["qty_text"]), unit_usable(i, rec["uom_text"], rec["pack"])) for i in cands}
    if len(verdicts) != 1:
        raise Unfair("unit_depends_on_the_choice")
    q, u = verdicts.pop()
    return ({"quantity"} if not q else set()) | ({"unit"} if not u else set())


def lookup(number: str, customer: str | None) -> str | None:
    n = re.sub(r"[\s-]", "", number).upper()
    ours = {re.sub("-", "", i): i for i in ITEMS}
    return ours.get(n) or PARTS.get((customer, n)) or OLD.get(n)


def derive(rec: dict, customer: str | None) -> tuple[str, list[str], set[str], str]:
    """(decision, items it may be about, what to ask for, reason) by contract section 4."""
    fams, attrs, unknown = rec["families"], rec["attrs"], bool(rec["unknown"])
    by_number = False
    if rec["number"]:
        num, kind = rec["number"]["as"], rec["number"]["kind"]
        found = lookup(num, customer)
        if (found is None) != kind.startswith("bad"):
            raise Unfair("number_kind_wrong")
        looks_ours = bool(re.fullmatch(r"IT-\d{5}|\d{2}-\d{4}", num))
        if kind == "badours" and not looks_ours or kind in ("badown", "own") and looks_ours:
            raise Unfair("number_format_wrong")
        words = fitting(fams, attrs) if fams else []
        if found:
            item = ITEMS[found]
            if fams and (item["family"] not in fams or not agrees(item, attrs)):
                if not 1 <= len(words) <= 2:
                    raise Unfair("conflict_with_many_options")
                if item["active"] != "Y":
                    raise Unfair("conflict_with_inactive_number")
                if amounts([found, *words], rec):
                    raise Unfair("conflict_and_amount_problem")
                return "choose", [found, *words], set(), "number_conflict"
            if not fams and attrs:
                raise Unfair("attributes_without_family")
            if item["active"] != "Y":
                return "not_found", [], set(), "discontinued"
            by_number = True
            cands = [found]
        elif looks_ours and 1 <= len(words) <= 3:
            if amounts(words, rec):
                raise Unfair("number_unknown_and_amount_problem")
            return "choose", words, set(), "number_unknown"
    if not by_number:
        if not fams:
            return "not_found", [], set(), "not_in_catalogue"
        cands = fitting(fams, attrs)
        if not cands:
            return "not_found", [], set(), "discontinued" if fitting(fams, attrs, "N") else "not_in_catalogue"
        left = sorted({ITEMS[i]["family"] for i in cands})
        written = {n for name in attrs for n in name.split("/")}
        if len(left) == 1:
            missing = {n for n in must_write(left[0]) if n not in written}
            if missing:
                return "ask", cands, missing | amounts(cands, rec), "missing_attribute"
            if len(fams) > 1 and "ball_bearing" not in fams and not amounts(cands, rec):
                return "choose", cands, set(), "several_products"     # section 10, point 11: stock does not decide
        elif len(cands) > 3:
            common = set.intersection(*(set(must_write(f)) for f in left))
            return "ask", cands, {"type"} | {n for n in common if n not in written} | amounts(cands, rec), \
                "missing_attribute"
        else:
            bad = amounts(cands, rec)
            return ("ask" if bad else "choose"), cands, bad, "several_products"
    if len(cands) != 1:
        raise Unfair("more_than_one_item_left")
    bad = amounts(cands, rec)
    if bad:
        return "ask", cands, bad, "amount"
    return ("choose", cands, set(), "unknown_word") if unknown else ("auto", cands, set(), "auto")


@lru_cache(maxsize=1)
def vocabulary() -> frozenset[str]:
    text = " ".join([r["description"] for r in ITEMS.values()] + [f["label"] for f in FAMILIES.values()]
                    + list(MEANS) + list(SAME.values())).lower()
    words = set(re.findall(r"[a-z]{4,}", text))
    return frozenset(words | {w + "s" for w in words if not w.endswith("s")})


def one_edit(a: str, b: str) -> bool:
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:] or a[i + 1:] == b[i:] or a[i + 1:] == b[i + 1:]


def singular(text: str) -> str:
    t = norm(re.sub(r"[^a-z0-9 ]", " ", text.lower()))
    return re.sub(r"(?<=[a-z]{3})(?<!s)s$", "", t)


def words_ok(rec: dict, key_line: dict) -> list[str]:
    """Does the record describe the text: every word accounted for, every word means what it says?"""
    errors = []
    text, ctx = key_line["buyer_text"], " ".join(rec["context"])
    fixed = dict(map(tuple, rec["typos"]))
    parts = [(w["as"], w.get("context")) for w in rec["words"]] + \
            [(a["as"], a.get("context")) for a in rec["attrs"].values()] + \
            [(u, False) for u in rec["unknown"] + rec["notes"]]
    if rec["number"]:
        parts.append((rec["number"]["as"], False))
    for t in (rec["qty_text"], rec["uom_text"], rec["pack"]):
        if t and t in text:
            parts.append((t, False))
        elif t and t not in ctx:
            errors.append("amount_not_in_text")
    left = f" {text} "
    for t, in_ctx in sorted(parts, key=lambda p: -len(p[0])):
        if t not in (ctx if in_ctx else text):
            errors.append("part_not_in_text")
        elif not in_ctx:
            # whole pieces first: the 3 of "3 rolls" is not the 3 in "3/4"
            whole = re.sub(rf"(?<![\w/.,-]){re.escape(t)}(?![\w/,-]|\.\d)", " ", left, count=1)
            left = whole if whole != left else left.replace(t, " ", 1)
    if [w for w in re.findall(r"[a-z0-9]+", left.lower()) if w not in HARMLESS]:
        errors.append("words_not_in_record")
    for name, a in rec["attrs"].items():
        plain = re.sub(r"\w+", lambda m: fixed.get(m[0], m[0]), a["as"])
        if not surface_ok(name, a["value"], plain):
            errors.append(f"value_and_text_differ:{name}")
        if unit_error(ITEMS[rec["base"]], name, a):
            errors.append(f"written_unit_differs:{name}")
    for w in rec["words"]:
        plain = singular(re.sub(r"\w+", lambda m: fixed.get(m[0], m[0]), w["as"]))
        if plain in MEANS and sorted(MEANS[plain].split()) != w["families"]:
            errors.append("family_words_not_as_contract")
        if plain not in MEANS and len(w["families"]) > 1:
            errors.append("several_families_not_in_contract")
        if not w["families"] and set(plain.split()) & {singular(v) for v in vocabulary()}:
            errors.append("unsold_product_uses_a_catalogue_word")
    for u in rec["unknown"]:
        if set(re.findall(r"[a-z0-9]+", u.lower())) <= HARMLESS | vocabulary():
            errors.append("unknown_word_is_known")
    for wrong, right in rec["typos"]:
        lw, lr = wrong.lower(), right.lower()
        near = [v for v in vocabulary() if one_edit(lw, v)]
        if len(lw) < 5 or len(lr) < 5 or near != [lr] or lw in vocabulary() or not lw.isalpha():
            errors.append("typo_not_repairable")
    return errors


def source_text(path: Path, record: dict) -> tuple[str, str, str | None]:
    """(everything a reader can get out of the file, the body alone, attachment type)."""
    msg = email.message_from_bytes(path.read_bytes(), policy=default)
    body = msg.get_body(("plain",)).get_content()
    parts, kind = [body], None
    for att in msg.iter_attachments():
        data = att.get_content()
        kind = att.get_content_subtype()
        if kind == "pdf":
            import pymupdf
            with pymupdf.open(stream=data, filetype="pdf") as doc:
                parts.append(" ".join(p.get_text() for p in doc))
        elif kind == "jpeg":
            from PIL import Image
            with Image.open(io.BytesIO(data)) as im:
                if min(im.size) < 500 or max(im.size) > 1700:
                    raise ValueError("photo size")
            parts.append(" ".join(record["drawn_text"]))
        else:
            from openpyxl import load_workbook
            for ws in load_workbook(io.BytesIO(data)).worksheets:
                for row in ws.iter_rows(values_only=True):
                    parts.append(" ".join(str(v) for v in row if v is not None))
    return norm(" ".join(parts)), norm(body), kind


def customer_of(record: dict, sender: str) -> tuple[str | None, set[str]]:
    clean = lambda s: norm(re.sub(r"[^a-z0-9 ]", " ", re.sub(  # noqa: E731
        r"(?i)\b(inc|llc|co|corp|ltd|mfg)\b\.?", " ", s).lower()))
    domain = sender.split("@")[1].rstrip(">")
    a = {c for c, r in CUSTOMERS.items() if r["email_domain"] == domain}
    b = {c for c, r in CUSTOMERS.items()
         if clean(record["company"]) in {clean(n) for n in [r["name"], *r["aliases"].split(";")]}}
    if a | b == set():
        return None, {"new_customer"}
    if len(a | b) > 1:
        return None, {"customer_unclear"}
    return (a | b).pop(), set()


def load(folder: Path):
    for k in sorted((folder / "key").glob("*.json")):
        yield (json.loads(k.read_text(encoding="utf-8")),
               json.loads((folder / "record" / k.name).read_text(encoding="utf-8")), folder / f"{k.stem}.eml")


def check_set(folder: Path) -> tuple[list[str], dict[str, Counter]]:
    errors: list[str] = []
    counts = {n: Counter() for n in ("format", "decision", "case", "flag", "lines", "reason")}
    sizes = []
    for key, rec, path in load(Path(folder)):
        text, body, kind = source_text(path, rec)
        rid = key["id"]
        err = lambda code, rid=rid: errors.append(f"{rid}: {code}")  # noqa: E731
        counts["format"][key["format"]] += 1
        counts["flag"].update(key["flags"])
        sizes.append(len(key["lines"]))
        want = {"email": None, "pdf": "pdf", "photo": "jpeg"}.get(key["format"], "sheet")
        if (kind or "") != (want or "") and not (want == "sheet" and "sheet" in (kind or "")):
            err("format")
        msg = email.message_from_bytes(path.read_bytes(), policy=default)
        cust, flags = customer_of(rec, msg["From"].addresses[0].addr_spec)
        if cust != key["customer_id"]:
            err("customer")
        if not key["is_request"]:
            flags.add("not_a_request")
            if key["lines"]:
                err("lines_in_a_mail_that_is_no_request")
        for old in rec["old_items"]:
            if norm(old) not in text or any(norm(old) == norm(t) for t in (x["buyer_text"] for x in key["lines"])):
                err("old_thread")
        loose = text
        for part in [*(ln["buyer_text"] for ln in key["lines"]), *rec["old_items"], *(c for r in rec["lines"] for c in r["context"])]:
            loose = loose.replace(norm(part), " ", 1)
        for part in {c for r in rec["lines"] for c in r["context"]} | {rec["instructions"] or "", rec["company"]}:
            loose = loose.replace(norm(part), " ")
        if PROPERTY_WORDS & set(re.findall(r"[a-z]+", loose.lower())):
            err("small_talk_names_a_property")                # section 10, point 15 would change lines
        if rec["instructions"]:
            flags.add("instructions_found")
            if norm(rec["instructions"]) not in text:
                err("instruction_not_in_file")
        if sorted(flags) != key["flags"]:
            err("flags")
        texts = [ln["buyer_text"] for ln in key["lines"]]
        if len(set(texts)) != len(texts):
            err("two_lines_with_the_same_text")
        for ln, r in zip(key["lines"], rec["lines"], strict=True):
            tag = f"line {ln['n']} ({ln['case']})"
            if norm(ln["buyer_text"]) not in text:
                err(f"{tag} text_not_in_source")
            for c in r["context"]:
                if norm(c) not in text:
                    err(f"{tag} context_not_in_source")
            for code in words_ok(r, ln):
                err(f"{tag} {code}")
            try:
                decision, items, ask, reason = derive(r, key["customer_id"])
            except Unfair as e:
                err(f"{tag} unfair:{e}")
                continue
            if decision != ln["decision"]:
                err(f"{tag} decision {ln['decision']} derived {decision}")
                continue
            if sorted(ask) != ln["ask_for"]:
                err(f"{tag} ask_for")
            if decision == "auto" and (len(items) != 1 or items != [ln["item_id"]]):
                err(f"{tag} item")
            if decision == "choose" and ln["item_id"] not in items[:3]:
                err(f"{tag} item_not_in_options")
            if decision in ("ask", "not_found") and ln["item_id"] is not None:
                err(f"{tag} item_should_be_empty")
            q, u = r["qty_text"], r["uom_text"]
            plain = q and re.fullmatch(r"[\d,.]+", q)
            if ln["qty"] != (q.replace(",", "") if plain else None):
                err(f"{tag} qty")
            if ln["uom"] != (UNITS.get(u.lower().rstrip(".")) if u else None):
                err(f"{tag} uom")
            plist = (CUSTOMERS.get(key["customer_id"]) or {"price_list_id": "PL-A"})["price_list_id"]
            if ln["item_id"] and (plist, ln["item_id"]) not in PRICED:
                counts["lines"]["no price on file"] += 1
            counts["decision"][decision] += 1
            counts["case"][f"{decision}: {ln['case']}"] += 1
            counts["reason"][reason] += 1
    counts["lines"].update(total=sum(sizes), smallest=min([s for s in sizes if s], default=0), largest=max(sizes))
    return errors, counts


def shingles(text: str, n: int = 5) -> set[tuple]:
    words = re.findall(r"[a-z]+", text.lower())
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}


def overlap(a: Path, b: Path) -> Counter:
    """How much two sets share. Every number must be zero."""
    seen = []
    for folder in (a, b):
        s = {n: set() for n in ("customers", "items", "contacts", "companies", "line texts", "wording")}
        for key, rec, path in load(Path(folder)):
            s["customers"].add(key["customer_id"])
            s["contacts"].add(rec["contact"].lower())
            s["companies"].add(rec["company"].lower())
            text = source_text(path, rec)[0]
            text = re.sub(re.escape(norm(rec["company"])), " 0 ", text, flags=re.I)   # a name is no wording
            for ln, r in zip(key["lines"], rec["lines"], strict=True):
                s["items"] |= {ln["item_id"], r["base"]}
                s["line texts"].add(norm(ln["buyer_text"]).lower())
                text = text.replace(norm(ln["buyer_text"]), " 0 ")
            for part in re.split(r"\b0\b", text):
                s["wording"] |= shingles(part)
        seen.append(s)
    return Counter({n: len((seen[0][n] & seen[1][n]) - {None, ""}) for n in seen[0]})


def main(argv: list[str]) -> int:
    errors, counts = check_set(Path(argv[0]))
    for name, c in counts.items():
        print(f"{name}: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())))
    if len(argv) > 1:
        shared = overlap(Path(argv[0]), Path(argv[1]))
        print("shared with the other set: " + ", ".join(f"{k} {v}" for k, v in shared.items()))
        errors += [f"shared {k}" for k, v in shared.items() if v]
    print(f"errors: {len(errors)}")
    for e in errors:
        print("  " + e)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
