"""A 60 second video of the real demo page: 1920 x 1080, 30 frames per second, no sound.

    uv run python portfolio/make_video.py

Edge opens the demo and every click is a real click. The script takes sharp pictures of the page and turns them into
frames with a moving cursor, calm zooms and captions. Captions have their own band, so they never cover the page.
The line with the measured result on the end card comes from results.json. Without that file the line is left out.
"""
from __future__ import annotations

import argparse
import html
import io
import subprocess
from pathlib import Path

import pymupdf
from common import BASE_CSS, HERE, RESULTS, WORK, at, browser, go, make_quote, measured, open_demo, request_id, shoot_html
from PIL import Image, ImageDraw

FPS = 30
W, H, BAND = 1920, 1080, 168
STAGE = H - BAND                                   # the page is shown in 1920 x 912
VIEW = (1440, 684)                                 # the size of the browser window, the same shape as the stage
SCALE = 8 / 3                                      # sharpness of the pictures: a zoom of 2 is still one to one
NAVY = "#0B1F45"
FULL = (0.0, 0.0, float(VIEW[0]), float(VIEW[1]))
CSS = BASE_CSS + "body{background:#0b1f45}"


def ease(t: float) -> float:
    return t * t * (3 - 2 * t)


def mix(a, b, t: float) -> tuple:
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def cursor_picture() -> Image.Image:
    big = Image.new("RGBA", (400, 560))
    draw = ImageDraw.Draw(big)
    arrow = [(30, 20), (30, 440), (128, 350), (192, 500), (262, 470), (198, 324), (330, 324)]
    draw.polygon(arrow, fill="#0B1F45")
    draw.line([*arrow, arrow[0], arrow[1]], fill="white", width=26, joint="curve")
    return big.resize((50, 70), Image.Resampling.LANCZOS)


class Movie:
    """Writes frames to ffmpeg. The camera and the cursor are in page coordinates."""

    def __init__(self, edge, out: Path):
        self.edge, self.frames = edge, 0
        self.picture: Image.Image | None = None
        self.camera, self.mouse = FULL, (1180.0, 560.0)
        self.arrow, self.show_mouse = cursor_picture(), True
        self.band = Image.new("RGB", (W, BAND), NAVY)
        self.log: list[tuple[float, str]] = []
        self.ffmpeg = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "slow",
             "-crf", "17", "-pix_fmt", "yuv420p", "-profile:v", "high", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)

    # -- one frame ------------------------------------------------------------------------------

    def _stage(self, picture: Image.Image, camera) -> Image.Image:
        k = picture.width / VIEW[0]
        x, y, w, h = camera
        return picture.resize((W, STAGE), Image.Resampling.BICUBIC, box=(x * k, y * k, min((x + w) * k, picture.width), min((y + h) * k, picture.height)))

    def _write(self, stage: Image.Image, ring: float | None = None) -> bytes:
        frame = Image.new("RGB", (W, H), NAVY)
        frame.paste(stage, (0, 0))
        if self.show_mouse:
            zoom = W / self.camera[2]
            x, y = (self.mouse[0] - self.camera[0]) * zoom, (self.mouse[1] - self.camera[1]) * zoom
            if ring is not None:
                size = 200
                mark = Image.new("RGBA", (size * 2, size * 2))
                r = 40 + 130 * ring
                ImageDraw.Draw(mark).ellipse((size - r, size - r, size + r, size + r), outline=(217, 178, 76, int(255 * (1 - ring))), width=16)
                mark = mark.resize((size, size), Image.Resampling.LANCZOS)
                frame.paste(mark, (int(x - size / 2), int(y - size / 2)), mark)
            frame.paste(self.arrow, (int(x - 4), int(y - 3)), self.arrow)
        frame.paste(self.band, (0, STAGE))
        data = frame.tobytes()
        self._send(data)
        return data

    def _send(self, data: bytes) -> None:
        self.ffmpeg.stdin.write(data)
        self.frames += 1

    # -- moves ----------------------------------------------------------------------------------

    @property
    def now(self) -> float:
        return self.frames / FPS

    def hold(self, seconds: float) -> None:
        data = self._write(self._stage(self.picture, self.camera))
        for _ in range(round(seconds * FPS) - 1):
            self._send(data)

    def until(self, second: float) -> None:
        """Stands still until this moment of the video."""
        left = second - self.now
        if left < 0.1:
            raise SystemExit(f"The scene before {second} s is {0.1 - left:.1f} s too long.")
        self.hold(left)

    def move(self, seconds: float, mouse=None, camera=None) -> None:
        start_mouse, start_camera = self.mouse, self.camera
        if camera:                                     # the cursor never leaves the picture
            x, y, w, h = camera
            wanted = mouse or self.mouse
            mouse = (min(max(wanted[0], x + w * .05), x + w * .93), min(max(wanted[1], y + h * .07), y + h * .86))
        n = round(seconds * FPS)
        for i in range(1, n + 1):
            t = ease(i / n)
            self.mouse = mix(start_mouse, mouse, t) if mouse else start_mouse
            self.camera = mix(start_camera, camera, t) if camera else start_camera
            self._write(self._stage(self.picture, self.camera))

    def click(self) -> None:
        stage = self._stage(self.picture, self.camera)
        for i in range(9):
            self._write(stage, i / 9)

    def change(self, picture: Image.Image, frames: int = 6, camera=None, caption: str | None = None) -> None:
        """A short dissolve to the next picture. The new caption comes when the new picture is the stronger one."""
        old = self._stage(self.picture, self.camera)
        self.picture, self.camera = picture, camera or self.camera
        new = self._stage(picture, self.camera)
        for i in range(1, frames + 1):
            if caption and i == frames // 2:
                self.caption(caption)
            self._write(Image.blend(old, new, i / frames))

    def caption(self, text: str) -> None:
        out = WORK / "caption.png"
        shoot_html(self.edge, f'<!doctype html><meta charset="utf-8"><style>{CSS} p{{height:{BAND}px;display:flex;align-items:center;justify-content:center;font-size:62px;font-weight:600;'
                              f'letter-spacing:-.012em;white-space:nowrap;border-top:5px solid #f4d98f}}</style><p><span>{html.escape(text)}</span></p>', W, BAND, out)
        self.band = Image.open(out).convert("RGB")
        self.log.append((self.now, text))

    def close(self) -> None:
        self.ffmpeg.stdin.close()
        if self.ffmpeg.wait():
            raise SystemExit("ffmpeg failed")


class Demo:
    """The real page. Every change on it is a real click."""

    def __init__(self, edge, movie: Movie):
        self.page, self.movie = open_demo(edge, *VIEW, SCALE), movie

    def picture(self) -> Image.Image:
        self.page.wait_for_timeout(120)
        return Image.open(io.BytesIO(self.page.screenshot())).convert("RGB")

    def box(self, target) -> tuple[float, float, float, float]:
        target = self.page.locator(target).first if isinstance(target, str) else target
        b = target.bounding_box()
        return b["x"], b["y"], b["width"], b["height"]

    def point(self, target) -> tuple[float, float]:
        x, y, w, h = self.box(target)
        return x + min(w / 2, 260), y + h / 2

    def frame_on(self, *targets, margin: float = 26, widest: float = 0) -> tuple:
        """A camera that shows these parts, in the shape of the stage, inside the page and never closer than 2x."""
        boxes = [self.box(t) for t in targets]
        x0, y0 = min(b[0] for b in boxes) - margin, min(b[1] for b in boxes) - margin
        x1, y1 = max(b[0] + b[2] for b in boxes) + margin, max(b[1] + b[3] for b in boxes) + margin
        w = min(max(x1 - x0, (y1 - y0) * VIEW[0] / VIEW[1], VIEW[0] / 2, widest), VIEW[0])
        h = w * VIEW[1] / VIEW[0]
        return min(max((x0 + x1 - w) / 2, 0), VIEW[0] - w), min(max((y0 + y1 - h) / 2, 0), VIEW[1] - h), w, h

    def click(self, target, camera=None, travel: float = 0.8, show: bool = True, caption: str | None = None) -> None:
        """Cursor to the target, a ring, the real click, the new picture."""
        target = self.page.locator(target).first if isinstance(target, str) else target
        self.movie.move(travel, mouse=self.point(target), camera=camera)
        self.movie.click()
        target.click()
        self.page.mouse.move(2, 2)
        if show:
            self.movie.change(self.picture(), caption=caption)

    def scroll(self, by: float, seconds: float = 0.9) -> None:
        """Real scrolling, one picture per frame."""
        start = self.page.evaluate("scrollY")
        n = round(seconds * FPS)
        for i in range(1, n + 1):
            self.page.evaluate("(y) => window.scrollTo(0, y)", start + by * ease(i / n))
            self.movie.picture = Image.open(io.BytesIO(self.page.screenshot())).convert("RGB")
            self.movie._write(self.movie._stage(self.movie.picture, self.movie.camera))

    def scroll_so_that(self, selector: str, top: float) -> None:
        """Without filming: this part comes to this height."""
        self.page.evaluate("([s, t]) => window.scrollBy(0, document.querySelector(s).getBoundingClientRect().top - t)", [selector, top])


def story(movie: Movie, demo: Demo, facts: dict | None) -> None:
    page = demo.page

    # 0 to 5 s: the queue
    waiting = page.locator("h1").inner_text().split()[0]
    movie.picture = demo.picture()
    movie.caption(f"{waiting} price requests wait for a person")
    movie.hold(1.6)
    first = page.locator(".request-row").first
    movie.move(1.5, mouse=demo.point(first), camera=demo.frame_on("h1", page.locator(".request-row").nth(2)))
    movie.until(4.4)
    movie.click()
    first.click()
    page.wait_for_selector(".request h1")

    # 5 to 11 s: the email in the buyer's own words
    at(page, "line-2").click()                      # closed before it is filmed: first all lines at a glance
    page.mouse.move(2, 2)
    movie.change(demo.picture(), 8, FULL, "A messy email comes in")
    movie.move(1.4, camera=demo.frame_on(".part-text mark >> nth=0", ".part-text mark >> nth=4", margin=40), mouse=(420, 610))
    movie.until(10.4)

    # 11 to 17 s: what is matched already
    matched = page.locator(".status.good").count()
    total = page.locator(".line").count()
    movie.caption(f"{matched} of {total} lines are already matched and priced")
    movie.move(1.2, camera=FULL)
    demo.scroll(150, 0.8)
    movie.hold(0.6)
    movie.move(1.2, camera=demo.frame_on("#line-1", "#line-5"), mouse=(930, demo.point("#line-3 .item")[1] + 14))
    movie.until(16.6)

    # 17 to 26 s: the unclear line
    demo.click(at(page, "line-2"), travel=0.7, caption="One line is unclear: two items fit")
    movie.move(1.2, camera=demo.frame_on("#line-2 .line-row", "#line-2 .options", margin=14))
    movie.until(21.6)
    demo.click("#line-2 .option .button >> nth=0", travel=0.9, caption="One click, and a person has decided")
    movie.move(0.9, camera=demo.frame_on("#line-1", "#line-3"), mouse=(930, 420))
    movie.until(24.8)
    assert "Remembered for Dunmore" in page.locator("#message").inner_text()
    movie.move(0.8, camera=demo.frame_on(".toast-box", widest=800), mouse=(1080, 640))
    movie.caption("The choice is remembered for this customer")
    movie.until(28.0)

    # 28 to 37 s: a missing detail in another request
    go(page, f"#/request/{request_id(page, 'Maintenance store refill')}")
    asked = page.locator(".is-selected")
    demo.scroll_so_that(".is-selected", 200)
    movie.change(demo.picture(), 8, FULL, "Another request: here a detail is missing")
    movie.hold(0.5)
    movie.move(1.0, camera=demo.frame_on(asked, margin=10), mouse=(1290, demo.box(asked)[1] + 150))
    movie.until(32.0)
    demo.click(".is-selected .ask-box .button", travel=0.7, show=False)
    page.locator(".toast-close").click()
    fold = at(page, "fold-mail")
    fold.click()
    demo.scroll_so_that(".folds", 60)
    movie.change(demo.picture(), 8, FULL, "It becomes a question to the customer")
    movie.move(1.0, camera=demo.frame_on("#question-draft"), mouse=(1330, 600))
    movie.until(37.4)

    # 37 to 45 s: approve and make the quote
    go(page, "#/")
    at(page, "tab-ready").click()
    page.mouse.move(2, 2)
    movie.change(demo.picture(), 8, FULL, "Settled requests are ready to approve")
    ready = page.locator(".request-row").first
    demo.click(ready, travel=1.1)
    approve = at(page, "bar-main")
    demo.click(approve, travel=1.2, show=False)
    page.locator(".toast-close").click()
    page.mouse.move(2, 2)
    movie.change(demo.picture(), caption="A person approves. Then the quote is made")
    movie.move(0.6, camera=(540, 256, 900, 427.5))
    target = at(page, "bar-main")
    movie.move(0.3, mouse=demo.point(target))
    movie.until(43.9)
    movie.click()
    pdf = make_quote(page, WORK / "video-quote.pdf")

    # 45 to 51 s: the real PDF
    movie.show_mouse = False
    movie.change(sheet(pdf), 8, FULL, "The quote is a PDF draft. Nothing is sent")
    movie.hold(0.5)
    movie.move(1.8, camera=(220, 8, 1000, 475))
    movie.move(2.0, camera=(220, 209, 1000, 475))
    movie.until(50.2)

    # 51 to 57 s: the next request of the same customer
    go(page, f"#/request/{request_id(page, 'RE: your quote from October')}")
    page.mouse.move(2, 2)
    page.evaluate("window.scrollTo(0, 0)")
    movie.show_mouse, movie.mouse = True, (1180.0, 560.0)
    movie.change(demo.picture(), 8, FULL, "Same customer, same words: already known")
    demo.click(at(page, "line-1"), travel=0.9)
    assert "From your choice" in page.locator(".line-panel").inner_text()
    movie.move(1.0, camera=demo.frame_on("#line-1", margin=16), mouse=(1210, 470))
    movie.until(55.6)

    # the end card
    end = WORK / "end.png"
    shoot_html(movie.edge, end_card(facts), W, H, end)
    card = Image.open(end).convert("RGB")
    movie.log.append((movie.now, "end card"))
    old = Image.new("RGB", (W, H), NAVY)
    old.paste(movie._stage(movie.picture, movie.camera), (0, 0))
    old.paste(movie.band, (0, STAGE))
    for i in range(1, 13):
        movie._send(Image.blend(old, card, i / 12).tobytes())
    for _ in range(60 * FPS - movie.frames):
        movie._send(card.tobytes())


def sheet(pdf: Path) -> Image.Image:
    """The first page of the quote on a dark desk, in the size of a page picture."""
    size = (round(VIEW[0] * SCALE), round(VIEW[1] * SCALE))
    with pymupdf.open(pdf) as doc:
        pix = doc[0].get_pixmap(dpi=220, clip=pymupdf.Rect(0, 26, 612, 447))
    paper = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    width = round(940 * SCALE)
    paper = paper.resize((width, round(paper.height * width / paper.width)), Image.Resampling.LANCZOS)
    desk = Image.new("RGB", size, NAVY)
    desk.paste(paper, ((size[0] - width) // 2, round(18 * SCALE)))
    return desk


def end_card(facts: dict | None) -> str:
    line = f'<p class="m">{"<br>".join(map(html.escape, facts["lines"]))}</p>' if facts else ""
    return f"""<!doctype html><meta charset="utf-8"><style>{BASE_CSS}
body{{width:{W}px;height:{H}px;background:radial-gradient(1500px 1100px at 74% 22%,#1f4384 0%,#12305f 42%,#0b1f45 78%,#091a3b 100%);display:flex;flex-direction:column;justify-content:center;padding:0 150px}}
h1{{font-size:132px;line-height:140px;font-weight:600;letter-spacing:-.035em;color:#f4d98f}}
p{{font-size:60px;line-height:78px;font-weight:500;margin-top:40px;text-wrap:balance}} .m{{font-size:50px;line-height:70px;color:#c9d8f5}}</style>
<h1>RFQ-to-Quote Agent</h1><p>Synthetic data.<br>A person approves every quote.</p>{line}"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Make the 60 second video")
    parser.add_argument("--results", type=Path, default=RESULTS)
    parser.add_argument("--out", type=Path, default=HERE / "video.mp4")
    args = parser.parse_args()
    WORK.mkdir(exist_ok=True)
    facts = measured(args.results)
    if not facts:
        print("  no results.json: the end card has no measured line")
    with browser() as edge:
        movie = Movie(edge, args.out)
        story(movie, Demo(edge, movie), facts)
        movie.close()
    for second, text in movie.log:
        print(f"  {second:5.1f} s  {text}")
    print(f"  {args.out}: {movie.frames / FPS:.1f} s, {args.out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
