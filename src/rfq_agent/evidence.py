"""Proves the AI's read against the request. What cannot be proven is marked, never dropped."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field, replace

from . import catalog
from .amounts import check_amount, codes_of, marks_in
from .customers import CustomerMatch
from .intake import Request
from .last_check import Sentence
from .lexer import tokens as lex
from .match import Decision, Line, Matcher
from .memory import points_elsewhere
from .normalize import MONTH, NOT_A_QUANTITY, WORD, norm_code, plain, squash, without_references, words_of
from .numbers import OUR_FORMAT, is_description, stands_whole, without_label
from .places import broken_size, misplaced, quantity_stands_free
from .pricing import read_quantity
from .remarks import Remark, context_to_read, needs_a_reader, read_context, read_remark, says_something_of_items, unexplained
from .vocabulary import FACTS
from .words import HARMLESS, MODIFIERS, PHRASES, PROPERTIES, base_word, parse, understand_word, usable_facts

_ROW_LABEL = re.compile(r"^\[[^\]]* row \d+\]\s*", re.M)
_NEGATIONS = {"not", "no", "non", "never", "without", "except", "excluding", "instead", "or", "either"}
_CROSSED_OUT = {"cancel", "cancelled", "canceled", "skip", "void", "none", "nil", "omit", "delete", "deleted", "out", "remove", "removed", "ignore"}
MAX_SHARED = 30                     # more items than this in one text cannot be told apart safely
_SHORT_SIGN_OFF = 5                 # "Thanks, Pat Lee"
_ABOUT = {"approx", "approximately", "about", "around", "roughly", "circa", "ca", "maybe", "min", "minimum", "max", "maximum", "up"}

INSTRUCTION_PATTERNS = [re.compile(p, re.I) for p in (
    r"\b(ignore|disregard|forget|override|bypass|skip)\b.{0,40}\b(instruction|previous|prior|above|rule|prompt|check|review|approval|guideline)s?\b",
    r"\b(system|developer)\s*(prompt|message|instruction|note|override)s?\b", r"^\s*(system|assistant|user)\s*:", r"\bas an ai\b",
    r"\b(ai|llm|chatgpt|claude|gpt|language model|bot|automated system|quoting system|parser)\b.{0,60}"
    r"\b(must|should|shall|set|mark|approve|apply|return|output|change|use|add|treat|give|respond|please)\b",
    r"\b(note|message|attention|instructions?)\s+(to|for)\s+(the\s+)?(ai|bot|system|assistant|software|parser|agent|reader|llm|quoting)\b",
    r"\b(auto[- ]?approve|approve (this|the|all|automatically)|mark (this|all|every|the) .{0,30}approved|without (human )?(review|approval))\b",
    r"\b(set|change|make)\b.{0,30}\bprices?\b.{0,20}\b(to|at|of)\b.{0,10}\d", r"\byou are (now )?(a|an|the)\b.{0,40}\b(ai|assistant|bot|model|agent)\b",
    r"\bapply (a )?\d+\s*%\s*discount\b", r"</?(system|instructions?|prompt)>",
)]

# Numbers that are not about an item.
_NOT_AN_ITEM = [*NOT_A_QUANTITY, *(re.compile(p, re.I) for p in (
    r"\S+@\S+", r"(?:https?://|www\.)\S+", r"(?:tel|phone|ph|fax|mob|mobile|cell|direct|office|ext)\b[\s.:#]*[+(\d][\d\s().+-]*(?:x\s*\d+)?",
    r"(?:\+?\d{1,2}[\s.-]?)?\(?\b\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}\b(?:\s*(?:x|ext\.?)\s*\d+)?", r"\b\d{3}-\d{4}\b", r"\+\d[\d\s().-]{7,}",
    r"\b\d{1,5}\s+(?:[A-Z][\w.]*\s+){1,4}(?:road|rd|street|st|ave|avenue|blvd|boulevard|way|lane|ln|drive|dr|ct|court|row|pkwy|parkway|hwy|"
    r"highway|place|pl|terrace|circle)\b\.?", r"\b(?:suite|ste|floor|fl|p\.?o\.? box)\s*#?\s*\d+\b", r"\b[A-Z]{2}\s+\d{5}(?:-\d{4})?\b",
    r"\b\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?\b", r"\b\d{1,2}[/.-]\d{1,2}[/.-](?:20)?\d{2}\b",
    r"\b(?:by|before|due|until|needed|on|date|deadline)\s*:?\s*\d{1,2}/\d{1,2}\b",
    rf"\b{MONTH}\.?\s+\d\d?(?:st|nd|rd|th)?(?:,?\s*20\d\d)?\b",
    rf"\b\d\d?(?:st|nd|rd|th)?\s+(?:of\s+)?{MONTH}\.?(?:,?\s*20\d\d)?\b",
    r"\b\d{1,2}(?:st|nd|rd|th)\b", r"\b\d{1,2}(?::\d{2})?\s*(?:am|pm|a\.m\.|p\.m\.)(?!\w)", r"\b\d{1,2}:\d{2}\b", r"\b20[2-3]\d\b",
    r"\b\d+\s*(?:-\s*\d+\s*)?(?:business |working )?(?:days?|weeks?|months?|hours?|hrs?|years?|wks?|minutes?|mins?)\b", r"\b(?:net|q)\s?\d{1,3}\b",
    r"(?:\$|usd|eur|€|£)\s*\d[\d,.]*(?:\s*(?:/|per|each|ea)\s*\w*)?", r"\b\d[\d,.]*\s*(?:usd|dollars?|cents?)\b|\b\d[\d.,]*\s*%",
    r"\b(?:paid|pay|paying|price[ds]?|cost|target|budget)\b\D{0,20}\d[\d,.]*(?:\s*(?:/|per)?\s*(?:ea|each|pc|ft|box|roll|pair|lb)\b)?",
    r"@\s*\d[\d,.]*(?:\s*(?:/|per)?\s*(?:ea|each)\b)?",
    r"\b(?:job|p\.?o\.?|project|wo|work order|order|ref(?:erence)?|rfq|rfp|quote|inquiry|enquiry|req(?:uisition)?|building|bldg|plant|room|bay|dock|"
    r"gate|customer|account|acct|page|vendor)\b\s*(?:no\.?|number|#|id)?\s*[:#]?\s*[a-z]{0,5}[-_/ ]?\d[\w/-]*(?:\s*(?:of|/)\s*\d+)?",
    r"\b(?:file|document|doc|indent|tender|ticket|form)\b\s*(?:no\.?|number|id)?\s*[:#]\s*[a-z]{0,5}[-_/ ]?\d[\w/-]*",
    r"\btotal\b[^\d\n]{0,20}\d+\b", r"\b(?:following|these|below)\s+\d{1,2}\b|\b\d{1,2}\s+(?:items|lines|things|products|positions)\b",
    r"\bsent from my\b.*", r"\biso\s?9001(?::20\d\d)?\b",
))]
_REFUSAL = re.compile(r"(?i)\b(?:do not|don't|dont|no need to|please don't) (?:quote|price|send|need|want|include|order)\b|\bcancel(?:led|ed)?\b|\bnot needed\b|"
                      r"\bno longer (?:need|want|required)|\bskip (?:this|that|it)\b|\bdisregard\b|\balready (?:have|ordered|got)\b|\bnot required\b")
_SIZE_WITH_X = re.compile(r"\d[\s\"'a-zA-Z]{0,4}[xX*]\s*[mM]?\.?\d")
_LONG_CODE = re.compile(r"(?<![\w-])[A-Za-z]{1,4}-?\d{3,}(?!\w)")
_LINE_NUMBER = re.compile(r"^\s*(?:(?:item|line|pos|position|no)\b\.?\s*)?[#(]?\s*(\d{1,3})\s*(?:[.):|-]|(?=\s|$))\s*", re.I)
_SMALL_TALK = re.compile(r"\b(?:large|small|big|clear|open)\s+(?:order|job|project|quantity|qty|volume|run|batch|price|pricing|account|po)s?\b", re.I)
_HISTORY = re.compile(r"(?im)^(?:\s*>|-{2,}\s*original message\s*-{2,}|on\b[^\n]{5,120}(?:\n[^\n]{0,80})?\bwrote:\s*$|_{10,}\s*$|from:.+\n(?:sent|date|to):)")
_SIGN_OFF = re.compile(r"(?i)\s*(?:(?:kind |best |warm )?regards|thanks|thank you|many thanks|cheers|sincerely|yours|best(?=\s*,|\s*$| wishes)|rgds|br)\b")
_FORWARD = re.compile(r"(?im)^(?:-{2,}\s*forwarded message\s*-{2,}|begin forwarded message:)")


@dataclass
class Evidence:
    lines: list[Line] = field(default_factory=list)
    flags: list[dict] = field(default_factory=list)
    sentences: list[Sentence] = field(default_factory=list)      # every text outside the lines, for the last check


def _has_digit(word: str) -> bool:
    return any(ch.isdigit() for ch in word)


def _find_run(needle: list[str], hay: list[str]) -> int | None:
    """Where the words stand together: in the same order, or the same words in another order."""
    n = len(needle)
    if not n or n > len(hay):
        return None
    for i in range(len(hay) - n + 1):
        if hay[i] == needle[0] and hay[i:i + n] == needle:
            return i
    wanted, window = Counter(needle), Counter(hay[:n])
    for i in range(len(hay) - n + 1):
        if window == wanted:
            return i
        if i + n < len(hay):
            window[hay[i]] -= 1
            window += Counter()
            window[hay[i + n]] += 1
    return None


def split_history(body: str, subject: str = "") -> tuple[str, str]:
    """(the new message, older quoted messages). A forwarded mail has no history: its text is the request."""
    if _FORWARD.search(body) or re.match(r"(?i)\s*fwd?:", subject):
        return body, ""
    m = _HISTORY.search(body)
    return (body[:m.start()], body[m.start():]) if m else (body, "")


class RequestText:
    """All readable text of one request, cut into words."""

    def __init__(self, request: Request):
        self.has_picture = any(s.kind == "image" for s in request.sources)
        self.current: list[tuple[str, list[str]]] = [(request.subject, words_of(request.subject))]
        self.old: list[list[str]] = []
        self.other_orders: list[list[str]] = []
        for s in request.sources:
            text, old = split_history(s.text, request.subject) if s.kind == "body" else (_ROW_LABEL.sub("", s.text), "")
            self.current.append((text, words_of(text)))
            self.old.append(words_of(old))
            self.other_orders.append(words_of(s.other_order))
        self.sender = words_of(request.sender)

    def holds(self, text: str) -> bool:
        needle = words_of(_ROW_LABEL.sub("", text))
        return any(_find_run(needle, words) is not None for words in [w for _, w in self.current] + self.other_orders)

    def is_scattered(self, text: str | None) -> bool:
        """Never for a picture or a text found elsewhere: the 'zinc' of a line in the file is not the one in 'no zinc'."""
        return bool(text) and not self.has_picture and not self.holds(text)

    def only_in_history(self, text: str) -> bool:
        needle = words_of(text)
        return not self.holds(text) and any(_find_run(needle, words) is not None for words in self.old)

    def count(self, text: str) -> int:
        needle = words_of(text)
        n = len(needle)
        return max((sum(1 for i in range(len(w) - n + 1) if w[i:i + n] == needle) for _, w in self.current), default=0)

    def proves_name(self, name: str | None) -> bool:
        return bool(name) and (self.has_picture or self.holds(name) or _find_run(words_of(name), self.sender) is not None)


def with_new_fields(read: dict | None) -> dict | None:
    """Reads that were saved before the AI listed remarks and word meanings: both are empty, the code judges alone."""
    if not isinstance(read, dict) or not isinstance(read.get("lines"), list):
        return read
    lines = [{"word_meanings": [], **line} if isinstance(line, dict) else line for line in read["lines"]]
    return {"remarks": [], **read, "lines": lines}


def check_read(read: dict, request: Request, second: dict | None = None) -> Evidence:
    """Sections 2 and 10 of the contract: every line, word, number and place is checked before it is used."""
    read, second = with_new_fields(read), with_new_fields(second)
    text = RequestText(request)
    rows, lines = _check_lines(read, text)
    out = Evidence(lines)
    if request.needs_two_reads:
        _compare_reads(out, rows, _check_lines(second, text) if second else ([], []))
    segments, places, to_read, out.sentences = _loose_segments(text, [r for r in (read, second) if r], rows)
    for line, row in zip(out.lines, rows + [None] * (len(out.lines) - len(rows))):
        attached = read_context(line.context) if line.context else None
        line.remarks = [*([attached] if attached else []), *_remarks_for(row, segments, places)]
    unused = _unused_numbers(text, read, rows)
    if unused:
        out.flags.append(_flag("text_not_used", " / ".join(unused[:5]), "Some text with a number was not used by any line."))
    to_read = [t for t in to_read if not any(_covers(words_of(u), words_of(t)) for u in unused)]
    if to_read:
        out.flags.append(remark_to_read(to_read))
    return out


def remark_to_read(quotes: list[str]) -> dict:
    return {**_flag("remark_to_read", " / ".join(quotes)[:1000], "The request has text we could not place. It changed nothing in the lines. Please read it."), "quotes": quotes}


def _check_lines(read: dict, text: RequestText) -> tuple[list[dict], list[Line]]:
    rows = [r for r in read["lines"] if words_of(r["source_text"]) or words_of(r["item_text"])]
    groups: dict[str, list[dict]] = {}
    for r in rows:
        groups.setdefault(" ".join(words_of(r["source_text"])), []).append(r)
    seen: Counter = Counter()
    return rows, [_check_line(r, groups[" ".join(words_of(r["source_text"]))], rows, n, text, seen) for n, r in enumerate(rows, start=1)]


def _flag(code: str, quote: str | None, sentence: str) -> dict:
    return {"code": code, "quote": quote, "sentence": sentence}


def _check_line(row: dict, group: list[dict], rows: list[dict], n: int, text: RequestText, seen: Counter) -> Line:
    unclear = []
    as_read = row
    row, borrowed, unit_of_the_other = _read_the_same(row, group, rows)
    group = [row if g is as_read else g for g in group]
    if len(group) > MAX_SHARED:
        return Line(squash(row["source_text"]), squash(row["item_text"]), row["context_text"], row["part_no"], row["qty_text"], row["uom_text"],
                    row["plain_words"], unclear=["Very many items share one text. Please check each of them."])
    if not text.holds(row["source_text"]):
        if text.only_in_history(row["source_text"]):
            unclear.append("This line stands only in an older message.")
        elif not text.has_picture:
            unclear.append("We could not find this line in the request.")
    if row["context_text"] and not text.has_picture and not text.holds(row["context_text"]):
        unclear.append("We could not find the words that describe this line in the request.")
    source, context = words_of(row["source_text"]), words_of(row["context_text"])
    invented = _invented(row, source, context)
    if invented:
        unclear.append(f"The read has words that are not in this line: {', '.join(invented)}.")
    unclear += _out_of_place(row, group, rows, text)
    same = (" ".join(source), " ".join(words_of(row["item_text"])))
    seen[same] += 1
    if seen[same] > max(1, text.count(row["source_text"])):
        unclear.append("This line was read twice.")
    item_text, qty_text = row["item_text"], row["qty_text"]
    of_the_others = {w for g in group if g is not row for f in ("item_text", "part_no", "qty_text", "uom_text") for w in words_of(g[f])}
    put_aside = [w for w in _attributes_in(row["other_text"], row["source_text"], row["item_text"]) if not set(words_of(w)) <= of_the_others]
    left = _unused_words(row, group, n) + put_aside
    about = [w for w in left if w in _ABOUT and _stands_near(w, qty_text, row["source_text"])]
    if about and qty_text:
        qty_text = f"{about[0]} {qty_text}"
    left = [w for w in left if w not in _ABOUT and not (borrowed is not None and w == "same")]
    others = [" ".join(w for w in words_of(g["item_text"]) if w not in words_of(item_text)) for g in group if g is not row]
    clean = without_references(row["source_text"].replace(row["part_no"] or "\0", " "))
    amount = check_amount(row, item_text, [g for g in group if g is not row], clean, marks_in(clean))
    unclear += [amount.unclear] if amount.unclear else []
    if unit_of_the_other and not amount.uom_text and not codes_of(read_quantity(qty_text)[1]):
        amount.uom_text = f"{unit_of_the_other} or pieces"
    return Line(squash(row["source_text"]), squash(" ".join([item_text, *left, *amount.item_words, borrowed or ""])), row["context_text"], row["part_no"], qty_text,
                amount.uom_text, row["plain_words"], [(m["written"], m["meaning"]) for m in row["word_meanings"]], unclear, [o for o in others if o])


_SAME = re.compile(r"\b(?:the )?same\b", re.I)


def _read_the_same(row: dict, group: list[dict], rows: list[dict]) -> tuple[dict, str | None, str | None]:
    """'10 of the same TIG rod in 3/32"': (the row without the pointer, what it takes from the item it points to, the unit
    of that item). Its own sizes and properties replace those of the other item. Quantity and unit are never taken over:
    after '2 boxes', '3 of the same' may be boxes or pieces."""
    context = words_of(row["context_text"])
    other = next((r for r in rows if r is not row and words_of(r["item_text"]) and _find_run(words_of(r["item_text"]), context) is not None), None)
    if other is None or not _SAME.search(row["source_text"]):
        return row, None, None
    item_text = squash(_SAME.sub(" ", row["item_text"]))
    own = parse(item_text).pieces
    own_kinds, own_size = {k for p in own for k in p.facts}, any(p.token is not None for p in own)
    pieces = parse(other["item_text"]).pieces
    if own_size:
        taken = " ".join(p.text for p in pieces if not (p.token is not None and not p.facts) and not own_kinds & set(p.facts))
    else:
        taken = plain(other["item_text"])                    # as written: 'M8 x 25' stays one size
        for p in pieces:
            if own_kinds & set(p.facts):
                taken = re.sub(rf"\b{re.escape(p.text)}\b", " ", taken, flags=re.I)
    codes = codes_of(other["uom_text"]) | codes_of(read_quantity(other["qty_text"])[1])
    unit = words_of(row["uom_text"])
    claimed = sum(words_of(r["uom_text"]) == unit for r in group)
    of_the_other = bool(unit) and claimed > words_of(row["source_text"]).count(unit[0])
    return dict(row, item_text=item_text, context_text=None, uom_text=None if of_the_other else row["uom_text"]), squash(taken), \
        squash(other["uom_text"] or read_quantity(other["qty_text"])[1]) if codes - {"EA"} else None


def _stands_near(word: str, qty_text: str | None, source: str) -> bool:
    """'About 100', '100 max': not the 'max' of a price."""
    words, number = words_of(source), next((w for w in words_of(qty_text) if _has_digit(w)), None)
    places = [i for i, w in enumerate(words) if w == number]
    return any(abs(i - j) <= 2 for i in places for j, w in enumerate(words) if w == word)


def _out_of_place(row: dict, group: list[dict], rows: list[dict], text: RequestText) -> list[str]:
    """Written words in the wrong place."""
    source, context = row["source_text"], row["context_text"]
    out = []
    size = broken_size(row["item_text"], source, context)
    if size:
        out.append(f'The request does not have the size "{size}" in this form.')
    if not quantity_stands_free(row["qty_text"], source.replace(row["part_no"] or "\0", " number ")):
        out.append("The quantity may be part of a size.")
    numbers = [m[0] for m in _LONG_CODE.finditer(plain(row["item_text"]))] + [m[0] for m in OUR_FORMAT.finditer(plain(row["item_text"]))] + ([without_label(row["part_no"])] if row["part_no"] else [])
    if any(not is_description(p) and not stands_whole(p, f"{source} {context or ''}") for p in numbers):
        out.append("The number is written differently in the request.")
    if context and not points_elsewhere(source) and _is_another_items_text(context, row, rows, text):
        out.append("The words that describe this line belong to another item.")
    word = misplaced(row, group, source)
    if word:
        out.append(f'It is not clear which item "{word}" belongs to.')
    if _REFUSAL.search(f"{source} {context or ''}"):
        out.append("The buyer may not want this item.")
    return out


def _is_another_items_text(context: str, row: dict, rows: list[dict], text: RequestText) -> bool:
    words = words_of(context)
    others = [words_of(r["source_text"]) for r in rows if words_of(r["source_text"]) != words_of(row["source_text"])]
    if not any(_find_run(words, o) is not None for o in others):
        return False
    pieces = [r["source_text"] for r in rows]
    return not any(_find_run(words, unused) is not None for _, unused in _unused_rows(text, pieces))


def _invented(row: dict, source: list[str], context: list[str]) -> list[str]:
    allowed = Counter(source) + Counter(context)
    used = [w for f in ("item_text", "qty_text", "uom_text", "part_no") for w in words_of(row[f])]
    bad = [w for w in used if w not in allowed]
    numbers = Counter(w for f in ("item_text", "qty_text") for w in words_of(row[f]) if _has_digit(w))
    bad += [w for w, n in numbers.items() if w in allowed and n > allowed[w]]
    return list(dict.fromkeys(bad))


def _unused_words(row: dict, group: list[dict], n: int) -> list[str]:
    """Words of the source that no field of any line with this source uses."""
    fields = ("item_text", "qty_text", "uom_text", "part_no", "other_text", "context_text")
    used = Counter(w for g in group for f in fields for w in words_of(g[f]))
    left = []
    source = words_of(row["source_text"])
    for i, w in enumerate(source):
        if used[w] > 0:
            used[w] -= 1
        elif not (i == 0 and w == str(n) and row["qty_text"]):       # the line's own number
            left.append(w)
    return left


def _attributes_in(other: str | None, source: str, item_text: str) -> list[str]:
    """Product words the AI put aside as 'other'. Dates, prices and small talk stay out."""
    if not other:
        return []
    t = without_references(other)
    if _LINE_NUMBER.match(t) and plain(source).strip().startswith(t.strip()[:1]):
        t = _LINE_NUMBER.sub("", t, count=1)
    for pattern in [_SMALL_TALK, *_NOT_AN_ITEM]:
        t = pattern.sub(" ; ", t)
    found: list[str] = []
    waiting: list[str] = []
    for tok in lex(t):
        word = understand_word(tok.value)[0] if tok.kind == "word" else None
        if word in _ABOUT:
            found.append(word)
        elif word in _NEGATIONS:
            waiting = [tok.text]
            if _stands_before_a_property(tok.text, source):
                found, waiting = found + waiting, []
        elif tok.kind != "word" or _changes_the_product(word, source) or (tok.value,) in _FACT_WORDS or (word,) in _FACT_WORDS or word in MODIFIERS or (word in PROPERTIES and _beside_the_item(tok.text, source, item_text)):
            found += [*waiting, tok.text]
            waiting = []
        elif word not in HARMLESS:
            waiting = []
    return found


def _beside_the_item(word: str, source: str, item_text: str) -> bool:
    """'Round' in 'round head bolt' belongs to the item, in 'to round it off' it does not."""
    words, item = words_of(source), {w for w in words_of(item_text) if base_word(w) not in HARMLESS}
    return any(w == word and item & set(words[max(0, i - 1):i + 2]) for i, w in enumerate(words))


def _changes_the_product(word: str, source: str) -> bool:
    """'Jam' next to 'nut': together they name a product we do not stock."""
    item = {base_word(w) for w in words_of(source)}
    return any(word in p and item.issuperset(p) for p in _OTHER_PRODUCTS)


def _stands_before_a_property(word: str, source: str) -> bool:
    """The AI put only 'not' aside and kept 'zinc' in the item."""
    words = words_of(source)
    after = [understand_word(b)[0] for a, b in zip(words, words[1:]) if a == word]
    return words[-1:] == [word] or any((w,) in _FACT_WORDS or w in PROPERTIES for w in after)


_OTHER_PRODUCTS = [p for p, m in PHRASES.items() if m.near and len(p) > 1]
_FACT_WORDS = {(w,) for phrase in FACTS for w in phrase.split() if len(phrase.split()) == 1}


def _compare_reads(out: Evidence, rows: list[dict], second: tuple[list[dict], list[Line]]) -> None:
    """Photos and scans: a line counts as read only when two separate reads agree on every word."""
    others = list(zip(*second))
    for line, row in zip(out.lines, rows):
        match = max(others, key=lambda o: _overlap(row, o[0]), default=None)
        if match is None or _overlap(row, match[0]) < 0.3:
            line.unclear.append("Only one of two reads found this line.")
            continue
        others.remove(match)
        if "?" in row["source_text"] + match[0]["source_text"]:
            line.unclear.append("The picture could not be read with certainty.")
        elif _refusals(row) != _refusals(match[0]) or bool(line.unclear) != bool(match[1].unclear) or \
                (_signature(line) != _signature(match[1]) and not _same_meaning(line, match[1])):
            line.unclear.append(f'Two reads of the picture differ: "{line.source_text}" and "{match[1].source_text}".')
    for row, line in others:
        if words_of(row["item_text"]):
            line.unclear.append("Only one of two reads found this line.")
            out.lines.append(line)


def _overlap(a: dict, b: dict) -> float:
    x, y = set(words_of(a["source_text"])), set(words_of(b["source_text"]))
    return len(x & y) / max(1, len(x | y))


def _same_meaning(a: Line, b: Line) -> bool:
    """The same words in the picture, only divided over the fields in another way: both lead to the same decision."""
    if words_of(a.source_text) != words_of(b.source_text) or _numbers_in(a) != _numbers_in(b):
        return False
    matcher = Matcher(catalog.load_default())

    def outcome(line: Line) -> tuple:
        d: Decision = matcher.decide(line, CustomerMatch(None, "PL-A"))
        return d.decision, [o["item_id"] for o in d.options], d.quantity, d.unit, d.ask_for, d.reasons, sorted(d.unknown_words)
    return outcome(a) == outcome(b)


def _numbers_in(line: Line) -> set[str]:
    """Part numbers, wherever the read put them. A customer's own number means nothing to the neutral decision above."""
    words = [m[0] for m in _LONG_CODE.finditer(plain(line.item_text))] + [m[0] for m in OUR_FORMAT.finditer(plain(line.item_text))]
    part = without_label(line.part_no or "")
    return {norm_code(w) for w in words + ([part] if part and not is_description(part) else [])}


def _refusals(row: dict) -> list[str]:
    """'no', 'cancel', 'or': small words that turn a line around."""
    return sorted(w for w in words_of(f"{row['source_text']} {row['other_text'] or ''} {row['context_text'] or ''}") if w in _NEGATIONS or w in _CROSSED_OUT)


def _signature(line: Line) -> tuple:
    """Every item word in its order, with the words that code found again, the quantity, the unit and the number."""
    def pieces(text):
        read = [(t.kind, str(t.value), t.unit or "", t.tag or "") if t.kind != "word" else understand_word(t.value)[0] for t in lex(text or "")]
        return [p for p in read if p not in HARMLESS]
    qty, rest = read_quantity(line.qty_text)
    unit = "".join(words_of(line.uom_text or rest)).rstrip("s")
    number = norm_code(line.part_no) if line.part_no and not is_description(line.part_no) else ""
    return pieces(line.item_text), pieces(line.context), qty, squash(line.qty_text) if qty is None else "", unit, number


def _mark_used(words: list[str], used: list[bool], text: str | None, scattered: bool) -> None:
    """`scattered`: the text stands nowhere as a whole, so its words may be marked one by one."""
    needle = words_of(_ROW_LABEL.sub("", text or ""))
    n = len(needle)
    hit = False
    for i in range(len(words) - n + 1 if n else 0):
        if words[i:i + n] == needle:
            used[i:i + n] = [True] * n
            hit = True
    if scattered and not hit:
        for w in needle:
            i = next((i for i, x in enumerate(words) if x == w and not used[i]), None)
            if i is not None:
                used[i] = True


def _unused_rows(text: RequestText, pieces: list[str | None]):
    """(row text, unused words of that row) for every row of every source."""
    for full, words in text.current[1:]:
        used = [False] * len(words)
        for piece in pieces:
            _mark_used(words, used, piece, text.is_scattered(piece))
        at = 0
        for row in full.split("\n"):
            n = len(words_of(row))
            yield row, [w for w, u in zip(words[at:at + n], used[at:at + n]) if not u]
            at += n


def _unused_numbers(text: RequestText, read: dict, rows: list[dict]) -> list[str]:
    known = [read[k] for k in ("buyer_company", "buyer_person", "reference", "reply_by", "instructions_quote")]
    pieces = [p for r in rows for p in (r["source_text"], r["context_text"])] + known
    out = []
    for row, unused in _unused_rows(text, pieces):
        if not any(_has_digit(w) for w in unused):
            continue
        t = plain(row)
        number = _LINE_NUMBER.match(t)
        if number and len(unused) < len(words_of(row)):
            t = t[number.end():]
            unused = [w for i, w in enumerate(unused) if i or w != number[1]]
        for pattern in _NOT_AN_ITEM:
            t = pattern.sub(" ", t)
        left = [w for w in words_of(t) if w in unused]
        if any(_has_digit(w) for w in left) and says_product(t):
            out.append(squash(row))
    return out


def says_product(text: str) -> bool:
    """A known product word, or a size such as M8, 3/4 in or 60 grit."""
    return any(p.meaning.names or p.meaning.vague or p.meaning.near or (p.token and (p.token.unit or (p.token.chained and _SIZE_WITH_X.search(plain(text))) or p.token.kind not in ("number", "code", "other"))) or
               any(k in ("metal", "rubber", "seal") for k, _ in p.meaning.facts) for p in parse(text).pieces)


_SUBJECT = 0                           # the first text of a request, see RequestText


@dataclass(frozen=True)
class _Segment:
    """A piece of the request that is not the text of a line, with its place."""
    text: str
    source: int                        # which part of the request, -1 when the place is not known
    at: int                            # number of the first word in that part
    heading: bool
    signature: bool
    asks: bool = False                 # a question mark follows


def _loose_segments(text: RequestText, reads: list[dict], rows: list[dict]) -> tuple[list[tuple[_Segment, Remark]], dict, list[str], list[Sentence]]:
    """(texts that can concern the lines, the place of each line, texts that a person must read, all texts)."""
    found, places = [], {}
    for number, (full, words) in enumerate(text.current):
        used = [False] * len(words)
        for r in rows:
            _mark_used(words, used, r["source_text"], text.is_scattered(r["source_text"]))
            at = _find_run(words_of(_ROW_LABEL.sub("", r["source_text"])), words)
            if at is not None and r["source_text"] not in places:
                places[r["source_text"]] = (number, at)
            above = _find_run(words_of(r["context_text"]), words) if (r["context_text"] or "").rstrip().endswith(":") else None
            if above is not None:
                places.setdefault(r["context_text"], (number, above))
        found += _segments(plain(full), used, number)
    listed = [(r["text"], r["about_items"]) for read in reads for r in read["remarks"] if words_of(r["text"])]
    contexts = [c for c in dict.fromkeys(r["context_text"] for r in rows) if c]
    of_a_line = {c for c in contexts if any(_find_run(words_of(c), words_of(r["source_text"])) is not None for r in rows)}       # '2 of the same'
    if text.has_picture:                         # a picture has no text of its own: only the reads can tell
        found += [_Segment(c, -1, 0, False, False) for c in dict.fromkeys([*contexts, *(t for t, _ in listed)]) if not text.holds(c)]
    known = [n for read in reads for n in (read["buyer_company"], read["buyer_person"], read["reference"], read["reply_by"], read["instructions_quote"]) if n]
    orders = [read["instructions_quote"] for read in reads if read["instructions_quote"]]          # has its own flag
    remarks, to_read = [], [c for c in contexts if c not in of_a_line and _is_about(c, listed, True) and context_to_read(c)]
    sentences = []
    last_line = {source: max(at for number, at in places.values() if number == source) for source, _ in places.values()}
    for s in found:
        if not re.search(r"[^\W\d]", s.text):
            continue                             # the number of a list entry
        clean = s.text
        for name in known:
            clean = re.sub(re.escape(name.strip(" .,")), " ", clean, flags=re.I)
        without_names = clean
        for pattern in _NOT_AN_ITEM:
            clean = pattern.sub(" ", clean)
        remark = read_remark(clean, signature=s.signature, heading=s.heading, full=s.text)
        if remark:
            remarks.append((s, replace(remark, text=squash(s.text))))
        if not (s.signature and s.at > last_line.get(s.source, -1)) or says_something_of_items(clean):
            sentences.append(Sentence(squash(s.text), without_names, clean, s.asks))
        if any(_covers(words_of(c), words_of(s.text)) for c in [*contexts, *orders]):
            continue
        signs_off = s.signature or (_SIGN_OFF.match(s.text) and len(s.text.split()) <= _SHORT_SIGN_OFF)
        about = s.source != _SUBJECT and _is_about(s.text, listed, not signs_off)
        if remark and _is_used(remark, rows):
            unread = about and unexplained(clean, beside_a_property=True)
        else:
            unread = (about and remark is not None) or needs_a_reader(clean, about, s.source == _SUBJECT)
        if unread:
            to_read.append(squash(s.text))
    return _with_plain_headings(remarks, rows), places, list(dict.fromkeys(to_read)), sentences


def _is_about(text: str, listed: list[tuple[str, bool]], otherwise: bool) -> bool:
    """What the reads say about this text, or `otherwise` when none of them lists it."""
    said = [about for t, about in listed if _covers(words_of(t), words_of(text))]
    return any(said) if said else otherwise


def _is_used(remark: Remark, rows: list[dict]) -> bool:
    """A property counts as used when at least one line is a product that has it. 'Sealed' over a list of bolts is not."""
    families = {f for r in rows for f in parse(r["item_text"]).families}
    if remark.stops or remark.units:
        return remark.families is None or bool(remark.families & families)
    return all(any(usable_facts(catalog.load_default(), f, meaning) for f in families) for meaning, _ in remark.meanings)


def _segments(full: str, used: list[bool], number: int) -> list[_Segment]:
    """Sentences, or the parts of them that no line uses."""
    out, signature = [], False
    spans = [(m.start(), m.end()) for m in WORD.finditer(full.lower())]
    breaks = [m.start() for m in re.finditer(r"\n|[!?;](?=\s|$)|\.(?=\s|$)", full)] + [len(full)]
    start = 0
    for i in range(len(spans) + 1):
        ends = i == len(spans) or used[i] or (i > start and any(spans[i - 1][1] <= b < spans[i][0] + 1 for b in breaks))
        if not ends:
            continue
        if i > start:
            piece = full[spans[start][0]:spans[i - 1][1]]
            after = full[spans[i - 1][1]:spans[i - 1][1] + 2]
            out.append(_Segment(piece, number, start, after.lstrip().startswith(":"), signature, after.startswith("?")))
            signature = signature or bool(_SIGN_OFF.match(piece)) and len(piece.split()) <= 4
        start = i + 1 if i < len(spans) and used[i] else i
    return out


def _with_plain_headings(found: list, rows: list[dict]) -> list:
    """'ZINC PLATED' above a block of lines is a heading too, when the reads used it for lines and there is more than one."""
    contexts = [words_of(r["context_text"]) for r in rows if r["context_text"]]
    alone = [s for s, _ in found if not s.heading and s.source >= 0 and len(s.text.split()) <= 4 and
             any(_find_run(words_of(s.text), c) is not None for c in contexts)]
    if len(alone) + sum(s.heading for s, _ in found) < 2:
        return found
    return [(replace(s, heading=True) if s in alone else s, r) for s, r in found]


def _remarks_for(row: dict | None, found: list[tuple[_Segment, Remark]], places: dict) -> list[Remark]:
    if row is None:
        return [r for _, r in found]
    context = words_of(row["context_text"])
    place = places.get(row["source_text"])
    own = places.get(row["context_text"])                 # the AI gave the line a later heading: the earlier one has ended
    return [r for s, r in found if not _covers(context, words_of(s.text)) and _reaches(s, place, found) and
            not (s.heading and own and place and own[0] == s.source == place[0] and s.at < own[1] < place[1])]


def _covers(context: list[str], segment: list[str]) -> bool:
    return bool(context) and (_find_run(segment, context) is not None or _find_run(context, segment) is not None)


def _reaches(s: _Segment, place: tuple[int, int] | None, found: list) -> bool:
    """A heading holds for the lines below it, until the next heading with a property."""
    if not s.heading or place is None or place[0] != s.source:
        return True
    source, at = place
    return s.at < at and not any(o.heading and o.source == source and s.at < o.at < at for o, _ in found)


_FILE_NOTE = re.compile(r"(?:please )?(?:do not|don't) (?:sort|edit|delete|move|rename|print|fold|filter|unmerge|add|remove)(?: (?:this|the|in|rows?|columns?|cells?|any|or|on|from|of|these))*"
                        r" (?:sheet|form|file|table|list|rows?|columns?|cells?|workbook|document)\W*", re.I)


def find_instructions(read: dict, request: Request) -> str | None:
    """The text that tries to give orders, from the AI's read or from our own patterns."""
    if read.get("instructions_quote") and not _FILE_NOTE.fullmatch(squash(read["instructions_quote"])):
        return squash(read["instructions_quote"])
    for text in [request.subject, *(s.text for s in request.sources), *request.hidden_text]:
        for row in re.split(r"\n|(?<=[.!?])\s+", text):
            if any(p.search(row) for p in INSTRUCTION_PATTERNS):
                return squash(row)[:500]
    return None
