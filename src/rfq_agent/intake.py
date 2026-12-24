"""Opens one email file and lists everything that can hold an item: body, PDF pages, Excel rows, photos.

A file that cannot be opened becomes a `problem` for a person. It never stops the run.
"""
from __future__ import annotations

import hashlib
import html
import io
import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from pathlib import Path

import openpyxl
from openpyxl.utils import get_column_letter
from PIL import Image, ImageOps

from .document import read_pdf, render_pages
from .normalize import squash

MAX_ROWS = 2000
MAX_BODY = 60_000
MAX_IMAGE_SIDE = 2000
LOGO_SIDE = 200              # a smaller picture is a logo or an icon, not a photo of a list


@dataclass
class Source:
    kind: str                            # "body", "pdf", "excel" or "image"
    name: str
    text: str = ""                       # "" for a photo or a scan
    other_order: str = ""                # PDF only: the same words in another order
    page: int | None = None


@dataclass
class Request:
    id: str
    sender: str = ""
    subject: str = ""
    date: str = ""
    sources: list[Source] = field(default_factory=list)
    hidden_text: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    sha256: str = ""
    images: list[bytes] = field(default_factory=list, repr=False)       # what the model looks at, PNG
    image_names: list[str] = field(default_factory=list)

    @property
    def format(self) -> str:
        kinds = [s.kind for s in self.sources]
        return "photo" if "image" in kinds else "excel" if "excel" in kinds else "pdf" if "pdf" in kinds else "email"

    @property
    def needs_two_reads(self) -> bool:
        return any(s.kind == "image" for s in self.sources)

    def to_json(self) -> dict:
        data = asdict(self)
        del data["images"]
        return data

    @classmethod
    def from_json(cls, data: dict) -> "Request":
        return cls(**{**data, "sources": [Source(**s) for s in data["sources"]]})


def read_request(path: Path) -> Request:
    raw = path.read_bytes()
    request = Request(path.stem, sha256=hashlib.sha256(raw).hexdigest())
    try:
        message = BytesParser(policy=policy.default).parsebytes(raw)
        request.sender = str(message.get("From", ""))
        request.subject = squash(str(message.get("Subject", "")))
        request.date = str(message.get("Date", ""))
        _add_body(message, request)
        parts = [p for p in message.walk() if not p.is_multipart() and (p.get_filename() or p.get_content_maintype() == "image")]
    except Exception as e:                                       # a broken mail can fail anywhere in the parser
        request.problems.append(f"The email could not be read ({type(e).__name__}).")
        return request
    for part in parts:
        _add_attachment(part, request)
    if not request.sources and not request.problems:
        request.problems.append("The email is empty.")
    return request


def _add_body(message: EmailMessage, request: Request) -> None:
    part = message.get_body(preferencelist=("plain", "html"))
    if part is None:
        return
    try:
        text = part.get_content()
    except (LookupError, UnicodeError):
        text = (part.get_payload(decode=True) or b"").decode("latin-1")
    if part.get_content_type() == "text/html":
        text, hidden = html_to_text(text)
        request.hidden_text += hidden
    text = text.replace("\r\n", "\n").strip()
    if len(text) > MAX_BODY:
        request.problems.append("The email text is very long. Only the first part was read.")
    if text:
        request.sources.append(Source("body", "email", text[:MAX_BODY]))


_HIDDEN_STYLE = r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0|(?<![-\w])color\s*:\s*(?:#fff(?:fff)?\b|white)|opacity\s*:\s*0(?![.\d])"


def html_to_text(source: str) -> tuple[str, list[str]]:
    """(visible text, hidden pieces). Table cells are separated by |, quoted mail is marked with >."""
    hidden: list[str] = []

    def hide(m):
        hidden.append(squash(html.unescape(re.sub(r"<[^>]+>", " ", m[2]))))
        return " "

    t = re.sub(r"(?is)<!--.*?-->|<(script|style|head)\b.*?</\1>", " ", source)
    t = re.sub(rf"(?is)<(\w+)[^>]*style\s*=\s*[\"'][^\"']*(?:{_HIDDEN_STYLE})[^\"']*[\"'][^>]*>(.*?)</\1>", hide, t)
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"(?i)<blockquote[^>]*>", "\n\x02", t)
    t = re.sub(r"(?i)</blockquote>", "\x03\n", t)
    t = re.sub(r"(?i)</t[dh]>\s*(?=<t[dh])", " | ", t)
    t = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h\d|table)>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    out, depth = [], 0
    for row in t.split("\n"):
        depth += row.count("\x02")
        clean = squash(row.replace("\x02", " ").replace("\x03", " "))
        out.append(("> " if depth and clean else "") + clean)
        depth -= row.count("\x03")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip(), [h for h in hidden if h]


def _add_attachment(part: EmailMessage, request: Request) -> None:
    name = squash(part.get_filename() or "picture")
    kind = _attachment_kind(part.get_content_type(), name.lower())
    data = part.get_payload(decode=True) or b""
    try:
        if not data:
            raise ValueError("the file is empty")
        if kind is None:
            raise ValueError("this kind of file is not supported")
        {"pdf": _add_pdf, "excel": _add_excel, "image": _add_image}[kind](name, data, request,
                                                                         part.get_content_disposition() != "attachment")
    except ValueError as e:
        request.problems.append(f'The attachment "{name}" could not be read: {e}.')
    except Exception as e:                                       # a damaged file can fail anywhere in its library
        request.problems.append(f'The attachment "{name}" could not be read ({type(e).__name__}).')


def _attachment_kind(content_type: str, name: str) -> str | None:
    if content_type == "application/pdf" or name.endswith(".pdf"):
        return "pdf"
    if name.endswith((".xlsx", ".xlsm")) or "spreadsheetml" in content_type:
        return "excel"
    return "image" if content_type in ("image/jpeg", "image/png", "image/jpg") or name.endswith((".jpg", ".jpeg", ".png")) else None


def _add_pdf(name: str, data: bytes, request: Request, inline: bool) -> None:
    pages = read_pdf(data)
    for page in pages:
        request.sources.append(Source("image" if page.is_scan else "pdf", name, page.text, page.reading_order, page.number))
        request.hidden_text += page.hidden_text
    request.images += render_pages(data)
    request.image_names += [f"{name}, page {p.number}" for p in pages]


def _add_image(name: str, data: bytes, request: Request, inline: bool) -> None:
    with Image.open(io.BytesIO(data)) as picture:
        picture = ImageOps.exif_transpose(picture).convert("RGB")
    if inline and max(picture.size) < LOGO_SIDE:
        return
    picture.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE))
    request.images.append(_png(picture))
    request.image_names.append(name)
    request.sources.append(Source("image", name))


def _png(picture: Image.Image) -> bytes:
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


def second_look(png: bytes) -> bytes:
    """Another picture of the same page for the second read: grey, more contrast, a little larger."""
    with Image.open(io.BytesIO(png)) as picture:
        grey = ImageOps.autocontrast(picture.convert("L"), cutoff=2)
    size = (min(MAX_IMAGE_SIDE, round(grey.width * 1.15)), round(grey.height * min(MAX_IMAGE_SIDE, round(grey.width * 1.15)) / grey.width))
    return _png(grey.resize(size, Image.Resampling.LANCZOS))


def _add_excel(name: str, data: bytes, request: Request, inline: bool) -> None:
    book = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    found = False
    for sheet in book.worksheets:
        rows = []
        for number, cells in enumerate(sheet.iter_rows(), start=1):
            if number > MAX_ROWS:
                request.problems.append(f'The sheet "{sheet.title}" is very long. Only the first {MAX_ROWS} rows were read.')
                break
            shown = [_cell(c.value) for c in cells if not sheet.column_dimensions[get_column_letter(c.column)].hidden] if cells else []
            unseen = [_cell(c.value) for c in cells if sheet.column_dimensions[get_column_letter(c.column)].hidden]
            hidden_row = sheet.sheet_state != "visible" or sheet.row_dimensions[number].hidden
            if hidden_row:
                shown, unseen = [], shown + unseen
            request.hidden_text += [squash(" ".join(u for u in unseen if u))] if any(unseen) else []
            if any(shown):
                rows.append(f"[{sheet.title} row {number}] " + " | ".join(shown).rstrip(" |"))
        if rows:
            found = True
            request.sources.append(Source("excel", f"{name}, sheet {sheet.title}", "\n".join(rows)))
    if not found:
        raise ValueError("no visible cells with text were found")


def _cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, (datetime, date)):
        return value.strftime("%Y-%m-%d")
    return squash(str(value))
