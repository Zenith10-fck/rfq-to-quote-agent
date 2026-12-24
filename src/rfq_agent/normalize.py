"""Cleaning text before it is compared. Pure functions, no I/O."""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

_WS = re.compile(r"\s+")
_COMPANY_SUFFIX = {
    "inc", "incorporated", "llc", "ltd", "limited", "corp", "corporation", "co", "company", "lp", "plc",
}
# Cyrillic and Greek letters that look like Latin ones, so "М6" (Cyrillic) reads as "M6".
_LOOKALIKE = str.maketrans(
    "АВЕКМНОРСТУХаеорсухіјѕԁԛԝІЅЈΑΒΕΖΗΙΚΜΝΟΡΤΥΧοιν",
    "ABEKMHOPCTYXaeopcyxijsdqwISJABEZHIKMNOPTYXoiv",
)
_PUNCT = {
    "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "−": "-", "﹣": "-", "－": "-",
    "“": '"', "”": '"', "„": '"', "″": '"', "‟": '"', "‘": "'", "’": "'", "′": "'", "`": "'",
    "×": "x", "✕": "x", "✖": "x", "∙": " ", "•": " ", "·": " ", "®": "", "™": "", "⌀": " dia ", "ø": " dia ",
    "Ø": " dia ", "\u00a0": " ",
}


def squash(text: str | None) -> str:
    """Collapse all whitespace to single spaces and trim."""
    return _WS.sub(" ", text or "").strip()


@lru_cache(maxsize=4096)
def plain(text: str | None) -> str:
    """Same characters for the same meaning: straight quotes, '1½' as '1-1/2', no look-alike
    letters, no invisible characters. Superscripts stay as they are: 'M6²' must not become 'M62'."""
    out: list[str] = []
    for ch in unicodedata.normalize("NFC", text or ""):
        if ch in _PUNCT:
            out.append(_PUNCT[ch])
            continue
        kind = unicodedata.decomposition(ch).split(" ")[0]
        if kind == "<fraction>":
            fraction = unicodedata.normalize("NFKC", ch).replace("⁄", "/")
            joined = "".join(out).rstrip()
            out = [joined + "-"] if joined[-1:].isdigit() else out
            out.append(fraction)
        elif kind in ("<super>", "<sub>"):
            out.append(f" {ch} ")
        elif unicodedata.category(ch) == "Cf":
            continue
        else:
            out.append(unicodedata.normalize("NFKC", ch).replace("⁄", "/"))
    return "".join(out).translate(_LOOKALIKE)


def norm_code(text: str | None) -> str:
    """Item and part numbers: spaces and dashes ignored, upper case."""
    return re.sub(r"[\s\-]", "", plain(text)).upper()


def norm_name(text: str | None) -> str:
    """Company name for matching: no case, punctuation or legal suffix."""
    words = re.findall(r"[a-z0-9]+", plain(text).lower())
    return " ".join(w for w in words if w not in _COMPANY_SUFFIX)


# A number or a word. Signs count only when they are not normal punctuation.
WORD = re.compile(r"\d+(?:[.,/]\d+)*|\.\d+|[^\W\d_]+|[^\w\s.,;:|/\\()\[\]{}'\"*_!?@#&<>=+~-]")


@lru_cache(maxsize=8192)
def _words(text: str | None) -> tuple[str, ...]:
    return tuple(re.sub(r"(?<=\d),(?=\d{3})", "", w) for w in WORD.findall(plain(text).lower()))


def words_of(text: str | None) -> list[str]:
    """The numbers and words of a text, for comparing a read with the request. '1,000' and '1000' are equal."""
    return list(_words(text))


MONTH = (r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|"
         r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b")          # not "markers" or "deck"


_NUMBER = r"\d[\d,]*(?:\.\d+)?"
NOT_A_QUANTITY = [re.compile(p, re.I) for p in (
    r"\b(?:p\.?o\.?|rfq|rfp|job|wo|work order|ref(?:erence)?|acct|account|invoice|project|building|bldg|page|code|budget|cost cent(?:er|re)|(?:order|quote|req|item|line) ?(?=no\b|number|#))\b"
    r"\s*(?:no\.?|number|#|id)?\s*[:#]?\s*[a-z]{0,5}[-_/ ]?\d[\w/-]*",
    rf"(?:\$|usd|eur|€|£|₹|\brs\.?|\binr|@)\s*{_NUMBER}(?:\s*(?:/|per)?\s*(?:ea|each|pcs?|piece|ft|foot|box|roll|pair|lb)\b)?", rf"\b{_NUMBER}\s*(?:usd|dollars?|cents?)\b",
    rf"\b(?:(?:paid|pay|target|budget)\b(?! (?:for|on)\b)\D{{0,20}}|(?:price[ds]?|cost)\s*(?:is|was|of|at|:|=|max\.?|about|around)?\s*(?=\d*\.\d|\S*\s*(?:each|per|/)|\D*$)(?=\d)){_NUMBER}(?:\s*(?:/|per)?\s*(?:ea|each|pcs?|piece|ft|foot|box|roll|pair|lb)\b)?",
    rf"\b(?:at|max\.?|under|below)\s(?:max\.?\s)?\d*\.\d+(?:\s*(?:/|per)?\s*(?:ea|each|pcs?|piece|ft|foot|box|roll|pair|lb)\b)",
    rf"\b(?:quotes|quoted|quoting|offers|offered|charges?|charged|asks|sells|sold|got|gets|bought|buying|buy)\b\D{{0,20}}(?:\d*\.\d+|{_NUMBER}(?=\s*(?:each|ea\b|/|per\b)))"
    r"(?:\s*(?:/|per)?\s*(?:ea|each|pcs?|piece|ft|foot|box|roll|pair|lb)\b)?",
    rf"\b(?:(?:can|could|will|would) (?:you|u) )?beat (?:\w+ ){{0,3}}{_NUMBER}",
    r"\b(?:by|before|due|until|needed|date)\s*:?\s*\d{1,2}/\d{1,2}(?:/\d{2,4})?\b", r"\b\d{1,2}(?:st|nd|rd|th)\b", r"\b\d{4}-\d{2}-\d{2}\b",
    rf"\b{MONTH}\.?,?\s+(?:\d\d?(?:st|nd|rd|th)?,?\s+)?20\d\d\b", rf"\b{MONTH}\.?\s+\d\d?\b", rf"\b\d\d?\s+{MONTH}\b",
    r"\b\d+\s*(?:business |working )?(?:days?|weeks?|months?|hours?|hrs?|wks?)\b", r"\b\d{1,2}(?::\d{2})?\s*(?:am|pm)\b",
)]


# "Group A", "Lot 3", "hall 7": the name of a part of the list or of a place.
LIST_NAMES = re.compile(r"\b(?:group|section|lot|area|category|block|schedule|zone|batch|annex(?:ure)?|appendix|exhibit|part|list|sheet|table|room|bay|floor|dept|department|hall|dock|gate|"
                        r"plant|machine|building|bldg|station|warehouse|page|line) (?:no\.? ?)?(?:[a-z]|\d{1,3}|[ivx]{1,4})\b(?!\s*\d)", re.I)


def without_references(text: str) -> str:
    """Order numbers, prices and dates are not quantities."""
    t = plain(text)
    for pattern in NOT_A_QUANTITY:
        t = pattern.sub(" ; ", t)
    return t
