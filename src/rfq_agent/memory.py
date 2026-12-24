"""Choices a person made before, per customer. They can be listed and removed."""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from .normalize import norm_code, plain, squash
from .words import parse


@dataclass(frozen=True)
class Choice:
    customer_id: str
    key: str
    words: str
    item_id: str
    chosen_by: str
    chosen_at: str


def memory_key(item_text: str, context: str | None = None, part_no: str | None = None) -> str:
    """The exact words, without quantity. Only case and spacing are ignored."""
    parts = [squash(plain(item_text)).lower().strip(" ,.;"), squash(plain(context)).lower(), norm_code(part_no)]
    return " | ".join(parts).rstrip(" |")


_POINTS_ELSEWHERE = re.compile(r"\b(?:same|ditto|idem|above|previous(?:ly)?|usual(?:ly)?|again|likewise|as before|like before|"
                               r"these|those|this|that|ones?|it|they|them|others?|such|see|drawings?|attach\w*|picture|photo|sketch|sample|below|"
                               r"(?:as|like|from|than)? ?last (?:time|order|month|week|year|quote))\b|(?:^|\s)(?:\"|''|-\"-)(?=\s|$)", re.I)


def points_elsewhere(text: str) -> bool:
    """'Same as above', 'ditto', 'as last time': these words mean another item in another request."""
    return bool(_POINTS_ELSEWHERE.search(plain(text)))


def can_be_remembered(words: str) -> bool:
    """The words must name a product by themselves. 'The zinc ones' or 'M6 x 20' mean something else next time."""
    return not points_elsewhere(words) and parse(words).named in ("named", "vague")


class Memory:
    def __init__(self, choices: list[Choice] | None = None):
        self._choices = {(c.customer_id, c.key): c for c in choices or []}

    def add(self, choice: Choice) -> bool:
        """False, and nothing stored, when the words do not name a product by themselves."""
        if not can_be_remembered(choice.key) or not can_be_remembered(choice.words):
            return False
        self._choices[(choice.customer_id, choice.key)] = choice
        return True

    def find(self, customer_id: str | None, key: str) -> Choice | None:
        return self._choices.get((customer_id, key))

    def remove(self, customer_id: str, key: str) -> bool:
        return self._choices.pop((customer_id, key), None) is not None

    def list(self, customer_id: str | None = None) -> list[Choice]:
        return sorted((c for c in self._choices.values() if customer_id in (None, c.customer_id)), key=lambda c: (c.customer_id, c.key))

    def save(self, path: Path) -> None:
        path.write_text(json.dumps([asdict(c) for c in self.list()], indent=2, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "Memory":
        return cls([Choice(**c) for c in json.loads(path.read_text(encoding="utf-8"))]) if path.exists() else cls()
