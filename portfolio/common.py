"""Shared by make_video.py and make_images.py: the demo page in Edge, the look of the covers and the measured numbers."""
from __future__ import annotations

import base64
import json
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DEMO = ROOT / "web" / "dist" / "index.html"
RESULTS = ROOT / "results.json"
WORK = HERE / "_work"
FONT_FILE = ROOT / "web" / "src" / "fonts" / "hanken-grotesk-latin-wght-normal.woff2"
FONT = base64.b64encode(FONT_FILE.read_bytes()).decode()
NOT_MEASURED = "TO BE MEASURED"

BASE_CSS = f"""@font-face{{font-family:H;src:url(data:font/woff2;base64,{FONT}) format("woff2");font-weight:100 900}}
*{{box-sizing:border-box;margin:0}}
body{{overflow:hidden;color:#fff;font-family:H,sans-serif;position:relative;font-variant-numeric:tabular-nums}}"""


def measured(path: Path = RESULTS) -> dict | None:
    """The numbers for the cover and the end card, or None when nothing is measured yet.
    Of several runs the worst one counts, so no text is better than any run."""
    if not path.exists():
        return None
    runs = list(json.loads(path.read_text(encoding="utf-8"))["runs"].values())
    worst = {k: max(r["metrics"][k] for r in runs) for k in ("wrong_items_unflagged", "wrong_quantities_unflagged", "prices_not_from_list")}
    items, quantities, prices = worst.values()
    requests = min(r["counts"]["requests"] for r in runs)
    matched = round(min(r["metrics"]["matched_automatically_pct"] for r in runs))
    times = {1: "once", 2: "twice"}.get(len(runs), f"{len(runs)} times")
    tested = f"{requests} new test requests, run {times}"
    wrong = "0 wrong items, quantities or prices" if not any(worst.values()) else f"{items} wrong items, {quantities} wrong quantities, {prices} wrong prices"
    automatic = f"{matched}% of clear lines matched automatically"
    return {"big": str(items), "claim": f"wrong item{'' if items == 1 else 's'} in the draft quotes", "note": f"{tested}. {automatic}", "lines": [f"{tested}: {wrong}", automatic]}


@contextmanager
def browser():
    with sync_playwright() as p:
        edge = p.chromium.launch(channel="msedge")
        yield edge
        edge.close()


def open_demo(edge, width: int, height: int, scale: float) -> Page:
    if not DEMO.exists():
        raise SystemExit(f"{DEMO} is missing. Build it first: uv run python web/build.py")
    context = edge.new_context(viewport={"width": width, "height": height}, device_scale_factor=scale, reduced_motion="reduce", accept_downloads=True,
                               timezone_id="America/New_York", locale="en-US")
    page = context.new_page()
    page.clock.set_fixed_time("2026-12-24T09:12:00-05:00")
    page.goto(DEMO.as_uri())
    page.wait_for_selector("h1")
    return page


def go(page: Page, address: str) -> None:
    page.evaluate("""(to) => new Promise((done) => { if (location.hash === to) return done();
        addEventListener('hashchange', () => setTimeout(done), { once: true }); location.hash = to; })""", address)


def request_id(page: Page, subject: str) -> str:
    """The requests are found by their subject, not by a number."""
    return page.evaluate("(s) => JSON.parse(document.getElementById('data').textContent).requests.find((r) => r.subject === s).id", subject)


def at(page: Page, focus: str):
    return page.locator(f'[data-focus="{focus}"]').first


def read_notes(page: Page) -> None:
    """Text outside the lines, when the engine wants a person to read it before the approval."""
    note = page.locator(".flag.to-read .button")
    if note.count():
        note.click()


def make_quote(page: Page, target: Path) -> Path:
    """Presses 'Make quote' and keeps the PDF that the page makes."""
    with page.expect_download() as got:
        at(page, "bar-main").click()
    got.value.save_as(target)
    return target


def shoot_html(edge, markup: str, width: int, height: int, out: Path) -> None:
    page = edge.new_page(viewport={"width": width, "height": height})
    page.set_content(markup)
    page.evaluate("document.fonts.ready")
    page.screenshot(path=str(out))
    page.close()
