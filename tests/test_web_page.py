"""The order desk page in a real browser (the installed Edge): every button, both full flows, every state, every width."""
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

import pymupdf
import pytest
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "web"))
import testkit  # noqa: E402

needs_results = pytest.mark.skipif(not testkit.HAS_RESULTS, reason="no engine results in web/demo-data")
WIDTHS = (360, 768, 1280, 1920)


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        yield browser
        browser.close()


class Desk:
    """A page with everything that went wrong on it."""

    def __init__(self, browser, path, width=1280, init=None, **more):
        self.context = browser.new_context(viewport={"width": width, "height": 850}, accept_downloads=True, reduced_motion="reduce", **more)
        self.context.set_default_timeout(20_000)                      # generous: the machine can be busy
        self.trouble, self.url = [], path.as_uri()
        self.page = self.context.new_page()
        if init:
            self.page.add_init_script(init)
        self.page.on("console", lambda m: self.trouble.append(m.text) if m.type in ("error", "warning") else None)
        self.page.on("pageerror", lambda e: self.trouble.append(str(e)))
        self.page.on("request", lambda r: self.trouble.append(f"request to {r.url[:80]}") if not r.url.startswith((self.url, "data:", "blob:")) else None)
        self.page.goto(self.url)

    def go(self, address):
        """Changes the address and waits until the page has drawn the new screen."""
        self.page.evaluate("""(to) => new Promise((done) => { if (location.hash === to) return done();
            addEventListener('hashchange', () => setTimeout(done), { once: true }); location.hash = to; })""", address)

    def open(self, request_id):
        self.go(f"#/request/{request_id}")
        self.page.wait_for_selector(".request h1")

    def at(self, focus):
        return self.page.locator(f'[data-focus="{focus}"]')

    def press(self, focus):
        self.at(focus).click()

    def text(self, selector="#app"):
        return self.page.locator(selector).inner_text()

    def message(self):
        return self.text("#message")

    def says(self, *words):
        """Waits until the message holds these words. Copying and downloading take a moment."""
        for w in words:
            self.page.locator("#message", has_text=w).wait_for()

    def follow(self, target):
        """Clicks a link to another screen and waits for that screen."""
        before = self.page.url
        target.click()
        self.page.wait_for_url(lambda url: url != before)
        self.page.locator('[data-focus="title"]:focus').wait_for()

    def focused(self):
        return self.page.evaluate("document.activeElement?.dataset?.focus ?? null")

    def overflow(self):
        return self.page.evaluate("""() => { const w = document.documentElement.clientWidth; const out = [];
            if (document.documentElement.scrollWidth > w) for (const e of document.querySelectorAll('body *')) { const r = e.getBoundingClientRect(); if (r.right > w + 1) out.push(e.className + ' ' + Math.round(r.right)); }
            return out.slice(0, 5); }""")


@pytest.fixture
def open_desk(browser):
    desks = []

    def make(which="demo", **more):
        path = {"demo": lambda: testkit.demo()[0], "states": lambda: testkit.states()[0], "empty": testkit.empty}[which]()
        desks.append(Desk(browser, path, **more))
        return desks[-1]

    yield make
    for desk in desks:
        desk.context.close()
        assert desk.trouble == []


def read_notes(desk):
    """The practice requests may have remarks to read. Which ones depends on the engine, so the flows read them when they are there."""
    note = desk.page.locator(".flag.to-read .button")
    if note.count():
        note.click()
        note.wait_for(state="detached")


def ids(which):
    return [r["id"] for r in getattr(testkit, which)()[1]["requests"]]


def pdf_text(download):
    with pymupdf.open(download.path()) as pdf:
        assert not pdf.is_repaired
        return [" ".join(page.get_text().split()) for page in pdf]


def settle(desk):
    """Settles whatever is open, the quickest way, by the page's own buttons."""
    page = desk.page
    for _ in range(80):
        if not page.locator(".status.open").count() and not page.locator(".flag:not(.done)").count():
            return
        if page.locator(".flag:not(.done)").count():
            page.locator('[data-focus="flag-checked"], [data-focus="flag-0"]').last.click()
        elif page.locator(".option .main").count():
            page.locator(".option .main").first.click()
            if page.locator(".quantity").count():
                page.locator('.line-panel [data-focus^="back-"]').click()
                page.locator('.line-panel [data-focus^="ask-"]').click()
        elif page.locator('.line-panel [data-focus^="ask-"]').count():
            page.locator('.line-panel [data-focus^="ask-"]').click()
        else:
            desk.press("bar-main")
    raise AssertionError("still open")


# -- the two full flows ---------------------------------------------------------------------------------

@needs_results
def test_full_flow_with_the_mouse(open_desk):
    desk = open_desk()
    page = desk.page
    assert "19 requests need you" in desk.text("h1") and "Demo with invented companies" in desk.text(".demo-note")
    desk.follow(desk.at("start"))
    assert desk.text("h1") == "Dunmore Fabrication Co." and page.locator("mark.on").inner_text() == "200 pcs M10 washers zinc"
    desk.press("bar-main")                                              # says what is open and goes there
    assert desk.focused() == "line-2" and page.locator('[data-focus="approve"]').count() == 0
    page.get_by_role("button", name="Choose Split lock washer M10 zinc").click()
    desk.says("Remembered for Dunmore Fabrication Co", "RE: your quote from October")
    read_notes(desk)
    assert desk.focused() == "bar-main"

    desk.press("bar-main")
    assert "Approved by Rina Cole" in desk.text(".bar")
    desk.press("undo-approval")
    assert "Approve quote" in desk.text(".bar")
    desk.press("bar-main")
    desk.press("line-1")
    desk.press("remove-1")                                              # a change takes the approval away
    desk.says("The approval was removed")
    assert "Approve quote" in desk.text(".bar")
    desk.press("line-1")
    desk.press("undo-1")
    desk.press("bar-main")
    with page.expect_download() as got:
        desk.press("bar-main")
    assert got.value.suggested_filename == "Northgate-quote-Q-2001.pdf"
    [sheet] = pdf_text(got.value)
    rows = page.evaluate("[...document.querySelectorAll('.line')].map(l => [l.querySelector('.item').innerText, l.querySelector('.cell-total').innerText.slice(1)])")
    assert len(rows) == 5
    for item, total in rows:
        assert item.split("\n")[-1] in sheet and total in sheet
    assert f"USD {sum(Decimal(t) for _, t in rows)}" in sheet
    assert "You wrote: 200 pcs M10 washers zinc" in sheet and "Dunmore Fabrication Co." in sheet

    assert "nothing was sent" in desk.text(".made") and page.locator('[data-focus="undo-approval"], .line-panel .ways').count() == 0
    with page.expect_download():
        desk.press("download")
    desk.context.grant_permissions(["clipboard-read", "clipboard-write"])
    desk.press("copy-reply-draft")
    desk.says("copied")
    assert "Hello Carol Whitten," in page.evaluate("navigator.clipboard.readText()")
    page.locator('[data-focus="fold-history"]').click()
    log = desk.text(".log")
    assert all(w in log for w in ("Matching rules", "Rina Cole", "Chose: Split lock washer M10 zinc", "Approval removed", "Approved the quote", "Made the quote"))

    page.reload()                                                       # the work is still there
    assert "Quote Q-2001 is made" in desk.text(".made")
    desk.open("dev-010")
    desk.press("line-1")
    assert "From your choice on" in desk.text(".line-panel") and '"need prices"' in desk.text(".line-panel")
    desk.press("remembered")
    page.get_by_role("button", name="Remove the choice").click()
    assert "Nothing remembered yet" in desk.text("dialog")
    page.keyboard.press("Escape")
    assert page.locator("dialog").count() == 0 and desk.focused() == "remembered"
    assert "Choose one" in desk.text("#line-1")


@needs_results
def test_full_flow_with_the_keyboard_only(open_desk):
    desk = open_desk()
    page = desk.page
    for _ in range(30):
        page.keyboard.press("Tab")
        if desk.focused() == "start":
            break
    page.keyboard.press("Enter")
    page.wait_for_selector(".request h1")
    assert desk.focused() == "title"
    page.keyboard.press("2")
    assert "Split lock washer M10 zinc" in desk.text("#line-2")
    if desk.page.locator(".flag.to-read").count():                      # the focus is already on "I read it"
        page.keyboard.press("Enter")
    assert desk.focused() == "bar-main"
    page.keyboard.press("Enter")
    with page.expect_download() as got:
        page.keyboard.press("Enter")
    assert desk.focused() == "download" and "USD 276.71" in pdf_text(got.value)[0]

    desk.open("dev-011")                                                # Up and Down move between lines, Enter opens
    desk.at("line-1").focus()
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    assert desk.focused() == "line-3" and desk.at("line-3").get_attribute("aria-expanded") == "true"


@needs_results
def test_focus_is_always_visible_and_never_hidden(open_desk):
    for width in (1280, 390):
        desk = open_desk(width=width)
        for request in ("dev-001", "dev-015"):
            desk.open(request)
            seen = 0
            for _ in range(45):
                desk.page.keyboard.press("Tab")
                got = desk.page.evaluate("""() => { const e = document.activeElement; if (!e || e === document.body) return null; const r = e.getBoundingClientRect(), s = getComputedStyle(e);
                    const x = Math.min(innerWidth - 2, Math.max(1, r.left + Math.min(r.width / 2, 40))), y = r.top + Math.min(r.height / 2, 20); const top = document.elementFromPoint(x, y);
                    return [e.dataset.focus ?? e.className, s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) >= 2 || e.type === 'radio', !!top && (e.contains(top) || top.contains(e) || top.closest('label')?.contains(e))]; }""")
                if got:
                    seen += 1
                    assert got[1] and got[2], (width, request, got)
            assert seen > 20


# -- one kind of line at a time ------------------------------------------------------------------------------

@needs_results
def test_a_missing_detail_can_be_filled_in(open_desk):
    desk = open_desk()
    desk.open("dev-006")
    panel = desk.page.locator(".line-panel")
    assert "Which grit do you need? We stock 60 grit, 120 grit." in panel.inner_text()
    panel.get_by_label("120 grit").check()
    assert panel.locator("output").inner_text() == "$21.50"
    desk.page.locator("#qty-3").fill("0")
    desk.press("use-3")
    assert "Write one number above zero" in panel.inner_text() and desk.focused() == "qty-3"
    desk.page.locator("#qty-3").fill("1.5")
    desk.press("use-3")
    assert "whole numbers only" in panel.inner_text()
    desk.page.locator("#qty-3").fill("1,000")
    desk.press("use-3")
    assert "$2,150.00" in desk.text("#line-3") and "You chose" in desk.text("#line-3")

    # Line 6 opens by itself: 200 pieces of something we sell by 100. Never 200 packs.
    assert "That is 2 dispensers of 100." in panel.inner_text() and desk.page.locator("#qty-6").input_value() == "2"
    desk.press("use-6")
    assert "2 dispensers of 100" in desk.text("#line-6")

    desk.open("dev-018")                                                # 4 boxes of 50, ours is a box of 100
    desk.press("line-5")
    assert desk.page.locator("#qty-5").input_value() == "" and "Pick a unit" in desk.text("#unit-5 option:checked")
    desk.page.locator("#qty-5").fill("2")
    desk.press("use-5")
    assert "Pick a unit." in desk.text(".line-panel .error") and desk.focused() == "unit-5"
    desk.page.locator("#unit-5").select_option(label="box of 100, our size")
    desk.press("use-5")
    assert "2 boxes of 100" in desk.text("#line-5") and "$36.00" in desk.text("#line-5")


@needs_results
def test_an_unknown_kind_and_a_question(open_desk):
    desk = open_desk()
    desk.open("dev-017")
    desk.page.locator(".line-panel").get_by_label("Welding gloves").check()
    assert "Welding gloves 14 in size L" in desk.text(".line-panel") and "$412.08" in desk.text(".line-panel output")
    desk.press("ask-4")
    assert desk.focused() == "line-5" and "Ask customer" in desk.text("#line-4")
    desk.press("fold-mail")
    draft = desk.page.locator("#question-draft").input_value()
    assert "gloves large, 24 pairs" in draft and "Which type do you need?" in draft and "Hello Dana Castellano," in draft
    desk.press("line-4")
    desk.press("undo-4")
    assert "Detail missing" in desk.text("#line-4")


@needs_results
def test_not_in_the_catalogue(open_desk):
    desk = open_desk()
    desk.open("dev-005")
    assert desk.page.locator(".option").count() == 3 and desk.text(".line-panel").count("Not the same") == 3
    desk.page.locator("#note-6").fill("Sorry, not in stock <b>any more</b>")
    desk.press("leave-6")
    assert "Not quoted" in desk.text("#line-6")
    read_notes(desk)
    desk.press("bar-main")
    with desk.page.expect_download() as got:
        desk.press("bar-main")
    sheet = " ".join(pdf_text(got.value))
    assert "Not quoted" in sheet and "Sorry, not in stock <b>any more</b>" in sheet and "flat washers M6 - 100" in sheet
    assert "We could not quote these lines" in desk.page.locator("#reply-draft").input_value()

    desk.open("dev-007")                                                # another item, found by search, that differs
    desk.press("line-6")
    desk.press("search-6")
    assert desk.focused() == "find-6"
    desk.page.keyboard.type("zzz")
    assert "Nothing found" in desk.text(".line-panel")
    desk.page.locator("#find-6").fill("wedge anchor 1/2 x 4")
    assert desk.page.locator(".results li").count() >= 1 and "Differs: " in desk.text(".results")
    desk.page.keyboard.press("ArrowDown")
    desk.page.keyboard.press("Enter")
    assert "Wedge anchor 1/2 x 4 in zinc" in desk.text("#line-6") and "Remembered" not in desk.message()
    desk.press("line-6")
    assert "You asked for diameter 3/8. This is 1/2 in." in desk.text(".line-panel") or "You asked for" in desk.text(".line-panel")


@needs_results
def test_search_finds_every_item_by_its_name_and_number(open_desk):
    desk = open_desk()
    desk.open("dev-001")
    desk.press("search-2")
    catalog = testkit.demo()[1]["catalog"]["items"]
    for item in [i for i in catalog if i["active"]][::24]:
        for words in (item["text"], item["id"]):
            desk.page.locator("#find-2").fill(words)
            assert item["text"] in desk.page.locator(".results li strong").first.inner_text(), words
    gone = next(i for i in catalog if not i["active"])
    desk.page.locator("#find-2").fill(gone["id"])
    assert gone["text"] not in desk.text(".results")


# -- warnings ------------------------------------------------------------------------------------------------

def test_warnings_need_a_person(open_desk):
    desk = open_desk("states")
    desk.open("orders")
    assert "ignore your price list" in desk.text(".flag blockquote")
    assert "1 warning, 1 line and 1 note still open. Go to the warning" in desk.text(".bar")
    boxes = desk.page.locator(".flag").all_inner_texts()
    assert "orders to the software" in boxes[0] and "Read before you approve" in boxes[1]          # the small one comes last
    desk.press("option-2-1")
    assert desk.focused() == "flag-0"
    desk.press("flag-0")
    assert "1 note to read before you approve" in desk.text(".bar") and desk.focused() == "flag-0"
    desk.press("flag-0")
    assert "Approve quote" in desk.text(".bar") and desk.focused() == "bar-main"
    desk.press("unflag-instructions_found")
    assert "1 warning still open" in desk.text(".bar")


@needs_results
def test_picking_the_customer_changes_the_prices(open_desk):
    desk = open_desk()
    catalog = testkit.demo()[1]["catalog"]
    desk.open("dev-015")
    prices = {}
    for customer in catalog["customers"]:
        if customer["name"] in ("Oakhaven Conveyor Co.", "Tallgrass Equipment Rental Inc."):
            if customer["name"].startswith("Tall"):
                desk.press("use-customer")
                desk.says("Pick a customer")
                desk.page.locator("#customer").select_option(customer["id"])
                desk.press("use-customer")
            else:
                desk.press("flag-0")
            assert desk.text("h1") == customer["name"]
            prices[customer["list"]] = desk.text("#line-1 .cell-price")
            washer = next(i for i in catalog["items"] if i["text"] == "Flat washer M6 stainless A2")
            assert washer["prices"][customer["list"]] in prices[customer["list"]]
            desk.press("unflag-customer_unclear")
    assert len(prices) == 2 and len(set(prices.values())) == 2


def test_every_other_state(open_desk):
    desk = open_desk("states")
    page = desk.page
    assert page.locator(".tab").nth(1).inner_text().replace("\n", " ") == "Ready to approve 1"
    desk.press("tab-ready")
    desk.follow(page.locator(".request-row"))
    assert "Approve quote" in desk.text(".bar")

    desk.open("unread")
    assert "This request could not be read" in desk.text() and "the PDF is damaged" in desk.text()
    desk.press("bar-main")
    assert "Closed without a quote" in desk.text()
    desk.press("bar-main")
    assert "This request could not be read" in desk.text()

    desk.open("half")
    assert "could not be read" in desk.text(".flag")
    desk.press("flag-0")
    assert "Approve quote" in desk.text(".bar")

    desk.open("unused")
    assert "30 hex nuts M8 stainless" in desk.text(".flag blockquote")
    desk.press("flag-0")
    assert desk.focused() == "find-2"
    page.keyboard.type("hex nut m8 stainless")
    page.locator(".results button").first.click()
    assert desk.focused() == "qty-2"
    page.keyboard.type("30")
    page.keyboard.press("Enter")
    assert "Hex nut M8 stainless A2" in desk.text("#line-2") and "30 pieces" in desk.text("#line-2")
    assert "1 note to read" in desk.text(".bar")                        # the engine lists the same text as a remark too
    read_notes(desk)
    assert "Approve quote" in desk.text(".bar")

    desk.open("question")
    desk.press("ask-1")
    assert "Waiting for the customer" in desk.text(".bar")
    desk.press("bar-main")
    page.locator("#message", has_text="Question email: copied").wait_for()
    desk.go("#/")
    assert "Waiting for customer" in desk.text(".tabs")
    desk.press("tab-made")
    assert "No quotes yet" in desk.text(".empty")


def test_sixty_lines(open_desk):
    desk = open_desk("states")
    desk.open("sixty")
    desk.page.keyboard.press("1")
    desk.says("5 other lines here")
    assert "Approve quote" in desk.text(".bar")
    desk.press("bar-main")
    with desk.page.expect_download() as got:
        desk.press("bar-main")
    pages = pdf_text(got.value)
    assert len(pages) >= 4 and all("Unit price" in p for p in pages[:3]) and f"Page {len(pages)} of {len(pages)}" in pages[-1]
    total = sum(Decimal(t.replace(",", "").strip("$")) for t in desk.page.locator(".cell-total").all_inner_texts() if t)
    assert f"USD {total:,}" in " ".join(pages)


def test_a_box_of_another_size_needs_a_clear_answer(open_desk):
    desk = open_desk("states")
    desk.open("packs")
    assert "50 lb box" in desk.text(".line-panel")
    assert desk.page.locator("#unit-1 option").all_inner_texts() == ["Pick a unit", "pound", "box of 10 pounds, our size"]
    assert desk.page.locator("#qty-1").input_value() == "" and desk.page.locator("#unit-1").input_value() == ""
    desk.page.locator("#qty-1").fill("2")
    desk.page.locator("#unit-1").select_option(label="box of 10 pounds, our size")
    desk.press("use-1")
    assert "2 boxes of 10 pounds" in desk.text("#line-1") and "$46.00" in desk.text("#line-1")


def test_remarks_are_a_small_thing_to_read(open_desk):
    desk = open_desk("states")
    row = desk.page.locator(".request-row", has_text="Quote for Monday")
    assert "2 notes to read" in row.inner_text() and "warning" not in row.inner_text()
    desk.open("notes")
    box = desk.text(".flag.to-read")
    assert "Read before you approve" in box and desk.page.locator(".quotes li").count() == 2
    assert 'Read "hv" as "hi-vis"' in desk.text("#line-1")
    desk.press("bar-main")                                              # approval is not possible yet: it goes to the text
    assert desk.focused() == "flag-0" and "2 notes to read before you approve" in desk.text(".bar")
    desk.press("line-1")
    assert desk.at("search-1").is_visible() and desk.at("quantity-1").is_visible()
    desk.press("flag-0")
    assert "Approve quote" in desk.text(".bar")
    desk.press("unflag-remark_to_read")
    assert "2 notes to read" in desk.text(".bar")
    desk.press("flag-0")
    desk.press("bar-main")
    with desk.page.expect_download() as got:
        desk.press("bar-main")
    assert "hv" in pdf_text(got.value)[0] and 'Read "' not in pdf_text(got.value)[0]


def test_buyer_text_is_never_code(open_desk):
    desk = open_desk("states")
    for request in ids("states"):
        desk.open(request)
        assert desk.page.evaluate("window.hacked") is None and desk.page.locator("#app script, #app img:not([alt])").count() == 0
    desk.open("long")
    assert "<script>window.hacked = true</script>" in desk.text(".lines")


def test_empty_queue(open_desk):
    desk = open_desk("empty")
    assert "Nothing needs you now" in desk.text("h1") and "No requests yet" in desk.text(".empty")
    for tab in ("ready", "made", "none", "needs"):
        desk.press(f"tab-{tab}")
        assert "No requests yet" in desk.text(".empty")


@needs_results
def test_queue_search_and_tabs(open_desk):
    desk = open_desk()
    desk.page.locator("#filter").fill("wedge anchor")
    assert desk.page.locator(".request-row").count() == 1 and "Oakhaven" in desk.text(".requests")
    desk.page.locator("#filter").fill("invoice")
    assert "No request matches" in desk.text(".empty")
    desk.page.get_by_role("button", name="No quote (1)").click()
    assert "Copy of invoice" in desk.text(".requests")
    desk.follow(desk.page.locator(".request-row"))
    assert "does not ask for a price" in desk.text()
    desk.press("bar-main")
    assert "Closed without a quote" in desk.text()
    desk.press("reset")
    desk.page.get_by_role("button", name="Keep my work").click()
    assert "Closed without a quote" in desk.text()
    desk.press("reset")
    desk.page.get_by_role("button", name="Start over").click()
    desk.page.wait_for_selector(".queue")
    assert "19 requests need you" in desk.text("h1")
    desk.go("#/request/%E0%A4%A")
    desk.says("does not exist")


# -- the browser's storage ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("init", ["Object.defineProperty(window, 'localStorage', { get() { throw new Error('blocked'); } });",
                                  "localStorage.setItem('northgate-order-desk', '{broken');",
                                  "localStorage.setItem('northgate-order-desk', JSON.stringify({ version: 'older', desks: {} }));"])
def test_it_works_without_or_with_damaged_storage(open_desk, init):
    desk = open_desk("states", init=init)
    desk.open("ready")
    desk.press("bar-main")
    with desk.page.expect_download():
        desk.press("bar-main")
    assert "is made" in desk.text(".made h2")


# -- looks ---------------------------------------------------------------------------------------------------------

CONTRAST = """() => { const rgb = (c) => (c.match(/[\\d.]+/g) || []).map(Number);
  const lum = ([r, g, b]) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const behind = (e) => { for (; e; e = e.parentElement) { const c = rgb(getComputedStyle(e).backgroundColor); if (c.length === 3 || c[3] === 1) return c; } return [255, 255, 255]; };
  const bad = new Set(); const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) { const e = walk.currentNode.parentElement; if (!walk.currentNode.textContent.trim() || e.closest('script,style,noscript,.sr') || !e.getClientRects().length) continue;
    const s = getComputedStyle(e), a = lum(rgb(s.color)), b = lum(behind(e)); const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    const big = parseFloat(s.fontSize) >= 24; if (ratio < (big ? 3 : 4.5)) bad.add(`${e.className || e.tagName}: ${ratio.toFixed(2)}`); }
  return [...bad]; }"""


@pytest.mark.parametrize("which", [pytest.param("demo", marks=needs_results), "states"])
def test_no_sideways_scrolling_and_readable_contrast(open_desk, which):
    desk = open_desk(which)
    page = desk.page
    for request in [None, *ids(which)]:
        desk.go(f"#/{'request/' + request if request else ''}")
        page.wait_for_selector(".request h1" if request else ".queue h1")
        assert page.evaluate(CONTRAST) == [], request
        for width in WIDTHS:
            page.set_viewport_size({"width": width, "height": 850})
            assert desk.overflow() == [], (request, width)
        page.set_viewport_size({"width": 360, "height": 740})
        if request:
            desk.press("view-original")
            assert desk.overflow() == [], (request, "original")
            assert page.locator(".original").is_visible() and not page.locator(".work").is_visible()
            desk.press("view-lines")
        page.set_viewport_size({"width": 1280, "height": 850})


@pytest.mark.parametrize("which", [pytest.param("demo", marks=needs_results), "states"])
def test_every_button_does_something(open_desk, which, seen=set()):                # noqa: B006 - shared on purpose
    """Presses each kind of button once, from a fresh page, in every kind of state, also after a quote is made."""
    desk = open_desk(which)
    page = desk.page
    look = """() => [document.body.innerText, location.hash, document.activeElement?.dataset?.focus, document.querySelectorAll('dialog').length, scrollY > 0,
        [...document.querySelectorAll('input,select,textarea,details')].map((e) => e.value ?? e.open)].join('|')"""
    buttons = """() => [...document.querySelectorAll('button, summary, a.button')].filter((e) => e.checkVisibility({ contentVisibilityAuto: true, visibilityProperty: true }) && e.getClientRects().length).map((e, i) => { e.dataset.i = i;
        const line = e.closest('.line'); const kind = line ? [...line.classList].find((c) => c.startsWith('is-') && c !== 'is-selected') : '';
        return [i, `${document.querySelector('main').className} ${e.closest('.made') ? 'made' : ''} ${kind} ${line?.classList.contains('is-selected')} ${(e.dataset.focus ?? e.className).replace(/-?\\d+$/, '').replace(/IT-.*|request-.*/, '')} ${e.closest('.bar') ? e.innerText.replace(/\\d+/g, '') : ''}`]; })"""
    pressed = 0
    some = [i for i in ids(which) if which == "states" or i[-3:] in ("001", "005", "006", "008", "013", "014", "015", "016", "017")]
    for request in [None, *some]:
        for stage in ("fresh", "approved", "made") if request else ("fresh",):
            def begin():
                page.evaluate("localStorage.clear()")
                page.goto("about:blank")
                page.goto(desk.url + (f"#/request/{request}" if request else ""))
                if stage != "fresh":
                    settle(desk)
                    if "Approve quote" not in desk.text(".bar"):
                        return False
                    desk.press("bar-main")
                    if stage == "made":
                        with page.expect_download():
                            desk.press("bar-main")
                return True
            if stage != "fresh" and request not in ("dev-001", "dev-003", "sixty"):
                continue
            if not begin():
                continue
            lines = page.locator(".line-row").count() if stage == "fresh" else 0
            for n in range(0, min(lines, 8) + 1):
                if n:
                    row = page.locator(".line-row").nth(n - 1)
                    if row.get_attribute("aria-expanded") == "false":
                        row.click()
                for i, name in page.evaluate(buttons):
                    if (stage, name) in seen:
                        continue
                    seen.add((stage, name))
                    downloads = []
                    page.once("download", lambda d: downloads.append(d))
                    before = page.evaluate(look)
                    page.locator(f'[data-i="{i}"]').first.click()
                    page.wait_for_timeout(30)
                    already = " tab" in name or "title" in name or "bar-main" in name or "back" in name
                    if page.evaluate(look) == before and not downloads and not already:
                        raise AssertionError(f"nothing happened: {request} {stage} {name}")
                    pressed += 1
                    begin()
                    if n and page.locator(".line-row").nth(n - 1).get_attribute("aria-expanded") == "false":
                        page.locator(".line-row").nth(n - 1).click()
                    page.evaluate(buttons)
    assert pressed > (60 if which == "demo" else 3)                         # the second page has only the kinds that are new
    desk.trouble = [t for t in desk.trouble if "about:blank" not in t]


def test_the_file_needs_nothing_else():
    text = testkit.states()[0].read_text(encoding="utf-8")
    page = re.sub(r'<script type="application/json".*?</script>', "", text, flags=re.S)
    assert not re.findall(r"""(?:src|href)=["'](?:https?:)?//""", page) and "fetch(" not in page and "innerHTML" not in page
    data = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', text, re.S)[1])
    assert data["requests"]
