// One line of a request: the row, and the panel where a person settles it.
import { assumptions, capital, compare, canBeRemembered, questionFor, readAs, withoutDot } from "./desk.mjs";
import { dollars, grouped, trimmed } from "./money.mjs";
import { answeredUnit, packsFor, perUnit, pickedUnit, quantityLabel, typedQuantity, unitsOf } from "./pricing.mjs";
import { candidates, searchCatalog } from "./search.mjs";
import { button, clock, count, h, icon, shortDate } from "./dom.mjs";

const MARKS = {
  a: { icon: "check", text: "Agrees", kind: "agree" },
  d: { icon: "cross", text: "Differs", kind: "differ" },
  u: { icon: "question", text: "Check", kind: "unsure" },
  n: { icon: "dash", text: "Not written", kind: "blank" },
};
const FIRST_RESULTS = 6;

/** What is left to do on a line, in a few words. */
export function lineStatus(line, state) {
  if (state.state === "accepted") return state.remembered ? { text: "Earlier choice", kind: "good", icon: "check" } : { text: "Matched", kind: "good", icon: "check" };
  if (state.state === "chosen") return { text: "You chose", kind: "good", icon: "check" };
  if (state.state === "asked") return { text: "Ask customer", kind: "asked", icon: "question" };
  if (state.state === "removed") return { text: "Not quoted", kind: "out", icon: "dash" };
  if (line.decision === "not_found") return { text: "Not in catalogue", kind: "open", icon: "cross" };
  if (line.decision === "ask") return { text: "Detail missing", kind: "open", icon: "question" };
  if (line.reasons.includes("added")) return { text: "Find the item", kind: "open", icon: "search" };
  return { text: line.options.length === 1 ? "Please check" : "Choose one", kind: "open", icon: "alert" };
}

export function lineRow(view, line) {
  const { desk, ui } = view;
  const state = desk.state.lines[line.n];
  const status = lineStatus(line, state);
  const item = desk.item(line.n);
  const open = ui.line === line.n;
  const settled = Boolean(item);
  const id = `line-${line.n}`;
  return h("li", { class: `line is-${status.kind}${open ? " is-selected" : ""}`, id },
    h("button", { type: "button", class: "line-row", "aria-expanded": String(open), "aria-controls": open ? `${id}-panel` : null, "data-focus": id, onclick: () => view.select(open ? null : line.n) },
      h("span", { class: "cell-n" }, String(line.n)),
      h("span", { class: "cell-item" },
        h("span", { class: settled ? "words small" : "words" }, h("span", { class: "sr" }, "Buyer wrote: "), line.text),
        settled && h("span", { class: "item" }, h("span", { class: "sr" }, "Our item: "), item.text),
        settled && readAs(line).length > 0 && h("span", { class: "read-as" }, readAs(line).join(" "))),
      h("span", { class: "cell-qty" }, settled ? quantityLabel(item, state.qty, state.uom) : line.qtyText ? h("span", { class: "raw" }, line.qty ? grouped(trimmed(line.qty)) : line.qtyText) : ""),
      h("span", { class: "cell-price" }, settled && state.unitPrice ? [dollars(state.unitPrice), h("small", {}, ` / ${perUnit(item)}`)] : ""),
      h("span", { class: "cell-total" }, settled ? (state.lineTotal ? dollars(state.lineTotal) : "No price") : ""),
      h("span", { class: `cell-status status ${status.kind}` }, icon(status.icon), status.text)),
    open && h("div", { class: "line-panel", id: `${id}-panel`, role: "group", "aria-label": `Line ${line.n}` }, panel(view, line, state)));
}

function panel(view, line, state) {
  if (view.locked) return settledPanel(view, line, state);
  if (view.ui.search === line.n) return searchPanel(view, line);
  if (view.ui.pick?.n === line.n) return quantityPanel(view, line, view.desk.catalog.byId[view.ui.pick.item]);
  if (state.state !== "open") return settledPanel(view, line, state);
  if (line.decision === "not_found") return notFoundPanel(view, line);
  if (line.decision === "ask") return askPanel(view, line);
  if (line.reasons.includes("added")) return searchPanel(view, line);
  return choosePanel(view, line);
}

// -- comparing ----------------------------------------------------------------------------------------

function theirWords(r) {
  if (r.mark === "n") return "not written";
  if (r.fact === "type") return { a: "as written", d: "not what was written", u: "not clear" }[r.mark];
  return `${r.mark === "d" ? "differs, " : ""}wrote "${r.written}"`;
}

function marks(rows) {
  return h("ul", { class: "marks" }, rows.map((r) => {
    const mark = MARKS[r.mark];
    return h("li", { class: mark.kind }, icon(mark.icon, `${mark.text}:`),
      h("span", { class: "fact" }, capital(r.label)),
      h("span", { class: "pair" }, h("span", { class: "ours" }, r.ours), h("span", { class: "theirs" }, theirWords(r))));
  }));
}

function optionPrice(view, line, item) {
  const priced = view.desk.price(line, item);
  if (!priced.unitPrice) return h("p", { class: "option-price" }, "No price on file");
  return h("p", { class: "option-price" }, h("strong", {}, priced.lineTotal ? dollars(priced.lineTotal) : dollars(priced.unitPrice)),
    priced.lineTotal ? ` ${quantityLabel(item, line.qty, priced.uom)}, ${dollars(priced.unitPrice)} per ${perUnit(item)}` : ` per ${perUnit(item)}`);
}

function optionCard(view, line, option, index, { verb, key }) {
  const item = view.desk.catalog.byId[option.item];
  return h("article", { class: "option" },
    h("h4", {}, item.text),
    option.notSame && h("p", { class: "not-same" }, "Not the same"),
    optionPrice(view, line, item),
    marks(compare(view.desk.catalog, line, item)),
    h("button", { type: "button", class: `button ${key ? "main" : "plain"}`, "data-focus": `option-${line.n}-${index + 1}`, "aria-label": `${verb} ${item.text}`,
      "aria-keyshortcuts": key ? String(index + 1) : null, onclick: () => view.pick(line.n, item.id) }, key && h("kbd", {}, String(index + 1)), h("span", {}, verb)));
}

function explain(line) {
  const notes = line.notes.filter((n) => !line.sentence.includes(n));
  return [h("p", { class: "sentence" }, line.sentence), notes.length > 0 && h("ul", { class: "notes" }, notes.map((n) => h("li", {}, n)))];
}

function otherWays(view, line, ways) {
  const all = {
    search: () => button("Search the catalogue", () => view.openSearch(line.n), { icon: "search", focus: `search-${line.n}` }),
    ask: () => button("Ask the customer", () => view.ask(line.n), { icon: "email", focus: `ask-${line.n}` }),
    remove: () => button("Leave this line out", () => view.leaveOut(line.n, ""), { icon: "cross", focus: `remove-${line.n}` }),
  };
  return h("div", { class: "ways" }, h("span", { class: "ways-label" }, "None of these?"), ways.map((w) => all[w]()));
}

function choosePanel(view, line) {
  const options = line.options.filter((o) => !o.notSame);
  const verb = options.length === 1 ? "Yes, use this item" : "Choose";
  return [explain(line),
    h("div", { class: `options has-${line.options.length}` }, line.options.map((o, i) => optionCard(view, line, o, i, { verb: o.notSame ? "Offer this" : verb, key: true }))),
    otherWays(view, line, ["search", "ask", "remove"])];
}

function notFoundPanel(view, line) {
  const words = line.reasons.includes("discontinued") ? "We no longer sell this item." : "We do not stock this item.";
  const note = h("input", { type: "text", id: `note-${line.n}`, value: words, maxlength: "160", "data-focus": `note-${line.n}` });
  return [explain(line),
    h("form", { class: "leave-out", onsubmit: (e) => { e.preventDefault(); view.leaveOut(line.n, note.value.trim()); } },
      h("label", { for: `note-${line.n}` }, "Note for the customer on the quote"), h("div", { class: "field-row" }, note,
        h("button", { type: "submit", class: "button main", "data-focus": `leave-${line.n}` }, h("span", {}, "Leave out with this note")))),
    line.options.length > 0 && [h("h4", { class: "sub" }, "Closest items we have. They are not the same."),
      h("div", { class: `options has-${line.options.length}` }, line.options.map((o, i) => optionCard(view, line, o, i, { verb: "Offer this instead", key: false })))],
    otherWays(view, line, ["search", "ask"])];
}

function askPanel(view, line) {
  return [explain(line),
    h("div", { class: "ask-grid" },
      h("section", { class: "ask-box" }, h("h4", {}, "Ask the customer"), h("blockquote", {}, questionFor(view.desk.catalog, line)),
        button("Add to the question email", () => view.ask(line.n), { kind: "main", icon: "email", focus: `ask-${line.n}` })),
      h("section", { class: "answer-box" }, h("h4", {}, "Or fill in the answer"), answerForm(view, line))),
    h("div", { class: "ways" }, h("span", { class: "ways-label" }, "Something else?"),
      button("Search the catalogue", () => view.openSearch(line.n), { icon: "search", focus: `search-${line.n}` }),
      button("Leave this line out", () => view.leaveOut(line.n, ""), { icon: "cross", focus: `remove-${line.n}` }))];
}

/** Pick the missing details; the matching item, quantity and price follow. */
function answerForm(view, line) {
  const { catalog } = view.desk;
  const facts = line.askFor.filter((f) => f !== "quantity" && f !== "unit");
  const all = facts.length ? candidates(catalog, line) : line.options.slice(0, 1).map((o) => catalog.byId[o.item]);
  const picked = {};
  const valueOf = (item, fact) => (fact === "type" ? catalog.families[item.family].label : item.facts[fact] ?? null);
  const fitting = (without = null) => all.filter((i) => Object.entries(picked).every(([f, v]) => f === without || v === null || valueOf(i, f) === v));
  const el = h("div", { class: "answer" });
  const result = h("div", { class: "answer-result", "aria-live": "polite" });

  const draw = () => {
    const chips = facts.map((fact) => {
      const label = fact === "type" ? "Kind of product" : capital(all.map((i) => catalog.families[i.family].facts[fact]?.label).find(Boolean) ?? fact);
      const values = [...new Set(all.map((i) => valueOf(i, fact)).filter(Boolean))].filter((v) => fact === "type" || fitting(fact).some((i) => valueOf(i, fact) === v));
      return h("fieldset", { class: "chips" }, h("legend", {}, label), values.map((v, i) => h("label", { class: "chip" },
        h("input", { type: "radio", name: `${fact}-${line.n}`, checked: picked[fact] === v, "data-focus": `chip-${line.n}-${fact}-${i}`, onchange: () => { picked[fact] = v; again(fact, i); } }), h("span", {}, v))));
    });
    const left = fitting();
    const done = facts.every((f) => picked[f] || !left.some((i) => valueOf(i, f)));
    const some = facts.some((f) => picked[f]);
    result.replaceChildren(...(left.length === 1 && (some || !facts.length || done) ? [quantityForm(view, line, left[0])]
      : done && left.length ? [h("ul", { class: "results" }, left.slice(0, 8).map((item) => resultRow(view, line, item)))]
        : [h("p", { class: "hint" }, `${count(left.length, "item fits", "items fit")}. Pick the ${some ? "next" : "missing"} detail.`)]));
    el.replaceChildren(...chips, result);
  };
  const again = (fact, i) => {
    for (const f of Object.keys(picked)) if (f !== fact && !fitting().length) picked[f] = null;
    draw();
    el.querySelector(`[data-focus="chip-${line.n}-${fact}-${i}"]`)?.focus();
  };
  draw();
  return el;
}

// -- quantity -----------------------------------------------------------------------------------------

export function quantityForm(view, line, item) {
  const { desk } = view;
  const state = desk.state.lines[line.n];
  const units = unitsOf(item);
  const current = state.item === item.id ? { qty: state.qty, uom: state.uom, problems: [] } : { qty: line.qty, ...desk.price(line, item) };
  const usable = current.uom ?? units[0].code;                      // no unit written on an item we sell by the piece
  const badUnit = current.problems.includes("unit");
  const packs = badUnit ? packsFor(item, line.qty, line.unit.code) : null;
  const known = packs ? units[0].code : !badUnit && units.some((u) => u.code === usable) ? usable : null;
  // A quantity in a unit we cannot use is never carried over: 200 pieces are not 200 boxes.
  const start = packs ?? (badUnit && line.unit.text !== null ? "" : current.qty ? trimmed(current.qty) : "");
  const wrote = [...new Set([line.qtyText, line.unit.text])].filter(Boolean).join(" ");
  const hint = packs ? `The buyer wrote "${wrote}". That is ${quantityLabel(item, packs, units[0].code)}.` : badUnit && wrote ? `The buyer wrote "${wrote}".` : "";
  const qty = h("input", { type: "text", inputmode: "decimal", id: `qty-${line.n}`, value: start, autocomplete: "off", size: "7", "data-focus": `qty-${line.n}` });
  const unit = h("select", { id: `unit-${line.n}`, "data-focus": `unit-${line.n}` }, !known && h("option", { value: "" }, "Pick a unit"),
    units.map((u) => h("option", { value: u.value, selected: u.code === known }, u.label)));
  const total = h("output", { class: "form-total", for: `qty-${line.n} unit-${line.n}` });
  const error = h("p", { class: "error", role: "alert" });
  const priced = () => {
    const quantity = typedQuantity(qty.value);
    if (quantity === null || !unit.value) return null;
    return desk.price(line, item, quantity, answeredUnit(line.amount, item, quantity, pickedUnit(unit.value)));
  };
  const update = () => {
    const p = priced();
    error.textContent = "";
    total.textContent = p?.lineTotal ? dollars(p.lineTotal) : p && !p.unitPrice ? "No price on file" : "";
  };
  qty.addEventListener("input", update);
  unit.addEventListener("change", update);
  update();
  const use = (event) => {
    event.preventDefault();
    const p = priced();
    if (p?.lineTotal) return view.choose(line.n, item.id, { qty: typedQuantity(qty.value), uom: unit.value });
    const badNumber = typedQuantity(qty.value) === null || p?.problems.includes("quantity");
    error.textContent = badNumber ? (typedQuantity(qty.value) === null ? "Write one number above zero, for example 25." : "This item is sold in whole numbers only.")
      : !unit.value ? "Pick a unit." : p.messages.join(" ");
    (badNumber ? qty : unit).focus();
    return undefined;
  };
  return h("form", { class: "quantity", onsubmit: use },
    h("p", { class: "quantity-item" }, h("strong", {}, item.text), ` ${item.prices[desk.state.list] ? `${dollars(item.prices[desk.state.list])} per ${perUnit(item)}` : "No price on file"}`),
    hint && h("p", { class: "hint" }, hint),
    h("div", { class: "field-row" },
      h("span", { class: "field" }, h("label", { for: `qty-${line.n}` }, "Quantity"), qty),
      h("span", { class: "field grow" }, h("label", { for: `unit-${line.n}` }, "Unit"), unit),
      total, h("button", { type: "submit", class: "button main", "data-focus": `use-${line.n}` }, h("span", {}, "Use this item"))),
    error);
}

function quantityPanel(view, line, item) {
  const priced = view.desk.price(line, item);
  return [h("p", { class: "sentence" }, priced.problems.length ? priced.messages.join(" ") : "Change the quantity or the unit."), quantityForm(view, line, item),
    h("div", { class: "ways" }, button("Back", () => view.closeTool(line.n), { icon: "back", focus: `back-${line.n}` }))];
}

// -- search -------------------------------------------------------------------------------------------

function resultRow(view, line, item) {
  const { catalog } = view.desk;
  const rows = compare(catalog, line, item);
  const say = (mark, word) => {
    const labels = rows.filter((r) => r.mark === mark).map((r) => r.label);
    return labels.length ? h("span", { class: MARKS[mark].kind }, icon(MARKS[mark].icon), `${word}: ${labels.join(", ")}`) : null;
  };
  const price = item.prices[view.desk.state.list];
  return h("li", {}, h("div", { class: "result" }, h("strong", {}, item.text), h("span", { class: "result-price" }, `${item.id}, ${price ? `${dollars(price)} per ${perUnit(item)}` : "no price on file"}`),
    line.all && h("span", { class: "result-marks" }, say("a", "Agrees"), say("d", "Differs"))),
  button("Use", () => view.pick(line.n, item.id), { focus: `use-${line.n}-${item.id}`, "aria-label": `Use ${item.text}` }));
}

function searchPanel(view, line) {
  const { catalog } = view.desk;
  const input = h("input", { type: "search", id: `find-${line.n}`, value: view.ui.query ?? "", autocomplete: "off", placeholder: "For example: hex nut M10, or an item number", "data-focus": `find-${line.n}` });
  const status = h("p", { class: "hint", role: "status" });
  const list = h("ul", { class: "results" });
  const more = button("Show more", () => { shown += 12; draw(); }, { kind: "small" });
  let shown = FIRST_RESULTS;
  const draw = () => {
    view.ui.query = input.value;
    const { exact, items } = searchCatalog(catalog, line, input.value);
    const words = input.value.trim();
    status.textContent = !words ? (items.length ? "Closest to what the buyer wrote:" : "Type a word, a size or an item number.")
      : !items.length ? `Nothing found for "${words}". Try fewer words.` : exact ? `${count(items.length, "item")} found.` : "No item has all these words. The closest ones:";
    list.replaceChildren(...items.slice(0, shown).map((item) => resultRow(view, line, item)));
    more.hidden = items.length <= shown;
  };
  input.addEventListener("input", () => { shown = FIRST_RESULTS; draw(); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !line.reasons.includes("added")) { e.preventDefault(); view.closeTool(line.n); }
    if (e.key === "Enter") e.preventDefault();
    if (e.key === "ArrowDown") { e.preventDefault(); list.querySelector("button")?.focus(); }
  });
  draw();
  const added = line.reasons.includes("added");
  return [h("label", { class: "sub", for: `find-${line.n}` }, "Search the whole catalogue"), h("div", { class: "search-field" }, icon("search"), input), status, list, more,
    h("div", { class: "ways" }, !added && button("Back", () => view.closeTool(line.n), { icon: "back", focus: `back-${line.n}` }),
      added && button("Ask the customer", () => view.ask(line.n), { icon: "email", focus: `ask-${line.n}` }),
      added && button("Leave this line out", () => view.leaveOut(line.n, ""), { icon: "cross", focus: `remove-${line.n}` }))];
}

// -- settled ------------------------------------------------------------------------------------------

function settledPanel(view, line, state) {
  const { desk } = view;
  const item = desk.item(line.n);
  const change = (text) => button(text, () => view.reopen(line.n), { icon: "undo", focus: `undo-${line.n}` });
  if (state.state === "asked") {
    return [h("p", { class: "sentence" }, "This question goes into the email to the customer:"), h("blockquote", {}, questionFor(desk.catalog, line)),
      !view.locked && h("div", { class: "ways" }, change("Undo, or fill in the answer"))];
  }
  if (state.state === "removed") {
    return [h("p", { class: "sentence" }, state.note ? `The quote lists this line as "Not quoted" with your note: ${state.note}` : "The quote lists this line as \"Not quoted\"."),
      !view.locked && h("div", { class: "ways" }, change("Undo"))];
  }
  if (!item) return [explain(line)];
  const known = desk.customer() && canBeRemembered(line, item);
  const from = state.remembered && desk.state.lines && view.requestOf(state.remembered.request);
  const story = state.state === "chosen" ? `You chose this item.${known ? ` These words are remembered for ${withoutDot(desk.customer().name)}.` : ""}`
    : state.remembered ? h("span", {}, `From your choice on ${shortDate(state.remembered.at)} at ${clock(state.remembered.at)}, in `,
      from ? h("a", { href: `#/request/${from.id}` }, `"${from.subject}"`) : "another request", `, line ${state.remembered.line}. The customer used the same words.`) : line.sentence;
  const notes = assumptions(desk.catalog, line, item);
  return [h("p", { class: "sentence" }, story), h("div", { class: "checked" }, marks(compare(desk.catalog, line, item))),
    notes.length > 0 && h("div", { class: "quote-notes" }, h("h4", {}, "The quote says"), h("ul", { class: "notes" }, notes.map((n) => h("li", {}, n)))),
    !view.locked && h("div", { class: "ways" },
      state.state === "chosen" && change("Undo my choice"),
      button("Change item", () => view.openSearch(line.n), { icon: "search", focus: `search-${line.n}` }),
      button("Change quantity", () => view.openPick(line.n, item.id), { focus: `quantity-${line.n}` }),
      state.state === "accepted" && button("Ask the customer", () => view.ask(line.n), { icon: "email", focus: `ask-${line.n}` }),
      state.state === "accepted" && button("Leave this line out", () => view.leaveOut(line.n, ""), { icon: "cross", focus: `remove-${line.n}` }))];
}
