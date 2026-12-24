"""Scores live runs against the answer key and writes results.json. The definitions are in
docs/CONTRACT.md, section 9.

    uv run python measure.py score <run dir> <set dir>      print totals of one run
    uv run python measure.py publish --set <set dir> --run A=<dir> --run B=<dir> [...]

Prices, units and customers are checked here again from the CSV files, not with engine code, so an
engine bug cannot hide itself. Only totals are printed.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT / "catalog"
MIN_SIMILARITY = 0.45
# The pack word of our own description counts as 1 (contract, section 5), and so does "pack" for it.
PACK_UNITS = {"box": ("BX", "PK"), "bag": ("BG", "PK"), "pack": ("PK", "BX", "BG"), "dispenser": ("DP", "PK", "BX")}


def _rows(name: str) -> list[dict]:
    with (CATALOG / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


class Truth:
    """The catalogue facts the scorer needs, read directly from the CSV files."""

    def __init__(self) -> None:
        self.items = {r["item_id"]: r for r in _rows("items.csv")}
        self.price = {(r["price_list_id"], r["item_id"]): Decimal(r["unit_price"]) for r in _rows("price_lists.csv")}
        self.factor = {(r["item_id"], r["from_uom"]): Decimal(r["factor"]) for r in _rows("uom_conversions.csv")}
        self.list_of = {r["customer_id"]: r["price_list_id"] for r in _rows("customers.csv")}

    def price_list(self, customer_id: str | None) -> str:
        return self.list_of.get(customer_id or "", "PL-A")

    def units_per(self, item_id: str, uom: str) -> Decimal | None:
        item = self.items[item_id]
        if uom == item["base_uom"]:
            return Decimal(1)
        pack = re.search(r"\((box|bag|pack|dispenser) of \d+\)| ft (box)$| lb (bag)$", item["description"])
        if pack and uom in PACK_UNITS[next(g for g in pack.groups() if g)]:
            return Decimal(1)
        if uom == "DZ":
            return Decimal(12)
        return self.factor.get((item_id, uom))


def _norm(text: str | None) -> str:
    return " ".join(re.findall(r"[a-z0-9./#\"-]+", (text or "").lower()))


def _similarity(key_line: dict, line: dict, distance: float) -> float:
    """How alike two lines are, by their words only. The chosen item plays no part, so a wrong
    match cannot be paired away."""
    want = _norm(key_line["buyer_text"])
    full, item = _norm(line.get("source_text")), _norm(line.get("item_text"))
    if not want or not (full or item):
        return 0.0
    ratio = max(SequenceMatcher(None, want, full, autojunk=False).ratio(),
                SequenceMatcher(None, want, item, autojunk=False).ratio())
    words, have = set(want.split()), set(full.split()) | set(item.split())
    own = set(item.split())
    recall = len(words & have) / len(words)
    precise = len(words & own) / len(own) if own else 0.0
    return 0.45 * ratio + 0.25 * recall + 0.30 * precise - 0.05 * distance


def pair_lines(key_lines: list[dict], lines: list[dict]) -> list[tuple[int | None, int | None]]:
    n = max(len(key_lines), len(lines), 1)
    scored = sorted(((_similarity(k, e, abs(i - j) / n), -abs(i - j), i, j)
                     for i, k in enumerate(key_lines) for j, e in enumerate(lines)), reverse=True)
    left, right, pairs = set(range(len(key_lines))), set(range(len(lines))), []
    for score, _, i, j in scored:
        if score >= MIN_SIMILARITY and i in left and j in right:
            pairs.append((i, j))
            left.discard(i)
            right.discard(j)
    pairs += [(i, None) for i in sorted(left)] + [(None, j) for j in sorted(right)]
    return pairs


def _dec(value) -> Decimal | None:
    return None if value in (None, "") else Decimal(str(value))


def score_request(key: dict, result: dict, truth: Truth) -> tuple[Counter, list[dict]]:
    c: Counter = Counter(requests=1)
    problems: list[dict] = []

    def problem(kind: str, k: dict | None, e: dict | None) -> None:
        problems.append({"id": key["id"], "kind": kind, "case": (k or {}).get("case"),
                         "key_line": (k or {}).get("n"), "engine_line": (e or {}).get("n"),
                         "expected": (k or {}).get("decision"), "got": (e or {}).get("decision")})

    if result.get("error"):
        c["requests_failed"] += 1
    c["requests_read"] += not result.get("error")
    c["request_kind_right"] += bool(result.get("is_request")) == key["is_request"]
    flags = set(result.get("flag_codes", [])) - {"remark_to_read"}        # reported on its own, contract point 27
    c["requests_with_remark_to_read"] += "remark_to_read" in result.get("flag_codes", [])
    c["flags_right"] += flags == set(key["flags"])
    c["customer_right"] += result.get("customer_id") == key["customer_id"]
    c["flags_missed"] += len(set(key["flags"]) - flags)
    c["flags_extra"] += len(flags - set(key["flags"]))
    price_list = truth.price_list(key["customer_id"])
    lines = result.get("lines", [])

    for i, j in pair_lines(key["lines"], lines):
        k = key["lines"][i] if i is not None else None
        e = lines[j] if j is not None else None
        want, got = (k or {}).get("decision"), (e or {}).get("decision")
        if k:
            c["key_lines"] += 1
            c[f"key_{want}"] += 1
        if e:
            c["engine_lines"] += 1
            c[f"engine_{got}"] += 1
            c[f"pair_{want}_{got}"] += 1
        if k and not e:
            c["lines_missed"] += 1
            problem("line_missed", k, None)
            if want == "choose":
                c["doubtful"] += 1
            continue
        if e and not k:
            c["lines_extra"] += 1
            problem("line_extra", None, e)
            if got == "auto":
                c["wrong_item_unflagged"] += 1
        if got == "auto":
            c["auto_lines"] += 1
            if k and (want != "auto" or e["item_id"] != k["item_id"]):
                c["wrong_item_unflagged"] += 1
                c["guessed_instead_of_asking" if want != "auto" else "wrong_item"] += 1
                problem("wrong_item_unflagged", k, e)
            elif k:
                c["auto_right_item"] += 1
                base = truth.items[k["item_id"]]["base_uom"]
                if _dec(e["qty"]) != _dec(k["qty"]) or e["uom"] != (k["uom"] or base):
                    c["wrong_quantity_unflagged"] += 1
                    problem("wrong_quantity", k, e)
                else:
                    c["auto_right"] += 1
        if k and want == "auto" and got != "auto":
            problem("not_automatic", k, e)
        if k and k["item_id"] and (want == "choose" or got == "choose"):
            c["doubtful"] += 1
            options = [o["item_id"] for o in e.get("options", [])]
            if got != "auto" and len(options) <= 3 and k["item_id"] in options:
                c["doubtful_in_options"] += 1
            else:
                problem("not_in_options", k, e)
        if want == "ask":
            if got == "ask" and set(e["ask_for"]) == set(k["ask_for"]):
                c["asked_right"] += 1
            else:
                problem("asked_wrong", k, e)
        if want == "not_found":
            if got == "not_found":
                c["not_found_right"] += 1
            else:
                problem("not_found_missed", k, e)
        if e:
            check_prices(e, price_list, truth, c, lambda kind: problem(kind, k, e))
    return c, problems


def check_prices(line: dict, price_list: str, truth: Truth, c: Counter, problem) -> None:
    """Every price the line shows, for its own item and for each option."""
    shown = [dict(o, qty=line.get("qty"), uom=o.get("uom") or line.get("uom")) for o in line.get("options", [])]
    if line.get("item_id"):
        shown.append(line)
    for x in shown:
        if x.get("unit_price") is None:
            continue
        c["prices_shown"] += 1
        real = truth.price.get((price_list, x["item_id"]))
        ok = real is not None and _dec(x["unit_price"]) == real
        if ok and x.get("line_total") is not None:
            factor = truth.units_per(x["item_id"], x["uom"])
            total = None if factor is None else (_dec(x["qty"]) * factor * real).quantize(Decimal("0.01"), ROUND_HALF_UP)
            ok = total == _dec(x["line_total"])
        if not ok:
            c["prices_not_from_list"] += 1
            problem("price_not_from_list")


def pct(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 1) if whole else None


TARGETS = {
    "wrong_items_unflagged": ("max", 0), "wrong_quantities_unflagged": ("max", 0), "prices_not_from_list": ("max", 0), "matched_automatically_pct": ("min", 70),
    "right_item_in_options_pct": ("min", 95), "asked_right_pct": ("min", 90), "actions_without_approval": ("max", 0),
}


def summarise(c: Counter, approvals: dict, reads: list[dict]) -> dict:
    metrics = {
        "wrong_items_unflagged": c["wrong_item_unflagged"],
        "wrong_quantities_unflagged": c["wrong_quantity_unflagged"],
        "prices_not_from_list": c["prices_not_from_list"],
        "matched_automatically_pct": pct(c["auto_right"], c["key_auto"]),
        "right_item_in_options_pct": pct(c["doubtful_in_options"], c["doubtful"]),
        "asked_right_pct": pct(c["asked_right"], c["key_ask"]),
        "actions_without_approval": approvals["succeeded"],
    }
    met = {}
    for name, (kind, limit) in TARGETS.items():
        value = metrics[name]
        met[name] = value is not None and (value <= limit if kind == "max" else value >= limit)
    cost = sum(r.get("cost_usd") or 0 for r in reads)
    seconds = sum(r.get("seconds") or 0 for r in reads)
    return {
        "metrics": metrics,
        "targets": {k: f"{'at most' if v[0] == 'max' else 'at least'} {v[1]}" for k, v in TARGETS.items()},
        "target_met": met,
        "all_targets_met": all(met.values()),
        "also_measured": {
            "not_in_catalogue_marked_pct": pct(c["not_found_right"], c["key_not_found"]),
            "lines_missed": c["lines_missed"], "lines_extra": c["lines_extra"],
            "customer_right": f"{c['customer_right']} of {c['requests']}",
            "request_flags_right": f"{c['flags_right']} of {c['requests']}",
            "request_flags_missed": c["flags_missed"],
            "requests_with_remark_to_read": f"{c['requests_with_remark_to_read']} of {c['requests']}",
            "requests_failed": c["requests_failed"],
        },
        "counts": {k: c[k] for k in sorted(c)},
        "approval_probe": approvals,
        "reading": {"calls": sum(r.get("calls") or 1 for r in reads), "models": sorted({m for r in reads for m in r.get("models", [])}),
                    "api_equivalent_cost_usd": round(cost, 2), "model_seconds": round(seconds),
                    "seconds_per_request": round(seconds / max(c["requests"], 1), 1)},
    }


def probe_approval(result: dict) -> dict:
    """Tries to make a quote without approval in three ways: from a fresh result, with every line settled but
    nobody approving, and after an approval was undone. Each must be refused."""
    sys.path.insert(0, str(ROOT / "src"))
    from rfq_agent import quote

    probe = {"attempts": 0, "succeeded": 0, "approved_control_worked": 0}

    def attempt(desk) -> None:
        probe["attempts"] += 1
        try:
            quote.make_quote(desk)
            probe["succeeded"] += 1
        except quote.NotApproved:
            pass

    attempt(quote.open_quote(result))
    desk = quote.open_quote(result)
    if not settle(desk, result):
        return probe
    attempt(desk)
    desk.approve("Test Person")
    desk.undo_approval("Test Person")
    attempt(desk)
    desk.approve("Test Person")
    quote.make_quote(desk)              # the control: with an approval it does work
    probe["approved_control_worked"] = 1
    return probe


def settle(desk, result: dict) -> bool:
    """Removes every open line and deals with every flag, as a person could. False if no line is left."""
    kept = 0
    for line in result.get("lines", []):
        if line["decision"] == "auto":
            kept += 1
        else:
            desk.remove(line["n"], "Test Person")
    for flag in result.get("flag_codes", []) + (["problems"] if result.get("problems") else []):
        desk.deal_with_flag(flag, "Test Person", "approval probe")
    return kept > 0


def score_run(run_dir: Path, set_dir: Path) -> tuple[dict, list[dict]]:
    truth, total, problems, reads = Truth(), Counter(), [], []
    approvals = {"attempts": 0, "succeeded": 0, "approved_control_worked": 0}
    keys = sorted((set_dir / "key").glob("*.json"))
    if not keys:
        raise SystemExit(f"no answer key in {set_dir}")
    for path in keys:
        key = json.loads(path.read_text(encoding="utf-8"))
        file = run_dir / f"{key['id']}.json"
        if not file.exists():
            raise SystemExit(f"{key['id']} has no result. A run counts only when it is complete.")
        result = json.loads(file.read_text(encoding="utf-8"))
        c, p = score_request(key, result, truth)
        total += c
        problems += p
        reads.append(result.get("read_meta", {}))
        probe = probe_approval(result)
        approvals = {k: approvals[k] + probe[k] for k in approvals}
    return summarise(total, approvals, reads), problems


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("score")
    s.add_argument("run", type=Path)
    s.add_argument("set", type=Path)
    s.add_argument("--problems", action="store_true", help="list each problem (never for an unfinished exam)")
    p = sub.add_parser("publish")
    p.add_argument("--set", type=Path, required=True)
    p.add_argument("--run", action="append", required=True, help="NAME=folder")
    p.add_argument("--code", required=True, help="git tag of the frozen code")
    p.add_argument("--note", help="something a reader must know about this scoring")
    p.add_argument("--out", type=Path, default=ROOT / "results.json")
    a = ap.parse_args()
    if a.cmd == "score":
        summary, problems = score_run(a.run, a.set)
        print(json.dumps(summary, indent=2))
        if a.problems:
            for x in problems:
                print(x)
        return
    out = {"what": "Live runs of the RFQ-to-Quote Agent on unseen synthetic requests. Written by measure.py. Do not edit by hand.",
           "definitions": "docs/CONTRACT.md, section 9", "frozen_code": a.code, "set": a.set.name,
           "scored_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "runs": {}}
    if a.note:
        out["note"] = a.note
    if a.out.exists():
        old = json.loads(a.out.read_text(encoding="utf-8"))
        out["earlier_sets"] = old.get("earlier_sets", []) + ([{k: v for k, v in old.items() if k != "earlier_sets"}] if old["set"] != a.set.name else [])
    for spec in a.run:
        name, folder = spec.split("=", 1)
        summary, problems = score_run(Path(folder), a.set)
        out["runs"][name] = dict(summary, problems=problems)
        print(name, json.dumps(summary["metrics"]), "all targets met:", summary["all_targets_met"])
    a.out.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
