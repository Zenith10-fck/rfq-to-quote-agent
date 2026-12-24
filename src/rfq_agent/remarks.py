"""Texts outside the lines (contract points 15, 23 and 24).

A property, a refusal or a unit in such a text is checked against every line that was about to be matched. Anything
else that is not clearly harmless is only shown to a person: it never touches a line.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace

from .amounts import marks_in
from .catalog import Catalog, Item
from .normalize import words_of
from .vocabulary import CATEGORIES, EVERYDAY_PROPERTIES, EVERYDAY_THINGS, TABLE_WORDS, UNIT_CODES
from .words import ADDS, HARMLESS, KNOWN, MODIFIERS, PROPERTIES, TALK, Meaning, base_word, clean_heading, compare_fact, item_facts, parse, stops_a_line, usable_facts

_NEGATIONS = {"not", "no", "non", "never", "without", "nothing", "none", "avoid", "cannot"}
_EXCEPT = re.compile(r"\b(?:except|excluding|other than|apart from|but not)\b", re.I)
_NO_ORDER_YET = re.compile(r"\b(?:is |are |but )?(?:not (?:yet )?(?:an?|any) |no (?:yet )?)(?:firm |purchase |binding )*(?:orders?|commitment|po)\b(?: (?:yet|to buy))?", re.I)
# "Zinc is a no go", "zinc will not work here".
_UNWANTED = re.compile(r"\bno[- ]go\b|(?<!no )\b(?:problems?|trouble)\b|\bfail(?:s|ed|ure|ing)?\b|\b(?:will|does|would|did)(?: not|n'?t) (?:work|do|last|hold)\b|\bwon'?t (?:work|do|last|hold)\b|"
                       r"\b(?:banned|forbidden|unsuitable)\b|\b(?:no|not) (?:good|use)\b", re.I)
_CLAUSE = re.compile(r"[,;:!?\u2013\u2014]|\.(?=\s|$)|(?<=\s)-+(?=\s)|\b(?:but|because|since|although|though)\b", re.I)
_ONLY = re.compile(r"\b(?:nothing|none|no \w+|not anything) (?:but|except|other than)\b", re.I)
# "Stainless instead of zinc" and "change zinc to stainless" both refuse zinc.
_INSTEAD = re.compile(r"\b(?:instead of|rather than|better than|in place of)\b", re.I)
_CHANGE = re.compile(r"\b(?:swap|change|switch|replace|exchange)\s+(.{2,25}?)\s+(?:for|to|with|by|into)\s+", re.I)
_PUT_OFF = re.compile(r"\b(?:can wait|later|elsewhere|already|enough|on hold|hold|ignore|off the list|no need|postpone\w*|not now|for now|not needed|not (?:for|about))\b", re.I)
_REFUSAL = re.compile(r"\b(?:cancel\w*|(?<!not )(?<!n't )forget|leave out|leave off|skip|drop|remove|delete|scratch|strike|omit|hold off on|disregard|"
                      r"(?:do not|don't|dont|no longer|not) (?:\w+ )?(?:need|want|quote|send|require|order|include|price)\w*|no longer|no need for|not required)\b", re.I)
# A request that may be taken back is never left to the AI alone.
_TAKEN_BACK = re.compile(r"\b(?:cancel\w*|forget|skip|disregard|drop (?:it|that|this|them)|scratch (?:it|that|this)|ignore|example|wrong|elsewhere|have enough|changed? our mind)\b", re.I)
# It tells how sizes, numbers or items are to be understood, or what they are for.
_HOW_TO_READ = re.compile(
    r"\b(?:fine|coarse) (?:pitch|threads?)\b|\b(?:half|double|twice|part|triple) (?:of )?(?:the |all |these |those )*(?:quantit\w+|amounts?|numbers)\b|"
    r"\b(?:sizes?|dimensions?|lengths?|diameters?|measures|measurements?|threads?)\b.{0,20}\b(?:in|are|is)\b.{0,20}\b(?:inch\w*|mm|cm|metric|imperial|millimet\w+|feet|short\w*|long\w*|small\w*|large\w*|big\w*)\b|"
    r"\bfor (?:\w+ ){0,3}(?:temperatures?|food|drinking|marine|outdoors?|offshore|oxygen|steam|acids?|chemicals?|medical|explosive|hazardous|corrosive|salt ?water|freezers?|cold storage)\b|"
    r"\b(?:same|previous|last|old|earlier|usual|former)\b (?:(?:order|time|quote|year|month|batch|delivery)(?:'?s)? )?"
    r"(?:sizes?|items?|parts?|materials?|finish\w*|colou?rs?|brands?|types?|grades?|quantit\w+|quality|specs?|specifications?|ones?|goods|products?|makes?)\b|"
    r"\b(?:long|short|large|small|thick|thin|wide|big|heavy|light|left|right|double|loose)(?:er|est)? (?:ones?|versions?|types?|kinds?|sizes?|models?)\b", re.I)
_EVERY_LINE = re.compile(r"\b(?:everything|all|whole|entire|these|them|items|lines)\b", re.I)
_AMOUNTS = re.compile(r"\b(?:quantit\w+|qtys?|all|prices?|pricing|counts?|amounts?|numbers|everything|per)\b", re.I)
_PER_MANY = re.compile(r"\bper (?:\d|c\b|m\b|hundred|thousand)|\b(?:multiply|triple)\b|\bdouble (?!check)|\b(?:\d+|two|three|four|five|six|eight|ten) ?times (?:the|this|that|these|those|as|all|over)\b|\btwice (?:the|this|that|these|those|as)\b|"
                       r"\b(?:list|orders?|quantit\w+|amounts?|everything|all|each|it|them|these|those|items?) (?:\w+ ){0,2}(?:\d+|two|three|four|five|six|ten) times\b|\bx ?\d+ |\bx ?\d{2,}|(?<!\w)/ ?\d{2,4}\b|\bof \d{2,}", re.I)
_A_NAME = re.compile(r"(?:\b(?i:mr|mrs|ms|attn|attention|ask for|ask|call|contact|tell|from|cc|with)\b\.?:? +(?:[A-Z][a-z]+ +)?(?:Gray|Grey|Green|Brown|White|Black|Silver|Amber|Red|Blue|Tan|Small|Large)\b)"
                     r"|\b(?:Gray|Grey|Green|Brown|White|Black|Silver|Amber|Red|Blue) (?!Tape|Gloves?|Lens|Glasses|Paint|Hats?|Ties)[A-Z][a-z]+")
# Things that are not on a price request. "Stainless tanks" and "the green gate" say nothing about a line.
_OTHER_THINGS = set("""shop tank gate door building truck house street road sink kitchen equipment railing work works company plant boat trailer sign button light
line area room wall floor roof fence vessel structure tower bridge entrance dock office bin rack shelf container file folder team page box sheet""".split())
_UNLESS = re.compile(r"\bunless\b|\botherwise\b|\bdefault\b", re.I)
_ASKS = re.compile(r"\b(?:all|everything|every|each|both|only|must|please|pls|plz|need|want|prefer|should|no|not|nothing|without|cannot|won|ps|unless|except|"
                   r"have to|has to|make sure|instead|these|those|parts?|items?)\b", re.I)
_SMALL_TALK = re.compile(r"\b(?:is|are|be|not|isn't|all|make|anything|something|everything|crystal|loud and) clear\b|\bclear (?:up|on|about|by|with)\b|"
                         r"\b(?:large|small|big|open|medium|blanket) (?:order|job|project|quantity|quantities|qty|volume|run|batch|account|company|shop|po)s?\b|"
                         r"\bblack friday\b|\bgreen light\b|\bred tape\b|\bopen (?:until|from|to|on|for|monday|24)\b|\bopen\?|\bcut[- ]off\b|\bstraight away\b|"
                         r"\bin the red\b|\bwhite paper\b|\bnatural gas\b", re.I)
# Requests for something the catalogue does not record. They can concern every line.
_SPECIAL = re.compile(r"\b(?:rohs|reach compliant|din|iso(?! ?9001)|astm|asme|fda|food[- ](?:grade|safe)|kevlar|insulated|waterproof|flame|fire ?proof|hardened|"
                      r"(?<!zinc )(?<!nitrile )(?:plated|coated|uncoated)|alloy|domestic|made in|usa|oem|genuine|sterile|reinforced|(?:left|right)[- ]hand|"
                      r"fine thread|metric|imperial|(?:grade|class|gr\.?) ?\d+|marine|heavy[- ]duty|fully threaded|imported|"
                      r"same (?:finish|material|colou?r|size|grade|type|brand|quality|thing|items?))\b", re.I)
_MANY = re.compile(r"\b(?:hundreds?|thousands?|kgs?|kilos?|kilograms?|grams?|tonnes?|tons?)\b|\(\s*\d+\s*'?s\b|\bx ?\d{2,}\b", re.I)
_NOT_ALONE_A_UNIT = {"each", "nos", "off", "set", "kit", "sheet", "bottle", "can", "tube", "strip", "tin", "jar", "tray", "coil", "case", "gal", "bucket"}
# Beside an item these words mean another item.
_POINTER = re.compile(r"\b(?:same|ditto|idem|last time|as (?:above|before|usual|discussed|agreed|last))\b", re.I)
_VERB = re.compile(r"\b(?:is|are|am|was|were|will|be|been|has|have|had|do|does|did|can|could|may|would|please|send|call|let|need|want)\b", re.I)
_NO_SUBSTITUTES = re.compile(r"\bno (?:substitut\w+|alternatives?|equivalents?|replacements?)\b", re.I)
# Known from the catalogue or from its neighbours, but everyday words in a mail. Alone they are no reason to stop a reader.
_ARTICLES = {("the",), ("a",), ("an",), ("of",)}
_EVERYDAY = {base_word(w) for w in EVERYDAY_PROPERTIES | EVERYDAY_THINGS | set("long left right double half wide thick loose".split())}
# Harmless in a sentence, but beside an item they point to something else.
_POINTS = {base_word(w) for w in "same again previous usual other another see last next only unless as like brand equivalent preferred prefer used must".split()}
_SHORT = 4                                  # so few words are a heading, not a sentence
# "Zinc for all of these" is a finish: it says nothing about a brass nipple, which has no finish.
_PLATINGS, _NOT_PLATED = {"zinc", "black oxide", "galvanized"}, {"brass", "aluminum"}
_CERTAIN = {"metal", "rubber", "seal"}      # these words are hardly ever small talk


@dataclass(frozen=True)
class Remark:
    text: str
    meanings: tuple[tuple[Meaning, bool], ...]       # (words, is it a refusal such as "no zinc")
    families: frozenset[str] | None = None           # None: every family
    spared: frozenset[str] = frozenset()             # "all stainless except the washers"
    unless_written: bool = False
    stops: bool = False                              # "cancel the washers"
    units: frozenset[str] = frozenset()              # "quantities are in boxes"


def read_remark(text: str, signature: bool = False, heading: bool = False, full: str | None = None, attached: bool = False) -> Remark | None:
    """None when the text names no property, refusal or unit that can concern a line. In a signature only a real request
    counts. `text` is without dates, prices and addresses, `full` is the whole sentence. `attached`: the AI gave it to a line."""
    full = full or text
    cells = [c for c in re.split(r"\||\s{2,}", full.strip()) if c.strip()]
    clean = _plainly(text)
    before, *after = _EXCEPT.split(clean, maxsplit=1)
    asks = bool(_ASKS.search(clean))
    pieces = parse(before, literal=True).pieces
    bare = heading or len(cells) > 1 or all(p.facts or all(w in HARMLESS or w in TALK for w in p.words) for p in pieces if p.words)
    is_title = heading or len(cells) > 1 or (len(pieces) <= _SHORT and not _VERB.search(clean))
    unwanted = {p.meaning for clause in _CLAUSE.split(before) if _UNWANTED.search(clause) for p in parse(clause, literal=True).pieces if p.facts}
    found, changes = [], False
    for i, p in enumerate(pieces):
        if signature and not asks:
            break
        if not p.facts:
            changes = changes or (is_title and stops_a_line(p, pieces[i + 1:]) and not _is_size(p) and not set(p.words) & (_NEGATIONS | TABLE_WORDS))
            continue
        certain = bool(set(p.facts) & _CERTAIN) and "color" not in p.facts
        if p.facts.get("metal") == "steel" or (_of_something_else(pieces, i) and not (certain and asks)):
            continue
        if certain or asks or bare:
            found.append((p.meaning, _refused(pieces, i) or p.meaning in unwanted))
    named = _families(pieces) if not any(set(p.words) & ADDS for p in pieces) else set()        # 'with nuts' is about the bolts
    refused = _REFUSAL.search(clean)
    stops = bool(named and (refused or _PUT_OFF.search(clean) or _no_product(pieces)) or refused and _EVERY_LINE.search(clean) or changes or
                 (asks or heading) and _SPECIAL.search(clean) or attached and (refused or _PUT_OFF.search(clean) or _POINTER.search(clean)))
    units = _title_units(full) if is_title and _title_units(full) else _units(full) if _AMOUNTS.search(full) or _PER_MANY.search(full) or heading else _unit_cells(cells)
    if not found and not stops and not units:
        return None
    return Remark(text, tuple(found), frozenset(named) if named else None, frozenset(_families(parse(after[0], literal=True).pieces)) if after else frozenset(),
                  bool(_UNLESS.search(clean)), stops, units)


def _plainly(text: str) -> str:
    """Without names and small talk. 'Stainless instead of zinc' becomes 'stainless no zinc'."""
    clean = _SMALL_TALK.sub(" ", _ONLY.sub("only", _A_NAME.sub(" ", clean_heading(text))))
    clean = _NO_ORDER_YET.sub(" ", _NO_SUBSTITUTES.sub(" ", clean))
    return _CHANGE.sub(r" no \1 ; ", _INSTEAD.sub(" no ", clean))


def says_something_of_items(text: str) -> bool:
    """A request or a product name. In a signature everything else is a name or an address."""
    return bool(_ASKS.search(text)) or bool(_families(parse(text, literal=True).pieces))


def without_substitute_note(text: str) -> str:
    """'No substitutes' does not refuse the finish it stands beside."""
    return _NO_SUBSTITUTES.sub(" ", text)


def _is_size(p) -> bool:
    return p.token is not None and p.token.kind != "grade"


def _title_units(text: str) -> frozenset[str]:
    """Any unit word in a title or heading, also those we do not sell by: 'Goods | Pallets', 'Qty (kg)', 'in hundreds'."""
    text = re.sub(r"(?i)\b[a-z]{2,5}[\s:.#-]*\d{2,}[/-]\d[\w/-]*", " ", text)              # "PR 2027-118" is a document, not a pair
    codes = {UNIT_CODES.get(base_word(w)) for w in re.findall(r"[a-z]+", text.lower()) if base_word(w) not in _NOT_ALONE_A_UNIT} - {None}
    return frozenset(codes | ({"?"} if _MANY.search(text) or _PER_MANY.search(text) else set()))


def _unit_cells(cells: list[str]) -> frozenset[str]:
    """'Goods | Pallets': a column that only holds a unit."""
    marks = [marks_in(c) for c in cells] if len(cells) > 1 else []
    return frozenset(m[0].code for m, c in zip(marks, cells) if len(m) == 1 and len(words_of(c)) <= 2)


def needs_a_reader(text: str, about_items: bool, is_subject: bool = False) -> bool:
    """True when a person must read this text. The AI's `about_items` can only add doubt. The code adds its own for a
    product or property word, a request that is taken back, and a text that tells how the items are to be understood. A subject may name the products: 'bearings for bay 3'."""
    if _TAKEN_BACK.search(text) or _HOW_TO_READ.search(text) or (about_items and unexplained(text)):
        return True
    pieces = [p for p in parse(_NO_ORDER_YET.sub(" ", clean_heading(text)), literal=True).pieces if p.words not in _ARTICLES and not (is_subject and p.meaning != Meaning() and not p.facts)]
    says = [_says_something_of_an_item(p) for p in pieces]
    return any(clear for clear, _ in says) or any(a and b for (_, a), (_, b) in zip(says, says[1:]))


def _says_something_of_an_item(p) -> tuple[bool, bool]:
    """(clearly, only beside another such word such as 'open end'). A 'sheet', a 'file' and 'open' stand in many mails."""
    size = p.token is not None and p.token.kind in ("metric", "unc", "grade", "awg", "hash")
    known = bool(p.meaning.names or p.meaning.vague or p.meaning.near or p.facts or any(w in MODIFIERS or w in PROPERTIES for w in p.words))
    everyday = bool(p.words) and all(w in _EVERYDAY for w in p.words)
    return size or (known and not everyday), known


def unexplained(text: str, beside_a_property: bool = False) -> bool:
    """A word that neither the item vocabulary nor the small list of harmless words knows. `beside_a_property`: only the
    two words before and after a property count, 'zinc with frimble coat'."""
    for part in re.split(r"[.:;!?](?:\s|$)", clean_heading(text)) if beside_a_property else [clean_heading(text)]:
        pieces = parse(part, literal=True).pieces
        for i, p in enumerate(pieces):
            near = not beside_a_property or any(q.facts for q in pieces[max(0, i - 2):i + 3])
            if near and not (p.facts or p.meaning.names or stops_a_line(p, [])) and \
                    (not p.words or not all((w in HARMLESS or w in TALK or w in TABLE_WORDS) and w not in _POINTS for w in p.words)):
                return True
    return False


def context_to_read(text: str) -> bool:
    """A heading that the AI gave to a line. Its property is compared with the item, so only words beside it are open."""
    has_property = any(p.facts for p in parse(clean_heading(text), literal=True).pieces)
    return unexplained(_NO_SUBSTITUTES.sub(" ", text), beside_a_property=has_property)


def read_context(text: str) -> Remark | None:
    """What the AI attached to a line. Its properties are read with the item, so only the rest is judged here: refusals,
    conditions and units."""
    remark = read_remark(text, heading=True, attached=True)
    if remark is None:
        return None
    refused = tuple(m for m in remark.meanings if m[1])
    remark = replace(remark, meanings=refused, families=remark.families if refused else None)
    return remark if refused or remark.stops or remark.units else None


def _of_something_else(pieces, i: int) -> bool:
    """'Stainless tanks', 'the green gate': the next word is a thing we do not know from any product."""
    after = pieces[i + 1] if i + 1 < len(pieces) else None
    if after is None or len(after.words) != 1 or after.facts or after.meaning.names:
        return False
    return after.words[0] in _OTHER_THINGS or after.words[0] not in KNOWN


def _no_product(pieces) -> bool:
    """'No bolts please'."""
    return any(a.words == ("no",) and (b.meaning.names or b.meaning.vague) for a, b in zip(pieces, pieces[1:]))


def _units(clean: str) -> frozenset[str]:
    if _PER_MANY.search(clean):
        return frozenset(["?"])
    return frozenset(m.code if m.size is None else "?" for m in marks_in(clean)) | (frozenset(["EA"]) if re.search(r"\beach\b", clean, re.I) else frozenset())


def _refused(pieces, i: int) -> bool:
    """'No zinc', 'we cannot use zinc', 'zinc is not acceptable'. In 'zinc, not stainless' only stainless is refused."""
    after = pieces[i + 1:i + 5]
    if not any(p.facts for p in after) and any(w in _NEGATIONS or w in ("out", "unacceptable", "rejected") for p in after[:2] for w in p.words):
        return True
    for p in reversed(pieces[max(0, i - 4):i]):
        if p.facts:
            return False
        if any(w in _NEGATIONS for w in p.words):
            return True
    return False


def _families(pieces) -> set[str]:
    named = set().union(*(p.meaning.names | p.meaning.vague | p.meaning.near for p in pieces if not p.facts), set())
    return named | {f for p in pieces for w in p.words for f in CATEGORIES.get(w, "").split()}


def contradicts(catalog: Catalog, remark: Remark, item: Item, own_words: set[str], unit: str, unit_written: bool) -> bool:
    """True when the remark would change, add or contradict something on a line matched to this item."""
    if remark.families is not None and item.family not in remark.families:
        return False
    units = remark.units - ({"EA"} if unit_written else set())        # "Pieces" as a title says nothing when the line has its own unit
    if remark.stops or units - {unit}:
        return True
    ours = item_facts(catalog, item)
    if item.family == "foil_tape":
        ours.pop("metal", None)
    own_metal = ours.get("metal", (None, None))
    wanted: dict[str, bool] = {}
    for meaning, refused in remark.meanings:
        for kind, value in usable_facts(catalog, item.family, meaning):
            if kind not in ours or (not refused and remark.families is None and value in _PLATINGS and own_metal[0] != "finish" and own_metal[1] in _NOT_PLATED):
                continue
            attribute, own = ours[kind]
            if attribute in own_words and (remark.unless_written or item.family in remark.spared):
                continue
            same = compare_fact(kind, value, own) == "agree"
            if refused and same:
                return True
            if not refused:
                wanted[kind] = wanted.get(kind, False) or same or value == own
    return not all(wanted.values())
