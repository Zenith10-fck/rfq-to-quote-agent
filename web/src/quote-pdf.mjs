// The quote as a PDF. Input: the data of Desk.makeQuote().
import { grouped, trimmed } from "./money.mjs";
import { Pdf, wrap } from "./pdf.mjs";

const NAVY = "#0B1F45", GOLD = "#D9B24C", INK = "#14213D", SOFT = "#56627A", LINE = "#DFE5F0", TINT = "#F4F6FA";
const LEFT = 48, RIGHT = 564, BOTTOM = 728;
const COLUMNS = { n: 48, item: 72, itemEnd: 316, qty: 356, unit: 364, unitEnd: 438, price: 502, total: 564 };
const MONTHS = "January February March April May June July August September October November December".split(" ");
export const VALID_DAYS = 30;

export function longDate(iso, addDays = 0) {
  const d = new Date(iso);
  d.setDate(d.getDate() + addDays);
  return `${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}`;
}

export function quotePdf(quote) {
  const pdf = new Pdf({ title: `Quote ${quote.number}`, author: "Northgate Supply (demo with invented data)" });
  let y = firstPage(pdf, quote);
  y = tableHead(pdf, y);

  const need = (height, withHead = false) => {
    if (y + height <= BOTTOM) return;
    pdf.addPage();
    y = nextPage(pdf, quote);
    if (withHead) y = tableHead(pdf, y);
  };

  for (const line of quote.lines) {
    const row = priceRow(line);
    need(row.height, true);
    drawPriceRow(pdf, line, row, y);
    y += row.height;
  }
  need(46);
  pdf.line(LEFT, y, RIGHT, y, { color: NAVY, width: 1.2 });
  pdf.text("Total", 440, y + 22, { size: 11, bold: true, color: NAVY, align: "right" });
  pdf.text(`USD ${grouped(quote.total)}`, RIGHT, y + 22, { size: 13, bold: true, color: NAVY, align: "right" });
  y += 46;

  const section = (title, intro, rows) => {
    if (!rows.length) return;
    const blocks = rows.map(({ n, written, note }) => ({ n, words: clip(wrap(written, 470, 9), 6), note: note ? wrap(note, 470, 8.5) : [] }));
    const heightOf = (b) => b.words.length * 12 + b.note.length * 11 + 9;
    need(40 + heightOf(blocks[0]));
    pdf.text(title, LEFT, y + 12, { size: 11, bold: true, color: NAVY });
    pdf.text(intro, LEFT, y + 26, { size: 8.5, color: SOFT });
    y += 38;
    for (const b of blocks) {
      need(heightOf(b));
      pdf.text(String(b.n), LEFT, y + 9, { size: 9, color: SOFT });
      b.words.forEach((t, i) => pdf.text(t, COLUMNS.item, y + 9 + i * 12, { size: 9, color: INK }));
      b.note.forEach((t, i) => pdf.text(t, COLUMNS.item, y + 9 + b.words.length * 12 + i * 11, { size: 8.5, color: SOFT }));
      y += heightOf(b);
      pdf.line(LEFT, y - 4, RIGHT, y - 4, { color: LINE });
    }
    y += 12;
  };
  section("Waiting for your answer", "These lines have no price yet. Please reply to the question.", quote.waiting.map((w) => ({ ...w, note: w.question })));
  section("Not quoted", "These lines are not part of this quote.", quote.notQuoted);

  need(30);
  pdf.text(`Prices are in US dollars. This quote is valid for ${VALID_DAYS} days, until ${longDate(quote.madeAt, VALID_DAYS)}.`, LEFT, y + 10, { size: 9, color: INK });
  const count = pdf.pages.length;
  for (let page = 0; page < count; page += 1) {
    pdf.text("Synthetic data: the companies, items and prices are invented.", LEFT, 764, { size: 7.5, color: SOFT, page });
    pdf.text(`Page ${page + 1} of ${count}`, RIGHT, 764, { size: 7.5, color: SOFT, align: "right", page });
  }
  return pdf.bytes();
}

function firstPage(pdf, quote) {
  pdf.addPage();
  pdf.text("Northgate Supply", LEFT, 62, { size: 19, bold: true, color: NAVY });
  pdf.text("Industrial parts and supplies", LEFT, 77, { size: 9, color: SOFT });
  pdf.text("Quote", RIGHT, 62, { size: 19, color: NAVY, align: "right" });
  pdf.text(quote.number, RIGHT, 77, { size: 9, color: SOFT, align: "right" });
  pdf.box(LEFT, 90, RIGHT - LEFT, 2.4, NAVY);
  pdf.box(LEFT, 90, 60, 2.4, GOLD);

  let left = 118;
  pdf.text("For", LEFT, left, { size: 8, color: SOFT });
  left += 14;
  for (const t of clip(wrap(quote.customer.name, 270, 11, true), 4)) {
    pdf.text(t, LEFT, left, { size: 11, bold: true });
    left += 14;
  }
  for (const text of [quote.customer.address, quote.customer.person && `Attention: ${quote.customer.person}`].filter(Boolean)) {
    for (const t of clip(wrap(text, 270, 9), 3)) {
      pdf.text(t, LEFT, left, { size: 9 });
      left += 12;
    }
  }
  let right = 118;
  const facts = [["Date", longDate(quote.madeAt)], ["Valid until", longDate(quote.madeAt, VALID_DAYS)], ["Your reference", quote.reference], ["Prepared by", quote.preparedBy]];
  for (const [label, value] of facts.filter((f) => f[1])) {
    pdf.text(label, 360, right, { size: 9, color: SOFT });
    for (const t of clip(wrap(value, 128, 9), 3)) {
      pdf.text(t, 436, right, { size: 9 });
      right += 14;
    }
  }
  return Math.max(left, right) + 14;
}

function nextPage(pdf, quote) {
  pdf.text("Northgate Supply", LEFT, 46, { size: 11, bold: true, color: NAVY });
  pdf.text(`Quote ${quote.number}`, RIGHT, 46, { size: 9, color: SOFT, align: "right" });
  pdf.box(LEFT, 54, RIGHT - LEFT, 1.4, NAVY);
  return 72;
}

function tableHead(pdf, y) {
  pdf.box(LEFT, y, RIGHT - LEFT, 20, TINT);
  const head = (text, x, align) => pdf.text(text, x, y + 13, { size: 8, bold: true, color: NAVY, align });
  head("No.", COLUMNS.n + 4);
  head("Item", COLUMNS.item);
  head("Qty", COLUMNS.qty, "right");
  head("Unit", COLUMNS.unit);
  head("Unit price", COLUMNS.price, "right");
  head("Total", COLUMNS.total - 4, "right");
  return y + 20;
}

function priceRow(line) {
  const width = COLUMNS.itemEnd - COLUMNS.item;
  const item = clip(wrap(line.description, width, 9.5, true), 5);
  const written = clip(wrap(`You wrote: ${line.written}`, width, 7.5), 6);
  const notes = line.notes.flatMap((n) => clip(wrap(n, width, 7.5), 4));
  const unit = wrap(line.unit, COLUMNS.unitEnd - COLUMNS.unit, 9);
  const height = 7 + Math.max(item.length * 12 + (written.length + notes.length) * 9.5, unit.length * 11, 21) + 5;
  return { item, written, notes, unit, height };
}

function drawPriceRow(pdf, line, row, y) {
  const top = y + 13;
  pdf.text(String(line.n), COLUMNS.n + 4, top, { color: SOFT });
  row.item.forEach((t, i) => pdf.text(t, COLUMNS.item, top + i * 12, { size: 9.5, bold: true }));
  let at = top + row.item.length * 12 - 1;
  for (const t of row.written) {
    pdf.text(t, COLUMNS.item, at, { size: 7.5, color: SOFT });
    at += 9.5;
  }
  for (const t of row.notes) {
    pdf.text(t, COLUMNS.item, at, { size: 7.5, color: "#7A5A12" });
    at += 9.5;
  }
  pdf.text(grouped(trimmed(line.qty)), COLUMNS.qty, top, { align: "right" });
  row.unit.forEach((t, i) => pdf.text(t, COLUMNS.unit, top + i * 11, {}));
  pdf.text(grouped(line.unitPrice), COLUMNS.price, top, { align: "right" });
  pdf.text(`per ${line.per}`, COLUMNS.price, top + 10, { size: 7.5, color: SOFT, align: "right" });
  pdf.text(grouped(line.lineTotal), COLUMNS.total - 4, top, { align: "right" });
  pdf.line(LEFT, y + row.height, RIGHT, y + row.height, { color: LINE });
}

function clip(rows, most) {
  return rows.length <= most ? rows : [...rows.slice(0, most - 1), `${rows[most - 1]} ...`];
}

