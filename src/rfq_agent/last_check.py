"""The safety net after all lines are decided (contract point 23).

It does not try to understand a sentence. A text outside the lines that names a finish, material or colour may be silent
only when it has no word of refusal, doubt or trouble and every matched item has exactly the named value.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .catalog import Catalog, Item
from .match import Decision
from .normalize import words_of
from .remarks import without_substitute_note, unexplained
from .vocabulary import MATERIAL_WORDS, METAL_NOT_RECORDED
from .words import PHRASES, Meaning, base_word, compare_fact, item_facts, parse, usable_facts

_KINDS = {"metal", "color", "rubber", "cutter", "cloth"}
_DOUBT = re.compile(
    r"\?|\b(?:no|not|non|never|none|nothing|without|except|excluding|cannot|neither|nor|hardly|barely|instead|rather|unless|otherwise|maybe|perhaps|possibly|might|may|if|or|either|unsure|probably|"
    r"had|was|were|been|used|got|sent|previous(?:ly)?|before|last|former(?:ly)?|old|again|stop\w*|avoid\w*|hat(?:e|es|ed)|dislik\w*|bad|worse|worst|poor\w*|wrong\w*|problems?|trouble\w*|issues?|"
    r"fail\w*|rust\w*|corro\w*|broke\w*|mistake\w*|error|concern\w*|doubt\w*|worr\w*|complain\w*|reject\w*|refus\w*|return\w*|banned|forbidden|unsuitable|unacceptable|cancel\w*|forget|skip|drop|"
    r"too|out|off|but|unfortunately|sorry|careful|expensive|cheap\w*)\b|n['\u2019]t\b", re.I)
_CLAUSE = re.compile(r"[,;:!\u2013\u2014]|\.(?=\s|$)|(?<=\s)-+(?=\s)|\b(?:because|since|although|though|so)\b", re.I)
# "Mr. Brown", "if anything is not clear", "Black Friday".
_NO_COLOUR = re.compile(r"\b(?:mr|mrs|ms|miss)\.? +(?:[A-Z][a-z]+ +)?[A-Z][a-z]+|(?i:\b(?:not|isn't|crystal|loud and|make (?:it |this )?)\s*clear\b|\bclear (?:up|on|about)\b|\bblack friday\b|\bgreen light\b|\bred tape\b)|\S+@\S+|\S*www\.\S+")


@dataclass(frozen=True)
class Sentence:
    """A text outside the lines, without the buyer's names in `named`, and also without dates, prices and addresses in `clean`."""
    text: str
    named: str
    clean: str
    asks: bool = False


def sentences_to_read(catalog: Catalog, sentences: list[Sentence], decisions: list[Decision]) -> list[str]:
    """The sentences that a person must read, whatever the AI said about them."""
    items = [catalog.items[d.options[0]["item_id"]] for d in decisions if d.decision == "auto"]
    stopped = [d.stopped_by for d in decisions if d.stopped_by]
    out = []
    for s in sentences:
        named = _named_in(s)
        if not named:
            continue
        differs = any(not _has(catalog, item, facts, word) for item in items for facts, word in named)
        if differs or (_is_doubtful(s) and s.text not in stopped):
            out.append(s.text)
    return out


def _named_in(s: Sentence) -> set[tuple[tuple, str]]:
    """Every (facts, word) that is a finish, a material or a colour. Numbers such as 304 count only outside addresses."""
    return {found for text in (s.clean, re.sub(r"\S*\d\S*", " ", s.named)) for found in _values(text)}


def _values(text: str) -> list[tuple[tuple, str]]:
    found = []
    for p in parse(_NO_COLOUR.sub(" ", text), literal=True).pieces:
        meanings = [p.meaning] if p.facts else [PHRASES.get((w,), Meaning()) for w in p.words]        # 'copper, washers' is a name too
        found += [(facts, "") for m in meanings if (facts := tuple((k, value) for k, value in m.facts if k in _KINDS))]
        found += [((), w) for w in p.words if w in MATERIAL_WORDS]
    return found


def _is_doubtful(s: Sentence) -> bool:
    text = without_substitute_note(_NO_COLOUR.sub(" ", s.clean))
    text = re.sub(r"(?i)\b(?:only|must)\b", " ", text)                    # 'zinc only' is a plain wish
    return s.asks or bool(_DOUBT.search(text)) or any(_values(clause) and unexplained(clause) for clause in _CLAUSE.split(text))


def _has(catalog: Catalog, item: Item, facts: tuple, word: str) -> bool:
    """True when the item has the named value, or when neither its data nor its description can say anything about it."""
    written = {base_word(w) for w in words_of(item.description)}
    materials = written & MATERIAL_WORDS
    if word:
        return word in written or not (materials or _own(catalog, item).keys() - {"color"})
    own = _own(catalog, item)
    both = [(k, value) for k, value in facts if k in own]
    if both:
        return any(compare_fact(k, value, own[k]) == "agree" for k, value in both)
    kinds = {k for k, _ in facts}
    if "color" in kinds:
        return True
    return not (materials or own.keys() - {"color"} or ("metal" in kinds and item.family in METAL_NOT_RECORDED))


def _own(catalog: Catalog, item: Item) -> dict[str, str]:
    """Finish, material and colour of an item, from its data and from its description."""
    described = {k: value for p in parse(item.description).pieces for k, value in usable_facts(catalog, item.family, p.meaning) if k in _KINDS}
    return described | {k: value for k, (_, value) in item_facts(catalog, item).items() if k in _KINDS}
