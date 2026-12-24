"""Opens a PDF: page text, hidden text and page images. Uses PyMuPDF. No model calls here."""
from __future__ import annotations

from dataclasses import dataclass, field

import pymupdf

from .normalize import squash

MIN_WORDS_FOR_TEXT_LAYER = 15
TINY_FONT_PT = 3.5
CHECK_DPI = 100
MIN_INK_CONTRAST = 60     # darkest against lightest pixel inside a word's box, 0-255 grey


@dataclass
class Page:
    number: int                 # starts at 1
    text: str                   # visible text, one table row per line ("" for a scan)
    reading_order: str = ""     # the same words in the order the file stores them
    hidden_text: list[str] = field(default_factory=list)
    is_scan: bool = False


def _visible(buf: bytes, width: int, height: int, box: tuple[float, float, float, float]) -> bool:
    x0, y0, x1, y1 = (int(b) for b in box)
    x0, x1, y0, y1 = max(0, x0), min(width, x1 + 1), max(0, y0), min(height, y1 + 1)
    if x1 <= x0 or y1 <= y0:
        return False                                # off the page
    rows = [buf[r * width + x0: r * width + x1] for r in range(y0, y1)]
    return max(map(max, rows)) - min(map(min, rows)) >= MIN_INK_CONTRAST


def _split_visible(page: "pymupdf.Page") -> tuple[list[tuple], list[str], str]:
    """(visible words with position, hidden spans, visible text in file order).

    Judged by the rendered page, not by the text colour: there must be real ink inside the box
    of each span. This catches white on white, covered and invisible text, and still allows
    white text on a dark band. Text under 3.5 pt is always reported as hidden."""
    pix = page.get_pixmap(dpi=CHECK_DPI, colorspace=pymupdf.csGRAY, annots=False)
    sx, sy = pix.width / page.rect.width, pix.height / page.rect.height
    words, hidden, stream = [], [], []
    for block in page.get_text("rawdict").get("blocks", []):
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                text = squash("".join(c["c"] for c in span["chars"]))
                if not text:
                    continue
                x0, y0, x1, y1 = span["bbox"]
                readable = any(ch.isalnum() for ch in text)
                if readable and (span["size"] < TINY_FONT_PT or
                                 not _visible(pix.samples, pix.width, pix.height, (x0 * sx, y0 * sy, x1 * sx, y1 * sy))):
                    hidden.append(text)
                    continue
                stream.append(text)
                words.append((x0, y0, x1, y1, text))
    return words, hidden, "\n".join(stream)


def _rows(words: list[tuple]) -> str:
    """Words on the same height become one line, left to right."""
    rows: list[list[tuple]] = []
    for w in sorted(words, key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        middle = (w[1] + w[3]) / 2
        if rows and abs(middle - sum((r[1] + r[3]) / 2 for r in rows[-1]) / len(rows[-1])) < max(2.5, (w[3] - w[1]) * 0.4):
            rows[-1].append(w)
        else:
            rows.append([w])
    return "\n".join("  ".join(w[4] for w in sorted(row)) for row in rows)


def _is_scan(page: "pymupdf.Page", word_count: int) -> bool:
    """A page is a scan when it carries a large image and almost no text."""
    if word_count >= MIN_WORDS_FOR_TEXT_LAYER:
        return False
    area = page.rect.width * page.rect.height
    return any(r.width * r.height >= 0.3 * area for img in page.get_images(full=True) for r in page.get_image_rects(img[0]))


def read_pdf(data: bytes) -> list[Page]:
    """Raises ValueError when the file cannot be read."""
    try:
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise ValueError("the PDF has a password")
            if not pdf.page_count:
                raise ValueError("the PDF has no pages")
            return [_page(p, i) for i, p in enumerate(pdf, start=1)]
    except (pymupdf.FileDataError, pymupdf.EmptyFileError, RuntimeError) as e:
        raise ValueError("the PDF is damaged") from e


def _page(page: "pymupdf.Page", number: int) -> Page:
    words, hidden, stream = _split_visible(page)
    if _is_scan(page, sum(len(w[4].split()) for w in words)):
        return Page(number, "", hidden_text=hidden + ([squash(stream)] if stream else []), is_scan=True)
    return Page(number, _rows(words), stream, hidden)


def render_pages(data: bytes, dpi: int = 150) -> list[bytes]:
    """One PNG per page."""
    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        return [p.get_pixmap(dpi=dpi, annots=False).tobytes("png") for p in pdf]
