"""Quantity, unit and price. Exact decimals. The only price source is the price list."""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from decimal import ROUND_HALF_UP, Decimal

from .catalog import Catalog, Item
from .lexer import Token
from .normalize import plain, squash
from .vocabulary import CONTAINER_WORDS, ONE_PIECE_UNITS

_NUMBER = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+"
_QTY = re.compile(rf"^(?:(?:qty|quantity)\.?[\s:]*)?\(?(?:x\s*)?({_NUMBER})\)?(?:\s*x(?![a-z]))?\s*(.*)$", re.ASCII)
_WORD_NUMBERS = {w: i for i, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)}
_MAX_DIGITS = 9
_MORE_UNITS = {word: code for code, words in {
    "EA": "nos no off pce pces unit units stk stck", "M": "metre metres meter meters m mtr mtrs", "FT": "lf lft", "PR": "prs", "PK": "packet packets package packages pkgs pks pkts",
    "CS": "ctns", "BX": "bxs", "RL": "rls", "CAN": "can cans", "TUBE": "tube tubes", "CARTRIDGE": "cartridge cartridges", "SPOOL": "spool spools",
    "GAL": "gal gals gallon gallons", "JUG": "jug jugs", "SHEET": "sheet sheets", "BOTTLE": "bottle bottles", "SET": "set sets",
}.items() for word in words.split()}
_SIGNS = {"'": "FT", "#": "LB"}
CONTAINER_CODES = {"BX", "CS", "PK", "RL", "BG", "DP"}
_FILLER = {"of", "a", "the", "linear", "lin", "running"}
_PACK_OF = re.compile(r"([a-z]+)\.? of (\d[\d,]*)(?: ?(?:pcs?|pieces?|ea|each))?")
_OUR_PACK = re.compile(r"\((box|bag|pack|dispenser) of (\d+)\)|\b(box|bag)$")
CENT = Decimal("0.01")
UNIT_NAMES = {"EA": "piece", "BX": "box", "CS": "case", "PK": "pack", "RL": "roll", "FT": "foot", "LB": "pound", "PR": "pair",
              "DZ": "dozen", "BG": "bag", "DP": "dispenser", "M": "metre", **{code: code.lower() for code in ONE_PIECE_UNITS if code != "PR"}, "GAL": "gallon"}


@dataclass(frozen=True)
class Unit:
    code: str | None = None       # normalised code, None when missing or not known
    text: str | None = None       # as written, None when not written
    size: Decimal | None = None   # the 100 in "box of 100"
    from_item_text: bool = False
    also: frozenset = frozenset()  # other units in the item text


@dataclass
class Priced:
    uom: str | None
    factor: int | None = None
    unit_price: Decimal | None = None
    line_total: Decimal | None = None
    problems: list[str] = field(default_factory=list)   # "quantity", "unit"
    messages: list[str] = field(default_factory=list)


def read_quantity(text: str | None) -> tuple[Decimal | None, str]:
    """(quantity, rest of the text). '100 pcs' -> (100, 'pcs'). A range or 'a few' -> (None, '')."""
    t = squash(plain(text)).lower().rstrip(".")
    word = re.match(r"([a-z]+)\b\s*(.*)$", t)
    if word and word[1] in _WORD_NUMBERS:
        return Decimal(_WORD_NUMBERS[word[1]]), word[2]
    m = _QTY.match(t)
    if not m or re.fullmatch(r"\d{1,3}\.\d{3}", m[1]) or re.search(r"\d\s*(?:-|to|or)\s*\d|^[-~]|\d ?\?|\? ?\d", t):
        return None, ""
    value = Decimal(m[1].replace(",", ""))
    rest = m[2].strip(" -")
    if value <= 0 or len(m[1].split(".")[0].replace(",", "")) > _MAX_DIGITS or re.match(r"[\d,.+/*%]|(?:k|or|to)\b", rest):
        return None, ""
    return value, rest


def read_unit(catalog: Catalog, text: str | None) -> Unit:
    """One clear unit, or 'box of 100'. 'ft roll', 'lb box' and '100 pcs/bx' are not one clear unit."""
    t = re.sub(r"\((?:s|es)\)", "s", squash(plain(text)).lower()).strip(" .")
    if not t:
        return Unit()
    if t in _SIGNS:
        return Unit(_SIGNS[t], text)
    pack = _PACK_OF.fullmatch(t)
    if pack and _unit_code(catalog, pack[1]) in CONTAINER_CODES:
        return Unit(_unit_code(catalog, pack[1]), text, Decimal(pack[2].replace(",", "")))
    codes = {_unit_code(catalog, w) for w in re.findall(r"[a-z]+", t) if w not in _FILLER} | {_SIGNS[c] for c in t if c in _SIGNS}
    if len(codes) != 1 or None in codes or re.search(r"\d", t):
        return Unit(None, text)
    return Unit(codes.pop(), text)


def _unit_code(catalog: Catalog, word: str) -> str | None:
    return catalog.unit_aliases.get(word) or _MORE_UNITS.get(word)


def with_item_text(unit: Unit, packs: list[Token], unit_words: list[str], catalog: Catalog) -> Unit:
    """Adds what the item text says about packing: 'gloves (box of 100)', 'roll air hose'."""
    codes = {_unit_code(catalog, w) for w in unit_words}
    if len(packs) > 1:
        return Unit(None, " ".join(p.text for p in packs))
    if packs:
        size, code = Decimal(int(packs[0].value)), CONTAINER_WORDS.get(packs[0].unit)
        if unit.text is None:
            return Unit(None, packs[0].text)                  # "gloves (box of 100) | 5": 5 boxes or 5 pieces?
        if unit.code == code and unit.size in (None, size):
            return Unit(code, unit.text, size)
        return Unit(unit.code, unit.text, unit.size or size, True)
    if codes and unit.text is None:
        clear = len(codes) == 1 and codes <= {"EA", "RL", "PR"}
        return Unit(codes.pop() if clear else None, " ".join(dict.fromkeys(unit_words)), None, clear)
    return replace(unit, also=frozenset(codes - {unit.code}))


def for_item(unit: Unit, item: Item) -> Unit:
    """'6 cans' of an aerosol means 6 pieces."""
    if item.family in ONE_PIECE_UNITS.get(unit.code, "").split():
        return replace(unit, code="EA")
    return unit


def our_pack(catalog: Catalog, item: Item) -> tuple[str, Decimal | None] | None:
    """('BX', 100) when the item is a pack, None when it is sold loose."""
    m = _OUR_PACK.search(item.description)
    if not m and "pack" not in catalog.families[item.family]["attributes"]:
        return None
    return CONTAINER_WORDS[(m[1] or m[3])], Decimal(m[2]) if m[2] else None


def factor_for(catalog: Catalog, item: Item, unit: Unit) -> tuple[int | None, str]:
    """(how many of our price unit one written unit is, why not)."""
    pack = our_pack(catalog, item)
    base = item.base_uom
    ours = UNIT_NAMES[pack[0]] + (f" of {pack[1]}" if pack[1] else "") if pack else UNIT_NAMES[base]
    sold_by = f"We sell it by the {ours}."
    if unit.text is None:
        return (1, "") if not pack and base in ("EA", "RL") else (None, f"No unit was written. {sold_by}")
    if unit.code is None:
        return None, f'We do not know the unit "{unit.text}" for this item. {sold_by}'
    name = UNIT_NAMES[unit.code]
    if unit.also - {base, pack[0] if pack else base}:
        return None, f"The request names more than one unit. {sold_by}"
    if pack and unit.code == pack[0]:
        fits = unit.size is None or unit.size == pack[1]
        return (1, "") if fits else (None, f"The request says {name} of {unit.size}, ours is a {ours}.")
    if pack and unit.size == pack[1]:
        unit = replace(unit, size=None)              # the pack size repeats our own description
    if not pack and unit.from_item_text and unit.size is not None:
        return None, f"It is not clear if the quantity counts pieces or a {name} of {unit.size}."
    if unit.code == base and not pack:
        return (1, "") if unit.size is None or str(unit.size) == item.attributes.get("roll_length") else \
            (None, f"The size {unit.size} in the unit cannot be checked. {sold_by}")
    factor = catalog.conversions.get((item.item_id, unit.code))
    if unit.code == "DZ" and not pack and base in ("EA", "PR"):
        factor = 12
    if factor is None:
        return None, f"We cannot change a {name} into our unit for this item. {sold_by}"
    if unit.size is not None and unit.size != factor:
        return None, f"The request says {name} of {unit.size}, ours is a {name} of {factor}."
    return factor, ""


def price_line(catalog: Catalog, item: Item, price_list: str, qty_text: str | None, qty: Decimal | None, unit: Unit) -> Priced:
    unit = for_item(unit, item)
    factor, why_not = factor_for(catalog, item, unit)
    out = Priced(unit.code, factor)
    if qty is None or (qty != qty.to_integral_value() and not (item.base_uom in ("FT", "LB") and unit.code == item.base_uom)):
        out.problems.append("quantity")
        out.messages.append(f'"{qty_text}" is not one plain quantity.' if qty_text else "No quantity was written.")
    if factor is None:
        out.problems.append("unit")
        out.messages.append(why_not)
    out.unit_price = catalog.prices.get((price_list, item.item_id))
    if out.unit_price is None:
        out.messages.append("No price on file.")
    elif not out.problems:
        out.line_total = (qty * factor * out.unit_price).quantize(CENT, ROUND_HALF_UP)
    return out
