// What a person does with one request: settle the lines, approve, make the quote. Nothing is ever sent.
// The same gate as src/rfq_agent/quote.py; tests/test_web_rules.py runs both on the practice requests.
import { sum } from "./money.mjs";
import { answeredUnit, perUnit, pickedUnit, priceLine, typedQuantity, unitLabel } from "./pricing.mjs";

export const SYSTEM = "system";
export const TO_READ = "remark_to_read";                 // small: text to read, the lines keep their decision
export const CUSTOMER_FLAGS = ["new_customer", "customer_unclear"];
const SETTLED = ["accepted", "chosen", "asked", "removed"];
const NO_UNIT = { code: null, text: null, size: null, fromItem: false };

export class NotAllowed extends Error {}
export class NotApproved extends NotAllowed {}

/** Adds quick look-ups to the catalogue that came with the page. */
export function openCatalog(raw) {
  const catalog = { ...raw, byId: {}, markStart: {}, customerById: {} };
  let at = 0;
  for (const item of raw.items) {
    catalog.byId[item.id] = item;
    catalog.markStart[item.id] = at;
    at += Object.keys(item.facts).length;
  }
  for (const c of raw.customers) catalog.customerById[c.id] = c;
  return catalog;
}

/** How one catalogue item compares with the buyer's words: rows of {fact, label, written, ours, mark}. */
export function compare(catalog, line, item) {
  const rows = [];
  const option = line.options.find((o) => o.item === item.id);
  if (option) {
    for (const [fact, label, written, ours, mark] of option.rows) rows.push({ fact, label, written, ours, mark });
  } else if (line.all) {
    const written = line.all.written[item.family] ?? { words: {}, clash: [] };
    for (const [label, words, ours] of written.clash) rows.push({ fact: label, label, written: words, ours, mark: "d" });
    Object.entries(item.facts).forEach(([fact, ours], i) => {
      rows.push({ fact, label: catalog.families[item.family].facts[fact].label, written: written.words[fact] ?? null, ours,
        mark: line.all.marks[catalog.markStart[item.id] + i] });
    });
  }
  const kind = { fact: "type", label: "kind of product", written: null, ours: catalog.families[item.family].label };
  const kinds = line.all?.families ?? [];
  if (!kinds.length) rows.unshift({ ...kind, mark: line.decision === "not_found" ? "d" : "u" });
  else if (!kinds.includes(item.family)) rows.unshift({ ...kind, mark: "d" });
  else if (kinds.length > 1 && line.reasons.includes("several_products")) rows.unshift({ ...kind, mark: "u" });
  else if (new Set(line.options.map((o) => catalog.byId[o.item].family)).size > 1) rows.unshift({ ...kind, mark: "a" });
  return rows;
}

/** The engine uses an earlier choice only when it fits the words. The build asked the engine for every likely item. */
export function canBeRemembered(line, item) {
  return line.remember.includes(item.id);
}

/** How short words were read: 'Read "hv" as "hi-vis".' For the clerk, not for the quote. */
export function readAs(line) {
  return line.notes.filter((n) => n.startsWith('Read "'));
}

/** What was assumed for a chosen item. These sentences go on the quote. */
export function assumptions(catalog, line, item) {
  const only = line.options.length === 1 && line.options[0].item === item.id && !line.options[0].notSame;
  const rows = compare(catalog, line, item);
  const out = rows.filter((r) => r.mark === "d" && r.written).map((r) => `You asked for ${r.label} ${r.written}. This is ${r.ours}.`);
  if (rows.some((r) => r.mark === "d" && r.fact === "type")) out.push("This is a different kind of product from the one you asked for.");
  if (line.decision === "auto" || only) return [...out, ...line.notes.filter((n) => n.includes("not written"))];
  for (const r of rows.filter((x) => x.mark === "n")) {
    const stocked = catalog.families[item.family].facts[r.fact]?.stocked ?? 2;
    out.push(`${capital(r.label)} not written. ${stocked === 1 ? `We stock ${r.ours} only.` : `This is ${r.ours}.`}`);
  }
  return out;
}

/** For a name at the end of a sentence: "Acme Co." needs no second full stop. */
export function withoutDot(name) {
  return name.replace(/\.$/, "");
}

export function capital(text) {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export class Memory {
  constructor(choices = []) {
    this.choices = choices;
  }

  add(choice) {
    this.remove(choice.customer, choice.key);
    this.choices.push(choice);
  }

  find(customer, key) {
    return this.choices.find((c) => c.customer === customer && c.key === key) ?? null;
  }

  remove(customer, key) {
    const before = this.choices.length;
    this.choices = this.choices.filter((c) => c.customer !== customer || c.key !== key);
    return this.choices.length < before;
  }
}

export class Desk {
  constructor(catalog, request, { memory = new Memory(), now = () => new Date().toISOString(), saved = null } = {}) {
    Object.assign(this, { catalog, request, memory, now });
    this.state = saved ?? {
      customer: request.customer, list: request.list, flags: this.allFlags(), dealt: {}, lines: {}, added: [], log: [], approvedBy: null, approvedAt: null,
      closed: null, quote: null,
    };
    if (!saved) for (const line of this.lines()) this.state.lines[line.n] = this.start(line);
  }

  // -- reading ----------------------------------------------------------------------------------

  allFlags() {
    return [...this.request.flags.map((f) => f.code), ...(this.request.problems.length ? ["problems"] : [])];
  }

  /** The engine's lines for the customer of this request, plus lines a person added. */
  lines() {
    const changed = this.state?.customer && this.state.customer !== this.request.customer ? this.request.ifCustomer?.[this.state.customer] ?? [] : [];
    const own = this.request.lines.map((l) => changed.find((c) => c.n === l.n) ?? l);
    return [...own, ...(this.state?.added ?? []).map(addedLine)];
  }

  line(n) {
    const line = this.lines().find((l) => l.n === n);
    if (!line) throw new NotAllowed(`There is no line ${n}.`);
    return line;
  }

  item(n) {
    return this.catalog.byId[this.state.lines[n].item] ?? null;
  }

  customer() {
    return this.catalog.customerById[this.state.customer] ?? null;
  }

  price(line, item, qty = line.qty, unit = line.unit) {
    return priceLine(this.catalog, item, this.state.list, qty === line.qty ? line.qtyText : qty, qty, unit);
  }

  total() {
    return sum(Object.values(this.state.lines).map((l) => l.lineTotal).filter(Boolean));
  }

  /** What stops the approval: [{kind, code or n, text}] */
  missing() {
    const { flags, lines } = this.state;
    const all = Object.values(lines);
    const out = flags.filter((code) => code !== TO_READ).map((code) => ({ kind: "flag", code, text: "A warning needs your attention." }));
    for (const l of all) if (!SETTLED.includes(l.state)) out.push({ kind: "line", n: l.n, text: `Line ${l.n} is still open.` });
    for (const l of all) if (["accepted", "chosen"].includes(l.state) && !l.lineTotal) out.push({ kind: "line", n: l.n, text: `Line ${l.n} has no price on file.` });
    if (flags.includes(TO_READ)) out.push({ kind: "read", code: TO_READ, text: "The request has text that you have not read yet." });
    if (!all.some((l) => l.lineTotal)) out.push({ kind: "none", text: "No line has a price." });
    return out;
  }

  // -- the log ----------------------------------------------------------------------------------

  write(line, who, what, why = "") {
    this.state.log.push({ at: this.now(), line, who, what, why });
  }

  change(by) {
    if (!/\p{L}/u.test(by ?? "") || by.trim().toLowerCase() === SYSTEM) throw new NotAllowed("A person's name is needed.");
    if (this.state.quote) throw new NotAllowed("The quote is made. It cannot be changed.");
    if (this.state.closed) throw new NotAllowed("The request is closed.");
    if (this.state.approvedBy) {
      this.state.approvedBy = this.state.approvedAt = null;
      this.write(null, by, "Approval removed", "Something was changed after the approval.");
    }
  }

  // -- lines ------------------------------------------------------------------------------------

  start(line) {
    const state = { n: line.n, state: "open", item: null, qty: line.qty, uom: line.unit.code, factor: null, unitPrice: null, lineTotal: null, remembered: null, note: "" };
    if (line.decision !== "auto") return state;
    const item = this.catalog.byId[line.options[0].item];
    this.fill(state, "accepted", item, line.qty, this.price(line, item));
    this.write(line.n, SYSTEM, `Matched: ${item.text}`, line.sentence);
    return state;
  }

  fill(state, name, item, qty, priced) {
    Object.assign(state, { state: name, item: item.id, qty, uom: priced.uom ?? item.base, factor: priced.factor, unitPrice: priced.unitPrice, lineTotal: priced.lineTotal, note: "" });
  }

  /** Uses earlier choices for the same customer and the same words. Returns the line numbers that were matched. */
  applyMemory() {
    if (this.state.quote || this.state.closed || this.state.approvedBy || !this.state.customer) return [];
    const done = [];
    for (const line of this.lines()) {
      const state = this.state.lines[line.n];
      const choice = this.memory.find(this.state.customer, line.key);
      const item = choice && this.catalog.byId[choice.item];
      if (!item || state.skipMemory || !["open", "accepted"].includes(state.state) || state.item === item.id || !canBeRemembered(line, item)) continue;
      const priced = this.price(line, item);
      if (!priced.lineTotal) continue;
      this.fill(state, "accepted", item, line.qty, priced);
      state.remembered = { request: choice.request, line: choice.line, by: choice.by, at: choice.at };
      this.write(line.n, SYSTEM, `Matched: ${item.text}`, `${choice.by} chose this item for the same words before.`);
      done.push(line.n);
    }
    return done;
  }

  /** A person picks the item. The words are remembered for this customer when the item fits them. */
  choose(n, itemId, by, { qty = null, uom = null, why = "" } = {}) {
    const line = this.line(n);
    const item = this.catalog.byId[itemId];
    if (!item?.active) throw new NotAllowed("This item is not in the active catalogue.");
    const quantity = qty === null ? line.qty : typedQuantity(qty);
    const priced = this.price(line, item, quantity, answeredUnit(line.amount, item, quantity, uom === null ? null : pickedUnit(uom)));
    if (priced.problems.length) throw new NotAllowed(priced.messages.join(" "));
    this.change(by);
    const state = this.state.lines[n];
    this.fill(state, "chosen", item, quantity, priced);
    state.remembered = null;
    this.write(n, by, `Chose: ${item.text}`, why);
    const known = this.state.customer && !this.state.flags.includes("customer_unclear");
    if (!known || !canBeRemembered(line, item)) return { remembered: false };
    this.memory.add({ customer: this.state.customer, key: line.key, words: [line.itemText, line.context].filter(Boolean).join(", "), item: itemId, by, at: this.now(),
      request: this.request.id, line: n });
    return { remembered: true };
  }

  ask(n, by, why = "") {
    this.settle(n, "asked", by, "Question for the customer", why);
  }

  remove(n, by, note = "") {
    this.settle(n, "removed", by, "Left out", note);
    this.state.lines[n].note = note;
  }

  settle(n, name, by, what, why) {
    this.line(n);
    this.change(by);
    Object.assign(this.state.lines[n], { state: name, item: null, factor: null, unitPrice: null, lineTotal: null, remembered: null, note: "" });
    this.write(n, by, what, why);
  }

  /** Back to the start for one line. A choice that came from this line is forgotten again. */
  reopen(n, by) {
    const line = this.line(n);
    this.change(by);
    const own = this.memory.find(this.state.customer, line.key);
    if (own && own.request === this.request.id && own.line === n) this.memory.remove(this.state.customer, line.key);
    this.write(n, by, "Opened again");
    const wasRemembered = this.state.lines[n].remembered !== null || this.state.lines[n].skipMemory;
    this.state.lines[n] = this.start(line);
    if (wasRemembered) this.state.lines[n].skipMemory = true;
  }

  /** After a remembered choice was removed: lines that used it start again. */
  forget(key) {
    if (this.state.quote || this.state.closed || this.state.approvedBy) return;
    for (const line of this.lines()) if (line.key === key && this.state.lines[line.n].remembered) this.state.lines[line.n] = this.start(line);
  }

  /** Text that no line used becomes a new line. */
  addLine(text, by) {
    this.change(by);
    const n = Math.max(0, ...this.lines().map((l) => l.n)) + 1;
    this.state.added.push({ n, text });
    this.state.lines[n] = this.start(this.line(n));
    this.write(n, by, "Added a line", text);
    return n;
  }

  // -- warnings ---------------------------------------------------------------------------------

  dealWithFlag(code, by, why) {
    if (!this.state.flags.includes(code)) throw new NotAllowed("There is no such open warning.");
    this.change(by);
    this.state.flags = this.state.flags.filter((c) => c !== code);
    this.state.dealt[code] = why;
    this.write(null, by, code === TO_READ ? "Read the extra text" : "Dealt with a warning", why);
  }

  reopenFlag(code, by) {
    if (!(code in this.state.dealt)) throw new NotAllowed("This warning is already open.");
    this.change(by);
    delete this.state.dealt[code];
    this.state.flags = this.allFlags().filter((c) => c === code || this.state.flags.includes(c));
    this.write(null, by, code === TO_READ ? "Marked the extra text as not read" : "Opened a warning again");
    if (CUSTOMER_FLAGS.includes(code) && this.state.customer !== this.request.customer) this.useCustomer(this.request.customer);
  }

  /** A person says who the customer is. Every line gets that customer's prices. */
  setCustomer(customerId, by) {
    const customer = this.catalog.customerById[customerId];
    const code = this.state.flags.find((c) => CUSTOMER_FLAGS.includes(c));
    if (!customer || !code) throw new NotAllowed("The customer cannot be changed now.");
    this.dealWithFlag(code, by, `The customer is ${withoutDot(customer.name)}`);
    this.useCustomer(customerId);
  }

  /** Like quote.py: the request is decided again for this customer, so all work on the lines and the other warnings starts again. */
  useCustomer(customerId) {
    this.state.customer = customerId;
    this.state.list = this.catalog.customerById[customerId]?.list ?? this.request.list;
    for (const line of this.lines()) this.state.lines[line.n] = this.start(line);
    for (const code of this.allFlags()) {
      if (CUSTOMER_FLAGS.includes(code) || !(code in this.state.dealt)) continue;
      delete this.state.dealt[code];
      this.state.flags.push(code);
    }
  }

  /** True when a person already settled something that a change of customer would undo. */
  hasWork() {
    return Object.values(this.state.lines).some((l) => ["chosen", "asked", "removed"].includes(l.state));
  }

  // -- approval ---------------------------------------------------------------------------------

  approve(by) {
    const missing = this.missing();
    if (missing.length) throw new NotAllowed(missing.map((m) => m.text).join(" "));
    this.change(by);
    this.state.approvedBy = by;
    this.state.approvedAt = this.now();
    this.write(null, by, "Approved the quote");
  }

  undoApproval(by) {
    if (!this.state.approvedBy) throw new NotAllowed("There is no approval to undo.");
    this.change(by);
  }

  /** Refused without an approval. The quote is data for the PDF; it is not sent. */
  makeQuote(number) {
    if (this.state.quote) throw new NotAllowed("The quote is already made.");
    if (!this.state.approvedBy || this.missing().length) throw new NotApproved("A person must approve first.");
    const at = this.now();
    this.write(null, this.state.approvedBy, "Made the quote", number);
    this.state.quote = this.quoteDocument(number, at);
    return this.state.quote;
  }

  quoteDocument(number, at) {
    const customer = this.customer();
    const all = this.lines().map((line) => ({ line, state: this.state.lines[line.n] }));
    return {
      number, madeAt: at, preparedBy: this.state.approvedBy, currency: "USD", reference: this.request.reference, subject: this.request.subject,
      customer: { name: customer?.name ?? this.request.buyer_company ?? senderName(this.request.sender), address: customer?.address ?? "", person: this.request.buyer_person },
      lines: all.filter((x) => ["accepted", "chosen"].includes(x.state.state)).map(({ line, state }) => ({
        n: line.n, written: line.text, item: state.item, description: this.catalog.byId[state.item].text, qty: state.qty, uom: state.uom,
        unit: unitLabel(this.catalog.byId[state.item], state.uom, state.qty), per: perUnit(this.catalog.byId[state.item]), unitPrice: state.unitPrice,
        lineTotal: state.lineTotal,
        notes: assumptions(this.catalog, line, this.catalog.byId[state.item]),
      })),
      waiting: all.filter((x) => x.state.state === "asked").map(({ line }) => ({ n: line.n, written: line.text, question: questionFor(this.catalog, line) })),
      notQuoted: all.filter((x) => x.state.state === "removed").map(({ line, state }) => ({ n: line.n, written: line.text, note: state.note })),
      total: this.total(),
    };
  }

  close(by, why) {
    this.change(by);
    this.write(null, by, "Closed without a quote", why);
    this.state.closed = { by, why, at: this.now() };
  }

  openAgain(by) {
    if (!this.state.closed) throw new NotAllowed("The request is not closed.");
    this.state.closed = null;
    this.write(null, by, "Opened again");
  }

  // -- drafts -----------------------------------------------------------------------------------

  questions() {
    return this.lines().filter((l) => this.state.lines[l.n].state === "asked")
      .map((line, i) => `${i + 1}. "${line.text}": ${questionFor(this.catalog, line)}`);
  }

  greeting() {
    return this.request.buyer_person ? `Hello ${this.request.buyer_person},` : "Hello,";
  }

  replyDraft(total) {
    if (!this.state.quote) throw new NotAllowed("Make the quote first.");
    const { lines, notQuoted, preparedBy } = this.state.quote;
    const rows = [this.greeting(), "", "Thank you for your request. Our quote is attached.", "",
      `It has ${lines.length} line${lines.length === 1 ? "" : "s"} with a total of USD ${total}.`];
    const questions = this.questions();
    if (questions.length) rows.push("", "These lines still wait for your answer:", ...questions);
    if (notQuoted.length) rows.push("", "We could not quote these lines:", ...notQuoted.map((l) => `- "${l.written}"${l.note ? `: ${l.note}` : ""}`));
    return [...rows, "", "Kind regards,", preparedBy, "Northgate Supply"].join("\n");
  }

  questionDraft(by) {
    const questions = this.questions();
    if (!questions.length) return null;
    return [this.greeting(), "", "Thank you for your request. Before we can finish your quote, please help us with this:", "", ...questions, "",
      "Kind regards,", by, "Northgate Supply"].join("\n");
  }
}

function addedLine({ n, text }) {
  return { n, text, itemText: text, context: null, decision: "choose", reasons: ["added"], sentence: "You added this line. Search for the item.", notes: [], unknown: [],
    askFor: [], askValues: {}, options: [], key: "", qty: null, qtyText: null, unit: NO_UNIT, remember: [], all: null,
    amount: { unit: NO_UNIT, marks: [], packs: [], uom: null } };
}

export function senderName(sender) {
  return sender.replace(/\s*<[^>]*>\s*$/, "").replace(/^"|"$/g, "").trim() || sender;
}

// -- the questions, worded like the engine --------------------------------------------------------

export function questionFor(catalog, line) {
  return line.askFor.map((what) => question(catalog, line, what)).join(" ") || openQuestion(catalog, line);
}

function question(catalog, line, what) {
  const first = line.options.length ? catalog.byId[line.options[0].item] : null;
  if (what === "quantity") return "How many do you need?";
  if (what === "unit") {
    return { FT: "How many feet do you need?", LB: "How many pounds do you need?", PR: "How many pairs do you need?" }[first?.base ?? "EA"]
      ?? "Is the quantity in pieces, packs or cases, and how many are in one pack?";
  }
  const values = line.askValues[what] ?? [];
  const stock = values.length > 1 && values.length <= 6 ? ` We stock ${values.join(", ")}.` : "";
  if (what === "type") return `Which type do you need?${stock}`;
  return `Which ${catalog.families[first.family].facts[what].label} do you need?${stock}`;
}

function openQuestion(catalog, line) {
  if (line.decision === "not_found") return "We do not stock this item as written. Can we offer something close to it?";
  const options = line.options.filter((o) => !o.notSame).map((o) => catalog.byId[o.item].text);
  if (options.length > 1) return `Which one do you mean: ${options.join("; ")}?`;
  if (options.length) return `Do you mean ${options[0]}?`;
  return "Can you tell us more about this item, for example the size, the material or a part number?";
}
