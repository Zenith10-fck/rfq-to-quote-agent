"""Which customer wrote this? Exact email domain or exact name. No fuzzy match."""
from __future__ import annotations

from dataclasses import dataclass
from email.utils import parseaddr

from .catalog import Catalog
from .normalize import norm_name

STANDARD_LIST = "PL-A"


@dataclass(frozen=True)
class CustomerMatch:
    customer_id: str | None
    price_list: str
    flag: str | None = None            # "new_customer" or "customer_unclear"
    possible: tuple[str, ...] = ()


def find_customer(catalog: Catalog, sender: str, company: str | None) -> CustomerMatch:
    domain = parseaddr(sender)[1].rpartition("@")[2].lower()
    by_domain = [c for c in catalog.customers.values() if domain and c.domain == domain]
    wanted = norm_name(company)
    by_name = [c for c in catalog.customers.values() if wanted and wanted in {norm_name(n) for n in (c.name, *c.aliases)}]
    possible = tuple(sorted({c.customer_id for c in by_domain + by_name}))
    if not possible:
        return CustomerMatch(None, STANDARD_LIST, "new_customer")
    if len(possible) == 1:
        return CustomerMatch(possible[0], catalog.customers[possible[0]].price_list)
    return CustomerMatch(None, STANDARD_LIST, "customer_unclear", possible)
