"""Do the words of a read stand where the request has them? A read can use only written words and still mix them up."""
from __future__ import annotations

import re

from .normalize import WORD, plain, words_of
from .words import HARMLESS, TALK, base_word, parse

_SIZE_UNITS = {"in", "inch", "inches", "mm", "cm", "m", "ft", "yd", "npt", "mnpt", "grit", "tpi", "oz", "ml", "gal", "awg", "deg", "id", "od", "flute", "shade"}
_BEFORE_A_SIZE = re.compile(r"(?:[\d\"']|mm|in)\s*x\s*$|(?<![a-z])m$|#$|\d[-/.,]$")
_AFTER_A_SIZE = re.compile(r"^(?:\"|/\d|-\d+/\d|\.\d|\s*(?:mm|cm|inch|inches|grit|tpi|deg|awg|ga|oz|ml)\b|\s*in\b(?=\s*(?:$|x\b|\d|,))|\s*x\s*(?!\d+/\d)\.?\d)")
_STRONG_BREAK = {"and", "plus", "also", "then"}


def _stands_together(run: list[str], words: list[str]) -> bool:
    n = len(run)
    return any(words[i:i + n] == run for i in range(len(words) - n + 1))


def broken_size(item_text: str, *places: str | None) -> str | None:
    """A size such as 'M8 x 25' or '60 grit' that does not stand together, in this order, in the request."""
    words = words_of(item_text)
    written = [words_of(p) for p in places if p]
    i = 0
    while i < len(words):
        if not words[i][-1].isdigit():
            i += 1
            continue
        start = i - 1 if i and words[i - 1] == "m" else i
        i += 1
        while i < len(words):
            if words[i] in _SIZE_UNITS:
                i += 1
            elif words[i] in ("x", "by") and i + 1 < len(words) and words[i + 1][-1].isdigit():
                i += 2
            elif words[i] in ("x", "by") and words[i + 1:i + 2] == ["m"] and i + 2 < len(words):
                i += 3
            else:
                break
        run = words[start:i]
        if len(run) > 1 and not any(_stands_together(run, w) for w in written):
            return " ".join(run)
    return None


def quantity_stands_free(qty_text: str | None, source: str) -> bool:
    """False when the number of the quantity is only found inside a size: the 40 of M8 x 40."""
    m = re.search(r"\d[\d,]*(?:\.\d+)?", plain(qty_text))
    if not m:
        return True
    text = plain(source).lower()
    places = [p for p in re.finditer(rf"(?<![\d.]){re.escape(m[0])}(?![\d])", text)]
    if any(re.match(r"\s*(?:ft|feet|foot|')(?![a-z])", text[p.end():]) for p in places):
        return True                                  # 'hose 3/4 x 50 ft': nobody stocks a hose by its length
    return not places or any(not _BEFORE_A_SIZE.search(text[:p.start()]) and not _AFTER_A_SIZE.search(text[p.end():]) for p in places)


def misplaced(row: dict, group: list[dict], source: str) -> str | None:
    """Two items share one text. A word that only one of them gets must stand on that item's side."""
    lines = [_words_of_line(r) for r in group]
    if len(group) < 2 or all(w == lines[0] for w in lines):
        return None
    me = next(i for i, r in enumerate(group) if r is row)
    spans = [(m[0], m.start(), m.end()) for m in WORD.finditer(plain(source).lower())]
    words = words_of(source)
    common = set.intersection(*(set(w) for w in lines))
    anchors = [_anchor(r, [o for o in group if o is not r], words) for r in group]
    if None in anchors or len(set(anchors)) < len(anchors):
        own = [w for w in lines[me] if w not in common and _matters(w)]
        return own[0] if own else None
    low, high = _side(anchors[me], anchors, spans, plain(source))
    for w in lines[me]:
        if w not in common and _matters(w) and w in words and w not in words[low:high]:
            return w
    return None


def _words_of_line(row: dict) -> list[str]:
    return [w for f in ("part_no", "item_text", "qty_text", "uom_text") for w in words_of(row[f])]


def _matters(word: str) -> bool:
    base = base_word(word)
    return word[-1].isdigit() or (base not in HARMLESS and base not in TALK and word not in ("x", "each", "ea", "pcs", "pc"))


def _anchor(row: dict, others: list[dict], words: list[str]) -> int | None:
    """Where this item stands: its own name, or else its own size or number."""
    own = [w for f in ("part_no", "item_text") for w in words_of(row[f])]
    taken = {w for o in others for f in ("part_no", "item_text") for w in words_of(o[f])}
    alone = [w for w in own if w not in taken and _matters(w)]
    facts = {w for p in parse(row["item_text"]).pieces if p.facts and not p.meaning.names for w in words_of(p.text)}
    for wanted in ([w for w in alone if w not in facts and not w[-1].isdigit()], [w for w in alone if w not in facts], alone):
        places = [i for i, w in enumerate(words) if w in wanted]
        if places:
            return max(places, key=lambda i: (sum(w in own for w in words[max(0, i - 3):i + 4]), -i))
    return None


def _side(anchor: int, anchors: list[int], spans, source: str) -> tuple[int, int]:
    """First and last word that belong to the item at `anchor`."""
    ordered = sorted(anchors)
    at = ordered.index(anchor)
    low = _border(ordered[at - 1], anchor, spans, source) if at else 0
    high = _border(anchor, ordered[at + 1], spans, source) if at + 1 < len(ordered) else len(spans)
    return low, high


def _border(a: int, b: int, spans, source: str) -> int:
    """The best break between two items: 'and' before a comma, the last one if there are more."""
    best, strength = a + 1, 0
    for i in range(a + 1, b + 1):
        gap = source[spans[i - 1][2]:spans[i][1]]
        here = 2 if spans[i][0] in _STRONG_BREAK or any(c in gap for c in ";&\n") or source[spans[i][1]:].lower().startswith("as well as") else \
            1 if any(c in gap for c in ",/|") else 0
        if here and here >= strength:
            best, strength = i, here
    return best
