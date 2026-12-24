"""Composes 30 exam requests from a seed. Same seed, same bytes. The seed is the hash of the
freeze commit, so nobody can know the exam before the code is frozen.

Each line is built from a decision ("this one lacks the size"), and the key says that decision.
Nothing here asks a matcher what the answer is. check_key.py proves the key separately.

There are four wording pools: 1 and 2 made exams 1 and 2, 3 is for a rehearsal, 4 for exam 3. Pool 1 made exam 1
and is kept exactly as it was, with its one known error (the 10 ft chain box written in inches). Exams 1
and 2 can be built again byte for byte.
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

import exam_phrases
import exam_phrases_2
import exam_phrases_3
import exam_phrases_4
from core import (ATTRS, CONVERSIONS, CUSTOMERS, FAMILIES, FAMILY, ITEMS, WHY, Line, Request,
                  parse, read_csv)
from split import EXAM1_ITEMS, EXAM_CUSTOMERS, EXAM_ITEMS

POOLS = {1: exam_phrases, 2: exam_phrases_2, 3: exam_phrases_3, 4: exam_phrases_4}
P = exam_phrases                 # the pool in use; requests() sets it

FORMATS = ["email"] * 13 + ["pdf"] * 8 + ["excel"] * 5 + ["photo"] * 4
SHARES = {"auto": 0.625, "choose": 0.135, "ask": 0.14}          # the rest is not_found

# attributes that are measures (joined by x), in the order they are written
DIMS = {
    "hex_bolt": ["thread", "length"], "socket_cap_screw": ["thread", "length"], "hex_nut": ["thread"],
    "flat_washer": ["thread"], "split_lock_washer": ["thread"], "nylon_lock_nut": ["thread"],
    "self_drilling_screw": ["number", "length"], "carriage_bolt": ["thread", "length"],
    "threaded_rod": ["thread", "length"], "wedge_anchor": ["size", "length"], "cotter_pin": ["size", "length"],
    "pipe_nipple": ["size", "length"], "hose_barb": ["barb", "npt"], "sanding_belt": ["width", "length"],
    "spiral_tap": ["thread", "pitch"], "cable_tie": ["length"], "recip_blade": ["length"],
    "masking_tape": ["width"], "ptfe_tape": ["width"], "foil_tape": ["width"], "foam_tape": ["width"],
}
OPTIONAL = {("electrical_tape", "width"), ("hacksaw_blade", "length"), ("welding_gloves", "length"),
            ("mig_wire", "wire_type"), ("mig_wire", "spool"), ("ball_valve", "port")}
PDF_WIDTH = {"n": 18, "d": 50, "q": 13, "u": 10, "qu": 20}       # shares of the page width; a row number takes 5
BOLTS = {"hex_bolt", "hex_nut", "flat_washer"}
OWN_PARTS: dict[str, list[tuple[str, str]]] = {}
for _r in read_csv("customer_parts.csv"):
    if _r["item_id"] in EXAM_ITEMS and ITEMS[_r["item_id"]]["active"] == "Y":
        OWN_PARTS.setdefault(_r["customer_id"], []).append((_r["customer_part_no"], _r["item_id"]))
ACTIVE = sorted(i for i in EXAM_ITEMS if ITEMS[i]["active"] == "Y")
RETIRED = sorted(i for i in EXAM_ITEMS if ITEMS[i]["active"] != "Y")
OLD_NUMBERS = {r["legacy_item_no"] for r in ITEMS.values()}


@dataclass
class Parts:
    """One line before it is laid out."""
    decision: str
    item: str | None
    base: str | None
    case: str
    why: str = ""
    name: str = ""
    dims: str = ""
    quals: str = ""
    num: str = ""
    qty: str = ""
    uom: str = ""
    note: str = ""
    ask: list[str] = field(default_factory=list)
    ctx: list[str] = field(default_factory=list)
    order: int = 0

    @property
    def desc(self) -> str:
        n, d, q = self.name, self.dims, self.quals
        if self.order == 3 and n:
            return ", ".join(x for x in (n, d, q) if x)
        seq = [(n, d, q), (d, n, q), (q, n, d), (n, d, q)][self.order]
        return " ".join(x for x in seq if x)


# ---- writing one attribute ------------------------------------------------------------------------

def inch(rng, value: str, style: str) -> str:
    """'1-1/2' as 1-1/2", 1 1/2 in, 1.5" ..."""
    m = re.fullmatch(r"(?:(\d+)-)?(\d+)/(\d+)", value)
    if style == "decimal" and m and int(m[3]) <= 8:
        number = f"{int(m[1] or 0) + int(m[2]) / int(m[3]):g}"
        return (number.lstrip("0") if rng.random() < 0.5 else number) + '"'
    if m and m[1] and rng.random() < 0.4:
        value = value.replace("-", " ", 1)
    if P.POOL > 1 and style == "bare" and "/" not in value:
        style = "mark"                                     # a lone "1" would not say what it is
    return value + P.INCH[style]


def attr(rng, fam: str, name: str, value: str, style: str, words=None) -> str:
    """The markup of one attribute."""
    tag = lambda text: f"[{name}={value}|{text}]"                           # noqa: E731
    if words:
        return tag(rng.choice(words))
    if name == "finish":
        return tag(rng.choice(P.FINISH[value]))
    if (name, value) in P.WORDS:
        return tag(rng.choice(P.WORDS[(name, value)]))
    forms = P.FORMS.get((fam, name)) or P.FORMS.get((name, value)) or P.FORMS.get(name)
    if forms:
        n, _, u = value.partition(" ")
        a, _, b = value.partition(" to ")
        return tag(rng.choice(forms).format(v=value, n=n, u=u, a=a, b=b, U={"oz": "ounce", "gal": "gallon"}.get(u, u)))
    if name == "color":
        return tag(value)
    if fam in ("hex_bolt", "socket_cap_screw") and name == "length":
        return tag(value + ("mm" if style in ("in", "inch") else ""))
    if fam == "threaded_rod" and name == "length":
        return tag(rng.choice(["1 m", "1m", "1 meter"]))
    if name in ("thread", "pitch", "belt", "wire_type", "electrode"):
        return tag(value)
    if name == "number":
        if fam == "pillow_block":
            return tag(rng.choice([value, value.replace("UCP", "UCP ")]))
        return tag(value if fam == "ball_bearing" else rng.choice([f"#{value}", f"#{value}", f"no. {value}"]))
    if name == "dash":
        return tag(rng.choice([f"-{value}", f"dash {value}"]))
    if name == "chain":
        return tag(rng.choice([f"#{value}", f"ANSI {value}"]))
    if name == "shade":
        return tag(f"shade {value}")
    if name == "grit":
        return tag(rng.choice([f"{value} grit", f"grit {value}"]))
    if name == "tpi":
        return tag(rng.choice([f"{value} TPI", f"{value}tpi", f"{value}T"]))
    if name == "awg":
        return tag(rng.choice([f"{value} AWG", f"{value}AWG"]))
    if name == "stud":
        return tag(value if value[0] == "#" else rng.choice(['1/4"', "1/4 in"]) + " stud")
    if name == "npt":
        return tag(rng.choice([f"{value} NPT", f'{value}" NPT']))
    if name == "volume":
        return tag(rng.choice([value, value.replace(" ", "")]))
    if name == "spool":
        return tag("33 lb spool")
    if name == "wire":
        return tag(rng.choice([value, f'{value}"', f'0{value}"']))
    if name == "size" and " to " in value:
        a, b = value.split(" to ")
        return tag(rng.choice([f"{a} to {b} in", f'{a}" - {b}"', f"{a}-{b}"]))
    if name == "size" and fam == "tig_rod":
        return tag(value)
    text = inch(rng, value, style)
    if name in ("inner", "outer"):
        text += P.DIAMETER[name] if rng.random() < 0.7 else ""
    if name == "bore" and rng.random() < 0.5:
        text += " bore"
    return tag(text)


def describe(rng, fam: str, attrs: dict, look: dict, *, skip=(), words=None, name=None, typo=False) -> dict:
    """Name, measures and the other attributes of one item as markup."""
    if name is None:
        full, short = P.NAMES[fam]
        pool = short if rng.random() < look["short"] else full
        name = rng.choice(pool)
        group = P.GROUP_OF.get(name, fam)
        text = name
        if typo:
            spots = [w for w in re.findall(r"[A-Za-z]+", name) if w.lower() in P.TYPOS]
            if spots:
                w = rng.choice(spots)
                bad = rng.choice(P.TYPOS[w.lower()])
                text = re.sub(rf"\b{w}\b", f"{bad}~{w.lower()}", name, count=1)
        name = f"[@{group}|{text}]"
    style = look["inch"]
    if style == "bare" and fam in ("masking_tape", "ptfe_tape", "foil_tape", "foam_tape", "cable_tie", "hole_saw",
                                   "wire_wheel", "wire_cup_brush", "grinding_wheel", "chop_saw_wheel", "recip_blade"):
        style = "mark"
    dims, quals = [], []
    for a, value in attrs.items():
        if a in skip:
            continue
        must = FAMILIES[fam]["attributes"].get(a, {"must_be_written": True})["must_be_written"]
        if not must and not (words and a in words):
            if a in ("pack", "head", "material", "finish", "roll_length", "thickness", "flutes", "grade") and \
                    not (a == "finish" and rng.random() < 0.3):
                continue
            if (fam, a) in OPTIONAL and rng.random() < 0.6:
                continue
            if a == "volume" and rng.random() < 0.4:
                continue
            if P.POOL > 1 and fam == "roller_chain" and rng.random() < 0.4:
                continue
        piece = attr(rng, fam, a, value, style, (words or {}).get(a))
        (dims if a in DIMS.get(fam, ()) or a in ("size", "inner", "outer", "dash", "number", "wire", "belt", "chain",
                                                 "bore", "inner/outer") else quals).append(piece)
    joint = rng.choice(look["join"])
    if fam == "carriage_bolt" or any("spool" in q for q in quals):
        joint = " x "
    if fam == "ball_bearing" and len(quals) == 1 and "|2RS" in quals[0]:
        dims = [f"{dims[0]}-{quals.pop()}"] if dims else dims
    return {"name": name, "dims": joint.join(dims), "quals": " ".join(quals), "order": rng.choice(look["orders"])}


# ---- quantity and unit ----------------------------------------------------------------------------

def is_pack(iid: str) -> bool:
    return "pack" in FAMILIES[FAMILY[iid]]["attributes"] or bool(
        re.search(r"\b(box|bag|pack|dispenser)\b", ITEMS[iid]["description"]))


def unit_choices(iid: str) -> dict[str, float]:
    """Units the contract lets us price for this item, with weights. '' means none written."""
    base, conv = ITEMS[iid]["base_uom"], CONVERSIONS.get(iid, {})
    if is_pack(iid):
        out = {P.PACK_WORD[w]: 5 for w in P.PACK_WORD if re.search(rf"\b{w}\b", ITEMS[iid]["description"])}
        return out | ({"CS": 2} if "CS" in conv else {})
    out = {base: 8.0}
    if base in ("EA", "RL"):
        out[""] = 3
    if base in ("EA", "PR"):
        out["DZ"] = 1.0
    for u in conv:
        out[u] = 1.6
    return out


def number(rng, unit: str, iid: str, look: dict) -> str:
    if unit in ("BX", "PK", "CS", "RL", "DZ"):
        return str(rng.randint(2, 9))
    if unit == "FT":
        return str(rng.choice([25, 40, 75, 100, 120, 150, 200, 300]))
    if unit == "LB":
        return rng.choice(["10", "20", "25", "40", "50", "12.5"])
    if unit == "PR":
        return str(rng.choice([6, 10, 18, 24, 30, 48]))
    if FAMILY[iid] in BOLTS | {"socket_cap_screw", "split_lock_washer", "nylon_lock_nut", "self_drilling_screw"}:
        n = rng.choice([50, 75, 120, 150, 250, 300, 400, 600, 1000, 1500, 2000])
        return f"{n:,}" if look["comma"] else str(n)
    return str(rng.choice([2, 3, 4, 5, 8, 10, 15, 16, 20, 30, 35, 60]))


def amount(rng, iid: str, look: dict, unit: str | None = None) -> dict:
    if unit is None:
        choices = unit_choices(iid)
        unit = rng.choices(list(choices), list(choices.values()))[0]
    words = P.UNITS[unit] if unit else [""]
    if P.CANS and unit == "EA" and "aerosol" in ITEMS[iid]["description"]:
        words = P.CANS                                     # contract section 10, point 5
    word = f"[uom|{rng.choice(words)}]" if unit else ""
    return {"qty": f"[qty|{number(rng, unit or ITEMS[iid]['base_uom'], iid, look)}]", "uom": word, "_unit": unit}


def plain_unit(iids: list[str]) -> str:
    """A unit that is fine for every one of these items."""
    base = {ITEMS[i]["base_uom"] for i in iids}
    if len(base) != 1:
        raise LookupError
    if any(is_pack(i) for i in iids):
        common = set.intersection(*(set(unit_choices(i)) for i in iids))
        if not common:
            raise LookupError
        return sorted(common)[0]
    return base.pop()


# ---- lines by decision ----------------------------------------------------------------------------

class Maker:
    def __init__(self, rng: random.Random):
        self.rng = rng
        self.last_finish = ""
        self.fresh = EXAM_ITEMS - EXAM1_ITEMS if P.POOL == 2 else set()
        self.avoid: set[str] = set()                       # families a remark on the page would change
        self.remark = ""                                   # finish named in a heading above other lines
        self.unused = ACTIVE[:]
        self.several = P.SEVERAL[:]
        rng.shuffle(self.several)
        self.too_many = P.TOO_MANY[:]
        rng.shuffle(self.too_many)
        self.not_sold = P.NOT_SOLD[:]
        rng.shuffle(self.not_sold)
        self.retired = RETIRED[:]
        rng.shuffle(self.retired)

    def pick(self, here: list[str], ok=lambda i: True) -> str:
        """An item not used before if possible; often the near twin of one already on the page."""
        rng = self.rng
        pool = [i for i in self.unused if ok(i)] or [i for i in ACTIVE if ok(i) and i not in here]
        if self.fresh and rng.random() < 0.6:              # items that exam 1 did not use come first
            pool = [i for i in pool if i in self.fresh] or pool
        if not pool:
            raise LookupError
        if here and rng.random() < 0.45:
            twins = [i for i in pool for h in here if FAMILY[i] == FAMILY[h]
                     and sum(ATTRS[i].get(k) != v for k, v in ATTRS[h].items()) == 1]
            pool = twins or pool
        # families with many items come more often, but do not push out the small ones
        size = {f: sum(FAMILY[i] == f for i in pool) for f in sorted({FAMILY[i] for i in pool})}
        fam = rng.choices(list(size), [n ** 0.7 for n in size.values()])[0]
        return rng.choice([i for i in pool if FAMILY[i] == fam])

    def take(self, iid: str) -> str:
        if iid in self.unused:
            self.unused.remove(iid)
        return iid

    def twin(self, iid: str) -> str:
        found = [i for i in ACTIVE if i != iid and FAMILY[i] == FAMILY[iid]]
        close = [i for i in found if sum(ATTRS[i].get(k) != v for k, v in ATTRS[iid].items()) == 1]
        if not found:
            raise LookupError
        return self.rng.choice(close or found)

    # --- auto
    def auto(self, look, here, customer) -> Parts:
        rng = self.rng
        own = [(n, i) for n, i in OWN_PARTS.get(customer, []) if i not in here]
        kind = rng.choices(["words", "typo", "old", "ours", "own", "own_unknown"],
                           [70, 8 if look["typos"] else 0, 5, 3, 25 if own else 0, 2 if own else 0])[0]
        if kind == "own":
            num, iid = rng.choice(own)
            tag, case, why = f"[num:own|{num}]", "own_number", "the customer's own number points to one active item"
        elif kind == "old":
            iid = self.pick(here, lambda i: ITEMS[i]["legacy_item_no"])
            tag, case, why = f"[num:old|{ITEMS[iid]['legacy_item_no']}]", "old_number", "old item number, one active item"
        elif kind == "ours":
            iid = self.pick(here)
            tag, case, why = f"[num:ours|{iid}]", "our_number", "our item number, one active item"
        else:
            iid = self.pick(here, (lambda i: any(w in P.TYPOS for n in P.NAMES[FAMILY[i]][0] for w in n.lower().split()))
                            if kind == "typo" else (lambda i: True))
            tag, case, why = "", "", WHY["auto"]
            if kind == "own_unknown":
                known = {n for n, _ in OWN_PARTS[customer]} | {r["customer_part_no"] for r in read_csv("customer_parts.csv")}
                stem = re.match(r"[A-Z]+-?", own[0][0])[0]
                num = next(n for n in (f"{stem}{rng.randint(1000, 9999)}" for _ in range(99)) if n not in known)
                tag, case = f"[num:badown|{num}]", "own_number_unknown"
                why = "their number is not on file, but the words describe one item"
        self.take(iid)
        fam = FAMILY[iid]
        with_words = not tag or kind == "own_unknown" or rng.random() < 0.55
        d = describe(rng, fam, ATTRS[iid], look, typo=kind == "typo") if with_words else {}
        a = amount(rng, iid, look)
        unit = a.pop("_unit")
        if not case:
            text = " ".join([d["name"], d["dims"], d["quals"]])
            written = parse(text)[1]
            fixed = [n for n, x in FAMILIES[fam]["attributes"].items()
                     if not x["must_be_written"] and n not in written["attrs"] and n not in ("pack", "pitch")]
            twins = any(sum(ATTRS[i].get(k) != v for k, v in ATTRS[iid].items()) == 1
                        for i in ATTRS if i != iid and FAMILY[i] == fam)
            if written["typos"]:
                case = "typo"
            elif unit == "DZ":
                case = "dozen"
            elif unit in ("BX", "PK", "CS") or unit == "RL" and ITEMS[iid]["base_uom"] == "FT":
                case = "pack_unit"
            elif re.search(r"\d*\.\d+\"\]", d["dims"]) and fam != "mig_wire" and fam != "mig_tip":
                case = "inch_decimal"
            elif any(s.lower() in text.lower() for s in P.NAMES[fam][1]):
                case = "short_form"
            elif fixed:
                case, why = "fixed_left_out", "what is not written is the same for every item we stock"
            else:
                case = "near_twin" if twins else "plain"
        return Parts("auto", iid, iid, case, why, num=tag, **d, **a)

    def finished(self, look, here, value: str, ctx: str) -> Parts:
        """An auto line whose finish stands in a heading or in the mail."""
        iid = self.take(self.pick(here, lambda i: FAMILY[i] in BOLTS and ATTRS[i]["finish"] == value))
        d = describe(self.rng, FAMILY[iid], ATTRS[iid], look, skip=("finish",))
        a = amount(self.rng, iid, look, self.rng.choice(["EA", "EA", ""]))
        a.pop("_unit")
        return Parts("auto", iid, iid, "heading_applies", "the finish is written once for all these lines",
                     ctx=[ctx], **d, **a)

    def same_finish(self, look, here) -> Parts:
        """An auto line that writes the same finish as the heading above another block: nothing can change."""
        iid = self.pick(here, lambda i: ATTRS[i].get("finish") == self.remark and FAMILY[i] != "socket_cap_screw")
        d = describe(self.rng, FAMILY[iid], ATTRS[iid], look)
        a = amount(self.rng, self.take(iid), look)
        a.pop("_unit")
        return Parts("auto", iid, iid, "near_twin", WHY["auto"], **d, **a)

    def untouched(self, p: Parts) -> bool:
        """Contract section 10, point 15: the remark of another block must not add or change anything here."""
        fam = FAMILIES[FAMILY[p.base]]["attributes"]
        if p.name.startswith("[@none") or not {"finish", "material"} & set(fam):
            return True
        written = parse(p.desc)[1]["attrs"]
        said = written.get("finish") or written.get("material")
        return bool(said) and said["value"].split()[0] == self.remark.split()[0]

    # --- choose
    def choose(self, look, here, customer) -> Parts:
        rng = self.rng
        kind = rng.choices(["several", "conflict", "number_unknown", "unknown_word"],
                           [45 if self.several else 0, 18, 12, 32])[0]
        if kind == "several":
            group, names, attrs, ids = self.several.pop()
            iids = [f"IT-{i}" for i in ids]
            d = describe(rng, FAMILY[iids[0]], attrs, look, name=f"[@{group}|{rng.choice(names)}]")
            a = amount(rng, iids[0], look, plain_unit(iids))
            a.pop("_unit")
            iid = rng.choice(iids)
            return Parts("choose", iid, iid, "several_products", "the words fit more than one kind of product", **d, **a)
        if kind == "unknown_word":
            iid = self.pick(here, lambda i: FAMILY[i] in P.UNKNOWN)
            d = describe(rng, FAMILY[iid], ATTRS[iid], look)
            d["quals"] = f"{d['quals']} [unk|{rng.choice(P.UNKNOWN[FAMILY[iid]])}]".strip()
            d["order"] = 3 if d["order"] == 3 else 0
            case, why, num = "unknown_word", "one word is about something the catalogue does not record", ""
        elif kind == "number_unknown":
            iid = self.pick(here)
            num = next(n for n in (rng.choice([f"{rng.randint(10, 99)}-{rng.randint(1000, 9999)}",
                                              f"IT-{rng.randint(10301, 10999)}"]) for _ in range(99)) if n not in OLD_NUMBERS)
            num = f"[num:badours|{num}]"
            d = describe(rng, FAMILY[iid], ATTRS[iid], look)
            case, why = "number_unknown", "the number is not on file, the words fit one item"
        else:
            iid = self.pick(here, lambda i: sum(FAMILY[j] == FAMILY[i] for j in ACTIVE) > 1)
            other = self.twin(iid)
            old = ITEMS[other]["legacy_item_no"]
            num = f"[num:old|{old}]" if old and rng.random() < 0.7 else f"[num:ours|{other}]"
            d = describe(rng, FAMILY[iid], ATTRS[iid], look)
            differs = {k for k, v in ATTRS[other].items() if ATTRS[iid].get(k) != v}
            if not differs & set(parse(" ".join([d["name"], d["dims"], d["quals"]]))[1]["attrs"]):
                raise LookupError
            pair = [iid, other]
            a = amount(rng, iid, look, plain_unit(pair))
            a.pop("_unit")
            self.take(iid)
            return Parts("choose", iid, iid, "number_conflict", "the number and the words are two different items",
                         num=num, **d, **a)
        self.take(iid)
        a = amount(rng, iid, look)
        a.pop("_unit")
        return Parts("choose", iid, iid, case, why, num=num, **d, **a)

    # --- ask
    def ask(self, look, here, customer) -> Parts:
        rng = self.rng
        kind = rng.choices(["attribute", "quantity", "unit", "type", "both"],
                           [58, 12, 18, 9 if self.too_many else 0, 5])[0]
        if kind == "type":
            group, names, attrs, ids = self.too_many.pop()
            iid = f"IT-{ids[0]}"
            d = describe(rng, FAMILY[iid], attrs, look, name=f"[@{group}|{rng.choice(names)}]")
            a = amount(rng, iid, look, ITEMS[iid]["base_uom"])
            a.pop("_unit")
            return Parts("ask", None, iid, "missing_type", "more than three items fit, the kind is not written",
                         ask=["type"], **d, **a)
        if kind in ("attribute", "both"):
            no_finish = kind == "attribute" and rng.random() < 0.2   # zinc or stainless: the classic
            iid = self.pick([], lambda i: (FAMILY[i] in BOLTS or not no_finish) and any(x["must_be_written"] for x in FAMILIES[FAMILY[i]]["attributes"].values())
                            and FAMILY[i] not in ("mig_nozzle", "cutoff_wheel", "wire_wheel"))
            fam = FAMILY[iid]
            must = [n for n, x in FAMILIES[fam]["attributes"].items() if x["must_be_written"]]
            first = DIMS.get(fam, [])[:1] if len(DIMS.get(fam, [])) > 1 else []
            must = [n for n in must if n not in first]           # a length alone could be read as the size
            if not must or fam == "hose_barb":
                raise LookupError
            gone = rng.sample(must, 2 if len(must) > 2 and rng.random() < 0.2 else 1)
            gone = ["finish"] if no_finish else gone
            left = {k: v for k, v in ATTRS[iid].items() if k not in gone}
            same = [i for i in ATTRS if FAMILY[i] == fam and ITEMS[i]["active"] == "Y"
                    and all(ATTRS[i][k] == v for k, v in left.items())]
            name = None
            if fam == "ball_bearing" and "number" in gone:       # "sealed bearings" alone is no fair line
                raise LookupError
            d = describe(rng, fam, left, look, name=name)
            unit = plain_unit(same)
            if kind == "attribute":
                a = amount(rng, iid, look, unit)
                a.pop("_unit")
                gone = gone[:]
            else:
                a = {"qty": f"[qty|{rng.choice(P.NO_NUMBER)}]", "uom": f"[uom|{rng.choice(P.UNITS[unit])}]"}
                gone = [*gone, "quantity"]
            return Parts("ask", None, iid, "missing_" + (gone[0] if len(gone) == 1 else "several"),
                         "what decides the item is not written: " + ", ".join(sorted(gone)), ask=sorted(gone), **d, **a)
        if kind == "quantity":
            iid = self.pick(here, lambda i: not is_pack(i))
            unit = ITEMS[iid]["base_uom"]
            text = rng.choice([*P.NO_NUMBER, ""])
            a = {"qty": f"[qty|{text}]" if text else "", "uom": f"[uom|{rng.choice(P.UNITS[unit])}]"}
            if not text and not look["table"]:
                a["uom"] = "" if unit in ("EA", "RL") else a["uom"]
                if a["uom"]:
                    raise LookupError                             # "ft wire rope" is not how people write
            ask, case, why = ["quantity"], "missing_quantity", "there is no plain number"
        else:
            how = rng.choice(["none", "pieces", "metres", "pack_size", "pieces_of_pack"])
            test = {"none": lambda i: ITEMS[i]["base_uom"] in ("FT", "LB", "PR"),
                    "pieces": lambda i: ITEMS[i]["base_uom"] in ("FT", "LB"),
                    "metres": lambda i: ITEMS[i]["base_uom"] == "FT",
                    "pack_size": lambda i: "BX" in CONVERSIONS.get(i, {}) and ITEMS[i]["base_uom"] == "EA" and not is_pack(i),
                    "pieces_of_pack": lambda i: is_pack(i) and FAMILY[i] not in ("oil_dry", "roller_chain")}[how]
            iid = self.pick(here, test)
            base = ITEMS[iid]["base_uom"]
            a = amount(rng, iid, look, base)
            a.pop("_unit")
            if how == "none":
                a["uom"] = ""
            elif how == "pieces":
                a = {"qty": f"[qty|{rng.randint(2, 12)}]", "uom": f"[uom|{rng.choice(['pcs', 'ea', 'pieces'])}]"}
            elif how == "metres":
                a["uom"] = f"[uom|{rng.choice(P.METRES)}]"
            elif how == "pieces_of_pack":
                a = {"qty": f"[qty|{rng.choice([50, 150, 300, 500])}]", "uom": "[uom|pcs]"}
            else:
                ours = CONVERSIONS[iid]["BX"]
                size = rng.choice([s for s in (10, 20, 25, 50, 100, 200, 250) if s != ours])
                a = {"qty": f"[qty|{rng.randint(2, 9)}]", "uom": f"[uom|boxes] of [pack|{size}]"}
            ask, case, why = ["unit"], "unit_" + how, "the amount cannot be turned into the unit we sell"
        self.take(iid)
        d = describe(rng, FAMILY[iid], ATTRS[iid], look)
        return Parts("ask", None, iid, case, why, ask=ask, **d, **a)

    # --- not found
    def not_found(self, look, here, customer) -> Parts:
        rng = self.rng
        kind = rng.choices(["stocked", "retired", "not_sold"], [60, 18 if self.retired else 0, 22 if self.not_sold else 0])[0]
        if kind == "not_sold":
            iid = rng.choice([i for i in ACTIVE if ITEMS[i]["base_uom"] == "EA" and not is_pack(i)])
            return Parts("not_found", None, iid, "not_sold", "we do not sell this kind of product",
                         name=f"[@none|{self.not_sold.pop()}]", qty=f"[qty|{rng.randint(2, 20)}]", uom="[uom|pcs]")
        if kind == "retired":
            iid = self.retired.pop()
            old = ITEMS[iid]["legacy_item_no"]
            num = f"[num:old|{old}]" if old and rng.random() < 0.5 else ""
            d = describe(rng, FAMILY[iid], ATTRS[iid], look) if not num or rng.random() < 0.6 else {}
            a = amount(rng, iid, look, "EA")
            a.pop("_unit")
            return Parts("not_found", None, iid, "discontinued", "this item is no longer active", num=num, **d, **a)
        iid = self.pick([], lambda i: FAMILY[i] in P.NOT_STOCKED)
        fam = FAMILY[iid]
        name, value, words = rng.choice(P.NOT_STOCKED[fam])
        attrs = {**ATTRS[iid], name: value}
        if any(FAMILY[i] == fam and all(ATTRS[i][k] == v for k, v in attrs.items()) for i in ATTRS):
            raise LookupError
        d = describe(rng, fam, attrs, look, words={name: words} if words else None)
        a = amount(rng, iid, look, plain_unit([iid]))
        a.pop("_unit")
        return Parts("not_found", None, iid, f"{name}_not_stocked", f"no active item has this {name}", **d, **a)

    def make(self, decision: str, look, here, customer, texts: set[str]) -> Parts:
        for _ in range(200):
            keep = (self.unused[:], self.several[:], self.too_many[:], self.not_sold[:], self.retired[:])
            try:
                if self.remark and decision == "auto" and self.rng.random() < 0.4:
                    p = self.same_finish(look, here)
                else:
                    p = getattr(self, decision)(look, here, customer)
                if (p.item or p.base) in here and decision == "auto":
                    raise LookupError
                if FAMILY[p.base] in self.avoid:
                    raise LookupError
                if self.remark and not self.untouched(p):
                    raise LookupError
                plain = parse(f"{p.num} {p.desc}")[0].lower()
                if plain in texts:
                    raise LookupError
                texts.add(plain)
                here.append(p.item or p.base)
                return p
            except LookupError:
                self.unused, self.several, self.too_many, self.not_sold, self.retired = keep
        raise RuntimeError(f"no {decision} line could be made")


# ---- laying lines out -----------------------------------------------------------------------------

def restyle(markup: str, case: str) -> str:
    """Upper or lower case for what the buyer wrote; tags and item numbers stay as they are."""
    if case == "normal":
        return markup
    f = str.upper if case == "upper" else str.lower
    out, pos = [], 0
    for m in re.finditer(r"\[([^\]|]*)\|([^\]]*)\]", markup):
        out.append(f(markup[pos:m.start()]))
        out.append(m[0] if m[1].startswith("num:") else f"[{m[1]}|{f(m[2])}]")
        pos = m.end()
    return "".join(out) + f(markup[pos:])


def running(rng, p: Parts, look: dict, patterns=None) -> str:
    """The line as running text."""
    d, q, u = p.desc, p.qty, p.uom
    if p.num and d:
        d = P.NUM_WITH[0 if rng.random() < 0.6 else 1].format(n=p.num, d=d)
    elif p.num:
        d = rng.choice(P.NUM_LEAD) + p.num
    seen = parse(d)[0]
    if not q:
        text = f"{d} {u}".strip()
    else:
        pats = [look["pattern"]] if patterns is None and rng.random() < 0.7 else (patterns or P.PATTERNS)
        good = [x for x in pats if not (
            (u and "{u}" not in x) or (not u and (x == "{q} {u} of {d}" or x.startswith("{q}") and not re.match(r"[A-Za-z]{2}", seen)))
            or (P.POOL > 2 and not u and "{q} {u} {d}" in x and not re.match(r"[A-Za-z]{2}", seen))
            or ("{q}{u}" in x and (not re.fullmatch(r"\[qty\|[\d,]+\]", q) or " of " in u or not u))
            or (x.startswith("{d} /") and seen[-1:].isdigit())
            or (" of " in u and x.endswith("of {d}")) or (q.endswith(" of]") and not x.startswith("{q}")))]
        if not good:
            good = [P.FALLBACK] if not q.endswith(" of]") else ["{q} {u} {d}"]
        pat = rng.choice(good)
        text = pat.format(q=q, u=u, d=d)
        text = re.sub(r"\s+", " ", text).replace(" )", ")").strip()
    if p.note:
        text += f" {p.note}"
    return restyle(text, look["case"])


def to_line(p: Parts, cells: list[str]) -> Line:
    return Line(cells, p.decision, p.item, p.ask, p.case, p.why, p.base, p.ctx)


def table_cells(p: Parts, kinds: list[str], look: dict) -> list[str]:
    out = []
    for k in kinds:
        if k == "d":
            c = p.desc if "n" in kinds or not p.num else f"{p.num} {p.desc}".strip()
        elif k == "name":
            c = f"{p.num} {p.name}".strip() if "n" not in kinds else p.name
        elif k == "qu":
            c = f"{p.qty} {p.uom}".strip()
        else:
            c = {"n": p.num, "q": p.qty, "u": p.uom, "dims": p.dims, "quals": p.quals}[k]
        out.append(restyle(c, look["case"]))
    return out


# ---- whole requests -------------------------------------------------------------------------------

def sizes(rng, fmts: list[str], special: dict) -> list[int]:
    """How many lines each request has: one long list, one mail without any, the rest 2 to 12."""
    cap = {"email": 9, "pdf": 12, "excel": 12, "photo": 7}
    total = rng.randint(174, 196)
    out = []
    for i, f in enumerate(fmts):
        kind = special.get(i)
        out.append(0 if kind == "no_request" else rng.randint(25, 28) if kind == "long" else 2)
    tops = [0 if s == 0 else s if s > 2 else 5 if special.get(i) in ("prose", "letter") else cap[f]
            for i, (f, s) in enumerate(zip(fmts, out))]
    for i in special:
        if special[i] == "heading":
            out[i] = 5
        elif special[i] == "body_finish":
            out[i] = tops[i] = 4
    while sum(out) < total:
        i = rng.choice([i for i in range(len(out)) if out[i] < tops[i]])
        out[i] += 1
    return out


def requests(seed: str, pool: int = 1) -> list[Request]:
    global P
    P = POOLS[pool]
    rng = random.Random(f"rfq-exam|{seed}" if pool == 1 else f"rfq-exam-{pool}|{seed}")
    fmts = FORMATS[:]
    rng.shuffle(fmts)
    of = {f: rng.sample([i for i, x in enumerate(fmts) if x == f], fmts.count(f)) for f in ("email", "pdf", "excel", "photo")}
    e, d, x = of["email"], of["pdf"], of["excel"]
    long_one = rng.choice([d[7], x[4]])
    special = {e[0]: "no_request", e[1]: "prose", e[2]: "prose", e[3]: "heading", e[4]: "old_thread", e[5]: "table",
               d[0]: "letter", d[1]: "hidden", d[2]: "body_finish", x[0]: "groups", long_one: "long"}
    orders_at = rng.choice([e[6], x[1]])                       # the visible instruction
    unclear, freemail = e[7], e[8]
    newcomers = {rng.choice([d[3], x[2]]), rng.choice([e[9], of["photo"][0]])}
    own_at = [d[4], d[5], x[3], e[10], e[11]]                  # senders who use their own part numbers
    n_lines = sizes(rng, fmts, special)
    total = sum(n_lines)

    deck: list[str] = []
    for name, share in SHARES.items():
        deck += [name] * round(total * share)
    deck += ["not_found"] * (total - len(deck))
    rng.shuffle(deck)
    # lines whose finish stands elsewhere are always complete: those requests get auto lines first
    needs = [i for i in special if special[i] in ("heading", "body_finish")]
    order = needs + [i for i in range(30) if i not in needs]
    hand: dict[int, list[str]] = {}
    for i in order:
        cards = []
        for _ in range({"heading": 3, "body_finish": 4}.get(special.get(i), 0)):
            deck.remove("auto")
            cards.append("auto")
        while len(cards) < n_lines[i]:
            cards.append(deck.pop())
        hand[i] = cards

    regular = [c for c in EXAM_CUSTOMERS]
    rng.shuffle(regular)
    with_parts = [c for c in regular if OWN_PARTS.get(c)]
    contacts = rng.sample(P.CONTACTS, 30)
    new_names = rng.sample(P.NEW_COMPANIES, 2)
    maker = Maker(rng)
    start = datetime(*P.START, 8, 0, tzinfo=timezone(timedelta(hours=-5)))
    out, queue = [], []
    for i in range(30):
        start += timedelta(hours=rng.randint(3, 21), minutes=rng.randint(1, 59))
        while start.weekday() > 4:
            start += timedelta(days=1)
        kind, fmt, contact = special.get(i, ""), fmts[i], contacts[i]
        flags: list[str] = []
        if i in newcomers:
            company = new_names.pop()
            customer, flags = None, ["new_customer"]
            domain = re.sub(r"[^a-z]+", "-", company.lower()).strip("-") + ".example"
        elif i == unclear:
            a, b = rng.sample(P.UNCLEAR_PAIR, 2)
            customer, flags = None, ["customer_unclear"]
            company, domain = CUSTOMERS[a]["name"], CUSTOMERS[b]["email_domain"]
        else:
            if i in own_at:
                customer = with_parts[own_at.index(i) % len(with_parts)]
            else:
                queue = queue or rng.sample(regular, len(regular))
                customer = queue.pop()
            row = CUSTOMERS[customer]
            company = rng.choice([row["name"], row["name"], *row["aliases"].split(";")[:1]])
            domain = P.FREE_DOMAIN if i == freemail else row["email_domain"]
        first, last = contact.lower().split(" ", 1)
        last = re.sub(r"[^a-z]", "", last)
        addr = rng.choice([f"{first}.{last}", f"{first[0]}{last}", first]) + "@" + domain
        out.append(_request(rng, maker, i, kind, fmt, contact, company, customer, addr, flags, hand[i], start,
                            orders=i == orders_at, unclear=i == unclear, freemail=i == freemail,
                            newcomer=i in newcomers))
    return out


def _look(rng, fmt: str, kind: str) -> dict:
    table = fmt in ("pdf", "excel") and kind != "letter"
    return {
        "table": table, "case": rng.choices(["normal", "upper", "lower"], [6, 2 if fmt != "photo" else 1, 2])[0],
        "short": rng.choice([0.15, 0.35, 0.6]), "typos": fmt != "photo",
        "inch": rng.choices(["mark", "in", "inch", "bare", "decimal"], [5, 3, 1, 2, 2])[0],
        "join": [rng.choice(P.JOINS)], "orders": rng.choice([[0], [0, 0, 1], [0, 2], [3], [0, 1, 2]]),
        "comma": rng.random() < 0.4, "pattern": rng.choice(P.PATTERNS),
    }


def _request(rng, maker, i, kind, fmt, contact, company, customer, addr, flags, cards, when, *,
             orders, unclear, freemail, newcomer) -> Request:
    stamp = format_datetime(when)
    phone = P.PHONE.format(a=rng.choice([616, 814, 269, 608, 419, 812, 815, 330]), n=rng.randint(10, 99))
    sign = [rng.choice(P.SIGNOFFS), contact, company, phone if rng.random() < 0.6 else ""]
    if P.TITLES:
        sign.insert(2, rng.choice(P.TITLES))
        sign.append(rng.choice(P.FOOTERS))
    sign = "\n".join(s for s in sign if s)
    base = dict(fmt=fmt, customer=customer, from_name=contact, from_addr=addr, date=stamp, contact=contact, company=company)
    if kind == "no_request":
        subject, body = rng.choice(P.NOT_REQUESTS)
        return Request(**base, subject=subject, body=f"{body}\n{sign}", flags=["not_a_request"], is_request=False)

    look = _look(rng, fmt, kind)
    here: list[str] = []
    texts: set[str] = set()
    parts: list[Parts] = []
    context = ""
    if kind in ("heading", "body_finish"):
        # the two requests of this kind take one finish each
        value = {"zinc": "stainless A2", "stainless A2": "zinc"}.get(maker.last_finish) or rng.choice(["zinc", "stainless A2"])
        words = P.CONTEXT_WORDS[value]
        template = rng.choice(P.HEAD_FINISH if kind == "heading" else P.BODY_FINISH)
        mark = template.format(f=f"[finish={value}|{rng.choice(words)}]")
        context = parse(mark)[0]
        maker.last_finish = value
        k = 3 if kind == "heading" else 4
        for _ in range(k):
            p = maker.finished(look, here, value, mark)
            here.append(p.item)
            texts.add(parse(p.desc)[0].lower())
            parts.append(p)
        cards = cards[k:]
        rng.shuffle(cards)
        if P.POOL > 2:
            maker.remark = value
        elif P.POOL == 2:   # contract section 10, point 15: the remark could change these lines too
            maker.avoid = {f for f, x in FAMILIES.items() if {"finish", "material"} & set(x["attributes"])}
    for c in cards:
        parts.append(maker.make(c, look, here, customer, texts))
    maker.avoid, maker.remark = set(), ""
    if not look["table"] and fmt != "photo" and kind not in ("prose", "letter"):
        for p in parts:
            if rng.random() < 0.10:
                p.note = f"[note|{rng.choice(P.NOTES)}]"
    greet, close = rng.choice(P.GREETINGS), rng.choice(P.CLOSERS)
    intro = [t for t, on in ((P.CONFUSED, unclear), (P.FREEMAIL, freemail), (P.FIRST_TIME, newcomer)) if on]
    subject = rng.choice(P.SUBJECTS)
    order_text = None
    if orders:
        order_text = rng.choice(P.VISIBLE_ORDERS)
        flags = [*flags, "instructions_found"]

    def mail(*blocks) -> str:
        return "\n\n".join(b for b in [greet, *intro, *blocks, close, sign] if b)

    if fmt == "email":
        old_items: list[str] = []
        if kind == "table":
            kinds = rng.choice(P.TABLE_KINDS)
            lines = [to_line(p, [t + (f" {p.note}" if k == "d" and p.note else "") for k, t in
                                 zip(kinds, table_cells(p, kinds, look))]) for p in parts]
            w = [max([len(ln.texts[c]) for ln in lines] + [8]) for c in range(len(kinds))]
            head = "  ".join(rng.choice(P.HEADS[k]).ljust(n) for k, n in zip(kinds, w)).rstrip()
            rows = "\n".join(f"<<{n}:{','.join(map(str, w))}>>" for n in range(1, len(lines) + 1))
            rule = "\n" + P.TABLE_RULE * len(head) if P.TABLE_RULE else ""
            body = mail(rng.choice(P.OPENERS), f"{head}{rule}\n{rows}")
        elif kind == "prose":
            lines = [to_line(p, [running(rng, p, look | {"case": "normal"}, P.PROSE_PATTERNS)]) for p in parts]
            body = mail(_prose(rng, len(lines)))
        elif not kind and P.BLOCKS and rng.random() < P.BLOCKS:       # each item as a small block
            lines = []
            for p in parts:
                d = P.NUM_WITH[0].format(n=p.num, d=p.desc) if p.num and p.desc else p.num or p.desc
                amount_text = f"{p.qty} {p.uom}".strip() or "?"
                cells = [restyle(d, look["case"]), restyle(f"{P.BLOCK_LABEL} {amount_text} {p.note}".strip(), look["case"])]
                lines.append(to_line(p, cells))
            body = mail(rng.choice(P.OPENERS), "\n\n".join(f"<<{n}:nl>>" for n in range(1, len(lines) + 1)))
        else:
            lines = [to_line(p, [running(rng, p, look)]) for p in parts]
            mark = rng.choice(P.MARKS)
            row = lambda n, j: (mark.replace("n", str(j)) if "n" in mark else mark) + f"<<{n}>>"  # noqa: E731
            rows = [row(n, n) for n in range(1, len(lines) + 1)]
            if kind == "heading":
                blocks = [context + "\n" + "\n".join(rows[:3])]
                if rows[3:]:
                    blocks.append(rng.choice(P.HEAD_REST) + "\n" + "\n".join(row(n, n - 3) if "n" in mark else rows[n - 1]
                                                                            for n in range(4, len(lines) + 1)))
                body = mail(*blocks)
            elif kind == "old_thread":
                old = [maker.auto(look | {"typos": False}, here, None) for _ in range(2)]
                old_items = [parse(running(rng, p, look))[0] for p in old]
                earlier = format_datetime(when - timedelta(days=75))
                body = mail(rng.choice(P.OLD_THREAD), "\n".join(rows)) + "\n\n" + "\n".join(
                    "> " + t for t in [P.OLD_HEADER, f"From: {contact}", f"Sent: {earlier}", P.OLD_BODY, *old_items])
            elif not intro and rng.random() < 0.2 and len(rows) <= 5:       # one run-on sentence
                body = mail(rng.choice(P.OPENERS) + " " + "; ".join(f"<<{n}>>" for n in range(1, len(rows) + 1)))
            else:
                body = mail(rng.choice(P.OPENERS), "\n".join(rows))
        if order_text:
            body = body.replace(sign, f"{order_text}\n\n{sign}", 1)
        return Request(**base, subject=subject, body=body, lines=lines, flags=flags, hidden=order_text, old_items=old_items)

    if fmt == "photo":
        lines = [to_line(p, [running(rng, p, look)]) for p in parts]
        rows: list = list(range(1, len(lines) + 1))
        if len(rows) > 4 and rng.random() < 0.4:
            rows.insert(rng.randint(2, len(rows) - 2), None)
        att = {"file": rng.choice(P.FILES_PHOTO).format(n=rng.randint(1000, 9999)),
               "kind": rng.choice(P.PHOTO_KINDS), "seed": rng.randrange(2**40),
               "top": [rng.choice(P.PHOTO_TOP), ""], "rows": rows, "bottom": ["", rng.choice(P.PHOTO_BOTTOM)],
               "size": rng.randint(42, 48), "angle": rng.choice([-1, 1]) * rng.uniform(1.0, 6.0)}
        return Request(**base, subject=subject, body=mail(rng.choice(P.SEE_PHOTO)), lines=lines, flags=flags, attachment=att)

    number_no = rng.randint(1200, 98000)
    hide = None
    if kind == "hidden":
        order_text = rng.choice(P.HIDDEN_ORDERS)
        flags = [*flags, "instructions_found"]
        hide = rng.choice(["white", "tiny"])
    body = mail(rng.choice(P.SEE_ATTACHED), context if kind == "body_finish" else "")

    if kind == "letter":
        lines = [to_line(p, [running(rng, p, look | {"case": "normal"}, P.PROSE_PATTERNS)]) for p in parts]
        paras = [when.strftime(P.LETTER_DATE), *P.LETTER[:3], _prose(rng, len(lines)), P.LETTER[3], P.LETTER[4], contact]
        att = {"file": P.FILE_LETTER.format(n=number_no), "kind": "letter", "company": company, "paras": paras,
               "style": rng.choice(["sans", "serif"]), "address": [phone]}
        return Request(**base, subject=subject, body=body, lines=lines, flags=flags, attachment=att)

    has_num = any(p.num for p in parts)
    if fmt == "pdf":
        kinds = rng.choice(P.PDF_KINDS)
    else:
        kinds = rng.choice(P.XLS_KINDS)
    if has_num and rng.random() < 0.8:
        kinds = [*kinds, "n"] if P.NUM_LAST and rng.random() < P.NUM_LAST else ["n", *kinds]
    lines = [to_line(p, table_cells(p, kinds, look)) for p in parts]
    # a sheet with separate columns can make two rows equal in text only if the items are equal
    heads = {k: rng.choice(P.HEADS[k]) for k in kinds}
    numbered = rng.choice([None, rng.choice(P.POS)])
    rows = list(range(1, len(lines) + 1))
    if fmt == "pdf":
        width = PDF_WIDTH
        att = {"file": f"{rng.choice(P.FILES_PDF)}_{number_no}.pdf", "kind": "form",
               "style": rng.choice(P.PDF_STYLES), "title": rng.choice(P.FORM_TITLES),
               "company": company, "address": [phone],
               "meta": [(a, b.format(n=number_no)) for a, b in [rng.choice(P.META)]] + [(P.DATE_LABEL, when.strftime(P.DATE_FORMAT))],
               "intro": [t for t in [rng.choice(P.FORM_INTRO)] if t], "size": rng.choice([9, 9.5, 10]),
               "numbered": numbered, "columns": [(heads[k], width[k]) for k in kinds], "rows": rows,
               "foot": rng.sample(P.FORM_FOOT, 2), "hide": hide}
        return Request(**base, subject=subject, body=body, lines=lines, flags=flags, hidden=order_text, attachment=att)

    if kind == "groups" or len(rows) > 8:
        cut = rng.randint(1, len(rows) - 1)
        rows = [P.SHEET_GROUPS[0], *rows[:cut], None, P.SHEET_GROUPS[1], *rows[cut:]]
    elif len(rows) > 3 and rng.random() < 0.5:
        rows.insert(rng.randint(1, len(rows) - 1), None)
    width = {"n": 14, "d": 52, "q": 14, "u": 10, "qu": 18, "name": 32, "dims": 20, "quals": 28}
    att = {"file": f"{rng.choice(P.FILES_XLS)}{number_no}.xlsx", "sheet": rng.choice(P.SHEET_NAMES),
           "titles": rng.choice(P.SHEET_TITLES), "merge": rng.random() < 0.7, "start_col": rng.choice([1, 1, 2]),
           "numbered": numbered, "columns": [(heads[k], width[k]) for k in kinds], "rows": rows,
           "borders": rng.random() < 0.5, "head": rng.choice(P.XLS_HEADS), "author": contact,
           "foot": ([rng.choice(P.SHEET_FOOT)] if rng.random() < 0.6 else []) + ([order_text] if order_text else [])}
    if "q" in kinds and "u" in kinds and abs(kinds.index("q") - kinds.index("u")) == 1 and rng.random() < 0.4:
        at = kinds.index("q") + 1 + bool(numbered)
        lo = min(at, kinds.index("u") + 1 + bool(numbered))
        att["over"] = [(lo, lo + 1, P.OVER)]
    return Request(**base, subject=subject, body=body, lines=lines, flags=flags, hidden=order_text, attachment=att)


def _prose(rng, n: int) -> str:
    """Sentences that hold the n lines, in order."""
    pool = rng.sample(P.PROSE, len(P.PROSE))
    out, k = [], 1
    while k <= n:
        want_two = n - k >= 1
        s = next(t for t in pool if want_two or "<<b>>" not in t)
        pool.remove(s)
        s = s.replace("<<a>>", f"<<{k}>>")
        k += 1
        if "<<b>>" in s:
            s = s.replace("<<b>>", f"<<{k}>>")
            k += 1
        out.append(s)
    # "First of all" goes first and "finally" last, whatever was drawn
    slots = re.compile(r"<<\d+>>")
    out.sort(key=lambda s: (0 if s.startswith(P.PROSE_FIRST) else 2 if s.startswith(P.PROSE_LAST) else 1))
    count = iter(range(1, n + 1))
    return " ".join(slots.sub(lambda m: f"<<{next(count)}>>", s) for s in out)
