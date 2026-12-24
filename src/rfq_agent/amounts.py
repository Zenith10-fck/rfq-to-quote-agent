"""Checks quantity and unit against the whole line of the buyer, wherever the AI put the words.

Every unit in the line must be the unit of the quantity, part of the item itself, or our own pack size.
Any other one makes the unit unclear. The quantity is the number that stands next to its unit.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal

from .normalize import plain, squash, without_references, words_of
from .pricing import read_quantity
from .vocabulary import LOOSE_UNITS, OWN_MEASURES, SHARED_NAMES, UNIT_CODES
from .words import ELECTRODES, base_word, parse, pieces_of

_SIGNS = {"'": "FT", "#": "LB"}
_TAPES = set(SHARED_NAMES["tape"].split())


@dataclass(frozen=True)
class Mark:
    """One unit in the line: '250 ft', 'roll', '100/box'."""
    code: str
    text: str
    number: Decimal | None = None      # the number that stands before it
    size: Decimal | None = None        # the 100 of "100/box"


@dataclass
class Amount:
    uom_text: str | None
    item_words: list[str] = field(default_factory=list)      # units that must be compared with our item
    unclear: str | None = None


def _decimal(value) -> Decimal:
    return Decimal(value.numerator) / Decimal(value.denominator)


def marks_in(text: str) -> list[Mark]:
    """Every unit of a line. `text` comes from `without_references`."""
    found: list[Mark] = []
    before: Decimal | None = None
    for p in pieces_of(text):
        tok, number = p.token, before
        before = None
        if tok is not None and tok.kind == "number":
            if tok.unit and tok.value in ELECTRODES:            # "type 7018 lb 10": the 7018 is no weight
                found.append(Mark(tok.unit.upper(), tok.unit))
            elif tok.unit in ("ft", "lb", "gal"):
                found.append(Mark(tok.unit.upper(), tok.text, _decimal(tok.value)))
            elif tok.unit is None and tok.tag is None and not tok.sized:
                before = None if p.meaning.names else _decimal(tok.value)       # 7018 is an electrode, not a quantity
        elif tok is not None and tok.kind == "pack":
            counts = tok.text[0].isalpha()                    # "5 boxes of 100": the 5 counts the boxes
            found.append(Mark(UNIT_CODES.get(base_word(tok.unit), "PK"), tok.text, number if counts else None, _decimal(tok.value)))
        elif len(p.words) == 1 and p.words[0] in UNIT_CODES and (number is not None or (p.words[0] not in LOOSE_UNITS and not p.meaning.names)):
            found.append(Mark(UNIT_CODES[p.words[0]], p.text, number))
    return found


def amounts_in(text: str) -> list[Mark]:
    """The units of a text, without order numbers, prices and dates."""
    return marks_in(without_references(text))


def codes_of(text: str | None) -> set[str]:
    t = squash(plain(text)).lower()
    signs = {code for sign, code in _SIGNS.items() if t.startswith(sign) or t.endswith(sign)}
    return signs | {UNIT_CODES[base_word(w)] for w in re.findall(r"[a-z]+", t) if base_word(w) in UNIT_CODES}


def is_our_measure(mark: Mark, families: list[str]) -> bool:
    """The 10 ft of a '10 ft box' of roller chain."""
    wanted = f"{mark.number} {mark.code.lower()}"
    return any(wanted in own.split("|") for f, own in OWN_MEASURES.items() if f in families or not families)


_MEASURE = re.compile(r"^(\d+)\s*-?\s*(ft|feet|foot|'|lbs?|#|pounds?|gal|gallons?|oz|ounces?|ml)\.?[\s-]+(?=[a-z])", re.I)
_MEASURE_CODES = {"feet": "ft", "foot": "ft", "'": "ft", "lbs": "lb", "#": "lb", "pound": "lb", "pounds": "lb", "gallon": "gal", "gallons": "gal", "ounce": "oz", "ounces": "oz"}


def _without_our_measure(uom_text: str | None, families: list[str]) -> str | None:
    """'40 lb bags' of our oil absorbent are bags. '50 lb bags' are not ours."""
    m = _MEASURE.match(plain(uom_text).strip())
    if not m or f"{m[1]} {_MEASURE_CODES.get(m[2].lower(), m[2].lower())}" not in {OWN_MEASURES.get(f) for f in families}:
        return uom_text
    return plain(uom_text).strip()[m.end():]


_ONLY_A_SIZE = re.compile(r"^(\d+(?:\.\d+)?)\s*-?\s*(?:oz|ounces?|ml|gal|gallons?)\.?$", re.I)


def _size_as_unit(row: dict) -> str | None:
    """'14 oz' as the unit of 12 is the size of the item, not a unit we could sell by."""
    m = _ONLY_A_SIZE.match(plain(row["uom_text"]).strip())
    return row["uom_text"] if m and Decimal(m[1]) != read_quantity(row["qty_text"])[0] else None


def _used(row: dict) -> tuple[Decimal | None, set[str]]:
    quantity, rest = read_quantity(row["qty_text"])
    return quantity, codes_of(rest) | codes_of(row["uom_text"])


def check_amount(row: dict, item_text: str, others: list[dict], clean: str, marks: list[Mark]) -> Amount:
    """`clean` and `marks` belong to the text of the line, `others` are the lines that share this text."""
    families = parse(item_text).families
    size = _size_as_unit(row)
    row = dict(row, uom_text=None if size else _without_our_measure(row["uom_text"], families))
    item_text = f"{item_text} {size or ''}"
    out = Amount(row["uom_text"], [size] if size else [])
    quantity, used = _used(row)
    if quantity is None:
        return out
    for number, codes in map(_used, others):
        marks = [m for m in marks if not (m.number == number and (m.code in codes or not codes)) and not (m.number is None and m.size is None and m.code in codes - used)]
    if _number(quantity) not in map(_number, _numbers(clean)):
        out.unclear = "The quantity may be a number that means something else."
    plain_marks = [m for m in marks if m.size is None or m.number is not None]
    trouble: list[str] = []
    for m in marks:
        if m.size is None and is_our_measure(m, families):
            continue
        if m.size is not None and m.number is None:
            only_here = quantity == m.size and _count(clean, quantity) < 2
            if only_here or (m.code in used and not any(x.code == m.code for x in plain_marks)):
                trouble.append(m.text)
            elif not set(words_of(m.text)) <= set(words_of(item_text)):
                out.item_words.append(m.text)
        elif m.number == quantity:
            if m.code not in (used or ({"EA", "RL"} if families and set(families) <= _TAPES else {"EA"})):
                trouble.append(_unit_only(m))
        elif m.number is not None:
            trouble.append(m.text if m.text[0].isdigit() else f"{_number(m.number)} {m.text}")
            if m.code not in ("FT", "LB", "GAL"):
                out.unclear = "The quantity may be another number in this line."
        elif m.code not in used and base_word(m.text) not in {base_word(w) for w in words_of(item_text)}:
            out.item_words.append(m.text)
    if trouble:
        out.uom_text = _two_units([*filter(None, [squash(row["uom_text"])]), *trouble])
    return out


def _unit_only(mark: Mark) -> str:
    return re.sub(r"^[\d.,\s-]+", "", mark.text) or mark.text


def _two_units(texts: list[str]) -> str:
    """All the units that were written. Never reads as one clear unit."""
    joined = " / ".join(dict.fromkeys(texts))
    return joined if len(codes_of(joined)) > 1 or any(ch.isdigit() for ch in joined) else f"{joined} or pieces"


def _numbers(clean: str) -> list[Decimal]:
    return [Decimal(w) for w in words_of(clean) if re.fullmatch(r"\d+(?:\.\d+)?|\.\d+", w)] + \
           [read_quantity(w)[0] or Decimal(0) for w in words_of(clean) if w.isalpha()]


def _number(value: Decimal) -> str:
    return format(value.normalize(), "f")


def _count(clean: str, quantity: Decimal) -> int:
    return [_number(n) for n in _numbers(clean)].count(_number(quantity))
