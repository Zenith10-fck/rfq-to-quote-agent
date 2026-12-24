// A small PDF writer: A4 or Letter pages, Helvetica, lines and boxes. No library, works in the browser and in node.
import { BOLD_WIDTHS, REGULAR_WIDTHS } from "./helvetica.mjs";

// The characters of WinAnsi 128 to 159. The rest of WinAnsi is the same as Unicode.
const WIN_ANSI = "\u20ac\u0000\u201a\u0192\u201e\u2026\u2020\u2021\u02c6\u2030\u0160\u2039\u0152\u0000\u017d\u0000\u0000\u2018\u2019\u201c\u201d\u2022\u2013\u2014\u02dc\u2122\u0161\u203a\u0153\u0000\u017e\u0178";
const LIKE = { "\u2032": "'", "\u2033": '"', "\u2010": "-", "\u2011": "-", "\u2212": "-", "\u2300": "dia ", "\u2044": "/", "\u2715": "x", "\u2716": "x", "\u2264": "<=", "\u2265": ">=" };

/** Unicode text to WinAnsi codes. A character the font does not have becomes "?", never a wrong one. */
export function encode(text) {
  const codes = [];
  for (const ch of String(text).normalize("NFC").replace(/[\s\u00a0]+/g, " ")) {
    const code = ch.codePointAt(0);
    const special = WIN_ANSI.indexOf(ch);
    if ((code >= 32 && code < 127) || (code >= 160 && code <= 255)) codes.push(code);
    else if (special >= 0 && code) codes.push(128 + special);
    else if (LIKE[ch]) codes.push(...[...LIKE[ch]].map((c) => c.charCodeAt(0)));
    else if (code >= 32 && !/\p{Cf}|\p{M}|\p{Cc}/u.test(ch)) codes.push(63);
  }
  return codes;
}

export function textWidth(text, size, bold = false) {
  const widths = bold ? BOLD_WIDTHS : REGULAR_WIDTHS;
  return encode(text).reduce((w, c) => w + widths[c - 32], 0) * size / 1000;
}

/** Splits text into rows that fit. A word longer than a row is cut into pieces. */
export function wrap(text, width, size, bold = false) {
  const rows = [];
  let row = "";
  for (let word of String(text).split(/\s+/).filter(Boolean)) {
    if (row && textWidth(`${row} ${word}`, size, bold) <= width) {
      row += ` ${word}`;
      continue;
    }
    if (row) rows.push(row);
    while (textWidth(word, size, bold) > width) {
      const letters = [...word];
      let n = letters.length - 1;
      while (n > 1 && textWidth(letters.slice(0, n).join(""), size, bold) > width) n -= 1;
      rows.push(letters.slice(0, n).join(""));
      word = letters.slice(n).join("");
    }
    row = word;
  }
  if (row) rows.push(row);
  return rows.length ? rows : [""];
}

export class Pdf {
  constructor({ width = 612, height = 792, title = "", author = "" } = {}) {
    Object.assign(this, { width, height, title, author });
    this.pages = [];
  }

  addPage() {
    this.pages.push([]);
    return this.pages.length - 1;
  }

  /** Draws on the last page, or on an earlier one. y is measured from the top. */
  put(command, page = this.pages.length - 1) {
    this.pages[page].push(command);
  }

  text(text, x, y, { size = 9, bold = false, color = "#14213D", align = "left", page } = {}) {
    const at = align === "right" ? x - textWidth(text, size, bold) : align === "center" ? x - textWidth(text, size, bold) / 2 : x;
    const codes = encode(text).map((c) => c.toString(16).padStart(2, "0")).join("");
    this.put(`BT /${bold ? "F2" : "F1"} ${num(size)} Tf ${rgb(color)} rg ${num(at)} ${num(this.height - y)} Td <${codes}> Tj ET`, page);
  }

  line(x1, y1, x2, y2, { color = "#DFE5F0", width = 0.6 } = {}) {
    this.put(`${rgb(color)} RG ${num(width)} w ${num(x1)} ${num(this.height - y1)} m ${num(x2)} ${num(this.height - y2)} l S`);
  }

  box(x, y, w, h, color) {
    this.put(`${rgb(color)} rg ${num(x)} ${num(this.height - y - h)} ${num(w)} ${num(h)} re f`);
  }

  /** The finished file. */
  bytes() {
    const count = this.pages.length;
    const pageNumber = (i) => 6 + i * 2;
    const objects = [
      "<< /Type /Catalog /Pages 2 0 R /Lang (en-US) >>",
      `<< /Type /Pages /Count ${count} /Kids [${this.pages.map((_, i) => `${pageNumber(i)} 0 R`).join(" ")}] >>`,
      "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
      "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
      `<< /Title ${utf16(this.title)} /Author ${utf16(this.author)} >>`,
    ];
    this.pages.forEach((commands, i) => {
      const content = commands.join("\n");
      objects.push(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${num(this.width)} ${num(this.height)}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents ${pageNumber(i) + 1} 0 R >>`);
      objects.push(`<< /Length ${content.length} >>\nstream\n${content}\nendstream`);
    });
    let out = "%PDF-1.4\n";
    const starts = objects.map((body, i) => {
      const start = out.length;
      out += `${i + 1} 0 obj\n${body}\nendobj\n`;
      return start;
    });
    const table = out.length;
    out += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n${starts.map((s) => `${String(s).padStart(10, "0")} 00000 n \n`).join("")}`;
    out += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R /Info 5 0 R >>\nstartxref\n${table}\n%%EOF\n`;
    return Uint8Array.from(out, (c) => c.charCodeAt(0));       // everything above is plain ASCII
  }
}

function num(value) {
  return String(Math.round(value * 100) / 100);
}

function rgb(hex) {
  return [1, 3, 5].map((i) => num(parseInt(hex.slice(i, i + 2), 16) / 255)).join(" ");
}

function utf16(text) {
  let hex = "FEFF";
  for (let i = 0; i < text.length; i += 1) hex += text.charCodeAt(i).toString(16).padStart(4, "0");
  return `<${hex}>`;
}
