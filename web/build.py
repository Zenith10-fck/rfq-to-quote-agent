"""Builds the order desk page: one HTML file with the data, fonts, pictures and code inside.

    uv run python web/build.py                                           the demo, from web/demo-data and test-set/dev
    uv run python web/build.py --results out/my-run --requests my-mails --out desk.html

It reads finished engine results (<results>/<id>.json), the saved AI reads (<results>/reads/<id>.json) and the
emails. No AI is called. The page itself needs no server and makes no network request.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import re
import sys
from email.utils import parsedate_to_datetime
from pathlib import Path

import pymupdf
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))

from rfq_agent import catalog as catalog_module  # noqa: E402
from rfq_agent import pricing  # noqa: E402
from rfq_agent.amounts import amounts_in, codes_of, is_our_measure  # noqa: E402
from rfq_agent.catalog import Catalog, Item  # noqa: E402
from rfq_agent.customers import CustomerMatch  # noqa: E402
from rfq_agent.evidence import check_read  # noqa: E402
from rfq_agent.intake import Request, read_request  # noqa: E402
from rfq_agent.match import Matcher, read_amount  # noqa: E402
from rfq_agent.memory import Choice, Memory, can_be_remembered  # noqa: E402
from rfq_agent.normalize import plain, squash  # noqa: E402
from rfq_agent.pipeline import decide_request  # noqa: E402
from rfq_agent.slots import kind_of  # noqa: E402
from rfq_agent.vocabulary import ONE_PIECE_UNITS  # noqa: E402
from rfq_agent.words import compare_item, parse, read_as  # noqa: E402

SOURCE = HERE / "src"
DEMO_RESULTS = HERE / "demo-data"                # recorded AI reads and results of the 20 practice requests
DEMO_REQUESTS = ROOT / "test-set" / "dev"
MODULES = ["money", "pricing", "desk", "helvetica", "pdf", "quote-pdf", "store", "dom", "search", "original", "line", "request", "queue", "dialogs", "main"]
STATUS_LETTER = {"agree": "a", "disagree": "d", "unsure": "u", "not_written": "n"}
IMAGE_WIDTH = 1300
REQUEST_FIELDS = ("id", "status", "error", "format", "sender", "subject", "date", "buyer_company", "buyer_person", "reference", "reply_by", "notes", "problems")


# -- words for the page: the same ones the engine puts in its options (tests/test_web_rules.py compares them) ---------

UNIT_AFTER = {"inch": " in", "wire": " in", "mm": " mm", "metre": " m", "foot": " ft", "yard": " yd", "grit": " grit", "tpi": " TPI", "awg": " AWG", "npt": " NPT", "range": " in"}
CLASH_LABEL = {"metal": "material", "rubber": "material", "color": "colour", "gender": "male or female", "cutter": "material", "wires": "wire type", "angle": "angle",
               "strap": "suspension", "handle": "handle", "padding": "padding", "fit": "size", "cloth": "material"}


def shown_value(item: Item, attribute: str) -> str:
    """'25' -> '25 mm'"""
    text = item.attributes[attribute]
    return text + UNIT_AFTER.get(kind_of(item.family, attribute), "") if text[-1:].isdigit() else text


# -- catalogue ------------------------------------------------------------------------------------

def catalog_json(catalog: Catalog) -> dict:
    lists = sorted({c.price_list for c in catalog.customers.values()})
    addresses = {r["customer_id"]: r["bill_to_address"] for r in catalog_module._rows(catalog_module.DEFAULT_FOLDER / "customers.csv")}
    conversions: dict[str, dict] = {}
    for (item_id, unit), factor in catalog.conversions.items():
        conversions.setdefault(item_id, {})[unit] = factor
    items = []
    for item in catalog.items.values():
        pack = pricing.our_pack(catalog, item)
        items.append({
            "id": item.item_id, "text": item.description, "base": item.base_uom, "family": item.family, "active": item.active, "old": item.old_number,
            "pack": [pack[0], None if pack[1] is None else str(pack[1])] if pack else None, "roll": item.attributes.get("roll_length"),
            "facts": {a: shown_value(item, a) for a in item.attributes}, "units": conversions.get(item.item_id, {}),
            "prices": {p: format(catalog.prices[(p, item.item_id)], "f") for p in lists if (p, item.item_id) in catalog.prices},
        })
    return {
        "items": items, "priceLists": lists,
        "families": {k: {"label": f["label"], "facts": {a: {"label": s["label"], "must": s["must_be_written"], "stocked": len(s["values"])}
                                                       for a, s in f["attributes"].items()}} for k, f in catalog.families.items()},
        "customers": [{"id": c.customer_id, "name": c.name, "list": c.price_list, "address": addresses.get(c.customer_id, ""), "domain": c.domain}
                      for c in catalog.customers.values()],
        "onePiece": {code: families.split() for code, families in ONE_PIECE_UNITS.items()}, "unitNames": pricing.UNIT_NAMES,
    }


# -- one request ----------------------------------------------------------------------------------

class _Always(Memory):
    """A memory that always gives the same item, to ask the engine if it would use that choice."""

    def __init__(self, item_id: str):
        super().__init__()
        self.item_id = item_id

    def find(self, customer_id, key):
        return Choice(customer_id or "", key, "", self.item_id, "a person", "2026-01-01")


def _can_remember(catalog: Catalog, line, customer: CustomerMatch, families: list[str], options: list[dict]) -> list[str]:
    """The items the engine would use as a remembered choice for these words."""
    if not can_be_remembered(" ".join(filter(None, [line.item_text, line.context]))):
        return []                                        # "the zinc ones", "as last time" or only a number
    items = {i.item_id for f in families for i in catalog.by_family[f] if i.active} | {o["item_id"] for o in options}
    out = []
    for item_id in sorted(items):
        again = Matcher(catalog, _Always(item_id)).decide(line, customer)
        if "remembered" in again.reasons and again.decision != "choose" and again.options[0]["item_id"] == item_id:
            out.append(item_id)
    return out


def _customer(result: dict) -> CustomerMatch:
    return CustomerMatch(result["customer_id"], result["customer"]["price_list"])


def _option(option: dict) -> dict:
    return {"item": option["item_id"], "notSame": option["not_the_same"],
            "rows": [[c["attribute"], c["label"], c["written"], c["ours"], STATUS_LETTER[c["status"]]] for c in option["comparison"]]}


def _against_all(catalog: Catalog, parsed) -> dict:
    """How every catalogue item compares with the words of one line, for the catalogue search."""
    readings, letters, written = {}, [], {}
    for item in catalog.items.values():
        if item.family not in readings:
            reading = readings[item.family] = read_as(catalog, parsed, item.family)
            words = {a: w.text for a, w in reading.written.items() if a in item.attributes}
            clash = [[CLASH_LABEL.get(kind, kind), text, ours] for kind, text, ours in reading.conflicts]
            if words or clash:
                written[item.family] = {"words": words, "clash": clash}
        status = compare_item(catalog, readings[item.family], item)
        letters.append("".join(STATUS_LETTER[status[a]] for a in item.attributes))
    return {"marks": "".join(letters), "written": written, "families": list(parsed.families)}


def _unit_json(unit: pricing.Unit) -> dict:
    return {"code": unit.code, "text": unit.text, "size": None if unit.size is None else format(unit.size, "f"), "fromItem": unit.from_item_text, "also": sorted(map(str, unit.also))}


def _amount_json(row: dict, catalog: Catalog) -> dict:
    """What the page needs to check a person's unit like quote.py does: a bare 'box' does not answer '50 lb box'."""
    _, unit = read_amount(catalog, row["qty_text"], row["uom_text"], parse(row["item_text"], row["context_text"]))
    said = f"{row['source_text']} {row['item_text']} {row['uom_text'] or ''}"
    marks = [[None if m.number is None else format(m.number, "f"), m.size is not None, [f for f in catalog.families if is_our_measure(m, [f])]] for m in amounts_in(said)]
    return {"unit": _unit_json(unit), "marks": marks, "packs": sorted(pricing.CONTAINER_CODES & codes_of(said)), "uom": row["uom"]}


def _readable(text: str) -> str:
    """Excel cells come as 'a | b | | c'. A person reads 'a, b, c'."""
    cells = [c.strip() for c in text.split("|")]
    return ", ".join(c for c in cells if c) if len(cells) > 2 else text


def lines_json(result: dict, request: Request, reads: list[dict], catalog: Catalog) -> list[dict]:
    if not result["lines"]:
        return []
    found = check_read(reads[0]["output"], request, reads[1]["output"] if len(reads) > 1 else None).lines
    if len(found) != len(result["lines"]):
        raise SystemExit(f"{result['id']}: the result and the saved read have a different number of lines. Run `rfq_agent.cli decide` again.")
    out = []
    customer = _customer(result)
    for row, line in zip(result["lines"], found):
        matcher = Matcher(catalog)
        _, parsed, _, _ = matcher.understand(line, customer.customer_id)            # with every proven short form written out
        again = matcher.decide(line, customer)
        if again.decision != row["decision"] or again.memory_key != row["memory_key"]:
            raise SystemExit(f"{result['id']} line {row['n']}: the result is older than the engine. Run `rfq_agent.cli decide` again.")
        _, unit = read_amount(catalog, line.qty_text, line.uom_text, parsed)
        out.append({
            "n": row["n"], "text": _readable(row["source_text"]), "itemText": row["item_text"], "context": row["context_text"], "decision": row["decision"],
            "reasons": row["reasons"], "sentence": row["sentence"], "notes": row["notes"], "unknown": row["unknown_words"], "askFor": row["ask_for"],
            "askValues": row["ask_values"], "options": [_option(o) for o in row["options"]], "key": row["memory_key"],
            "qty": row["qty"], "qtyText": row["qty_text"],
            "unit": _unit_json(unit), "amount": _amount_json(row, catalog),
            "remember": _can_remember(catalog, line, customer, parsed.families, row["options"]), "all": _against_all(catalog, parsed),
        })
    return out


def request_json(result: dict, eml: Path, saved: dict, catalog: Catalog) -> dict:
    request = read_request(eml)
    if saved["request"]["sha256"] != request.sha256:
        raise SystemExit(f"{result['id']}: the saved read belongs to another version of {eml.name}.")
    lines = lines_json(result, request, saved["reads"], catalog)
    out = {k: result[k] for k in REQUEST_FIELDS}
    out |= {"received": _received(result["date"]), "customer": result["customer_id"], "list": result["customer"]["price_list"], "possible": [p["customer_id"] for p in result["customer"]["possible"]],
            "flags": [{"code": f["code"], "quote": f["quote"], "quotes": f.get("quotes", []), "sentence": f["sentence"]} for f in result["flags"]], "lines": lines,
            "original": originals(request, eml, result["lines"])}
    if any(f["code"] in ("new_customer", "customer_unclear") for f in result["flags"]) and lines:
        out["ifCustomer"] = _if_customer(request, saved["reads"], catalog, lines)
    return out


def _received(header: str) -> str | None:
    """The date of the email with the sender's own time zone."""
    try:
        return parsedate_to_datetime(header).isoformat()
    except (TypeError, ValueError):
        return None


def _if_customer(request: Request, reads: list[dict], catalog: Catalog, base: list[dict]) -> dict:
    """What the engine decides when a person says who the customer is. Only the lines that change are kept."""
    out = {}
    for customer_id in catalog.customers:
        again = decide_request(request, reads, catalog, None, customer_id=customer_id)
        changed = [new for new, old in zip(lines_json(again, request, reads, catalog), base) if new != old]
        if changed:
            out[customer_id] = changed
    return out


# -- the buyer's original ----------------------------------------------------------------------------

def _loose(text: str) -> re.Pattern | None:
    words = [re.escape(w) for w in re.split(r"[\s|]+", text) if w]
    return re.compile(r"[\s|>]*".join(words), re.I) if words else None


def _place(text: str, wanted: str) -> list[int] | None:
    pattern = _loose(wanted)
    m = pattern.search(text) if pattern else None
    return [m.start(), m.end()] if m else None


def _narrow(text: str, place: list[int], item_text: str) -> list[int] | None:
    if place[1] - place[0] < 60:
        return None                                      # a short line needs no second mark
    inside = _place(text[place[0]:place[1]], item_text)
    return [place[0] + inside[0], place[0] + inside[1]] if inside and inside[1] - inside[0] < (place[1] - place[0]) * 0.7 else None


def originals(request: Request, eml: Path, lines: list[dict]) -> list[dict]:
    """Every part of the request, with the place of each line in it."""
    out, pictures = [], iter(zip(request.images, request.image_names))
    pdf_pages = _pdf_pages(eml)
    missing = {l["n"] for l in lines}
    for source in request.sources:
        part = {"kind": source.kind, "name": source.name, "page": source.page, "places": {}}
        if source.kind == "body":
            part["text"] = source.text
            for l in lines:
                place = _place(source.text, l["source_text"])
                if place and l["n"] in missing:
                    part["places"][l["n"]] = {"from": place[0], "to": place[1], "item": _narrow(source.text, place, l["item_text"])}
                    missing.discard(l["n"])
        elif source.kind == "excel":
            part["rows"] = []
            for i, row in enumerate(source.text.split("\n")):
                m = re.match(r"\[(.*) row (\d+)\] ?(.*)$", row, re.S)
                part["rows"].append([int(m[2]), m[3].split(" | ") if not m[3].startswith("| ") else ["", *m[3][2:].split(" | ")]])
                for l in lines:
                    if l["n"] in missing and _place(m[3], l["source_text"]):
                        part["places"][l["n"]] = {"row": i}
                        missing.discard(l["n"])
        else:
            png, _ = next(pictures)
            part |= _picture(png)
            page = pdf_pages.get((source.name, source.page))
            if source.kind == "pdf" and page:
                part["text"] = source.text
                for l in lines:
                    boxes = _boxes(page, l["source_text"]) if l["n"] in missing else None
                    if boxes:
                        part["places"][l["n"]] = {"boxes": boxes}
                        missing.discard(l["n"])
        out.append(part)
    return out


def _picture(png: bytes) -> dict:
    with Image.open(io.BytesIO(png)) as picture:
        picture = picture.convert("RGB")
    if picture.width > IMAGE_WIDTH:
        picture = picture.resize((IMAGE_WIDTH, round(picture.height * IMAGE_WIDTH / picture.width)), Image.Resampling.LANCZOS)
    data = io.BytesIO()
    picture.save(data, "WEBP", quality=78, method=5)
    return {"src": "data:image/webp;base64," + base64.b64encode(data.getvalue()).decode(), "width": picture.width, "height": picture.height}


def _pdf_pages(eml: Path) -> dict:
    """(file name, page) -> (width, height, words in reading order)."""
    from email import policy
    from email.parser import BytesParser
    pages = {}
    for part in BytesParser(policy=policy.default).parsebytes(eml.read_bytes()).walk():
        name = squash(part.get_filename() or "")
        if not name.lower().endswith(".pdf") and part.get_content_type() != "application/pdf":
            continue
        try:
            with pymupdf.open(stream=part.get_payload(decode=True), filetype="pdf") as pdf:
                for number, page in enumerate(pdf, start=1):
                    rows: list[list] = []
                    for w in sorted(page.get_text("words"), key=lambda w: (w[1] + w[3]) / 2):
                        if rows and abs((w[1] + w[3]) / 2 - (rows[-1][0][1] + rows[-1][0][3]) / 2) < 3:
                            rows[-1].append(w)
                        else:
                            rows.append([w])
                    pages[(name, number)] = (page.rect.width, page.rect.height, [(i, w) for i, row in enumerate(rows) for w in sorted(row)])
        except (pymupdf.FileDataError, pymupdf.EmptyFileError, RuntimeError, ValueError):
            continue                                     # the engine already reports a file that cannot be opened
    return pages


def _boxes(page: tuple, wanted: str) -> list[list[float]] | None:
    """The boxes of these words on the page, one per row, in percent of the page."""
    width, height, words = page
    target = re.sub(r"\s+", "", plain(wanted)).lower()
    joined, starts = "", []
    for _, w in words:
        starts.append(len(joined))
        joined += re.sub(r"\s+", "", plain(w[4])).lower()
    at = joined.find(target)
    if at < 0 or not target:
        return None
    rows: dict[int, list] = {}
    for (row, w), start in zip(words, starts):
        if at <= start < at + len(target):
            rows.setdefault(row, []).append(w)
    return [[round(100 * v, 2) for v in ((min(w[0] for w in r) - 3) / width, (min(w[1] for w in r) - 2) / height,
                                         (max(w[2] for w in r) - min(w[0] for w in r) + 6) / width, (max(w[3] for w in r) - min(w[1] for w in r) + 4) / height)]
            for r in rows.values()]


# -- the page ----------------------------------------------------------------------------------------

def page_data(results: Path, requests: Path) -> dict:
    catalog = catalog_module.load()
    out = []
    for path in sorted(results.glob("*.json")):
        result = json.loads(path.read_text(encoding="utf-8"))
        eml = requests / f"{result['id']}.eml"
        if not eml.exists():
            raise SystemExit(f"{eml} is missing.")
        saved = json.loads((results / "reads" / path.name).read_text(encoding="utf-8"))
        out.append(request_json(result, eml, saved, catalog))
    data = {"catalog": catalog_json(catalog), "requests": out}
    data["version"] = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:12]
    return data


def bundle() -> str:
    """The modules in one script. They use only plain `import {..}` and `export` in front of a declaration."""
    parts = []
    for name in MODULES:
        code = (SOURCE / f"{name}.mjs").read_text(encoding="utf-8")
        code = re.sub(r"^import\s[^;]*;\n", "", code, flags=re.M)
        parts.append(re.sub(r"^export\s+(?=(?:async\s+)?(?:function|const|class|let)\b)", "", code, flags=re.M))
    code = '"use strict";\n' + "\n".join(parts)
    if re.search(r"^\s*(?:import|export)\s", code, re.M):
        raise SystemExit("A module uses a form of import or export that the bundler does not know.")
    names = re.findall(r"^(?:async )?(?:function|const|class|let) (\w+)", code, re.M)
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        raise SystemExit(f"Two modules declare the same name: {', '.join(twice)}")
    return f"(() => {{\n{code}\nstart();\n}})();\n".replace("</script", "<\\/script")


def build(results: Path, requests: Path, out: Path) -> dict:
    data = page_data(results, requests)
    font = base64.b64encode((SOURCE / "fonts" / "hanken-grotesk-latin-wght-normal.woff2").read_bytes()).decode()
    style = (SOURCE / "style.css").read_text(encoding="utf-8").replace("%FONT%", f"data:font/woff2;base64,{font}")
    script = bundle()
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    page = (SOURCE / "index.html").read_text(encoding="utf-8")
    script_hash = base64.b64encode(hashlib.sha256(script.encode("utf-8")).digest()).decode()
    parts = {"HASH": script_hash, "STYLE": style, "DATA": text, "SCRIPT": script}
    page = re.sub(r"%(HASH|STYLE|DATA|SCRIPT)%", lambda m: parts[m[1]], page)         # one pass: a buyer's text can never be a mark
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8", newline="\n")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the order desk page")
    parser.add_argument("--results", type=Path, default=DEMO_RESULTS)
    parser.add_argument("--requests", type=Path, default=DEMO_REQUESTS)
    parser.add_argument("--out", type=Path, default=HERE / "dist" / "index.html")
    args = parser.parse_args(argv)
    data = build(args.results, args.requests, args.out)
    print(f"{args.out}: {len(data['requests'])} requests, {sum(len(r['lines']) for r in data['requests'])} lines, {args.out.stat().st_size / 1e6:.1f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
