"""The decision for one line. The steps follow docs/CONTRACT.md section 4, in that order."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace
from decimal import Decimal

from .catalog import Catalog, Item
from .customers import CustomerMatch
from .memory import Memory, can_be_remembered, memory_key
from .normalize import words_of
from .numbers import Numbers, find_numbers
from .pricing import Priced, Unit, for_item, our_pack, price_line, read_quantity, read_unit, with_item_text
from .short_forms import replaced, with_meanings
from .slots import catalogue_value, kind_of
from .remarks import Remark, contradicts
from .vocabulary import FAMILY_FACTS, ONE_PIECE_UNITS
from .words import Parse, Reading, compare_item, parse, read_as

MAX_OPTIONS = 3
_FOR_ALL = re.compile(r"\b(?:all|both|every\w*|each of|same)\b", re.I)
_KIND_LABEL = {"metal": "material", "rubber": "material", "color": "colour", "gender": "male or female", "cutter": "material",
               "wires": "wire type", "angle": "angle", "strap": "suspension", "handle": "handle", "padding": "padding", "fit": "size",
               "cloth": "material"}


@dataclass
class Line:
    """One line after the read was checked against the request."""
    source_text: str
    item_text: str
    context: str | None = None
    part_no: str | None = None
    qty_text: str | None = None
    uom_text: str | None = None
    plain_words: str | None = None
    meanings: list[tuple[str, str]] = field(default_factory=list)      # what the AI says the short words mean
    unclear: list[str] = field(default_factory=list)      # why the read is not proven
    nearby: list[str] = field(default_factory=list)       # words of the other item in the same sentence
    remarks: list[Remark] = field(default_factory=list)   # properties named outside the lines


@dataclass
class Decision:
    decision: str
    reasons: list[str] = field(default_factory=list)
    ask_for: list[str] = field(default_factory=list)
    ask_values: dict[str, list[str]] = field(default_factory=dict)   # what we stock for each thing we ask
    options: list[dict] = field(default_factory=list)
    sentence: str = ""
    notes: list[str] = field(default_factory=list)
    unknown_words: list[str] = field(default_factory=list)
    quantity: Decimal | None = None
    unit: str | None = None
    memory_key: str = ""
    stopped_by: str | None = None                             # the text outside the line that stopped it


@dataclass
class _Fit:
    """One item with everything that is known about how well it fits."""
    item: Item
    reading: Reading
    compared: dict[str, str]

    @property
    def disagrees(self) -> bool:
        return bool(self.reading.conflicts) or "disagree" in self.compared.values()

    def rank(self) -> tuple:
        values = list(self.compared.values())
        return (values.count("disagree") + 2 * len(self.reading.conflicts), -values.count("agree"), values.count("unsure"),
                len(self.reading.unknown), self.item.item_id)


def read_amount(catalog: Catalog, qty_text: str | None, uom_text: str | None, parsed: Parse) -> tuple[Decimal | None, Unit]:
    """Quantity and unit from everything the line says, also the '(50/box)' in the item text."""
    quantity, rest = read_quantity(qty_text)
    written, in_quantity = read_unit(catalog, uom_text), read_unit(catalog, rest)
    if written.text is None:
        written = in_quantity
    elif in_quantity.text is not None and in_quantity.code != written.code:
        written = Unit(None, f"{rest} {uom_text}")
    return quantity, with_item_text(written, parsed.packs, parsed.units, catalog)


class Matcher:
    def __init__(self, catalog: Catalog, memory: Memory | None = None):
        self.catalog = catalog
        self.memory = memory or Memory()

    def decide(self, line: Line, customer: CustomerMatch) -> Decision:
        numbers, parsed, read_as_words, disputed = self.understand(line, customer.customer_id)
        out = Decision("", memory_key=memory_key(line.item_text, line.context, line.part_no))
        out.notes += [f'Read "{a}" as "{b}".' for a, b in read_as_words + parsed.repairs]
        if disputed:
            line = replace(line, unclear=[*line.unclear, f"The word {_join([chr(34) + w + chr(34) for w in disputed])} can mean more than one thing."])
        out.notes += [f"Number {n} is not on file. Matched by the words." for n in numbers.not_on_file + numbers.buyers_own]
        out.quantity, unit = read_amount(self.catalog, line.qty_text, line.uom_text, parsed)
        out.unit = unit.code
        self._steps(line, parsed, numbers, customer.customer_id, out, _Offer(self.catalog, line, out.quantity, unit, customer.price_list))
        out.reasons = list(dict.fromkeys(out.reasons))
        if out.decision == "auto":
            out.unit = out.options[0]["uom"]
        elif out.unit in ONE_PIECE_UNITS and out.unit != "PR":
            out.unit = for_item(unit, self.catalog.items[out.options[0]["item_id"]]).code if out.options else None
            out.unit = out.unit if out.unit == "EA" else None
        return out

    def understand(self, line: Line, customer_id: str | None) -> tuple[Numbers, Parse, list[tuple[str, str]], list[str]]:
        """The numbers of a line, its words with every proven short form written out, and what was read as what."""
        numbers = find_numbers(self.catalog, line.item_text, line.part_no, customer_id)
        text, read_as_words, disputed = with_meanings(numbers.words, line.context, line.meanings)
        return numbers, parse(text, line.context), read_as_words, disputed

    # -- the steps ----------------------------------------------------------------------------

    def _steps(self, line, parsed: Parse, numbers: Numbers, customer_id, out: Decision, offer: "_Offer") -> None:
        fits = self._fits(parsed)
        candidates = [f for f in fits if f.item.active and not f.disagrees]
        if numbers.found:
            return self._by_number(line, parsed, numbers, candidates, out, offer)
        if numbers.not_on_file and 1 <= len(candidates) <= MAX_OPTIONS:
            out.decision, out.reasons = "choose", ["number_unknown"]
            out.sentence = f"Number {numbers.not_on_file[0]} is not on file. The words fit {_count(candidates)}. Please check."
            return self._finish_choose(candidates, line, out, offer)
        remembered = self.memory.find(customer_id, out.memory_key) if can_be_remembered(out.memory_key) else None
        if remembered:
            fit = self._fit_one(parsed, self.catalog.items[remembered.item_id])
            if fit.item.active and not fit.disagrees:
                out.reasons.append("remembered")
                out.notes.append(f"{remembered.chosen_by} chose this item for the same words on {remembered.chosen_at[:10]}.")
                fit.reading.unknown = []
                return self._single(fit, line, out, offer, "A person chose this item for these words before.")
            out.notes.append("An earlier choice for these words was not used, because it does not fit.")
        if not candidates:
            return self._nothing_fits(line, parsed, fits, out, offer)
        families = _families(candidates)
        if len(families) == 1:
            self._one_family(families[0], candidates, line, out, offer)
            other_type = self._other_type(fits, families[0])
            if other_type and out.decision == "auto":
                out.decision, out.reasons, out.sentence = "choose", ["several_products"], other_type
            return
        self._several_families(families, candidates, line, out, offer)

    def _other_type(self, fits: list[_Fit], family: str) -> str | None:
        """'Washer M16' fits only our flat washer because we stock no lock washer in M16. The buyer may still
        mean a lock washer, so this is a question. 'Bearing 6206' does say the type: only ball bearings have such numbers."""
        others = {f.item.family for f in fits if f.item.family != family and not _is_another_type(f.reading)}
        if not others:
            return None
        labels = [self.catalog.families[f]["label"] for f in sorted(others)]
        gone = [f.item.description for f in fits if f.item.family in others and not f.item.active and not f.disagrees]
        text = f"The words can also mean {_join(labels)}. With these details we only stock {self.catalog.families[family]['label']}."
        return text + (f" {gone[0]} fits too, but we no longer sell it." if gone else "") + " Please check."

    def _by_number(self, line, parsed, numbers: Numbers, candidates, out, offer) -> None:
        text, item = numbers.found[0]
        fit = self._fit_one(parsed, item)
        same = all(i.item_id == item.item_id for _, i in numbers.found)
        if fit.disagrees or not same or not self._family_fits(parsed, item):
            out.decision, out.reasons = "choose", ["number_conflict"]
            out.sentence = f"Number {text} is {item.description}, but the other words do not fit it. Please check which one is right."
            others = [self._fit_one(parsed, i) for _, i in numbers.found[1:]] + sorted(candidates, key=_Fit.rank)
            active = [f for f in [fit] + others if f.item.active]
            return self._finish_choose(active, line, out, offer, keep_order=True)
        if not item.active:
            out.decision, out.reasons = "not_found", ["discontinued"]
            out.sentence = f"Number {text} is {item.description}. We no longer sell it."
            return self._closest(parsed, [item.family], out, offer, line, like=item)
        self._single(fit, line, out, offer, f"Number {text} is on file and nothing else written disagrees.")

    def _single(self, fit: _Fit, line, out, offer, sentence: str) -> None:
        """One candidate is certain by number or by an earlier choice. Steps 6 to 8."""
        if fit.reading.unknown or line.unclear:
            self._could_not_check(fit.reading.unknown, line, out)
            return self._finish_choose([fit], line, out, offer)
        self._accept(fit, line, out, offer, sentence)

    def _nothing_fits(self, line, parsed: Parse, fits, out, offer) -> None:
        if line.unclear:
            out.decision = "choose"
            self._could_not_check([], line, out)
            return self._closest(parsed, parsed.families, out, offer, line)
        gone = [f for f in fits if not f.item.active and not f.disagrees]
        if gone and parsed.named == "named":
            out.decision, out.reasons = "not_found", ["discontinued"]
            out.sentence = f"{min(gone, key=_Fit.rank).item.description} fits, but we no longer sell it."
            return self._closest(parsed, parsed.families, out, offer, line)
        not_understood = parsed.named == "vague" and any(self._read(parsed, f).unknown != self._vague_words(parsed, f) for f in parsed.families)
        if parsed.named == "none" or not_understood:
            return self._unknown_product(line, parsed, out, offer)
        out.decision, out.reasons = "not_found", ["not_in_catalogue"]
        closest = parsed.families or parsed.near
        self._closest(parsed, closest, out, offer, line)
        out.sentence = "We do not stock this product." if not parsed.families else self._why_nothing_fits(out)

    @staticmethod
    def _vague_words(parsed: Parse, family: str) -> list[str]:
        return [p.text for p in parsed.pieces if family in p.meaning.vague]

    def _why_nothing_fits(self, out: Decision) -> str:
        different = [f"{c['label']} {c['written']}" for c in (out.options[0]["comparison"] if out.options else []) if c["status"] == "disagree"]
        return "Nothing in the catalogue fits every written detail." + (f" Not stocked: {', '.join(different)}." if different else "")

    def _unknown_product(self, line, parsed: Parse, out, offer) -> None:
        guess = parse(line.plain_words or replaced(line.item_text, [m for m in line.meanings if m[1]]))
        families = [] if guess.repairs else guess.families
        if parsed.pieces and families:
            out.decision, out.reasons = "choose", ["product_unclear"]
            out.sentence = "We could not tell which product is meant. These are the closest ones we found."
            readings = [self._read(parsed, f) for f in families]
            found = [f for f in self._compare(readings) if f.item.active]
            if [f for f in found if not f.disagrees]:
                found = [f for f in found if not f.disagrees]
            out.unknown_words = [p.text for p in parsed.pieces]
            return self._finish_choose(found, line, out, offer)
        out.decision, out.reasons = "not_found", ["not_in_catalogue"]
        out.sentence = "We could not find a product of ours in these words."

    def _one_family(self, family, candidates, line, out, offer) -> None:
        reading = candidates[0].reading
        missing = [a for a in self.catalog.must_be_written(family) if a not in reading.written]
        if missing:
            out.decision, out.reasons, out.ask_for = "ask", ["missing_attribute"], missing
            labels = [self.catalog.attribute_label(family, a) for a in missing]
            out.sentence = f"{self.catalog.families[family]['label']}: the {_join(labels)} {'is' if len(labels) == 1 else 'are'} not written."
            self._add_unclear(line, out)
            return self._finish_ask(candidates, out, offer)
        unsure = [reading.written[a].text for f in candidates for a, s in f.compared.items() if s == "unsure"]
        unknown = list(dict.fromkeys(reading.unknown + unsure))
        if unknown or line.unclear:
            self._could_not_check(unknown, line, out)
            return self._finish_choose(candidates, line, out, offer)
        if len(candidates) > 1:
            out.decision, out.reasons = "choose", ["several_products"]
            out.sentence = f"The words fit {_count(candidates)}. Please choose."
            return self._finish_choose(candidates, line, out, offer)
        elsewhere = self._words_elsewhere(candidates[0], line)
        if elsewhere:
            out.decision, out.reasons = "choose", ["reading_unclear"]
            out.sentence = f'The request also says "{elsewhere}". It is not clear if that belongs to this line.'
            return self._finish_choose(candidates, line, out, offer)
        self._accept(candidates[0], line, out, offer, "Everything the buyer wrote agrees with this item, and no other item fits.")

    def _several_families(self, families, candidates, line, out, offer) -> None:
        labels = [self.catalog.families[f]["label"] for f in families]
        if len(candidates) <= MAX_OPTIONS:
            out.decision, out.reasons = "choose", ["several_products"]
            out.sentence = f"The words fit {_count(candidates)}: {_join(labels)}. Please choose."
            unknown = min((f.reading.unknown for f in candidates), key=len)
            if line.unclear or unknown:
                self._could_not_check(unknown, line, out, keep=True)
            return self._finish_choose(candidates, line, out, offer)
        readings = {f.item.family: f.reading for f in candidates}
        first = self.catalog.must_be_written(families[0])
        shared = [a for a in first if all(a in self.catalog.must_be_written(f) and a not in readings[f].written for f in families)]
        size_decides = any(self._never_the_same(a, families) for a in shared)
        out.decision, out.reasons = "ask", ["several_products"]
        out.ask_for = shared if size_decides else ["type"] + shared
        out.sentence = f"The words can mean {len(families)} kinds of product: {_join(labels)}."
        self._add_unclear(line, out)
        self._finish_ask(candidates, out, offer)

    def _never_the_same(self, attribute: str, families: list[str]) -> bool:
        """No cut-off wheel has the size of a chop saw wheel, so the size also tells the type."""
        values = [set(self.catalog.families[f]["attributes"][attribute]["values"]) for f in families]
        return sum(map(len, values)) == len(set().union(*values))

    def _words_elsewhere(self, fit: _Fit, line: Line) -> str | None:
        """'All stainless please' in the mail, while this line was matched to a zinc-only item."""
        for text in line.nearby:
            reading = read_as(self.catalog, parse(text), fit.item.family)
            facts = {a: w for a, w in reading.written.items() if a not in fit.reading.written}
            reading.written = facts
            if not _FOR_ALL.search(line.source_text) and self._belongs_to_the_other(text, line, fit.item.family, reading):
                continue
            if reading.conflicts or "disagree" in compare_item(self.catalog, reading, fit.item).values():
                return text
        return None

    def _belongs_to_the_other(self, text: str, line: Line, family: str, reading: Reading) -> bool:
        """'Wedge anchors, zinc' beside socket screws, which we have in black only: the zinc is a word of the anchors.
        It must stand behind their name and before this item."""
        other = parse(text)
        if other.named != "named" or family in other.families:
            return False
        words, own = words_of(line.source_text), set(words_of(line.item_text)) - set(words_of(text))
        name = {w for p in other.pieces if p.meaning.names for w in words_of(p.text)}
        starts = next((i for i, w in enumerate(words) if w in own), 0)
        named = next((i for i, w in enumerate(words) if w in name), len(words))
        if any(w not in words[named:starts] or w in words[:named] + words[starts:] for r in reading.written.values() for w in words_of(r.text)):
            return False                                   # 'nuts and washers, stainless': behind both items it may count for both
        items = [i for i in self.catalog.items.values() if i.family == family]
        return bool(reading.written) and all("disagree" in compare_item(self.catalog, reading, i).values() for i in items)

    # -- finishing ----------------------------------------------------------------------------

    def _could_not_check(self, unknown: list[str], line: Line, out: Decision, keep: bool = False) -> None:
        out.decision = "choose"
        reasons = (["reading_unclear"] if line.unclear else []) + (["unknown_word"] if unknown else [])
        out.reasons = (out.reasons if keep else [r for r in out.reasons if r == "remembered"]) + reasons
        out.unknown_words = unknown
        parts = list(line.unclear)
        if unknown:
            parts.append(f"We could not check {_join([chr(34) + w + chr(34) for w in unknown])} against the catalogue.")
        out.sentence = " ".join(([out.sentence] if keep and out.sentence else []) + parts)

    def _add_unclear(self, line: Line, out: Decision) -> None:
        if line.unclear:
            out.reasons.append("reading_unclear")
            out.sentence = " ".join([out.sentence, *line.unclear])

    def _accept(self, fit: _Fit, line, out, offer, sentence: str) -> None:
        own_words = {a for a, w in fit.reading.written.items() if not w.context}
        unit = offer.price(fit.item).uom or (our_pack(self.catalog, fit.item) or (fit.item.base_uom,))[0]
        remark = next((r for r in line.remarks if contradicts(self.catalog, r, fit.item, own_words, unit, offer.unit.text is not None)), None)
        if remark:
            out.decision, out.reasons, out.stopped_by = "choose", ["reading_unclear"], remark.text
            out.sentence = f'The request also says "{remark.text}". Please check if that changes this line.'
            return self._finish_choose([fit], line, out, offer)
        out.options = [offer.option(fit)]
        out.notes += self._fixed_notes(fit)
        problems = offer.shared_problems([fit])
        if problems:
            out.decision, out.ask_for = "ask", problems
            out.reasons += [f"{p}_unclear" for p in problems]
            out.sentence = " ".join(out.options[0]["price_messages"])
            return
        out.decision, out.sentence = "auto", sentence

    def _finish_choose(self, fits: list[_Fit], line, out, offer, keep_order: bool = False) -> None:
        unique = list({f.item.item_id: f for f in (fits if keep_order else sorted(fits, key=_Fit.rank))}.values())[:MAX_OPTIONS]
        out.options = [offer.option(f) for f in unique]
        if len(unique) == 1:
            out.notes += self._fixed_notes(unique[0])
        problems = offer.shared_problems(unique)
        if problems and unique:
            out.decision, out.ask_for = "ask", out.ask_for + problems
            out.reasons += [f"{p}_unclear" for p in problems]

    def _finish_ask(self, fits: list[_Fit], out, offer) -> None:
        shown = sorted(fits, key=_Fit.rank)
        problems = offer.shared_problems(shown)
        for a in out.ask_for:
            values = [self.catalog.families[f.item.family]["label"] if a == "type" else _with_unit(f.item, a) for f in shown]
            out.ask_values[a] = list(dict.fromkeys(values))
        out.options = [offer.option(f) for f in shown[:MAX_OPTIONS]]
        out.ask_for += problems
        out.reasons += [f"{p}_unclear" for p in problems]

    def _closest(self, parsed: Parse, families, out, offer, line, like: Item | None = None) -> None:
        fits = [f for f in self._compare([self._read(parsed, x) for x in families]) if f.item.active]
        if like:
            fits = [_Fit(f.item, f.reading, _against(self.catalog, f.item, like)) for f in fits]
        fits.sort(key=lambda f: (f.rank()[0], _distance(self.catalog, f, like), f.rank()))
        out.options = [dict(offer.option(f), not_the_same=True) for f in fits[:MAX_OPTIONS]]

    def _fixed_notes(self, fit: _Fit) -> list[str]:
        notes = list(fit.reading.assumed)
        material = FAMILY_FACTS.get(fit.item.family, {}).get("metal")
        if material and not fit.reading.material_written:
            notes.append(f"Material not written. Ours is {material}.")
        for attribute, spec in self.catalog.families[fit.item.family]["attributes"].items():
            written = fit.reading.written.get(attribute)
            if written is None and not spec["must_be_written"] and attribute != "pack":
                only = " only" if len(spec["values"]) == 1 else ""
                notes.append(f"{spec['label'].capitalize()} not written. We stock {_with_unit(fit.item, attribute)}{only}.")
            elif written and written.values[0][0] == "dia":
                notes.append(f"Threads per inch not written. We stock {fit.item.attributes[attribute]} only.")
        return notes

    # -- comparing ----------------------------------------------------------------------------

    def _read(self, parsed: Parse, family: str) -> Reading:
        return read_as(self.catalog, parsed, family)

    def _compare(self, readings: list[Reading]) -> list[_Fit]:
        return [_Fit(i, r, compare_item(self.catalog, r, i)) for r in readings for i in self.catalog.by_family[r.family]]

    def _fits(self, parsed: Parse) -> list[_Fit]:
        readings = [self._read(parsed, f) for f in parsed.families]
        if all(r.conflicts for r in readings):
            readings = [_as_unknown(r) for r in readings]
        return self._compare(readings)

    def _fit_one(self, parsed: Parse, item: Item) -> _Fit:
        reading = self._read(parsed, item.family)
        return _Fit(item, reading, compare_item(self.catalog, reading, item))

    @staticmethod
    def _family_fits(parsed: Parse, item: Item) -> bool:
        return parsed.named == "none" or item.family in parsed.families




def _as_unknown(reading: Reading) -> Reading:
    """'Stainless' on our brass elbow: the catalogue has no material for it, so a person must look."""
    return replace(reading, conflicts=[], unknown=reading.unknown + [text for _, text, _ in reading.conflicts])


def _is_another_type(reading: Reading) -> bool:
    """The words rule this family out by what it is, not by what we happen to stock."""
    number = reading.written.get("number")
    other_numbering = bool(number) and {"ball_bearing": "bearing", "pillow_block": "code"}.get(reading.family) not in (None, number.values[0][0])
    return bool(reading.conflicts) or other_numbering or (reading.family == "chop_saw_wheel" and "size" in reading.written)


class _Offer:
    """Turns an item into an option with its comparison and price."""

    def __init__(self, catalog: Catalog, line: Line, qty: Decimal | None, unit: Unit, price_list: str):
        self.catalog, self.line, self.qty, self.unit, self.price_list = catalog, line, qty, unit, price_list
        self._priced: dict[str, Priced] = {}

    def price(self, item: Item) -> Priced:
        if item.item_id not in self._priced:
            self._priced[item.item_id] = price_line(self.catalog, item, self.price_list, self.line.qty_text, self.qty, self.unit)
        return self._priced[item.item_id]

    def shared_problems(self, fits: list[_Fit]) -> list[str]:
        """Quantity and unit are asked only when no option can use what was written. When the options are
        sold by different units, the question must wait until a person has chosen."""
        found = [self.price(f.item).problems for f in fits]
        sold_by = {(our_pack(self.catalog, f.item) or (f.item.base_uom,))[0] for f in fits}
        return [p for p in ("quantity", "unit") if found and all(p in x for x in found) and (p == "quantity" or len(sold_by) == 1)]

    def option(self, fit: _Fit) -> dict:
        priced = self.price(fit.item)
        comparison = self._comparison(fit)
        return {
            "item_id": fit.item.item_id, "description": fit.item.description, "active": fit.item.active, "not_the_same": False,
            "comparison": comparison, "sentence": _option_sentence(comparison),
            "base_uom": fit.item.base_uom, "uom": priced.uom or (fit.item.base_uom if not priced.problems else None),
            "factor": priced.factor, "unit_price": _money(priced.unit_price), "line_total": _money(priced.line_total),
            "problems": priced.problems, "price_messages": priced.messages,
        }

    def _comparison(self, fit: _Fit) -> list[dict]:
        rows = [{"attribute": kind, "label": _KIND_LABEL.get(kind, kind), "written": text, "ours": ours, "status": "disagree"}
                for kind, text, ours in fit.reading.conflicts]
        for attribute in fit.item.attributes:
            written = fit.reading.written.get(attribute)
            rows.append({"attribute": attribute, "label": self.catalog.attribute_label(fit.item.family, attribute),
                         "written": written.text if written else None, "ours": _with_unit(fit.item, attribute),
                         "status": fit.compared[attribute]})
        return rows


def _families(fits: list[_Fit]) -> list[str]:
    return list(dict.fromkeys(f.item.family for f in fits))


def _against(catalog: Catalog, item: Item, wanted: Item) -> dict[str, str]:
    return {a: "agree" if wanted.attributes.get(a) == value else "disagree" for a, value in item.attributes.items()}


def _distance(catalog: Catalog, fit: _Fit, like: Item | None) -> float:
    """How far the sizes are apart. Only used to sort the closest items."""
    total = 0.0
    for attribute, ours in fit.item.attributes.items():
        written = fit.reading.written.get(attribute)
        wanted = catalogue_value(like.family, attribute, like.attributes[attribute]) if like and attribute in like.attributes else \
            written.values[0] if written else None
        value = catalogue_value(fit.item.family, attribute, ours)
        if wanted and not isinstance(wanted, str) and kind_of(fit.item.family, attribute) != "fact" and wanted[0] == value[0] and \
                all(hasattr(x[1], "numerator") and x[1] > 0 for x in (wanted, value)):
            total += abs(math.log(wanted[1] / value[1]))
    return total


_UNIT_AFTER = {"inch": " in", "wire": " in", "mm": " mm", "metre": " m", "foot": " ft", "yard": " yd", "grit": " grit", "tpi": " TPI",
               "awg": " AWG", "npt": " NPT", "range": " in"}


def _with_unit(item: Item, attribute: str) -> str:
    text = item.attributes[attribute]
    after = _UNIT_AFTER.get(kind_of(item.family, attribute), "")
    return text + after if text[-1:].isdigit() else text


def _option_sentence(comparison: list[dict]) -> str:
    def named(status):
        return [r for r in comparison if r["status"] == status]
    parts = []
    if named("agree"):
        parts.append("Same: " + ", ".join(f"{r['label']} {r['ours']}" for r in named("agree")) + ".")
    if named("disagree"):
        parts.append("Different: " + ", ".join(f"{r['label']} (buyer wrote {r['written']}, this is {r['ours']})" for r in named("disagree")) + ".")
    if named("unsure"):
        parts.append("To check: " + ", ".join(f"{r['label']} (buyer wrote {r['written']}, this is {r['ours']})" for r in named("unsure")) + ".")
    if named("not_written"):
        parts.append("Not written: " + ", ".join(f"{r['label']} (this is {r['ours']})" for r in named("not_written")) + ".")
    return " ".join(parts)


def _money(value: Decimal | None) -> str | None:
    return None if value is None else format(value, "f")


def _join(words: list[str]) -> str:
    words = list(dict.fromkeys(words))
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}" if words else ""


def _count(fits: list) -> str:
    return "one item" if len(fits) == 1 else f"{len(fits)} items"
