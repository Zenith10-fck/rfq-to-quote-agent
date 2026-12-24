"""Proves by letters what the AI says a short word means (contract point 25). A meaning without proof is only a search hint."""
from __future__ import annotations

import re
from functools import lru_cache

from .normalize import plain
from .catalog import load_default
from .vocabulary import OTHER_TRADE_WORDS, SHORT_FORMS, TWO_LETTER_FORMS, UNIT_CODES
from .words import HARMLESS, KNOWN, MODIFIERS, PHRASES, TALK, PROPERTIES, Meaning, Parse, Piece, base_word, completes, is_part_of, one_edit_apart, parse, sub_phrases, usable_facts


_EVERY_WORD = sorted(w for w in KNOWN | OTHER_TRADE_WORDS if w.isalpha())


def _parts(text: str) -> list[str]:
    return re.findall(r"[a-z]+", plain(text).lower())


def _stands_for(short: str, full: str) -> bool:
    """Same first letter, and all letters in the same order."""
    return short[0] == full[0] and is_part_of(short, full)


@lru_cache(maxsize=20000)
def is_proven(written: str, meaning: str) -> bool:
    """'hv' is 'hi-vis', 's/drilling' is 'self drilling', 'griNing' is 'grinding'. 'cplg' is not 'coupler'."""
    short, full = _parts(written), _parts(meaning)
    if not short or not full or re.search(r"\d", written) or "".join(short) == "".join(full):
        return bool(short) and "".join(short) == "".join(full) and not re.search(r"\d", written)
    joined, whole = "".join(short), "".join(full)
    if joined in UNIT_CODES or base_word(joined) in UNIT_CODES or len(joined) < 2:
        return False
    words = tuple(base_word(w) for w in full)
    if set(words) <= HARMLESS | TALK:
        return False                                   # "shp is just shape" would make a written word disappear
    if not all(w in KNOWN for w in words) or (len(words) > 1 and words not in PHRASES and words not in sub_phrases()):
        return False                                   # two words must be one name we know: "ss" is not "stainless screw"
    if len(short) == len(full) and len(short) > 1:
        return all(_stands_for(s, f) for s, f in zip(short, full))
    return _stands_for(joined, whole) or (len(joined) >= 5 and one_edit_apart(joined, whole))


def usual_reading(written: str) -> str | None:
    """What the code itself reads in this word: 'zn' is zinc whatever the AI says."""
    word = "".join(_parts(written))
    if word in SHORT_FORMS or base_word(word) in KNOWN:
        return base_word(word)
    return None


def other_readings(written: str, meaning: str) -> set[str]:
    """Every other known word with the same proof."""
    said = {base_word(w) for w in _parts(meaning)}
    short = "".join(_parts(written))
    return {k for k in _EVERY_WORD if len(k) > len(short) and k not in said and _stands_for(short, k)}


def with_meanings(text: str, context: str | None, meanings: list[tuple[str, str]]) -> tuple[str, list[tuple[str, str]], list[str]]:
    """(text with the proven meanings, what was read as what, words the AI and the code read differently)."""
    plainly = parse(text, context)
    ready: list[tuple[str, str]] = []
    disputed: list[str] = []
    for written, meaning in dict(meanings).items():
        if not _find(written, text) or not is_proven(written, meaning):
            continue
        if not _is_read_already(written, plainly) or _names_it_with_a_neighbour(written, meaning, text, context, plainly):
            if _is_long_enough(written, meaning):
                ready.append((written, meaning))
        elif _is_another_thing(written, meaning, text, context, plainly):
            disputed.append(written)
    if not ready:
        return text, [], disputed
    full = replaced(text, ready)
    line = parse(full, context)
    used = [(w, m) for w, m in ready if not _another_reading_fits(w, m, line)]
    return replaced(text, used), used, disputed


def _find(written: str, text: str) -> re.Match | None:
    return re.search(rf"(?<![a-z0-9]){re.escape(plain(written).strip(' .,;:').lower())}(?![a-z0-9])", text.lower()) if _parts(written) else None


def replaced(text: str, pairs: list[tuple[str, str]]) -> str:
    for written, meaning in pairs:
        while m := _find(written, text):
            text = f"{text[:m.start()]}{plain(meaning).lower()}{text[m.end():].removeprefix('.')}"
            if _find(written, plain(meaning)):
                break
    return text


def _is_read_already(written: str, line: Parse) -> bool:
    """The code knows the word, repaired it, or found it inside a product name such as 'bi-metal h/saw'."""
    parts = _parts(written)
    return usual_reading(written) is not None or any("".join(_parts(raw)) == "".join(parts) for raw, _ in line.repairs) or \
        any(p.meaning.names and len(p.words) > len(parts) and is_part_of([base_word(w) for w in parts], p.words) for p in line.pieces)


def _is_long_enough(written: str, meaning: str) -> bool:
    short = "".join(_parts(written))
    return len(short) > 2 or "".join(_parts(meaning)) in TWO_LETTER_FORMS.get(short, "").split()


def _names_it_with_a_neighbour(written: str, meaning: str, text: str, context: str | None, line: Parse) -> bool:
    """'Flat wash' is a flat washer: 'wash' is a word we know, but only 'washer' makes a name with the word beside it."""
    word, said = base_word("".join(_parts(written))), {base_word(w) for w in _parts(meaning)}
    loose = any(p.words == (word,) and p.meaning == Meaning() for p in line.pieces) and word not in PROPERTIES
    return loose and any(said < set(p.words) and p.meaning.names for p in parse(replaced(text, [(written, meaning)]), context).pieces)


def _is_another_thing(written: str, meaning: str, text: str, context: str | None, line: Parse) -> bool:
    """A known product or property that is not what the code read. 'High speed steel' for HSS is the same in other words,
    and a meaning the code does not know says nothing."""
    words = tuple(base_word(w) for w in _parts(meaning))
    said = PHRASES.get(words, Meaning())
    if set(words) <= line.word_set() or (said.names | said.vague | said.near) & set(line.families):
        return False
    if _what_it_says(parse(replaced(text, [(written, meaning)]), context)) == _what_it_says(line):
        return False
    read = {fact for p in line.pieces for fact in p.meaning.facts}
    return any(w in MODIFIERS for w in words) or said != Meaning() and not set(said.facts) & read


def _what_it_says(line: Parse) -> tuple:
    """Products, properties, and the conditions that belong to neither."""
    loose = {w for p in line.pieces if not (p.facts or p.meaning.names) for w in p.words if w in MODIFIERS}
    return line.families, {fact for p in line.pieces for fact in p.meaning.facts}, loose


def _another_reading_fits(written: str, meaning: str, line: Parse) -> bool:
    """'br' next to a bearing may be brass or bearing, 'stn' may be standard or stainless. Every property the word can
    stand for counts, because nothing in the line shows which one is meant. In a product name, every other reading that
    makes another product there, or that is a common trade word, counts: 'pol tubing' may be polyethylene."""
    others = other_readings(written, meaning)
    said = tuple(base_word(w) for w in _parts(meaning))
    names = [p for p in line.pieces if set(said) < set(p.words) and p.meaning.names]
    if names:
        return bool(others & OTHER_TRADE_WORDS) or any(_fits_in_the_name(w, said, p) for w in others for p in names)
    if any(w in PROPERTIES or w in OTHER_TRADE_WORDS or PHRASES.get((w,), Meaning()).facts for w in others):
        return True
    rest = line.word_set() - set(said)
    return any(completes(f, w, rest | {w}) and not completes(f, w, rest) for w in others for f in line.families)


def _fits_in_the_name(word: str, said: tuple[str, ...], name: Piece) -> bool:
    """The other word makes another product in the same place, or is a property of this one."""
    at = next((i for i in range(len(name.words)) if name.words[i:i + len(said)] == said), None)
    other = PHRASES.get((*name.words[:at], word, *name.words[at + len(said):]), Meaning()) if at is not None else Meaning()
    fact = PHRASES.get((word,), Meaning())
    return bool(other.near or other.names - name.meaning.names) or any(usable_facts(load_default(), f, fact) for f in name.meaning.names)
