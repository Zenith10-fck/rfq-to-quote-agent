"""Finds item numbers in what the buyer wrote: ours, the customer's own, or our old one."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .catalog import Catalog, Item
from .lexer import tokens
from .normalize import norm_code, plain, squash
from .words import KNOWN, understand_word

_MARKED = r"(?:[*+~^!]+|\s*[(\[\"']\s*[A-Za-z]\d{0,2}\s*[)\]\"'])"         # "IT-10002*", "IT-10002 (A)"
# The whole number with whatever is glued to it: "IT-10002A" is one number, and it is not IT-10002.
OUR_FORMAT = re.compile(r"(?<![\w/.\-])(?:(?:IT|it|It)[\s-]*\d{5}|\d{2}-\d{4})(?:[-./]?\w+)*(?:\s[A-WYZ](?!\w))?"
                        + _MARKED + "?")
_FRONT_LABEL = re.compile(r"^(?:(?:item|part|art(?:icle|ikel)?|material|mat|cat(?:alog(?:ue)?)?|stock|code|number|p/n|pn|nos?|nr|sku|your|our|ref(?:erence)?)\b[\s.:#]*|[#:]\s*)+(?=\S)", re.I)
_LABEL = re.compile(r"(?:\b(?:your|our|old|item|part|art|cat|catalog|catalogue|stock|sku|ref|number|no|nr|code|pn)\b[\s.:]*|p/n[\s:]*|#\s*)+$", re.I)
_CODE_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-]*[0-9][A-Za-z0-9\-]*(?![A-Za-z0-9\-])(?!" + _MARKED + ")")


@dataclass
class Numbers:
    found: list[tuple[str, Item]] = field(default_factory=list)   # (as written, item)
    not_on_file: list[str] = field(default_factory=list)          # written in our own format
    buyers_own: list[str] = field(default_factory=list)           # the buyer's number, unknown to us
    words: str = ""                                               # the item text without the numbers


def look_up(catalog: Catalog, code: str, customer_id: str | None) -> Item | None:
    key = norm_code(code)
    if key in catalog.by_number:
        return catalog.by_number[key]
    if (customer_id, key) in catalog.customer_parts:
        return catalog.items[catalog.customer_parts[(customer_id, key)]]
    return catalog.by_old_number.get(key)


def is_description(part_no: str) -> bool:
    """'6206-2RS' or 'DIN 933' in the part number field describes the item. It is not a buyer's number."""
    if OUR_FORMAT.fullmatch(part_no.strip()):
        return False
    toks = tokens(part_no)
    if re.match(r"(?i)\s*(?:dash\s*)?-?\d{1,3}\s*$", part_no) or not any(ch.isdigit() for ch in part_no):
        return True
    if any(t.kind in ("metric", "unc", "range", "awg", "grade", "pack", "other") for t in toks):
        return True
    if any(t.kind == "word" and (understand_word(t.value)[0] in KNOWN) for t in toks):
        return True
    if any(t.kind == "code" and re.match(r"er70s|uc[a-z]|100r|e[67]0|r\d$|a[24]\b|[a-e]\d\d$", t.value) for t in toks):
        return True
    return any(t.kind == "number" and (t.unit or not t.whole or 6000 <= t.value < 7100) for t in toks)


def without_label(part_no: str) -> str:
    """'no. 79-5398' and 'Art. No: 79-5398' are the number 79-5398."""
    return _FRONT_LABEL.sub("", plain(part_no).strip()) or part_no


def stands_whole(number: str, text: str) -> bool:
    """The number is in the text with nothing glued to it."""
    parts = re.findall(r"[a-z]+|\d+", plain(number).lower())
    pattern = r"(?<![\w])" + r"[\s\-]*".join(map(re.escape, parts)) + r"(?![\w]|[-./]\w)(?!" + _MARKED + ")"
    return bool(parts) and re.search(pattern, plain(text).lower()) is not None


def _cut(text: str, start: int, end: int) -> str:
    before = _LABEL.sub("", text[:start].rstrip(" ("))
    return squash(f"{before} {text[end:].lstrip(' ),')}")


def find_numbers(catalog: Catalog, item_text: str, part_no: str | None, customer_id: str | None) -> Numbers:
    out = Numbers(words=squash(plain(item_text)))
    part = squash(plain(part_no))
    if part:
        part = without_label(part)
        item = look_up(catalog, part, customer_id)
        if item:
            out.found.append((part, item))
        elif OUR_FORMAT.fullmatch(part):
            out.not_on_file.append(part)
        elif not is_description(part):
            out.buyers_own.append(part)
        elif norm_code(part) not in norm_code(out.words):
            out.words = f"{out.words} {part}"
            part = ""
        else:
            part = ""
        if part:
            at = out.words.lower().find(part.lower())
            if at >= 0:
                out.words = _cut(out.words, at, at + len(part))
    _find_in_text(catalog, customer_id, out)
    out.words = "" if _LABEL.fullmatch(out.words.strip(" :.") + " ") else out.words         # only "part no." is left
    return out


def _find_in_text(catalog: Catalog, customer_id: str | None, out: Numbers) -> None:
    while m := OUR_FORMAT.search(out.words):
        item = look_up(catalog, m[0], customer_id)
        if item:
            out.found.append((m[0], item))
        else:
            out.not_on_file.append(m[0])
        out.words = _cut(out.words, m.start(), m.end())
    for m in list(_CODE_WORD.finditer(out.words)):
        target = catalog.customer_parts.get((customer_id, norm_code(m[0])))
        if target:
            out.found.append((m[0], catalog.items[target]))
            at = out.words.find(m[0])
            out.words = _cut(out.words, at, at + len(m[0]))
