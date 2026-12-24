"""The cover and four gallery images, 1600 x 1200, from the real demo page.

    uv run python portfolio/make_images.py

The cover number comes from results.json. Without that file the cover says TO BE MEASURED.
"""
from __future__ import annotations

import argparse
import base64
import html
from pathlib import Path

import pymupdf
from common import BASE_CSS, HERE, NOT_MEASURED, RESULTS, WORK, at, browser, go, make_quote, measured, open_demo, read_notes, request_id, shoot_html

W, H = 1600, 1200
e = html.escape
FIELD = "radial-gradient(1200px 1000px at 74% 22%,#1f4384 0%,#12305f 42%,#0b1f45 78%,#091a3b 100%)"
CSS = BASE_CSS + f"""
body{{width:{W}px;height:{H}px;background:{FIELD}}}
.k{{font-size:40px;line-height:48px;font-weight:500;color:#c9d8f5}}
.head{{position:absolute;left:92px;top:76px;right:92px}}
h1{{font-size:70px;line-height:78px;font-weight:540;letter-spacing:-.026em;margin-top:14px;text-wrap:balance}}
.shot{{position:absolute;left:92px;top:350px;width:1416px;height:850px;border-radius:16px 16px 0 0;overflow:hidden;background:#fdfdfe;box-shadow:0 40px 90px rgba(3,10,30,.45)}}
.shot img{{display:block;width:100%}}
.left{{position:absolute;left:92px;top:96px;bottom:96px;width:680px;display:flex;flex-direction:column}}
.big{{font-weight:560;letter-spacing:-.055em;color:#f4d98f;margin:auto 0 0 -8px;white-space:nowrap}}
.todo{{margin:auto 0 0;font-size:88px;line-height:96px;font-weight:700;color:#0b1f45;background:repeating-linear-gradient(-45deg,#f4d98f 0 34px,#e9b949 34px 68px);padding:44px 36px;border-radius:12px}}
.claim{{font-size:74px;line-height:82px;font-weight:520;letter-spacing:-.026em;margin-top:38px;text-wrap:balance}}
.note{{font-size:33px;line-height:46px;color:#b4c6ea;margin:auto 0 0;text-wrap:balance}}
.back{{position:absolute;left:898px;top:84px;width:830px;height:1200px;border-radius:18px;background:#34599c}}
.sheet{{position:absolute;left:852px;top:132px;width:830px;height:1200px;background:#fdfdfe;color:#14213d;border-radius:18px 0 0 0;padding:60px 142px 0 60px;box-shadow:0 40px 90px rgba(3,10,30,.45)}}
.dk{{font-size:27px;font-weight:560;color:#2d549c}} .dt{{font-size:50px;line-height:58px;font-weight:620;letter-spacing:-.022em;margin-top:10px}}
.dm{{font-size:27px;line-height:38px;color:#5d6a85;margin:10px 0 36px}}
.r{{padding:18px 0;border-top:1.5px solid #dfe5f0}}
.r p{{font-size:27px;line-height:36px;color:#5d6a85}} .r div{{display:flex;justify-content:space-between;align-items:center;font-size:33px;line-height:44px;white-space:nowrap}}
.hot{{background:#f7e2a4;font-weight:650;padding:4px 14px;margin:0 -14px;border-radius:6px}}
.gap{{height:100px;position:relative}} .gap+.r{{border-top:0}}
.chip{{position:absolute;right:-14px;top:4px;display:flex;align-items:center;gap:16px;background:#12305f;color:#fff;font-size:32px;font-weight:560;padding:19px 30px 19px 24px;border-radius:12px;white-space:nowrap;box-shadow:0 14px 30px rgba(9,26,59,.28)}}
.chip svg{{width:34px;height:34px}}
.shot.paper{{left:120px;width:1360px}}
"""


def uri(png: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png).decode()


def page_of(body: str) -> str:
    return f'<!doctype html><meta charset="utf-8"><style>{CSS}</style>{body}'


def cover(rows: list[dict], choice: dict, facts: dict | None) -> str:
    """The layout of covers.py: one measured number on the left, the checked document on the right."""
    if facts:
        size = {1: 520, 2: 460, 3: 400}.get(len(facts["big"]), 300)
        left = (f'<div class="big" style="font-size:{size}px;line-height:{int(size * .8)}px">{e(facts["big"])}</div><div class="claim">{e(facts["claim"])}</div>'
                f'<p class="note">{e(facts["note"])}</p>')
    else:
        print(f"  cover.png says {NOT_MEASURED}: there is no results.json yet")
        left = f'<div class="todo">{NOT_MEASURED}</div><div class="claim">Number and claim come from results.json</div><p class="note">{NOT_MEASURED}. Do not publish this image.</p>'
    chip = ('<div class="gap"><div class="chip"><svg viewBox="0 0 24 24" fill="none" stroke="#f4d98f" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round">'
            '<path d="M4 12.5l5.2 5.2L20 6.8"/></svg>Chosen by a person</div></div>')
    out = ""
    for row in rows:
        hot = row["words"] == choice["words"]
        out += f'<div class="r"><p>{e(row["words"])}</p><div class="{"hot" if hot else ""}"><span>{e(row["item"])}</span></div></div>' + (chip if hot else "")
    return page_of(f'<div class="left"><div class="k">Price requests into quotes</div>{left}</div><div class="back"></div>'
                   f'<div class="sheet"><div class="dk">Price request</div><div class="dt">Dunmore Fabrication Co.</div><div class="dm">What the buyer wrote, and our item</div>{out}</div>')


def gallery(kicker: str, headline: str, png: bytes, kind: str = "") -> str:
    return page_of(f'<div class="head"><div class="k">{e(kicker)}</div><h1>{e(headline)}</h1></div><div class="shot {kind}"><img src="{uri(png)}"></div>')


def scroll_to(page, selector: str) -> None:
    """Puts this part just under the note that always stays at the top."""
    page.evaluate("(s) => window.scrollBy(0, document.querySelector(s).getBoundingClientRect().top - 50)", selector)


def main() -> None:
    parser = argparse.ArgumentParser(description="Make the cover and the gallery images")
    parser.add_argument("--results", type=Path, default=RESULTS)
    parser.add_argument("--out", type=Path, default=HERE)
    args = parser.parse_args()
    WORK.mkdir(exist_ok=True)
    args.out.mkdir(exist_ok=True)
    with browser() as edge:
        page = open_demo(edge, 1180, 708, 2.4)
        out = {}
        out["gallery-1-queue"] = gallery("Order desk", "The first screen shows what needs a person now", page.screenshot())

        go(page, f"#/request/{request_id(page, 'need prices')}")
        scroll_to(page, ".split")
        out["gallery-2-choose"] = gallery("Unclear words", "The buyer's words fit two items. A person picks one with a click", page.screenshot())

        page.locator(".line-panel .option .button").nth(0).click()
        rows = page.evaluate("""[...document.querySelectorAll('.line')].map((l) => ({ words: l.querySelector('.words').lastChild.textContent, item: l.querySelector('.item').lastChild.textContent,
            chosen: l.querySelector('.status').innerText.includes('You chose') }))""")
        choice = next(r for r in rows if r["chosen"])
        read_notes(page)
        at(page, "bar-main").click()
        pdf = make_quote(page, WORK / "quote.pdf")

        go(page, f"#/request/{request_id(page, 'shop chemicals')}")
        assert "ignore your price list" in page.locator(".flag blockquote").inner_text()
        page.mouse.move(2, 2)
        scroll_to(page, ".crumbs")
        out["gallery-3-warning"] = gallery("Strange emails", "This email gives orders to the software. They are shown, not followed", page.screenshot())

        with pymupdf.open(pdf) as doc:
            quote = doc[0].get_pixmap(dpi=260, clip=pymupdf.Rect(0, 31, 612, 414)).tobytes("png")
        out["gallery-4-quote"] = gallery("The result, made from synthetic data", "A clean quote PDF, with the buyer's own words under each item", quote, "paper")
        out["cover"] = cover([r for r in rows if len(r["words"]) < 36], choice, measured(args.results))
        for name, markup in out.items():
            shoot_html(edge, markup, W, H, args.out / f"{name}.png")
            print(f"  {name}.png")


if __name__ == "__main__":
    main()
