"""Cuts item text into typed pieces: sizes, threads, codes, pack sizes and words. No product knowledge."""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from fractions import Fraction

from .normalize import plain

UNITS = {
    '"': "in", "''": "in", "in": "in", "in.": "in", "inch": "in", "inches": "in", "mm": "mm", "millimeter": "mm", "millimetre": "mm",
    "cm": "cm", "m": "m", "mtr": "m", "meter": "m", "metre": "m", "meters": "m", "metres": "m", "'": "ft", "ft": "ft", "ft.": "ft",
    "foot": "ft", "feet": "ft", "yd": "yd", "yds": "yd", "yard": "yd", "yards": "yd", "fl oz": "oz", "fl. oz": "oz", "oz": "oz", "oz.": "oz",
    "ounce": "oz", "ounces": "oz", "gal": "gal", "gal.": "gal", "gallon": "gal", "gallons": "gal", "ml": "ml", "qt": "qt", "quart": "qt",
    "lb": "lb", "lbs": "lb", "pound": "lb", "pounds": "lb", "grit": "grit", "gr": "grit", "g": "grit", "tpi": "tpi", "t": "tpi",
    "tooth": "tpi", "teeth": "tpi", "flute": "flute", "flutes": "flute", "fl": "flute", "f": "flute", "deg": "deg", "degree": "deg",
    "degrees": "deg", "awg": "awg", "ga": "awg", "gauge": "awg", "gage": "awg", "shade": "shade",
}
TAGS = {
    "id": "id", "od": "od", "npt": "npt", "long": "long", "length": "long", "wide": "wide", "width": "wide", "thick": "thick",
    "thickness": "thick", "dia": "dia", "diameter": "dia", "mnpt": "mnpt", "mpt": "mnpt", "arbor": "arbor", "stud": "stud", "bore": "id", "pitch": "pitch",
}
_FRACTION = r"\d{1,2}/(?:2|4|8|16|32|64)(?!\d)"
_NUMBER = rf"(?:(?!(?:90|45)\s)\d{{1,2}}(?:\s*-\s*|\s+){_FRACTION}|{_FRACTION}|\d+\.\d+|\.\d+|\d{{1,3}}(?:,\d{{3}})+|\d+)"
_UNIT = "|".join(re.escape(u) for u in sorted(UNITS, key=len, reverse=True))
_PACK = r"(?:boxes|box|bxs|bx|bags|bag|packs|pack|pkgs|pkg|packets|packet|pk|cases|case|cs|cartons|carton|ctn|dispensers|dispenser)"
_END = r"(?![a-z0-9])"

# Written forms that are easier to read after one replacement.
_REWRITES = [(re.compile(p), r) for p, r in [
    (r"\bcan't\b|\bcant\b", "can not"), (r"\bwon't\b|\bwont\b", "will not"), (r"(?<=[a-z])n't\b", " not"), (r"\bdont\b", "do not"),
    (r"(?<=[a-z])'(?:s|m|re|ve|ll|d)\b", ""),
    (r"\bs/steel\b", "stainless steel"), (r"\bf\.\s+(?=[a-z])", "for "), (r"\bup to\b|\bthrough to\b", "to"), (r"\bdash-(?=\d)", "dash "),
    (r"\binches\b", "in"), (r"(?<=\d)(m?npt|od|id)\b", r" \1"), (r"\bteeth per in(?:ch)?\b", "tpi"), (r"\bss\s*-\s*(304|316l?)\b", r"ss @\1 "), (r"\bs/s\b|(?<![a-z.])s\.\s?s\b\.?", "ss"), (r"\bt(?:ype)?\s?-?(304|316)\b", r" @\1 "),
    (r"\bpoly[\s-]?urethane\b", "polyurethane"), (r"\boil[\s-]?dri\b", "oil dry"),
    (r"\b(?:one[\s-])?half[\s-]inch\b", "1/2 in"), (r"\b(?:one[\s-])?quarter[\s-]inch\b", "1/4 in"), (r"\bthree[\s-]quarters?[\s-]inch\b", "3/4 in"),
    (r"\bthree[\s-]eighths?(?:[\s-]inch)?\b", "3/8 in"), (r"\bz/p\b", "zp"), (r"\b[wc]/w?(?=\s|[a-z])", "with "), (r"\bo\.?\s?/\s?d\b\.?|\bo\.d\b\.?", "od"),
    (r"\bi\.?\s?/\s?d\b\.?|\bi\.d\b\.?", "id"), (r"\binside dia(?:meter|\b)\.?", "id"), (r"\boutside dia(?:meter|\b)\.?", "od"),
    (r"\b((?:[a-z]\.){2,4}[a-z]?)(?![a-z])", lambda m: m[1].replace(".", "") + " "), (r"\baisi\s*-?\s*(?=30|31)", ""),
    (r"(?<=\bss)-(?=30|31)", " "), (r"\b18\s*[-/]\s*8\b", " @18-8 "),
    (r"\b(?:2|two)\s*-?\s*(?:part|component)\b", "two part"), (r"\b(?:2|two|both)\s+(?:rubber\s+)?seals\b", " @2rs "),
    (r"\b2\s*-?\s*rs1?\b(?:\s+both sides)?|\brs\s+(?:on\s+)?both\s+sides\b", " @2rs "), (r"\b2\s*-?\s*z\b", " @2z "),
    (r"(?<=\d{3})\s*-?\s*(2rs1?|2z|zz|rs)\b", r" @\1 "),
    (r"\b(x{1,4}|[234]\s?x)[\s-]*(?:lge?|lrg)\b", r"\1 large"), (r"\bx[\s-]*(?:sml?|small)\b", "xs"),
    (r"\b(?:2\s*-?\s*xl|xxl|2\s*x\s*-?\s*large|xx\s*-?\s*large|double xl)\b", " @2xl "), (r"\b(?:3\s*-?\s*xl|xxxl|3\s*x\s*-?\s*large|xxx\s*-?\s*large)\b", " @3xl "),
    (r"\b(?:4\s*-?\s*xl|xxxxl|4\s*x\s*-?\s*large|xxxx\s*-?\s*large)\b", " @4xl "), (r"\b(?:x\s*-?\s*large|extra\s*-?\s*large|x-l)\b", "xl"),
    (r"\b(?:x\s*-?\s*small|extra\s*-?\s*small)\b", "xs"),
    (r"\bone\s*-?\s*size(?:\s+fits\s+(?:all|most))?\b", " @one-size "), (r"\bn\s*-?\s*(95|99|100)\b", r" @n\1 "),
    (r"(?<![\d./-])(30|45|65|90)\s*-?\s*(?:deg(?:rees?|\b)\.?|°)", r" @\1-deg "), (r"\bbi-?\s?metal\b", "bimetal"),
    (r"(?<![a-z0-9])(316l?|304)\s*(?=(?:ss|stainless|sst)\b)|(?<=\bss)(304|316l?)\b", r" @\1\2 "),
    (r"&", " and "),
]]
_JOIN = [(re.compile(p), " x ") for p in (
    r"(?<=[\d\"'])\s*[x*]\s*(?=[.\d#])", r"(?<=\d)\s*[x*]\s*(?=m\d)", r"(?<=\d)\s+by\s+(?=[.\d#])", r"(?<=[\"'])\s*by\s+(?=[.\d#])",
)]
_JOIN_UNIT = re.compile(r"(?<=\d)(\s*(?:mm|cm|in\.?|ft|yd|npt|m))\s*(?:x|\*|by\b)\s*(?=[.\d#])")


@dataclass(frozen=True)
class Token:
    kind: str                 # word number metric unc hash dash code range awg grade pack x other
    text: str                 # as written, lower case
    value: object = None      # Fraction, or a tuple of them, or a string for codes and words
    unit: str | None = None
    tag: str | None = None
    whole: bool = False       # written as a plain whole number
    first: bool = False       # first of a chain such as 3 x 21
    chained: bool = False
    sized: bool = False       # "size 8"
    context: bool = False
    decimals: int = 0
    cut: bool = False         # written with a point: "wash."
    comma: bool = False       # followed by a comma: "plugs, steel pipe"


def number(text: str) -> Fraction | None:
    """'1-1/2', '1 1/2', '.75', '1,000' -> Fraction."""
    t = text.replace(",", "").strip()
    m = re.fullmatch(r"(?:(\d+)[\s-]+)?(\d+)/(\d+)", re.sub(r"\s*-\s*", "-", t))
    if m:
        if int(m[3]) == 0:
            return None
        return Fraction(int(m[1] or 0)) + Fraction(int(m[2]), int(m[3]))
    return Fraction(t if not t.startswith(".") else "0" + t) if re.fullmatch(r"\d*\.?\d+", t) else None


def _digits(m, kind):
    return Token(kind, m[0].strip(), Fraction(next(g for g in m.groups() if g)))


def _pack(m):
    parts = [g for g in m.groups() if g]
    count = next(p for p in parts if p[0].isdigit())
    word = next((p for p in parts if not p[0].isdigit()), "pack")
    return Token("pack", m[0].strip(), Fraction(count.replace(",", "")), unit=re.sub(r"(?<=x)es$|s$", "", word) if word != "cs" else "cs")


def _number(m):
    raw, unit = m["n"], m["u"]
    return Token("number", m[0].strip(), number(raw), unit=UNITS[re.sub(r"\s+", " ", unit)] if unit else None,
                 whole=raw.isdigit(), decimals=len(raw.split(".")[1]) if "." in raw else 0)


_RULES = [(re.compile(p), f) for p, f in [
    (rf"({_PACK})\s*(?:of|/)\s*(\d[\d,]*)(?!\s*(?:lb|oz|ft|gal|/|\d)|\.\d)", _pack),
    (rf"(\d[\d,]*)\s*(?:pcs?|pieces?|ea|ct|count)?\.?\s*(?:/|per|to an?|to the)\s*({_PACK}){_END}", _pack),
    (rf"(\d[\d,]*)\s*-?\s*(?:ct|count){_END}", _pack), (rf"(\d[\d,]*)\s*-\s*(pack|pk){_END}", _pack),
    (r"@([a-z0-9-]+)", lambda m: Token("word", m[1], m[1])),
    (r"(?:er\s*-?\s*)?70\s?s\s*-?\s*(\d)" + _END, lambda m: Token("code", m[0], f"er70s-{m[1]}")),
    (r"(?:sae\s*)?100\s*-?\s*r\s*-?\s*(\d+)(?:\s?at)?" + _END, lambda m: Token("code", m[0], f"100r{m[1]}")),
    (r"sae\s*#?\s*(\d{1,3})(?![\d/.a-z])", lambda m: _digits(m, "hash")), (r"#(\d{2,3})-1(?![\d/])", lambda m: _digits(m, "hash")),
    (r"\bas\s*-?\s*568\s*[a-z]?\s*-?\s*(\d{3})" + _END, lambda m: _digits(m, "dash")),
    (r"uc[a-z]{1,3}\s*-?\s*\d{3}(?:-\d+)?" + _END, lambda m: Token("code", m[0], re.sub(r"[\s-]", "", m[0]))),
    (r"a[24]\s*-\s*\d{2}" + _END, lambda m: Token("code", m[0], m[0])),
    (r"e\s*-?\s?(\d{4,5})" + _END, lambda m: Token("code", m[0], f"e{m[1]}")),
    (r"m\s?(\d{1,2}(?:\.\d)?)\s*-\s*(?=\d\.\d)", lambda m: _digits(m, "metric")),
    (r"m(\d{1,3}(?:\.\d+)?)(?![\d./]|[a-wyz])", lambda m: _digits(m, "metric")),
    (r"m\s(\d{1,2})(?=\s*x\s*\d)", lambda m: _digits(m, "metric")),
    (r"([a-e]x?)\s?-?(\d{2,3})(?![a-z0-9/.])", lambda m: Token("code", m[0], m[1] + m[2])),
    (r"(\d\d)\s*[-/]\s*(\d\d)\s*-?(?:awg|ga|gauge|gage)" + _END,
     lambda m: Token("awg", m[0], tuple(sorted((int(m[1]), int(m[2])))))),
    (r"(22-18|22-16|20-18|18-14|16-14|14-12|12-10)(?![\d/.-])", lambda m: Token("awg", m[0], tuple(sorted(map(int, m[1].split("-")))))),
    (r"#?((?:\d{1,2}-)?\d{1,2}/\d{1,2}(?=\"?\s*-)|(?<!\d)(?:4|6|8|10|12))\"?\s*-\s*(\d\d)(?!\d|/|\.\d|\s*(?:grit|tpi))(?:\s*(?:unc|unf|un)" + _END + ")?",
     lambda m: Token("unc", m[0], (number(m[1]) if "/" in m[1] else m[1], int(m[2])))),
    (rf"({_FRACTION}|\d*\.\d+)\s*(?:\"|in\.?|inch)?\s*(?:to|thru|through|-)\s*((?:\d-)?{_FRACTION}|\d*\.\d+|\d(?=\s*(?:\"|in\b)))",
     lambda m: Token("range", m[0], (number(m[1]), number(m[2])))),
    (r"(?:grade|gr\.?|class|cl\.?)\s*-?\s*(\d+(?:\.\d+)?)(?![\d/])|\bg(\d{2,3})" + _END, lambda m: _digits(m, "grade")),
    (r"(4\.6|5\.8|8\.8|10\.9|12\.9)(?!\d|\s*(?:mm|in\b|\"))", lambda m: _digits(m, "grade")),
    (r"(?:#|\bno\.?\s*(?=\d)|\bnumber\s+(?=\d)|\bnr\.?\s*(?=\d))\s*(\d{1,3})(?![\d/.])", lambda m: _digits(m, "hash")),
    (r"dash\s*(?:size\s*|no\.?\s*|#\s*)?-?\s*(\d{1,3})(?![\d/.])|(?<![\d\"'])-(\d{1,3})(?![\d/.])", lambda m: _digits(m, "dash")),
    (r"(?:grit\s*|\bp)(\d{2,4})" + _END, lambda m: replace(_digits(m, "number"), unit="grit", whole=True)),
    (r"(?:shade|sh\.?)\s*#?\s*(\d{1,2})" + _END, lambda m: replace(_digits(m, "number"), unit="shade", whole=True)),
    (r"tpi\s*(\d{1,2})" + _END, lambda m: replace(_digits(m, "number"), unit="tpi", whole=True)),
    (r"rc\s*-?(\d{2,3})(-1)?" + _END, lambda m: _digits(m, "hash")),
    (rf"(?P<n>\d+)(?P<u>)#(?!\d)", lambda m: replace(_digits(m, "number"), unit="lb", whole=True)),
    (rf"(?P<n>{_NUMBER})(?:\s*-?\s*(?P<u>{_UNIT})(?![a-z0-9]))?(?![a-z0-9])", _number),
    (r"(gallon|quart)" + _END, lambda m: Token("number", m[0], Fraction(1), unit=UNITS[m[1]], whole=True)),
    (r"[a-z]*\d[a-z0-9]*(?:[-/.][a-z0-9]+)*", lambda m: Token("code", m[0], m[0])),
    (r"x" + _END, lambda m: Token("x", "x")),
    (r"([a-z]{3,})\.(?=[\s,;:/)\-\d]|$)", lambda m: Token("word", m[1], m[1], cut=True)),
    (r"[a-z]+", lambda m: Token("word", m[0], m[0])),
    (r"[^\s\w]", lambda m: None),
    (r"\S", lambda m: Token("other", m[0], m[0])),
]]
_MEANINGFUL_SIGNS = set("~<>±+=%?!$€£")


def _prepare(text: str) -> str:
    t = plain(text).lower()
    for pattern, new in _REWRITES:
        t = pattern.sub(new, t)
    t = _JOIN_UNIT.sub(r"\1 x ", t)
    for pattern, new in _JOIN:
        t = pattern.sub(new, t)
    return t


def _scan(t: str) -> list[Token]:
    out: list[Token] = []
    pos = 0
    while pos < len(t):
        if t[pos].isspace():
            pos += 1
            continue
        for pattern, build in _RULES:
            m = pattern.match(t, pos)
            if m and m.end() > pos and _starts_clean(t, pos, m):
                break
        token = build(m)
        if token is not None:
            out.append(token)
        elif m[0] == "," and out:
            out[-1] = replace(out[-1], comma=True)
        elif m[0] in _MEANINGFUL_SIGNS and m[0] not in "?!":
            out.append(Token("other", m[0], m[0]))
        pos = m.end()
    return out


def _starts_clean(t: str, pos: int, m) -> bool:
    """A piece that starts with a letter or digit may not start in the middle of a word."""
    return pos == 0 or not (t[pos].isalnum() and t[pos - 1].isalnum() and t[pos - 1].isalpha() and t[pos].isalpha())


def _chain(tokens: list[Token]) -> list[Token]:
    """Marks sizes joined by x. '6 x 20 mm' means 6 mm x 20 mm."""
    out = list(tokens)
    for i, tok in enumerate(out):
        if tok.kind != "x":
            continue
        for j, first in ((i - 1, True), (i + 1, False)):
            if 0 <= j < len(out) and out[j].kind != "word":
                out[j] = replace(out[j], chained=True, first=out[j].first or (first and not out[j].chained))
    for i in range(len(out) - 3, -1, -1):
        a, x, b = out[i:i + 3]
        if a.kind == b.kind == "number" and x.kind == "x" and a.unit is None and a.tag is None and b.unit in ("in", "mm", "cm") \
                and b.tag != "npt":
            out[i] = replace(a, unit=b.unit)
    return out


def _tag(tokens: list[Token]) -> list[Token]:
    """'1/2 id', 'id 1/2', '1/4 npt', 'size 8': the word becomes part of the number."""
    out: list[Token] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        after = tokens[i + 1] if i + 1 < len(tokens) else None
        if tok.kind in ("number", "hash") and after and after.kind == "word" and after.value in TAGS and tok.tag is None:
            out.append(replace(tok, tag=TAGS[after.value], text=f"{tok.text} {after.text}"))
            i += 2
            continue
        third = tokens[i + 2] if i + 2 < len(tokens) else None
        if tok.kind == "number" and tok.tag is None and after and third and after.kind == "word":
            tag = {("male", "npt"): "mnpt", ("hose", "x"): "id"}.get((after.value, third.value or third.kind))
            if tag:
                out.append(replace(tok, tag=tag, text=f"{tok.text} {after.text}"))
                i += 3 if tag == "mnpt" else 2
                continue
        tube = tok.kind == "number" and tok.tag is None and after and not tok.chained and (after.kind == "dash" or (after.value == "jic" and third and third.kind == "dash"))
        if tube:
            out.append(replace(tok, tag="jic"))
            i += 1
            continue
        if tok.kind == "number" and after and after.value == "lg" and (tok.unit == "mm" or (i and tokens[i - 1].kind == "x")):
            out.append(replace(tok, tag="long", text=f"{tok.text} {after.text}"))
            i += 2
            continue
        if tok.kind == "word" and after and after.kind == "number":
            if tok.value in TAGS and tok.value != "npt":
                out.append(replace(after, tag=TAGS[tok.value], text=f"{tok.text} {after.text}"))
                i += 2
                continue
            if tok.value in ("size", "sz") and after.whole and after.unit is None:
                out.append(replace(after, sized=True))
                i += 2
                continue
        out.append(tok)
        i += 1
    return out


def tokens(text: str, context: bool = False) -> list[Token]:
    found = [t for t in _chain(_tag(_scan(_prepare(text)))) if t.kind != "x"]
    return [replace(t, context=True) for t in found] if context else found
