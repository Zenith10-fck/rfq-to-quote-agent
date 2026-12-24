// The buyer's request as it came in, with the selected line marked. Built once per request, then only the mark moves.
import { h, icon, button } from "./dom.mjs";

const TITLES = { body: "Email", pdf: "PDF", excel: "Excel sheet", image: "Photo" };

export function originalView(request, { onSelect, onZoom }) {
  const parts = request.original.map((part) => {
    const title = part.kind === "body" ? "Email" : part.name.replace(/, sheet .*$/, "");
    const sheet = part.kind === "excel" ? part.name.match(/, sheet (.*)$/)?.[1] : null;
    const extra = part.kind === "body" ? "" : [TITLES[part.kind], part.page ? `page ${part.page}` : "", sheet ? `"${sheet}"` : ""].filter(Boolean).join(", ");
    const body = part.kind === "body" ? textPart(part, onSelect) : part.kind === "excel" ? sheetPart(part, onSelect) : picturePart(part, title, onSelect);
    return h("section", { class: `part part-${part.kind}` },
      h("header", { class: "part-head" }, icon({ body: "email", pdf: "pdf", excel: "excel", image: "photo" }[part.kind]), h("h3", {}, title), extra && h("span", {}, extra),
        part.src && button("Larger", () => onZoom(part, title), { kind: "small", icon: "zoom", focus: `zoom-${title}-${part.page}` })),
      body);
  });
  for (const problem of request.problems) {
    parts.push(h("section", { class: "part" }, h("header", { class: "part-head" }, icon("alert"), h("h3", {}, "Not readable")), h("p", { class: "part-problem" }, problem)));
  }
  const unmarked = h("p", { class: "unmarked", hidden: true }, "This line is in the photo. Compare it by eye.");
  const el = h("div", { class: "original-parts" }, unmarked, parts);
  let first = true;
  return {
    el,
    select(n) {
      for (const mark of el.querySelectorAll(".on")) mark.classList.remove("on");
      const found = n === null ? [] : [...el.querySelectorAll(`[data-line~="${n}"]`)];
      for (const mark of found) mark.classList.add("on");
      unmarked.hidden = n === null || found.length > 0 || !request.original.some((p) => p.kind === "image");
      if (found.length) reveal(el, found[0], first);
      first = false;
    },
  };
}

/** Scrolls only the pane of the original, never the page. */
function reveal(el, mark, jump) {
  const pane = el.closest(".original");
  if (!pane || pane.scrollHeight <= pane.clientHeight + 1) return;
  const [box, view] = [mark.getBoundingClientRect(), pane.getBoundingClientRect()];
  if (box.top >= view.top + 50 && box.bottom <= view.bottom - 20) return;
  const calm = jump || window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  pane.scrollTo({ top: pane.scrollTop + box.top - view.top - view.height / 3, behavior: calm ? "auto" : "smooth" });
}

function textPart(part, onSelect) {
  const { text } = part;
  // Lines that share one sentence share its mark; the words of each line are marked inside it.
  const cuts = new Set([0, text.length]);
  const spans = [];
  for (const [n, place] of Object.entries(part.places)) {
    spans.push({ n, from: place.from, to: place.to, words: false });
    cuts.add(place.from).add(place.to);
    if (place.item) {
      spans.push({ n, from: place.item[0], to: place.item[1], words: true });
      cuts.add(place.item[0]).add(place.item[1]);
    }
  }
  const points = [...cuts].sort((a, b) => a - b);
  const pieces = points.slice(0, -1).map((from, i) => {
    const to = points[i + 1];
    const inside = spans.filter((s) => s.from <= from && s.to >= to);
    if (!inside.length) return text.slice(from, to);
    const words = inside.filter((s) => s.words);
    const target = Number((words[0] ?? inside[0]).n);
    return h("mark", { "data-line": [...new Set((words.length ? words : inside).map((s) => s.n))].join(" "), "data-sentence": words.length ? null : inside.length > 1 || inside[0].to - inside[0].from > 90,
      onclick: () => onSelect(target) }, text.slice(from, to));
  });
  const typedTable = /^\s*-{3,}\s+-{3,}/m.test(text);                 // columns made with spaces need letters of one width
  return h("div", { class: `part-text${typedTable ? " as-typed" : ""}` }, pieces);
}

function sheetPart(part, onSelect) {
  const wide = Math.max(...part.rows.map(([, cells]) => cells.length));
  const lineOf = Object.fromEntries(Object.entries(part.places).map(([n, p]) => [p.row, n]));
  return h("div", { class: "part-sheet", tabindex: "0", role: "region", "aria-label": `Table ${part.name}` }, h("table", {},
    h("tbody", {}, part.rows.map(([number, cells], i) => h("tr", { "data-line": lineOf[i] ?? null, onclick: lineOf[i] ? () => onSelect(Number(lineOf[i])) : null },
      h("th", { scope: "row" }, String(number)), Array.from({ length: wide }, (_, c) => h("td", {}, cells[c] ?? "")))))));
}

function picturePart(part, title, onSelect) {
  return h("div", { class: "part-picture" },
    h("img", { src: part.src, width: part.width, height: part.height, alt: part.kind === "pdf" ? `Page ${part.page} of ${title}` : `The buyer's picture ${title}` }),
    Object.entries(part.places).flatMap(([n, place]) => (place.boxes ?? []).map(([x, y, w, height]) =>
      h("span", { class: "box", "data-line": n, onclick: () => onSelect(Number(n)), style: { left: `${x}%`, top: `${y}%`, width: `${w}%`, height: `${height}%` } }))));
}
