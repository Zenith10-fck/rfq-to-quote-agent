"""Which written size or code can fill which attribute, and how two values are compared.

A value is a pair such as ("in", 3/4) or ("M", 6). Different systems are never converted:
6 mm is not 1/4 in.
"""
from __future__ import annotations

import re
from fractions import Fraction

from .lexer import Token, number, tokens
from .vocabulary import SELF_DRILLING_THREADS

COARSE_PITCH = {5: Fraction("0.8"), 6: Fraction(1), 8: Fraction("1.25"), 10: Fraction("1.5"), 12: Fraction("1.75"), 16: Fraction(2)}
GRITS = {24, 36, 40, 50, 60, 80, 100, 120, 150, 180, 220, 240, 320, 400, 600}
CHAIN_SIZES = {25, 35, 40, 41, 50, 60, 80, 100, 120, 140, 160}
_INCHES = {"in": 1, "ft": 12, "yd": 36}
_MM = {"mm": 1, "cm": 10, "m": 1000}

_KIND = {
    "size": "inch", "width": "inch", "length": "inch", "barb": "inch", "inner": "inch", "outer": "inch", "bore": "inch",
    "thickness": "inch", "roll_length": "yard", "npt": "npt", "wire": "wire", "dash": "dash", "volume": "volume", "spool": "pound",
    "pitch": "pitch", "grit": "grit", "tpi": "tpi", "flutes": "flute", "shade": "shade", "awg": "awg", "stud": "stud",
    "chain": "chain", "belt": "belt", "electrode": "electrode", "wire_type": "filler", "rod_type": "filler", "pack": "pack",
}
_KIND_BY_FAMILY = {
    ("hex_bolt", "length"): "mm", ("socket_cap_screw", "length"): "mm", ("threaded_rod", "length"): "metre",
    ("heat_shrink", "length"): "foot", ("roller_chain", "length"): "foot", ("carriage_bolt", "thread"): "unc",
    ("grease_fitting", "thread"): "grease", ("self_drilling_screw", "number"): "hash", ("hose_clamp", "number"): "hash",
    ("ball_bearing", "number"): "bearing", ("pillow_block", "number"): "pillow", ("proof_chain", "grade"): "grade",
    ("hydraulic_hose", "grade"): "hose grade", ("step_drill", "size"): "range", ("oil_dry", "pack"): "pound", ("surface_disc", "grit"): "fact",
}
TAGS_FOR = {
    "inner": {"id"}, "outer": {"od"}, "length": {"long"}, "width": {"wide"}, "thickness": {"thick"}, "size": {"dia"}, "bore": {"dia", "id"},
    "npt": {"npt", "mnpt"}, "stud": {"stud"}, "pitch": {"pitch"}, "thread": {"dia"}, "barb": {"id"},
}
_NPT_SIZES = {"pipe_plug", "ball_valve", "pipe_nipple"}      # their pipe size is an NPT size
_CODE_PREFIX = {"belt": "abcde", "electrode": "e", "filler": "er", "pillow": "uc", "hose grade": "100r"}


def kind_of(family: str, attribute: str) -> str:
    if attribute == "thread":
        return _KIND_BY_FAMILY.get((family, attribute), "metric")
    return _KIND_BY_FAMILY.get((family, attribute)) or _KIND.get(attribute, "fact")


def _inch_or_mm(tok: Token):
    if tok.unit in _MM:
        return ("mm", tok.value * _MM[tok.unit])
    if tok.unit in _INCHES or tok.unit is None:
        return ("in", tok.value * _INCHES.get(tok.unit, 1))
    return None


def _bare(tok: Token) -> bool:
    return tok.kind == "number" and tok.whole and tok.unit is None and not tok.chained


def read_exact(family: str, attribute: str, tok: Token):
    """The value if this piece can only mean this attribute: M6, #8, 60 grit, 1/4 NPT, 1/2 ID."""
    kind = kind_of(family, attribute)
    if tok.kind == "number" and tok.tag:
        if tok.tag in TAGS_FOR.get(attribute, ()) or (tok.tag == "npt" and family in _NPT_SIZES and attribute == "size"):
            return ("pitch", tok.value) if kind == "pitch" else read_loose(family, attribute, tok)
        if tok.tag == "npt" and kind == "grease":
            return ("npt", tok.value)
        return None
    if kind in ("metric", "unc", "grease"):
        if tok.kind == "metric":
            return ("M", tok.value)
        if tok.kind == "unc":
            return ("npt", tok.value[0]) if kind == "grease" and tok.value == (Fraction(1, 8), 27) else ("unc", tok.value)
    if kind in ("foot", "yard") and tok.unit in ("ft", "yd", "m") and tok.kind == "number":
        return _inch_or_mm(tok)
    if kind == "metre" and tok.unit == "m":
        return _inch_or_mm(tok)
    if kind == "wire" and _bare(tok) and len(tok.text) == 3 and tok.text.startswith("0"):
        return ("in", tok.value / 1000)
    if kind == "range" and tok.kind == "range":
        return ("range", tok.value)
    if kind == "dash" and (tok.kind in ("dash", "hash") or tok.sized or (family == "o_ring" and _bare(tok) and tok.value >= 100)):
        return ("#", tok.value)
    if kind in ("hash", "chain", "stud") and (tok.kind == "hash" or tok.sized or (kind == "chain" and _bare(tok) and tok.value in CHAIN_SIZES)):
        return ("#", tok.value)
    if kind == "hash" and tok.kind == "unc" and SELF_DRILLING_THREADS.get(tok.value[0]) == tok.value[1]:
        return ("#", Fraction(tok.value[0]))
    if kind == "bearing" and tok.kind == "code" and tok.value.startswith("uc"):
        return ("code", tok.value)
    if family == "proof_chain" and attribute == "size" and tok.kind == "hash":
        return ("#", tok.value)
    if kind in ("bearing", "pillow") and tok.kind == "number" and tok.whole and tok.unit is None and 1000 <= tok.value < 100000:
        return ("bearing", tok.value)
    if kind == "electrode" and _bare(tok) and 1000 <= tok.value < 100000:
        return ("code", f"e{tok.value}")
    if tok.kind == "code" and kind in _CODE_PREFIX:
        if kind == "hose grade" and re.fullmatch(r"r\d+(at)?", tok.value):
            return ("code", "100" + tok.value.removesuffix("at"))
        fits = tok.value[0] in _CODE_PREFIX[kind] if kind == "belt" else tok.value.startswith(_CODE_PREFIX[kind])
        return ("code", tok.value) if fits and tok.value[-1].isdigit() else None
    if kind == "volume" and tok.unit in ("oz", "gal", "ml", "qt", "lb") or kind == "pound" and tok.unit == "lb":
        return (tok.unit, tok.value)
    if kind == "grit" and (tok.unit == "grit" or tok.kind == "hash" or (_bare(tok) and tok.value in GRITS)):
        return ("grit", tok.value)
    if kind in ("tpi", "flute", "shade") and tok.unit == kind:
        return (kind, tok.value)
    if kind == "shade" and (tok.kind == "hash" or tok.sized):
        return (kind, tok.value)
    if kind == "awg" and tok.kind == "awg" or kind == "grade" and tok.kind == "grade":
        return (kind, tok.value)
    return None


def read_loose(family: str, attribute: str, tok: Token):
    """The value if this piece fits by its place in the text: the 20 in M6 x 20, the 3/4 in hose 3/4."""
    if tok.kind != "number":
        return None
    kind = kind_of(family, attribute)
    size = _inch_or_mm(tok)
    if kind == "metric" and size:
        if size[0] == "mm":
            return ("M", size[1])
        return size if tok.unit or not tok.whole else None
    if kind == "unc" and size:
        return ("dia", size[1]) if size[0] == "in" else size
    if kind in ("mm", "metre") and size:
        written_as_inch = tok.unit in _INCHES or (tok.unit is None and tok.value.denominator not in (1, 2))
        if written_as_inch:
            return size
        return size if tok.unit else ("mm", tok.value) if kind == "mm" or tok.value >= 100 else None
    if kind in ("inch", "npt", "wire", "stud"):
        return size
    if kind in ("foot", "yard") and size:
        return size if tok.unit else ("in", tok.value * (12 if kind == "foot" else 36))
    if kind == "hash" and tok.first and tok.whole and tok.unit is None:
        return ("#", tok.value)
    if kind == "grit" and tok.whole and tok.unit is None and tok.value in GRITS:
        return (kind, tok.value)
    if kind == "shade" and tok.whole and tok.unit is None:
        return (kind, tok.value)
    return None


def catalogue_value(family: str, attribute: str, text: str):
    """The same kind of pair for a value of our own catalogue."""
    kind = kind_of(family, attribute)
    if kind == "metric":
        return ("M", Fraction(text[1:]))
    if kind == "mm":
        return ("mm", Fraction(text))
    if kind == "metre":
        return ("mm", Fraction(text) * 1000)
    if kind in ("foot", "yard"):
        return ("in", Fraction(text) * (12 if kind == "foot" else 36))
    if kind in ("hash", "dash", "chain"):
        return ("#", Fraction(text))
    if kind in ("pitch", "grit", "tpi", "flute", "shade", "grade", "bearing"):
        return (kind, Fraction(text))
    if kind in ("inch", "npt", "wire"):
        return ("in", number(text))
    if kind == "fact":
        return ("fact", text)
    if kind == "awg":
        return read_exact(family, attribute, tokens(text + " awg")[0])
    if kind == "pack":
        return ("pack", Fraction(text))
    tok = tokens(text)[0]
    return read_exact(family, attribute, tok) or read_loose(family, attribute, tok)


def same_size(written, ours, decimals: int = 0) -> bool:
    """Equal as numbers. A fraction that was rounded to 3 or more decimals (.094 for 3/32) is equal."""
    if written[0] == "dia" and ours[0] == "unc":
        return written[1] == ours[1][0]
    if written[0] != ours[0]:
        return False
    if written[1] == ours[1]:
        return True
    rounded = decimals >= 3 and written[0] == "in" and ours[1].denominator in (16, 32, 64)
    return rounded and abs(written[1] - ours[1]) < Fraction(1, 1000)
