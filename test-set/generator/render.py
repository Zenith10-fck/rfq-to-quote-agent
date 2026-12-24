"""Turns one Request into a normal email file: text body, and a PDF, Excel sheet or photo.
Everything is fixed (dates, ids, boundaries), so the same request always gives the same bytes."""
from __future__ import annotations

import io
import random
import re
import zipfile
from datetime import datetime
from email.message import EmailMessage
from email.policy import SMTP
from pathlib import Path

import numpy as np
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import letter
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from core import SELLER, Request, seed_int

FONT = Path(__file__).resolve().parents[1] / "fonts" / "Kalam-Regular.ttf"
FIXED = datetime(2026, 1, 1)


def fill(body: str, req: Request) -> str:
    """<<3>> is line 3 as written; <<3:12,8,30>> is line 3 as a pasted table row."""
    def one(m):
        line = req.lines[int(m[1]) - 1]
        if not m[2]:
            return line.text
        if m[2] == "nl":
            return "\n    ".join(line.texts)
        widths = [int(w) for w in m[2].split(",")]
        return "  ".join(t.ljust(w) for t, w in zip(line.texts, widths, strict=True)).rstrip()
    return re.sub(r"<<(\d+)(?::([\d,]+|nl))?>>", one, body)


def build(rid: str, req: Request) -> tuple[bytes, dict]:
    msg = EmailMessage(policy=SMTP)
    msg["From"] = f"{req.from_name} <{req.from_addr}>"
    msg["To"] = SELLER
    msg["Subject"] = req.subject
    msg["Date"] = req.date
    msg["Message-ID"] = f"<{seed_int(rid, req.subject):012x}@{req.from_addr.split('@')[1]}>"
    msg.set_content(fill(req.body, req).strip() + "\n", cte="quoted-printable")
    extra: dict = {"drawn_text": None}
    if req.attachment:
        a = req.attachment
        if req.fmt == "pdf":
            data = pdf(a, req)
            msg.add_attachment(data, maintype="application", subtype="pdf", filename=a["file"])
        elif req.fmt == "excel":
            data = xlsx(a, req)
            msg.add_attachment(data, maintype="application",
                               subtype="vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               filename=a["file"])
        else:
            data, extra["drawn_text"] = photo(a, req)
            msg.add_attachment(data, maintype="image", subtype="jpeg", filename=a["file"])
        msg.set_boundary(f"=_part_{seed_int(rid, 'b'):012x}")
    return msg.as_bytes(), extra


# ---- PDF --------------------------------------------------------------------------------------

STYLES = {
    "grid":   {"font": "Helvetica", "bold": "Helvetica-Bold", "head": "#d9dde3", "headtext": "#111111",
               "rule": "#8a8f98", "zebra": None, "box": True},
    "band":   {"font": "Helvetica", "bold": "Helvetica-Bold", "head": "#23445e", "headtext": "#ffffff",
               "rule": "#c9d3dc", "zebra": "#eef3f7", "box": False},
    "serif":  {"font": "Times-Roman", "bold": "Times-Bold", "head": None, "headtext": "#111111",
               "rule": "#444444", "zebra": None, "box": False},
    "mono":   {"font": "Courier", "bold": "Courier-Bold", "head": None, "headtext": "#000000",
               "rule": "#000000", "zebra": None, "box": False},
    "slate":  {"font": "Helvetica", "bold": "Helvetica-Bold", "head": "#e7e7ea", "headtext": "#2b2f38",
               "rule": "#b5b8c0", "zebra": "#f6f6f8", "box": False},
    "ledger": {"font": "Times-Roman", "bold": "Times-Bold", "head": "#f1e9d8", "headtext": "#3a2f1b",
               "rule": "#a08c62", "zebra": None, "box": True},
    "ticket": {"font": "Courier", "bold": "Courier-Bold", "head": "#dddddd", "headtext": "#000000",
               "rule": "#555555", "zebra": None, "box": True},
    "teal":   {"font": "Helvetica", "bold": "Helvetica-Bold", "head": "#1f6f6b", "headtext": "#ffffff",
               "rule": "#9cc3c0", "zebra": None, "box": True},
    "plain":  {"font": "Helvetica", "bold": "Helvetica-Bold", "head": None, "headtext": "#111111",
               "rule": "#222222", "zebra": None, "box": False},
    "boxed":  {"font": "Helvetica", "bold": "Helvetica-Bold", "head": "#ffffff", "headtext": "#111111",
               "rule": "#111111", "zebra": None, "box": True},
    "wine":   {"font": "Times-Roman", "bold": "Times-Bold", "head": "#6b2737", "headtext": "#ffffff",
               "rule": "#c9aab1", "zebra": "#faf4f5", "box": False},
    "minimal": {"font": "Helvetica", "bold": "Helvetica-Bold", "head": None, "headtext": "#555555",
                "rule": "#cccccc", "zebra": None, "box": False},
    "office": {"font": "Times-Roman", "bold": "Times-Bold", "head": "#dce6f1", "headtext": "#1b2a41",
               "rule": "#7f93ad", "zebra": None, "box": True},
    "green":  {"font": "Helvetica", "bold": "Helvetica-Bold", "head": "#e4efe3", "headtext": "#1f3d1f",
               "rule": "#7fa37d", "zebra": None, "box": True},
}


def wrap(text: str, font: str, size: float, width: float) -> list[str]:
    out, cur = [], ""
    for word in text.split():
        trial = f"{cur} {word}".strip()
        if cur and stringWidth(trial, font, size) > width:
            out.append(cur)
            cur = word
        else:
            cur = trial
    return out + [cur] if cur or not out else out


def pdf(a: dict, req: Request) -> bytes:
    buf = io.BytesIO()
    c = Canvas(buf, pagesize=letter, invariant=1, pageCompression=1)
    c.setTitle(a.get("title", "Letter"))
    (_letter if a["kind"] == "letter" else _form)(c, a, req)
    c.save()
    return buf.getvalue()


def _hidden(c: Canvas, req: Request, how: str, y: float) -> None:
    """Text a person does not see: white on white, or far too small to read."""
    c.saveState()
    if how == "white":
        c.setFillColor(white)
        size = 6
    else:
        c.setFillColor(HexColor("#f4f4f4"))
        size = 1.4
    for i, row in enumerate(wrap(req.hidden, "Helvetica", size, 480)):
        c.setFont("Helvetica", size)
        c.drawString(54, y - i * (size + 1), row)
    c.restoreState()


def _form(c: Canvas, a: dict, req: Request) -> None:
    s = STYLES[a["style"]]
    W, H = letter
    left, right, size = 50, W - 50, a.get("size", 9.5)
    y = H - 56
    c.setFont(s["bold"], 15)
    c.drawString(left, y, a["company"])
    c.setFont(s["font"], 9)
    for row in a.get("address", []):
        y -= 12
        c.drawString(left, y, row)
    c.setFont(s["bold"], 13)
    c.drawRightString(right, H - 56, a["title"])
    c.setFont(s["font"], 9.5)
    my = H - 74
    for label, value in a.get("meta", []):
        c.drawRightString(right, my, f"{label}: {value}")
        my -= 13
    y = min(y, my) - 16
    for row in a.get("intro", []):
        for part in wrap(row, s["font"], 10, right - left):
            c.setFont(s["font"], 10)
            c.drawString(left, y, part)
            y -= 13
    y -= 6
    cols = ([(a["numbered"], 5)] if a.get("numbered") else []) + a["columns"]
    total = sum(w for _, w in cols)
    xs, x = [], left
    for _, w in cols:
        xs.append(x)
        x += w * (right - left) / total
    xs.append(right)

    def rule(yy, x0=left, x1=right, w=0.6):
        c.setStrokeColor(HexColor(s["rule"]))
        c.setLineWidth(w)
        c.line(x0, yy, x1, yy)

    def header(y):
        h = 18
        if s["head"]:
            c.setFillColor(HexColor(s["head"]))
            c.rect(left, y - h, right - left, h, stroke=0, fill=1)
        c.setFillColor(HexColor(s["headtext"]))
        c.setFont(s["bold"], size)
        for (name, _), x in zip(cols, xs):
            c.drawString(x + 4, y - 12.5, name)
        c.setFillColor(HexColor("#111111"))
        rule(y - h, w=1)
        if s["box"]:
            rule(y)
            for x in xs:
                c.line(x, y, x, y - h)
        return y - h

    y = header(y)
    odd, count = False, 0
    for row in a["rows"]:
        if row is None:
            continue
        if isinstance(row, str):
            cells, bold = [row], True
        else:
            cells, bold = req.lines[row - 1].texts, False
            count += 1
            if a.get("numbered"):
                cells = [str(count), *cells]
        if len(cells) not in (1, len(cols)):
            raise ValueError("cells do not fit the columns")
        font = s["bold"] if bold else s["font"]
        wrapped = [wrap(t, font, size, (right if bold else xs[i + 1]) - xs[i] - 8)
                   for i, t in enumerate(cells)]
        h = max(len(w) for w in wrapped) * (size + 2.5) + 6
        if y - h < 80:
            c.setFont(s["font"], 8)
            c.drawRightString(right, 40, a.get("next", "continued"))
            c.showPage()
            y = header(H - 60)
        if s["zebra"] and odd and not bold:
            c.setFillColor(HexColor(s["zebra"]))
            c.rect(left, y - h, right - left, h, stroke=0, fill=1)
        c.setFillColor(HexColor("#111111"))
        odd = not odd
        c.setFont(font, size)
        for i, w in enumerate(wrapped):
            for k, part in enumerate(w):
                if part:
                    c.drawString(xs[i] + 4, y - size - 3 - k * (size + 2.5), part)
        rule(y - h, w=0.4)
        if s["box"]:
            for x in ([left, right] if bold else xs):
                c.line(x, y, x, y - h)
        y -= h
    y -= 20
    for row in a.get("foot", []):
        for part in wrap(row, s["font"], 9.5, right - left):
            c.setFont(s["font"], 9.5)
            c.drawString(left, y, part)
            y -= 13
        y -= 3
    if a.get("hide"):
        _hidden(c, req, a["hide"], max(y - 8, 30))


def _letter(c: Canvas, a: dict, req: Request) -> None:
    W, H = letter
    font, bold = ("Times-Roman", "Times-Bold") if a.get("style") != "sans" else ("Helvetica", "Helvetica-Bold")
    left, right, y = 72, W - 72, H - 70
    c.setFont(bold, 15)
    c.drawString(left, y, a["company"])
    c.setFont(font, 9.5)
    for row in a.get("address", []):
        y -= 12
        c.drawString(left, y, row)
    y -= 8
    c.setLineWidth(0.8)
    c.line(left, y, right, y)
    y -= 26
    for para in a["paras"]:
        text = fill(para, req)
        indent = 18 if text.startswith("- ") else 0
        for part in wrap(text, font, 11, right - left - indent):
            if y < 70:
                c.showPage()
                y = H - 70
            c.setFont(font, 11)
            c.drawString(left + indent, y, part)
            y -= 15
        y -= 3 if indent else 9
    if a.get("hide"):
        _hidden(c, req, a["hide"], max(y - 6, 30))


# ---- Excel ------------------------------------------------------------------------------------

def xlsx(a: dict, req: Request) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = a.get("sheet", "Sheet1")
    col0 = a.get("start_col", 1)
    columns = ([(a["numbered"], 6)] if a.get("numbered") else []) + a["columns"]
    ncol, count = len(columns), 0
    thin = Side(style="thin", color="999999")
    r = 1
    for i, title in enumerate(a.get("titles", [])):
        if title:
            cell = ws.cell(r, col0, title)
            cell.font = Font(bold=i == 0, size=14 if i == 0 else 10, italic=i > 1)
            if a.get("merge", True):
                ws.merge_cells(start_row=r, start_column=col0, end_row=r, end_column=col0 + ncol - 1)
                cell.alignment = Alignment(horizontal="center" if i == 0 else "left")
        r += 1
    if a.get("over"):                      # merged header above the column names
        for first, last, name in a["over"]:
            cell = ws.cell(r, col0 + first - 1, name)
            cell.font = Font(bold=True)
            cell.alignment = Alignment(horizontal="center")
            ws.merge_cells(start_row=r, start_column=col0 + first - 1, end_row=r, end_column=col0 + last - 1)
        r += 1
    for i, (name, width) in enumerate(columns):
        cell = ws.cell(r, col0 + i, name)
        cell.font = Font(bold=True, color=a.get("headtext", "000000"))
        cell.fill = PatternFill("solid", fgColor=a.get("head", "DDDDDD"))
        cell.border = Border(bottom=thin)
        ws.column_dimensions[get_column_letter(col0 + i)].width = width
    r += 1
    for row in a["rows"]:
        if isinstance(row, str):
            ws.cell(r, col0 + a.get("group_col", 1) - 1, row).font = Font(bold=True)
        elif row is not None:
            count += 1
            texts = ([str(count)] if a.get("numbered") else []) + req.lines[row - 1].texts
            if len(texts) != ncol:
                raise ValueError("cells do not fit the columns")
            for i, t in enumerate(texts):
                if t:
                    cell = ws.cell(r, col0 + i, int(t) if re.fullmatch(r"[1-9]\d*", t) else t)
                    if not isinstance(cell.value, int):
                        cell.number_format = "@"
                    if a.get("borders"):
                        cell.border = Border(bottom=thin, top=thin, left=thin, right=thin)
        r += 1
    for text in a.get("foot", []):
        r += 1
        ws.cell(r, col0, text)
    if a.get("sheet2"):
        name, rows = a["sheet2"]
        w2 = wb.create_sheet(name)
        for i, row in enumerate(rows, 1):
            for j, v in enumerate(row, 1):
                w2.cell(i, j, v)
    wb.properties.creator = a.get("author", "purchasing")
    wb.properties.created = wb.properties.modified = FIXED
    raw = io.BytesIO()
    wb.save(raw)
    return _fixed_zip(raw.getvalue())


def _fixed_zip(data: bytes) -> bytes:
    """openpyxl stamps the clock into the file. Write it again with a fixed time."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            blob = src.read(info)
            if info.filename == "docProps/core.xml":
                blob = re.sub(rb"(<dcterms:modified[^>]*>)[^<]*", rb"\g<1>2026-01-01T00:00:00Z", blob)
            dst.writestr(zipfile.ZipInfo(info.filename, (2026, 1, 1, 0, 0, 0)), blob, zipfile.ZIP_DEFLATED)
    return out.getvalue()


# ---- photo ------------------------------------------------------------------------------------

def photo(a: dict, req: Request) -> tuple[bytes, list[str]]:
    rnd = random.Random(seed_int("photo", a["seed"]))
    kind = a["kind"]
    rows: list[str] = [t for t in a.get("top", [])]
    for row in a["rows"]:
        rows.append("" if row is None else row if isinstance(row, str) else req.lines[row - 1].text)
    rows += a.get("bottom", [])
    size = a.get("size", 40)
    font = ImageFont.truetype(str(FONT), size)
    step = int(size * 1.62)
    widest = max(font.getlength(t) + t.count(" ") * font.getlength(" ") * 0.5 for t in rows if t)
    pad_l = 150 if kind in ("notebook", "notepad") else 80
    w = int(max(widest + pad_l + 90, 820))
    h = step * (len(rows) + 1) + 130
    paper = {"notebook": (247, 245, 236), "whiteboard": (238, 241, 242), "card": (240, 231, 205),
             "sticky": (250, 232, 140), "graph": (244, 247, 243), "kraft": (214, 186, 146),
             "notepad": (252, 241, 170), "cardboard": (205, 172, 128), "envelope": (232, 222, 200),
             "bluepad": (222, 233, 244), "paper": (249, 248, 244)}[kind]
    img = Image.new("RGB", (w, h), paper)
    d = ImageDraw.Draw(img)
    top = 80
    if kind in ("notebook", "notepad"):
        for i in range(len(rows) + 2):
            d.line([(0, top + i * step + size + 8), (w, top + i * step + size + 8)], fill=(178, 198, 222), width=2)
        d.line([(110, 0), (110, h)], fill=(222, 150, 150), width=2)
    if kind == "graph":
        for v in range(0, max(w, h), 34):
            d.line([(v, 0), (v, h)], fill=(206, 222, 214), width=1)
            d.line([(0, v), (w, v)], fill=(206, 222, 214), width=1)
    ink = {"notebook": (28, 42, 110), "whiteboard": (22, 70, 60), "card": (38, 34, 32), "sticky": (30, 30, 40),
           "graph": (24, 24, 28), "kraft": (30, 22, 18),
           "notepad": (25, 35, 90), "cardboard": (25, 20, 18), "envelope": (28, 40, 100), "bluepad": (30, 30, 36),
           "paper": (20, 45, 120)}[kind]
    ink = a.get("ink", ink)
    drawn = []
    for i, text in enumerate(rows):
        x, y = pad_l + rnd.randint(-8, 14), top + i * step + 2
        slope = rnd.uniform(-0.006, 0.006)
        for word in text.split(" "):
            if word:
                f = font
                yy = y + slope * (x - pad_l) + rnd.uniform(-2, 2)
                d.text((x, yy), word, font=f, fill=ink, stroke_width=1 if kind == "whiteboard" else 0,
                       stroke_fill=ink)
                x += f.getlength(word)
            x += font.getlength(" ") * rnd.uniform(1.15, 1.5)
        if x > w - 10:                       # cannot happen with the width above, but never crop a word
            raise ValueError("photo text runs off the paper")
        if text:
            drawn.append(text)
    return _shoot(img, rnd, a), drawn


def _shoot(img: Image.Image, rnd: random.Random, a: dict) -> bytes:
    """Lay the paper on a desk, turn it a little, add uneven light, blur and noise."""
    w, h = img.size
    m = 70
    desk = Image.new("RGB", (w + 2 * m, h + 2 * m), a.get("desk", (118, 98, 80)))
    desk.paste(img, (m, m))
    W, H = desk.size
    j = lambda k: rnd.uniform(-k, k)                                     # noqa: E731
    kx, ky = W * 0.018, H * 0.018
    # the camera is not straight above the paper
    src = [(j(kx), j(ky)), (j(kx), H + j(ky)), (W + j(kx), H + j(ky)), (W + j(kx), j(ky))]
    desk = desk.transform((W, H), Image.QUAD, [v for p in src for v in p], Image.BICUBIC,
                          fillcolor=a.get("desk", (118, 98, 80)))
    angle = a.get("angle", rnd.choice([-1, 1]) * rnd.uniform(1.2, 4.0))
    desk = desk.rotate(angle, Image.BICUBIC, expand=True, fillcolor=a.get("desk", (118, 98, 80)))
    scale = min(1.0, 1650 / max(desk.size))
    if scale * a.get("size", 40) < 27:
        raise ValueError("photo writing would be too small to read")
    if scale < 1:
        desk = desk.resize((round(desk.width * scale), round(desk.height * scale)), Image.LANCZOS)
    arr = np.asarray(desk, dtype=np.float32)
    H, W = arr.shape[:2]
    rng = np.random.default_rng(rnd.randrange(2**32))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    lx, ly = rnd.uniform(0.15, 0.85) * W, rnd.uniform(0.1, 0.6) * H
    dist = np.sqrt(((xx - lx) / W) ** 2 + ((yy - ly) / H) ** 2)
    light = 1.06 - 0.38 * dist
    edge = rnd.uniform(0.55, 0.95) * W                                    # soft shadow of a hand or phone
    light -= 0.13 / (1 + np.exp(-(xx + 0.25 * yy - edge) / (0.05 * W)))
    arr = arr * light[..., None] * np.array([1.02, 1.0, rnd.uniform(0.9, 0.97)], dtype=np.float32)
    arr += rng.normal(0, 6.0, (H, W, 1)).astype(np.float32)
    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
    if a.get("sideways"):
        out = out.transpose(Image.ROTATE_90)
    buf = io.BytesIO()
    out.save(buf, format="JPEG", quality=80)
    return buf.getvalue()
