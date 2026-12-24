"""Building blocks: one marked-up string gives both the text a buyer writes and the record of
what was written. The answer key is made from that record, so text and key cannot drift apart.

Markup inside a line:
  [@washer|washers]          words that name a product (a family, families joined by +, or a group)
  [finish=stainless A2|SS]   an attribute value and the way it is written
  [qty|100] [uom|pcs]        quantity and unit; [pack|50] is a pack size written by the buyer
  [num:own|MRO-1613]         an item number: ours, old, own, badours (our format, not on file), badown
  [unk|grade 8.8]            words the catalogue knows nothing about
  [note|...]                 words that are not about the item (dates, target price)
  wrong~right                inside any part: a typing mistake and the word that was meant
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "catalog"
SELLER = "quotes@northgate-supply.example"

GROUPS = {
    "nut": "hex_nut+nylon_lock_nut", "washer": "flat_washer+split_lock_washer",
    "bolt": "hex_bolt+carriage_bolt", "drill": "hss_drill+cobalt_drill",
    "compression": "compression_elbow+compression_tee+compression_union+compression_connector",
    "jic": "jic_straight+jic_elbow", "coupler": "coupler_plug+coupler_socket",
    "gloves": "nitrile_coated_gloves+leather_gloves+cut_gloves+welding_gloves+disposable_gloves",
    "tape": "duct_tape+masking_tape+electrical_tape+ptfe_tape+packing_tape+foil_tape+foam_tape+antislip_tape",
    "tubing": "pvc_tubing+pu_tubing", "bearing": "ball_bearing+pillow_block",
    "grease": "lithium_grease+moly_grease",
}


def read_csv(name: str) -> list[dict]:
    with (CATALOG / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


ITEMS = {r["item_id"]: r for r in read_csv("items.csv")}
CUSTOMERS = {r["customer_id"]: r for r in read_csv("customers.csv")}
UOM = {r["alias"]: r["uom"] for r in read_csv("uom_aliases.csv")} | {"nos": "EA", "off": "EA", "cans": "EA"}
CONVERSIONS: dict[str, dict[str, int]] = {}
for _r in read_csv("uom_conversions.csv"):
    CONVERSIONS.setdefault(_r["item_id"], {})[_r["from_uom"]] = int(_r["factor"])
ATTRS: dict[str, dict[str, str]] = {}
FAMILY: dict[str, str] = {}
for _r in read_csv("item_attributes.csv"):
    FAMILY[_r["item_id"]] = _r["family"]
    ATTRS.setdefault(_r["item_id"], {})
    if _r["attribute"]:
        ATTRS[_r["item_id"]][_r["attribute"]] = _r["value"]
FAMILIES = json.loads((CATALOG / "families.json").read_text(encoding="utf-8"))

WHY = {
    "auto": "all attributes written, one active item",
    "choose": "the words leave more than one reading, a person has to pick",
    "ask": "something that decides the item, the amount or the unit is missing",
    "not_found": "no active item has what was written",
}

_TAG = re.compile(r"\[([^\]|]*)\|([^\]]*)\]")
_TYPO = re.compile(r"(\w+)~(\w+)")


def norm_uom(text: str | None) -> str | None:
    if not text:
        return None
    t = text.lower().strip()
    return UOM.get(t) or UOM.get(t.rstrip("."))


def norm_qty(text: str | None) -> str | None:
    if text and re.fullmatch(r"\d{1,3}(,\d{3})+|\d+(\.\d+)?", text):
        return text.replace(",", "")
    return None


def parse(markup: str) -> tuple[str, dict]:
    """Marked-up string -> (what the buyer sees, record of what was written)."""
    rec: dict = {"families": [], "words": [], "attrs": {}, "number": None, "qty_text": None,
                 "uom_text": None, "pack": None, "unknown": [], "notes": [], "typos": []}
    other: list[str] = []

    def surface(text: str) -> str:
        def fix(m):
            rec["typos"].append([m[1], m[2]])
            return m[1]
        return _TYPO.sub(fix, text)

    out, pos = [], 0
    for m in _TAG.finditer(markup):
        plain = surface(markup[pos:m.start()])
        out.append(plain)
        other.append(plain)
        tag, text = m[1], surface(m[2])
        out.append(text)
        pos = m.end()
        if tag.startswith("@"):
            fams = [] if tag == "@none" else GROUPS.get(tag[1:], tag[1:]).split("+")
            rec["families"] = sorted(set(rec["families"]) | set(fams))
            rec["words"].append({"as": text, "families": sorted(fams)})
        elif tag == "qty":
            rec["qty_text"] = text
        elif tag == "uom":
            rec["uom_text"] = text
        elif tag == "pack":
            rec["pack"] = text
        elif tag == "unk":
            rec["unknown"].append(text)
        elif tag == "note":
            rec["notes"].append(text)
        elif tag.startswith("num:"):
            rec["number"] = {"kind": tag[4:], "as": text}
        elif "=" in tag:
            name, value = tag.split("=", 1)
            rec["attrs"][name] = {"value": value, "as": text}
        else:
            raise ValueError(f"unknown tag {tag!r}")
    tail = surface(markup[pos:])
    out.append(tail)
    other.append(tail)
    text = "".join(out)
    if "[" in text or "|" in text or "~" in text:
        raise ValueError("markup left in a line")
    rec["other"] = [w for part in other for w in re.findall(r"[A-Za-z0-9]+", part)]
    return text, rec


@dataclass
class Line:
    """One wanted item. `cells` is one string for running text, several for a table row."""
    cells: list[str]
    decision: str
    item: str | None = None
    ask: list[str] = field(default_factory=list)
    case: str = "plain"
    why: str = ""
    base: str | None = None      # the item the line was built from, also when the key has none
    ctx: list[str] = field(default_factory=list)   # marked-up text elsewhere that belongs to it

    def __post_init__(self):
        self.base = self.base or self.item

    @property
    def texts(self) -> list[str]:
        return [parse(c)[0] for c in self.cells]

    @property
    def text(self) -> str:
        return " ".join(t for t in self.texts if t)

    def record(self) -> dict:
        _, rec = parse(" ".join(c for c in self.cells if c))
        rec["context"] = []
        for c in self.ctx:
            text, extra = parse(c)
            rec["context"].append(text)
            for name, a in extra["attrs"].items():
                rec["attrs"].setdefault(name, {**a, "context": True})
            if extra["families"] and not rec["families"]:
                rec["families"] = extra["families"]
                rec["words"] = [{**w, "context": True} for w in extra["words"]]
            for k in ("qty_text", "uom_text"):
                rec[k] = rec[k] or extra[k]
        rec["base"] = self.base
        return rec


def L(cells, decision, item=None, ask=(), case="plain", why="", base=None, ctx=()) -> Line:
    """Short form for hand-written lines: item numbers as 10001, cells split by ' ; '."""
    iid = f"IT-{item}" if item else None
    bid = f"IT-{base}" if base else None
    cells = [cells] if isinstance(cells, str) else list(cells)
    return Line(cells, decision, iid if decision in ("auto", "choose") else None, list(ask), case,
                why or WHY[decision], bid or iid, [ctx] if isinstance(ctx, str) else list(ctx))


@dataclass
class Request:
    fmt: str                         # email, pdf, excel, photo
    customer: str | None
    from_name: str
    from_addr: str
    subject: str
    date: str                        # RFC 2822, fixed in the data
    body: str
    lines: list[Line] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    is_request: bool = True
    contact: str = ""
    company: str = ""
    attachment: dict | None = None   # layout data for render.py
    hidden: str | None = None        # instruction text that must be somewhere in the file
    old_items: list[str] = field(default_factory=list)  # items in an old quoted mail, not wanted


def key_and_record(rid: str, req: Request, extra: dict) -> tuple[dict, dict]:
    klines, rlines = [], []
    for n, ln in enumerate(req.lines, 1):
        rec = ln.record()
        klines.append({"n": n, "buyer_text": ln.text, "qty": norm_qty(rec["qty_text"]),
                       "uom": norm_uom(rec["uom_text"]), "decision": ln.decision, "item_id": ln.item,
                       "ask_for": sorted(ln.ask), "case": ln.case, "why": ln.why})
        rlines.append({"n": n, "cells": ln.texts, **rec})
    key = {"id": rid, "format": req.fmt, "customer_id": req.customer, "is_request": req.is_request,
           "flags": sorted(req.flags), "lines": klines}
    record = {"id": rid, "contact": req.contact, "company": req.company, "instructions": req.hidden,
              "old_items": req.old_items, "lines": rlines, **extra}
    return key, record


def write_set(requests: list[Request], out: Path, prefix: str) -> None:
    import render
    built = []
    for i, req in enumerate(requests, 1):
        rid = f"{prefix}-{i:03d}"
        eml, extra = render.build(rid, req)
        key, record = key_and_record(rid, req, extra)
        built.append((rid, eml, key, record))
    out = Path(out)                      # nothing is written until every request could be built
    (out / "key").mkdir(parents=True, exist_ok=True)
    (out / "record").mkdir(parents=True, exist_ok=True)
    for rid, eml, key, record in built:
        (out / f"{rid}.eml").write_bytes(eml)
        for sub, data in (("key", key), ("record", record)):
            text = json.dumps(data, indent=1, ensure_ascii=False) + "\n"
            (out / sub / f"{rid}.json").write_text(text, encoding="utf-8", newline="\n")


def seed_int(*parts) -> int:
    return int.from_bytes(hashlib.sha256("|".join(map(str, parts)).encode()).digest()[:6], "big")
