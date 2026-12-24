"""From the buyer's words to families, attributes and words we do not understand. Code only, no AI."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace
from functools import lru_cache
from itertools import product

from . import vocabulary as v
from .catalog import Catalog, Item
from .lexer import Token, number, tokens
from .normalize import LIST_NAMES, NOT_A_QUANTITY
from .vocabulary import ARBOR, BEARING_SIZES
from .slots import COARSE_PITCH, catalogue_value, kind_of, read_exact, read_loose, same_size

_KEEP_S = {"lens", "gas", "this", "less", "series", "axis", "always", "plus", "as", "is", "us", "ss", "glass", "previous"}
_SPECIAL_PLURAL = {"ties": "tie", "dies": "die", "lenses": "lens", "glasses": "glass", "gases": "gas", "discs": "disc", "zincs": "zinc"}
_LETTERS_FOR_TYPO = 5
_MAX_MEANINGS = 12
_TURNED = 3                                  # turned names come after real phrases and before single words
_CODE_NAMES = {"er70s": "mig_wire tig_rod", "uc": "pillow_block", "100r": "hydraulic_hose", "e60": "stick_electrode",
               "e70": "stick_electrode", "e80": "stick_electrode"}
# A second size on these is a second end. It is never "the same size again".
_FITTINGS = {"compression_elbow", "compression_tee", "compression_union", "compression_connector", "pipe_nipple", "jic_straight", "jic_elbow",
             "coupler_plug", "coupler_socket", "ball_valve", "hose_barb", "grease_fitting", "pipe_plug"}
_BARE_ELECTRODES = {7014, 7018, 7024}
_BEARING_OR_ELECTRODE = {6010, 6011, 6013}
ELECTRODES = _BARE_ELECTRODES | _BEARING_OR_ELECTRODE
_NEVER_A_HINT = {"non", "no", "not", "without", "poly"}   # "poly" may be polyethylene
_SIZE_KINDS = {"metric", "unc", "range", "awg", "grade", "pack", "hash"}
ADDS = {"with", "plus", "including", "without", "add"}
_NUMBER_WORDS = {"one", "two", "three", "four", "five", "six"}
_MULTIPLE = {("way",), ("piece",), ("part",), ("start",), ("hole",), ("bolt",)}


def singular(word: str) -> str:
    if word in _SPECIAL_PLURAL:
        return _SPECIAL_PLURAL[word]
    if word in _KEEP_S or len(word) < 4 or not word.endswith("s") or word.endswith(("ss", "us", "is")):
        return word
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith(("shes", "ches", "xes", "sses")):
        return word[:-2]
    return word[:-1]


def base_word(word: str) -> str:
    """'blts' -> 'bolt', 'washers' -> 'washer'."""
    if word in v.SHORT_FORMS:
        return v.SHORT_FORMS[word]
    one = singular(word)
    return v.SHORT_FORMS.get(one, one)


def _phrase(text: str) -> tuple[str, ...]:
    return tuple(base_word(w) for w in text.split())


@dataclass(frozen=True)
class Meaning:
    names: frozenset = frozenset()      # families this phrase names
    vague: frozenset = frozenset()      # families it may name; a person must confirm
    near: frozenset = frozenset()       # a product we do not stock, close to these families
    facts: tuple = ()                   # (("metal", "zinc"), ...)


def _build_phrases() -> dict[tuple, Meaning]:
    parts: dict[tuple, dict] = {}

    def add(phrase: str, slot: str, families):
        parts.setdefault(_phrase(phrase), {}).setdefault(slot, set()).update(families)

    for family, names in v.ALL_NAMES.items():
        for name in names.split("|"):
            add(name, "names", [family])
    for name, families in v.SHARED_NAMES.items():
        add(name, "names", families.split())
    for name, families in v.VAGUE_NAMES.items():
        add(name, "vague", families.split())
    for family, names in v.NOT_STOCKED.items():
        for name in names.split("|"):
            add(name, "near", [family])
    for name, facts in v.FACTS.items():
        add(name, "facts", facts.items())
    return {p: Meaning(frozenset(d.get("names", ())), frozenset(d.get("vague", ())), frozenset(d.get("near", ())),
                       tuple(sorted(d.get("facts", ())))) for p, d in parts.items()}


def _build_hints() -> dict[str, set]:
    """Single words that point to a family when they stand apart: 'washers, flat'."""
    hints: dict[str, set] = {}
    for family, names in v.FAMILY_NAMES.items():
        for word in names.replace("|", " ").split() + v.FAMILY_WORDS.get(family, "").split():
            if word not in _NEVER_A_HINT:
                hints.setdefault(base_word(word), set()).add(family)
    return hints


def _build_partners() -> dict[tuple[str, str], list[frozenset]]:
    """(family, word) -> the names of the family with this word. 'Cap' belongs to a hex bolt only in 'hex cap screw'.
    A regional name counts only as a whole: 'screw hose clamp' must not explain the screw in 'screw for a hose clamp'."""
    out: dict[tuple[str, str], list[frozenset]] = {}
    names = [(name, [family]) for family, text in v.FAMILY_NAMES.items() for name in text.split("|")]
    for name, families in names + [(name, text.split()) for name, text in v.SHARED_NAMES.items()]:
        phrase = _phrase(name)
        for family in families:
            for word in phrase:
                out.setdefault((family, word), []).append(frozenset(phrase))
    return out


PHRASES = _build_phrases()
LONGEST = max(len(p) for p in PHRASES)
HINTS = _build_hints()
PARTNERS = _build_partners()
ALWAYS = {(f, base_word(w)) for f, words in v.FAMILY_WORDS.items() for w in words.split()}
METAL_WORDS = {p[0] for p, m in PHRASES.items() if len(p) == 1 and "metal" in dict(m.facts)}
HARMLESS = {base_word(w) for w in v.HARMLESS}
MODIFIERS = {base_word(w) for w in v.PROPERTIES | v.CONDITIONS} - {base_word(w) for w in v.EVERYDAY_PROPERTIES}
TALK = {base_word(w) for w in v.TALK}
PROPERTIES = {base_word(w) for w in v.PROPERTIES}
UNIT_WORDS = {base_word(w) for w in v.UNIT_WORDS}
_TRADE = {w for p in PHRASES for w in p if w.isalpha()} | set(HINTS) | HARMLESS | PROPERTIES | UNIT_WORDS
_JOINED = {"".join(p[i:i + 2]): p[i:i + 2] for p, m in PHRASES.items() if m.names or m.near for i in range(len(p) - 1)}
KNOWN = _TRADE | TALK | {base_word(w) for w in v.NOT_A_TYPO}
_BY_LENGTH: dict[int, list[str]] = {}
for _w in sorted(_TRADE | set(v.SHORT_FORMS)):
    _BY_LENGTH.setdefault(len(_w), []).append(_w)


def one_edit_apart(a: str, b: str) -> bool:
    """One letter added, dropped, changed, or two neighbours swapped."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) > len(b):
        a, b = b, a
    i = next((k for k in range(len(a)) if a[k] != b[k]), len(a))
    if len(a) < len(b):
        return a[i:] == b[i + 1:]
    return a[i + 1:] == b[i + 1:] or (i + 1 < len(a) and a[i] == b[i + 1] and a[i + 1] == b[i] and a[i + 2:] == b[i + 2:])


def _consonants(word: str) -> str:
    """The first letter and all consonants, doubled letters once: 'bottle' -> 'btl'."""
    bare = word[0] + re.sub(r"[aeiou]", "", word[1:])
    return re.sub(r"(.)\1+", r"\1", bare)


def is_part_of(short: str, word: str) -> bool:
    letters = iter(word)
    return all(ch in letters for ch in short)


_BY_CONSONANTS: dict[str, set[str]] = {}
for _w in sorted(_TRADE):
    if _w.isalpha() and len(_w) > 2:
        _BY_CONSONANTS.setdefault(_consonants(_w), set()).add(_w)


def _look_alikes(word: str, cut: bool) -> set[str]:
    forms = {word, singular(word)} | ({word[:-1]} if word.endswith("s") else set())
    found: set[str] = set()
    if len(word) >= _LETTERS_FOR_TYPO:
        found |= {base_word(k) for form in {word, singular(word)} for n in (-1, 0, 1) for k in _BY_LENGTH.get(len(form) + n, ()) if one_edit_apart(form, k)}
    for form in forms:
        if len(form) > 1:
            found |= {k for k in _BY_CONSONANTS.get(_consonants(form), ()) if len(form) < len(k) and is_part_of(form, k)}
        if len(form) >= (3 if cut else 4):
            found |= {k for k in _TRADE if len(k) > len(form) and k.startswith(form)}
    return found - {word}


@lru_cache(maxsize=20000)
def possible_words(word: str, cut: bool = False) -> frozenset[str]:
    """The trade words this may stand for: one typing mistake, dropped vowels ('btls'), or a cut word ('anch.').
    Never for units or words with digits. A usual short form such as 'blt' keeps its other readings."""
    if not word.isalpha() or len(word) < 3 or word in UNIT_WORDS or base_word(word) in UNIT_WORDS:
        return frozenset()
    if word in v.SHORT_FORMS or singular(word) in v.SHORT_FORMS:
        return frozenset(_look_alikes(word, cut) | {base_word(word)})
    if not cut and base_word(word) in KNOWN:
        return frozenset()
    return frozenset(_look_alikes(word, cut))


@lru_cache(maxsize=20000)
def understand_word(word: str) -> tuple[str, bool]:
    """(base word, was it repaired). A word alone is repaired only when exactly one known word fits."""
    base = base_word(word)
    fits = possible_words(word) if len(word) > 3 and base not in KNOWN else ()
    if len(fits) != 1 or fits <= HARMLESS:
        return base, False
    return next(iter(fits)), True


@dataclass(frozen=True)
class Piece:
    """A phrase or a size, with everything it can mean."""
    text: str
    words: tuple[str, ...] = ()
    meaning: Meaning = Meaning()
    token: Token | None = None
    context: bool = False

    @property
    def facts(self) -> dict:
        return dict(self.meaning.facts)

    def hint_families(self) -> set:
        if self.token is not None and self.token.kind == "code" and re.fullmatch(r"[a-e]x?\d\d", self.token.value):
            return {"v_belt"}
        if self.token is not None and self.token.kind == "number" and self.token.value in _BEARING_OR_ELECTRODE:
            return {"stick_electrode", "ball_bearing"}
        found = [HINTS.get(w, set()) for w in self.words]
        return set.intersection(*found) if found else set()


def _token_word(tok: Token) -> str | None:
    if tok.kind == "word" or (tok.kind == "code" and (tok.value,) in PHRASES):
        return tok.value
    if tok.kind == "number" and tok.whole and tok.text in ("304", "316"):
        return tok.text
    return None


def _read_short_forms(toks: list[Token], repairs: list[tuple[str, str]]) -> list[str | None]:
    """The base word of every token. A short form that fits several words is read with the words around it."""
    raw = [_token_word(t) for t in toks]
    words = [None if r is None else understand_word(r)[0] for r in raw]
    line = {w for w in words if w}
    families = _families_of(words)
    for i, r in enumerate(raw):
        if r and understand_word(r)[1]:
            m = PHRASES.get((words[i],), Meaning())
            if m.names or m.facts or any(completes(f, words[i], line) for f in HINTS.get(words[i], ()) if not families or f in families):
                repairs.append((r, words[i]))
            else:
                words[i] = r                       # 'asked' is not 'masked': a repaired word must have a place in the line
    open_words = {i: sorted(possible_words(r, toks[i].cut), key=lambda w: (len(w), w)) for i, r in enumerate(raw)
                  if r and not understand_word(r)[1] and (toks[i].cut or words[i] not in KNOWN or words[i] != singular(r))}
    usual = {i for i in open_words if words[i] != singular(raw[i])}           # 'blt', 'hd': one meaning unless a name says otherwise
    open_words = {i: c for i, c in open_words.items() if 0 < len(c) <= _MAX_MEANINGS and (i in usual or not (words[i] in KNOWN and _stands_alone(words[i])))}
    for i in open_words:
        clear = i not in usual and len(raw[i].removesuffix("s")) <= 3 and \
            len(_families_of([w if k not in open_words else None for k, w in enumerate(words) if k != i])) == 1
        word = _in_a_name(i, words, open_words)
        if clear and not (toks[i].cut and word and PHRASES.get((word,), Meaning()).facts):
            continue                               # the product is clear without it, so three letters may mean something else
        if word == "" and i in usual:
            words[i] = raw[i]                      # 'glove disp' may be disposable gloves or a dispenser
        elif not word and i not in usual:
            word = _in_the_family(i, words, open_words, toks)
        if word and word != words[i]:
            repairs.append((raw[i], word))
            words[i] = word
    return words


def _stands_alone(word: str) -> bool:
    """'Bolts.' at the end of a sentence is a full word. 'Mask.' and 'wash.' may be cut."""
    m = PHRASES.get((word,), Meaning())
    return bool(m.names or m.facts) or word in HARMLESS or word in TALK or word in PROPERTIES


def _in_a_name(i: int, words: list, open_words: dict[int, list[str]]) -> str | None:
    """'flat wash.' is 'flat washer': the one meaning that makes a product name with its neighbours. "" when two do."""
    hits: dict[Meaning, list[str]] = {}
    longest = 0
    for start in range(max(0, i - 3), i + 1):
        for end in range(max(i + 1, start + 2), min(len(words), start + 4) + 1):
            choices = [open_words.get(k, [words[k]]) if k != i else open_words[i] for k in range(start, end)]
            if None in [c[0] for c in choices] or math.prod(map(len, choices)) > 400:
                continue
            for run in product(*choices):
                for phrase in (run, (*run[1:], run[0])):
                    m = PHRASES.get(phrase)
                    if m and (m.names or m.near or m.facts) and end - start >= longest:
                        if end - start > longest:
                            hits, longest = {}, end - start
                        hits.setdefault(Meaning(m.names, frozenset(), m.near, m.facts), []).append(run[i - start])
    if len(hits) > 1:
        return ""
    fits = next(iter(hits.values()), None)
    return fits and (words[i] if words[i] in fits else min(fits, key=lambda w: (len(w), w)))


def _in_the_family(i: int, words: list, open_words: dict[int, list[str]], toks: list[Token]) -> str | None:
    """'berings 6205-2RS': the other words leave one product, and only one meaning belongs to it."""
    choices = open_words[i]
    if any(w in PROPERTIES or w in TALK for w in choices):
        return None
    others = [w if k not in open_words else None for k, w in enumerate(words)]
    families = _families_of(others) or _families_by_details(others, toks)
    around = {w for w in others if w}
    fits = [w for w in choices if any(completes(f, w, around | {w}) for f in families)]
    named = [w for w in choices if PHRASES.get((w,), Meaning()).names]
    fits = fits or [w for w in named if not families]
    alone = [w for w in choices if w not in fits and _stands_alone(w)]
    return fits[0] if len(fits) == 1 and not alone else None


def _families_of(words: list) -> set[str]:
    """Families named by the words that are already clear."""
    left: set[str] | None = None
    for n in range(LONGEST, 0, -1):
        for i in range(len(words) - n + 1):
            m = PHRASES.get(tuple(words[i:i + n])) if None not in words[i:i + n] else None
            if m and m.names:
                left = set(m.names) if left is None else (left & m.names or left)
        if left:
            break
    return left or set()


def _families_by_details(words: list, toks: list[Token]) -> set[str]:
    number = any(t.kind == "number" and t.whole and t.unit is None and t.value in BEARING_SIZES for t in toks)
    return {"ball_bearing"} if number and any(w and "seal" in dict(PHRASES.get((w,), Meaning()).facts) for w in words) else set()


def completes(family: str, word: str, words: set[str]) -> bool:
    """The word makes a name of this family together with other words of the line."""
    return (family, word) in ALWAYS or word not in _NEVER_A_HINT and any(p <= words for p in PARTNERS.get((family, word), ()))


def _joined_by_for(words: list[str | None]) -> list[tuple]:
    """'Blades for reciprocating saw' and 'tip of MIG gun' are named by both sides: 'reciprocating saw blade'."""
    found = []
    for c, w in enumerate(words):
        if w not in ("for", "of"):
            continue
        for left in range(1, 4):
            for right in range(1, 5):
                a, b = words[max(0, c - left):c], words[c + 1:c + 1 + right]
                if len(a) < left or len(b) < right or None in a or None in b:
                    continue
                m = PHRASES.get((*b, *a))
                if m and (m.names or m.near):
                    found.append((-(left + right), _TURNED, c - left, left + right + 1, Meaning(names=m.names, near=m.near)))
    return found


def _split_joined(toks: list[Token]) -> list[Token]:
    """'Splitlock' is 'split lock' and 'flatwasher' is 'flat washer': known words written as one."""
    out = []
    for t in toks:
        parts = _JOINED.get(singular(t.value)) if t.kind == "word" and base_word(t.value) not in KNOWN else None
        out += [replace(t, text=p, value=p, comma=t.comma and k == len(parts) - 1) for k, p in enumerate(parts)] if parts else [t]
    return out


def _read_literally(toks: list[Token]) -> list[str | None]:
    """Text outside the item is not repaired: 'Rgds' is not 'rigid'. Only a long misspelled property still counts."""
    out = []
    for t in toks:
        raw = _token_word(t)
        word, repaired = understand_word(raw) if raw else (None, False)
        is_property = repaired and len(raw) > 6 and bool(PHRASES.get((word,), Meaning()).facts)
        out.append(word if raw is None or not repaired or is_property else base_word(raw))
    return out


def _pieces(toks: list[Token], repairs: list[tuple[str, str]], literal: bool = False) -> list[Piece]:
    """Longest phrases first, so 'lag bolt' is found before 'bolt'."""
    toks = _split_joined(toks)
    words = _read_literally(toks) if literal else _read_short_forms(toks, repairs)
    found = []
    for i in range(len(words)):
        for n in range(1, LONGEST + 1):
            run = words[i:i + n]
            if len(run) < n or None in run:
                break
            meaning = PHRASES.get(tuple(run))
            if meaning:
                rank = 0 if meaning.names or meaning.facts else 1 if meaning.near else 2
                found.append((-n, rank, i, n, meaning))
                continue
            turned = PHRASES.get((*run[1:], run[0])) if n > 1 else None      # 'clamp, hose' is 'hose clamp'
            if turned and (turned.names or turned.near):
                found.append((-n if n > 2 and toks[i].comma and turned.names else -1.5, _TURNED, i, n, Meaning(names=turned.names, near=turned.near)))
    found += _joined_by_for(words)
    taken: dict[int, tuple[int, Meaning]] = {}
    used: set[int] = set()
    for _, _, i, n, meaning in sorted(found, key=lambda f: f[:4]):
        if used.isdisjoint(range(i, i + n)):
            used.update(range(i, i + n))
            taken[i] = (n, meaning)
    out: list[Piece] = []
    i = 0
    while i < len(toks):
        n, meaning = taken.get(i, (1, Meaning()))
        group = toks[i:i + n]
        tok = toks[i] if words[i] is None or toks[i].kind == "number" else None
        out.append(Piece(" ".join(t.text for t in group), tuple(w for w in words[i:i + n] if w), _code_meaning(tok, meaning), tok,
                         toks[i].context))
        i += n
    return out


@lru_cache(maxsize=1)
def sub_phrases() -> frozenset[tuple[str, ...]]:
    """Every run of two or more words inside a name of ours: 'split lock' in 'split lock washer'."""
    return frozenset(p[i:j] for p, m in PHRASES.items() if m.names for i in range(len(p)) for j in range(i + 2, len(p) + 1))


def pieces_of(text: str) -> list[Piece]:
    """The phrases, sizes, units and pack sizes of a text, in their order."""
    return _pieces(tokens(text), [])


def _code_meaning(tok: Token | None, meaning: Meaning) -> Meaning:
    if tok is None:
        return meaning
    if tok.kind == "code":
        for start, families in _CODE_NAMES.items():
            if tok.value.startswith(start):
                return Meaning(names=frozenset(families.split()))
    if tok.kind == "number" and tok.whole and tok.unit is None and tok.value in _BARE_ELECTRODES:
        return Meaning(names=frozenset(["stick_electrode"]))
    return meaning


@dataclass(frozen=True)
class Written:
    """What the buyer wrote for one attribute. More than one value means the text contradicts itself."""
    text: str
    values: tuple
    decimals: int = 0
    context: bool = False


@dataclass
class Reading:
    """The words, read as one family."""
    family: str
    written: dict[str, Written] = field(default_factory=dict)
    conflicts: list[tuple[str, str, str]] = field(default_factory=list)   # (kind, buyer's words, what ours is)
    unknown: list[str] = field(default_factory=list)
    material_written: bool = False
    assumed: list[str] = field(default_factory=list)     # standard details our own description does not give


@dataclass
class Parse:
    text: str
    pieces: list[Piece]
    families: list[str]
    named: str                       # "named", "vague", "not_stocked" or "none"
    near: list[str]
    outside: list[str]               # words that do not belong to any product that is left
    repairs: list[tuple[str, str]]
    packs: list[Token]
    units: list[str]

    def word_set(self) -> set[str]:
        return {w for p in self.pieces for w in p.words}


_TITLE_NUMBER = re.compile(r"\bno\b\.?(?=\s*(?:\||$|of\b|\s\s))|\bno\.", re.I)      # the column "No." is not a refusal


def _says_something(text: str) -> bool:
    return any(p.facts or p.meaning.names or p.meaning.near or stops_a_line(p, []) for p in _pieces(tokens(text), [], literal=True))


def clean_heading(text: str) -> str:
    """A text outside the item, without order numbers, dates, prices and list names such as 'group A'."""
    text = LIST_NAMES.sub(" ; ", re.sub(r"(?i)\b[a-z]/[a-z]\b", " ", text))
    text = _TITLE_NUMBER.sub(" number ", text) if len(re.split(r"\||\s{2,}", text.strip())) > 1 else text
    for pattern in NOT_A_QUANTITY:
        text = pattern.sub(lambda m: m[0] if _says_something(m[0]) else " ; ", text)
    return text


def stops_a_line(p: Piece, after: list[Piece]) -> bool:
    """True for a word outside the item text that is known to change a product: a property we do not record, a size, a
    refusal of what follows, an added part, 'three way'. Any other word there is only read by a person (contract point 24)."""
    if p.facts or (p.token is not None and (p.token.kind in _SIZE_KINDS or (p.token.kind == "number" and p.token.unit is not None))):
        return True
    names_something = any(q.facts or q.meaning.names or q.meaning.near or any(w in MODIFIERS for w in q.words) for q in after[:4])
    for w in p.words:
        if w in MODIFIERS or (w in _NEVER_A_HINT and names_something) or (w in _NUMBER_WORDS and after and after[0].words[:1] in _MULTIPLE):
            return True
        if w in ADDS and after and after[0].words and (after[0].meaning != Meaning() or after[0].words[0] not in HARMLESS | TALK):
            return True
    return False


_SMALL_TALK = re.compile(r"\bwhatever you (?:usually |normally |typically )?(?:have|carry|stock)\b(?: (?:on the shelf|in stock))?|"
                         r"\b(?:we are |we're )?(?:almost |nearly |completely )?(?:out of|running (?:low on|out of)|low on)\b", re.I)


def _without_small_talk(text: str) -> str:
    """'We are out of:' and 'whatever you usually have on the shelf' say nothing about the item."""
    return _SMALL_TALK.sub(" ", text)


def parse(text: str, context: str | None = None, literal: bool = False) -> Parse:
    repairs: list[tuple[str, str]] = []
    pieces = _pieces(tokens(_without_small_talk(text)), repairs, literal)
    if context:
        pieces += _pieces(tokens(_without_small_talk(clean_heading(context)), context=True), repairs, literal=True)
    packs = [p.token for p in pieces if p.token and p.token.kind == "pack"]
    units = [p.words[0] for p in pieces if len(p.words) == 1 and p.words[0] in UNIT_WORDS and p.meaning == Meaning() and
             not (p.context and v.UNIT_CODES[p.words[0]] == "EA")]
    pieces = [p for p in pieces if not (p.token and p.token.kind == "pack")]
    families, named, near, outside = _find_families(pieces)
    return Parse(text, pieces, families, named, near, outside, repairs, packs, units)


def _find_families(pieces: list[Piece]):
    outside: list[str] = []
    named = _narrow([p for p in pieces if p.meaning.names], lambda p: p.meaning.names, outside)
    status = "named"
    foreign = [p for p in pieces if p.meaning.near and not p.meaning.names and not p.context]
    if named is None and foreign:
        return [], "not_stocked", sorted(set().union(*(p.meaning.near for p in foreign))), []
    if named is None and not any(p.meaning.vague for p in pieces):
        named = _named_by_its_details(pieces)
    if named is None:
        named = _narrow([p for p in pieces if p.meaning.vague], lambda p: p.meaning.vague, outside)
        status = "vague" if named else "none"
        if named == {"silicone_sealant"} and any("color" in p.facts for p in pieces):
            status = "named"                                 # 'clear silicone'
    outside += [p.text for p in foreign if not named or not named & p.hint_families()]
    if named is None:
        return [], "none", [], outside
    hinting = [p for p in pieces if (p.words or p.token) and not p.meaning.names and not p.meaning.vague and not p.meaning.near]
    hinting += [p for p in pieces if p.meaning.vague and status == "named"]
    confirmed = False
    line_words = {w for p in pieces for w in p.words}
    for p in hinting:
        both = named & (_turned_round(p, pieces) or p.hint_families())
        if both and not p.meaning.facts:
            named = both
        confirmed = confirmed or (len(both) == 1 and any(completes(f, w, line_words) for f in both for w in p.words) or p.token is not None and len(both) == 1)
    variant = any(_is_a_variant(p, f, line_words) for p in pieces for f in named)
    if status == "vague" and confirmed and len(named) == 1 and not variant:
        status = "named"
    return sorted(named), status, [], outside


def _is_a_variant(p: Piece, family: str, words: set[str]) -> bool:
    """'Tap bolt' is not just any hex bolt. 'Chop saw' together with 'wheel' is our chop saw wheel."""
    return family in p.meaning.vague and len(p.words) > 1 and not all(completes(family, w, words) for w in p.words)


def _named_by_its_details(pieces: list[Piece]) -> set | None:
    """'Hex M6x20' is a hex bolt: nothing else hexagonal has a length. '6204-2RS' is a ball bearing."""
    toks = [p.token for p in pieces]
    for tok, after in zip(toks, toks[1:]):
        if tok and tok.kind == "metric" and tok.first and after and after.kind == "number" and any(p.words == ("hex",) for p in pieces):
            return {"hex_bolt"}
    numbers = [t for t in toks if t and t.kind == "number" and t.whole and t.unit is None and t.value in BEARING_SIZES]
    return {"ball_bearing"} if numbers and any("seal" in p.facts for p in pieces) else None


def _turned_round(p: Piece, pieces: list[Piece]) -> set:
    """'nuts (hex)' and 'nuts, hex' are 'hex nuts'."""
    found = [PHRASES.get((*p.words, *q.words), Meaning()).names for q in pieces if p.words and q.words and q is not p]
    return set().union(*found)


def _narrow(pieces: list[Piece], families_of, outside: list[str]):
    """Families that fit all the names. A name that fits none of them is reported, never dropped.
    Names that can also be a plain property ('silicone o-ring') are looked at last."""
    left = None
    for p in sorted(pieces, key=lambda p: (p.context, bool(p.meaning.facts))):
        families = set(families_of(p))
        if left is None:
            left = families
        elif left & families:
            left &= families
        elif not p.context and not p.meaning.facts and not left & p.hint_families():
            outside.append(p.text)
    return left


def fact_kind(family: str, attribute: str) -> str | None:
    return v.FACT_ATTRIBUTES_BY_FAMILY.get((family, attribute)) or v.FACT_ATTRIBUTES.get(attribute)


def _fact_attributes(catalog: Catalog, family: str) -> dict[str, str]:
    """{"metal": "finish"} for a hex bolt."""
    return {fact_kind(family, a): a for a in catalog.families[family]["attributes"]
            if fact_kind(family, a) and (kind_of(family, a) == "fact" or (family, a) in v.FACT_ATTRIBUTES_BY_FAMILY)}


def compare_fact(kind: str, written: str, ours: str) -> str:
    """'agree', 'disagree' or 'unsure'."""
    if written == ours or (kind == "metal" and written == "stainless" and ours == "stainless A2"):
        return "agree"
    return "unsure" if (kind, written, ours) in v.UNSURE_PAIRS else "disagree"


def read_as(catalog: Catalog, parsed: Parse, family: str) -> Reading:
    """Every piece must be explained by this family, or it is listed as unknown."""
    reading = Reading(family, unknown=list(parsed.outside))
    facts: dict[str, list[tuple[str, str, bool]]] = {}
    sizes: list[Piece] = []
    line = [w for p in parsed.pieces for w in p.words]
    apart = _parts_for_it(parsed, family)
    for i, p in enumerate(parsed.pieces):
        if i in apart:
            reading.unknown.append(p.text)
        elif p.context and not p.facts and family not in p.meaning.names and (p.token is None or not stops_a_line(p, [])):
            continue                                   # judged as a text outside the line, see remarks.py
        elif p.token is not None and p.token.kind != "other" and not _is_fact_number(catalog, family, p):
            sizes.append(p)
        elif not _read_words(catalog, family, p, reading, facts, line):
            reading.unknown.append(p.text)
    reading.material_written = bool(METAL_WORDS & parsed.word_set())
    held = facts.pop("hold", [])
    colors = {value for value, _, _ in facts.get("color", [])}
    reading.unknown += [text for value, text, _ in held if colors != {value}]     # 'high strength' agrees with red only
    for kind, found in facts.items():
        _settle_facts(catalog, family, kind, found, reading)
    _place_sizes(catalog, family, sizes, reading, facts)
    reading.unknown += [p.text for p in parsed.pieces if family in p.meaning.vague and not p.meaning.names and (parsed.named == "vague" or _is_a_variant(p, family, parsed.word_set()))]
    return reading


def _parts_for_it(parsed: Parse, family: str) -> set[int]:
    """'Screw for hose clamp' asks for a screw: a loose product word before 'for' or 'of' is not part of the name after it."""
    found = set()
    for i, p in enumerate(parsed.pieces[1:-1], 1):
        before, after = parsed.pieces[i - 1], parsed.pieces[i + 1:]
        if p.words in (("for",), ("of",)) and before.words and set(before.words) & set(HINTS) - UNIT_WORDS and not before.meaning.facts and family not in before.meaning.names and \
                any(family in a.meaning.names for a in after):
            found.add(i - 1)
    return found


def _is_fact_number(catalog: Catalog, family: str, p: Piece) -> bool:
    return bool(p.facts) and "metal" in _fact_attributes(catalog, family)


def usable_facts(catalog: Catalog, family: str, meaning: Meaning) -> list[tuple[str, str]]:
    """The facts of a phrase that say something about this family."""
    known = _fact_attributes(catalog, family).keys() | v.FAMILY_FACTS.get(family, {}).keys() | ({"hold"} if family == "thread_locker" else set())
    usable = [(k, val) for k, val in meaning.facts if k in known]
    if len(meaning.facts) > 1 and "finish" not in catalog.families[family]["attributes"]:
        usable = [(k, val) for k, val in usable if k != "metal"]         # "black" is a finish on a bolt, a colour on a tape
    return usable


def item_facts(catalog: Catalog, item: Item) -> dict[str, tuple[str | None, str]]:
    """{"metal": ("finish", "zinc")}: what we know about the item, and which attribute says it."""
    known = {kind: (None, value) for kind, value in v.FAMILY_FACTS.get(item.family, {}).items()}
    return known | {kind: (a, item.attributes[a]) for kind, a in _fact_attributes(catalog, item.family).items() if a in item.attributes}


def _read_words(catalog, family, p: Piece, reading: Reading, facts: dict, line: list[str]) -> bool:
    m, words = p.meaning, set(line)
    if family in m.names or (family in m.vague and p.words):
        return True
    usable = usable_facts(catalog, family, m)
    for kind, value in usable:
        facts.setdefault(kind, []).append((value, p.text, p.context))
    if usable:
        return True
    if not p.words or p.text in reading.unknown:
        return p.text in reading.unknown
    if m.near or m.names:
        return p.context or all(completes(family, w, words) for w in p.words)      # a heading that does not fit is already in `outside`
    return all((completes(family, w, words) and (line.count(w) < 2 or (family, w) in ALWAYS)) or w in HARMLESS or w in UNIT_WORDS for w in p.words)


def _settle_facts(catalog, family, kind, found, reading: Reading) -> None:
    attribute = _fact_attributes(catalog, family).get(kind)
    ours = catalog.families[family]["attributes"][attribute]["values"] if attribute else [v.FAMILY_FACTS[family][kind]]
    own = [f for f in found if not f[2]] or found
    values = _without_general(dict.fromkeys(f[0] for f in own))
    from_context = _without_general(dict.fromkeys(f[0] for f in found if f[2]))
    text = " ".join(dict.fromkeys(f[1] for f in own))
    answers = {o: {compare_fact(kind, w, o) for w in values} for o in ours}
    if values == ["steel"] and all(a == {"unsure"} for a in answers.values()):
        reading.unknown.append(text)
        return
    other = [c for c in from_context if c not in values and all(compare_fact(kind, c, w) == compare_fact(kind, w, c) == "disagree" for w in values)]
    if values == ["steel"] and any(compare_fact(kind, c, o) != "agree" for c in from_context if c != "steel" for o in ours):
        other = other or [c for c in from_context if c != "steel"]          # 'steel' in the line, 'all stainless' above it
    if len(values) > 1 or other:
        reading.unknown += [f[1] for f in found]
    if not attribute:
        if all(a == {"disagree"} for a in answers.values()):
            reading.conflicts.append((kind, text, ours[0]))
        elif any("agree" not in a for a in answers.values()):
            reading.unknown.append(text)
        return
    if not any("agree" in a for a in answers.values()) and any("unsure" in a for a in answers.values()):
        reading.unknown.append(text)
    reading.written[attribute] = Written(text, tuple(dict.fromkeys(values + other)), context=own[0][2])


def _without_general(values) -> list[str]:
    """'stainless 316' is 316. 'zinc plated steel' is zinc."""
    values = list(values)
    if any(x.startswith("stainless ") for x in values):
        values = [x for x in values if x != "stainless"]
    return [x for x in values if x != "steel"] if len(values) > 1 else values


def _place_sizes(catalog, family, sizes: list[Piece], reading: Reading, facts: dict) -> None:
    attributes = [a for a in catalog.families[family]["attributes"] if kind_of(family, a) not in ("fact", "pack") and a not in
                  _fact_attributes(catalog, family).values()]
    left = []
    thread: Token | None = None
    for p in sizes:
        tok = p.token
        if tok.kind == "metric":
            thread = tok
        elif thread and _is_pitch(tok, thread):
            _place_pitch(family, attributes, p, thread, reading)
            continue
        if _is_arbor(family, tok):
            reading.assumed.append(f"{p.text}: the usual arbor hole for this wheel. Our description does not give it.")
        elif not _place(family, attributes, p, reading, read_exact):
            left.append(p)
        elif tok.tag in ("npt", "mnpt") and "NPT" not in catalog.by_family[family][0].description:
            reading.assumed.append(f"{p.text}: the usual thread for this item. Our description does not give it.")
    for p in _without_standard_sizes(family, left, reading):
        if p.token.kind == "number" and _angle(catalog, family, p, reading):
            continue
        if p.token.tag in ("id", "od", "npt", "mnpt", "arbor", "long", "wide", "thick", "stud", "pitch") or \
                not _place(family, attributes, p, reading, read_loose, stop_at_first=p.token.first and p.token.unit is None):
            reading.unknown.append(p.text)
    if "width" in attributes and "length" in attributes or "thickness" in attributes:
        _order_by_size(reading, attributes)


def _is_arbor(family: str, tok: Token) -> bool:
    return (tok.kind == "number" and family in ARBOR and tok.value == number(ARBOR[family]) and tok.unit in (None, "in")
            and (tok.tag == "arbor" or (tok.tag is None and family != "chop_saw_wheel")))


def _without_standard_sizes(family: str, left: list[Piece], reading: Reading) -> list[Piece]:
    """'6204 20 mm bore' and '3/8 JIC -6' say the same size twice."""
    values = tuple(p.token.value for p in left if p.token.kind == "number" and p.token.unit in (None, "mm"))
    written = reading.written.get("number")
    if family == "ball_bearing" and written and written.values[0][0] == "bearing" and len(values) == len(left):
        size = BEARING_SIZES.get(int(written.values[0][1]))
        if size and (values == size or (values == size[:1] and left[0].token.tag == "id")):
            return []
    dash = reading.written.get("dash")
    if family in ("jic_straight", "jic_elbow") and dash:
        return [p for p in left if not (p.token.unit in (None, "in") and p.token.tag == "jic" and p.token.value * 16 == dash.values[0][1])]
    return left


def _place(family, attributes, p: Piece, reading: Reading, read, stop_at_first: bool = False) -> bool:
    for attribute in attributes:
        value = read(family, attribute, p.token)
        have = reading.written.get(attribute)
        if value is None:
            if stop_at_first and have is None and read is read_loose:
                return False
            continue
        if have is None:
            reading.written[attribute] = Written(p.text, (value,), p.token.decimals, p.context)
            return True
        if value in have.values and (p.context or have.context or not (p.token.chained or family in _FITTINGS)):
            return True
        if read is read_exact:
            reading.unknown.append(p.text)
            if not p.context:
                reading.written[attribute] = Written(f"{have.text} {p.text}", have.values + (value,), context=have.context)
            return True
    return False


def _is_pitch(tok: Token, thread: Token) -> bool:
    return tok.kind == "number" and (tok.tag == "pitch" or (tok.unit in (None, "mm") and tok.value < 4 and tok.tag is None))


def _place_pitch(family, attributes, p: Piece, thread: Token, reading: Reading) -> None:
    if "pitch" in attributes:
        reading.written["pitch"] = Written(p.text, (("pitch", p.token.value),))
    elif COARSE_PITCH.get(int(thread.value)) != p.token.value:
        reading.unknown.append(p.text)


def _angle(catalog, family, p: Piece, reading: Reading) -> bool:
    """A bare 90 or 45 next to an elbow or a grease fitting."""
    if not (p.token.whole and p.token.unit is None and not p.token.chained and p.token.value in (45, 90)):
        return False
    written = f"{p.token.value} deg"
    ours = v.FAMILY_FACTS.get(family, {}).get("angle")
    if ours:
        if ours != written:
            reading.conflicts.append(("angle", p.text, ours))
        return True
    if "angle" in catalog.families[family]["attributes"] and "angle" not in reading.written:
        reading.written["angle"] = Written(p.text, (written,))
        return True
    return False


def _order_by_size(reading: Reading, attributes) -> None:
    """A belt is 3 x 21 or 21 x 3, a wheel 4-1/2 x .045 or .045 x 4-1/2: the same thing."""
    small, big = ("width", "length") if "width" in attributes else ("thickness", "size")
    a, b = reading.written.get(small), reading.written.get(big)
    if a and b and a.values[0][0] == b.values[0][0] == "in" and a.values[0][1] > b.values[0][1]:
        reading.written[small], reading.written[big] = b, a


def compare_item(catalog: Catalog, reading: Reading, item: Item) -> dict[str, str]:
    """attribute -> 'agree', 'disagree', 'unsure' or 'not_written' for one item of the family."""
    out = {}
    for attribute, ours in item.attributes.items():
        written = reading.written.get(attribute)
        if written is None:
            out[attribute] = "not_written"
            continue
        kind = fact_kind(item.family, attribute)
        if isinstance(written.values[0], str):
            answers = {compare_fact(kind, w, ours) for w in written.values}
        else:
            value = catalogue_value(item.family, attribute, ours)
            answers = {"agree" if same_size(w, value, written.decimals) else "disagree" for w in written.values}
        out[attribute] = next(a for a in ("agree", "unsure", "disagree") if a in answers)
    return out
