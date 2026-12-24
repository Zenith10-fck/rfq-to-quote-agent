"""Loads the catalogue CSVs. Everything the engine knows about items, prices and customers."""
from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from .normalize import norm_code

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FOLDER = ROOT / "catalog"


@dataclass(frozen=True)
class Item:
    item_id: str
    description: str
    base_uom: str
    old_number: str | None
    active: bool
    family: str
    attributes: dict = field(hash=False)


@dataclass(frozen=True)
class Customer:
    customer_id: str
    name: str
    aliases: tuple[str, ...]
    domain: str
    price_list: str


@dataclass
class Catalog:
    families: dict
    items: dict[str, Item]
    customers: dict[str, Customer]
    customer_parts: dict[tuple[str, str], str]
    prices: dict[tuple[str, str], Decimal]
    conversions: dict[tuple[str, str], int]
    unit_aliases: dict[str, str]

    def __post_init__(self):
        self.by_family = {f: [i for i in self.items.values() if i.family == f] for f in self.families}
        self.by_number = {norm_code(i.item_id): i for i in self.items.values()}
        self.by_old_number = {norm_code(i.old_number): i for i in self.items.values() if i.old_number}

    def attribute_label(self, family: str, attribute: str) -> str:
        return self.families[family]["attributes"][attribute]["label"]

    def must_be_written(self, family: str) -> list[str]:
        return [a for a, spec in self.families[family]["attributes"].items() if spec["must_be_written"]]


def _rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load(folder: Path = DEFAULT_FOLDER) -> Catalog:
    families = json.loads((folder / "families.json").read_text(encoding="utf-8"))
    attributes: dict[str, dict] = {}
    family_of: dict[str, str] = {}
    for row in _rows(folder / "item_attributes.csv"):
        family_of[row["item_id"]] = row["family"]
        if row["attribute"]:
            attributes.setdefault(row["item_id"], {})[row["attribute"]] = row["value"]
    items = {r["item_id"]: Item(r["item_id"], r["description"], r["base_uom"], r["legacy_item_no"] or None, r["active"] == "Y",
                                family_of[r["item_id"]], attributes.get(r["item_id"], {}))
             for r in _rows(folder / "items.csv")}
    customers = {r["customer_id"]: Customer(r["customer_id"], r["name"], tuple(a for a in r["aliases"].split(";") if a),
                                            r["email_domain"].lower(), r["price_list_id"])
                 for r in _rows(folder / "customers.csv") if r["active"] == "Y"}
    return Catalog(
        families=families, items=items, customers=customers,
        customer_parts={(r["customer_id"], norm_code(r["customer_part_no"])): r["item_id"] for r in _rows(folder / "customer_parts.csv")},
        prices={(r["price_list_id"], r["item_id"]): Decimal(r["unit_price"]) for r in _rows(folder / "price_lists.csv")},
        conversions={(r["item_id"], r["from_uom"]): int(r["factor"]) for r in _rows(folder / "uom_conversions.csv")},
        unit_aliases={r["alias"].lower(): r["uom"] for r in _rows(folder / "uom_aliases.csv")},
    )


@lru_cache(maxsize=1)
def load_default() -> Catalog:
    """Our own catalogue, read once."""
    return load()
