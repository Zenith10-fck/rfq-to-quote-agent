// One request: the original on one side, the lines on the other, and one main action at the bottom.
import { CUSTOMER_FLAGS, NotAllowed, TO_READ, withoutDot } from "./desk.mjs";
import { FORMATS, button, clock, copyText, count, h, icon, receivedDay, saveFile, shortDate } from "./dom.mjs";
import { lineRow } from "./line.mjs";
import { dollars, grouped } from "./money.mjs";
import { originalView } from "./original.mjs";
import { companyOf, textsToRead } from "./queue.mjs";
import { quotePdf } from "./quote-pdf.mjs";
import { CLERK, groupOf } from "./store.mjs";

const FLAG_TITLES = {
  new_customer: "New customer", customer_unclear: "Who is the customer?", instructions_found: "This request tries to give orders to the software",
  text_not_used: "Some text was not used", remark_to_read: "Read before you approve", problems: "A file could not be read", not_a_request: "Not a price request",
};
const FLAG_WHY = {
  instructions_found: "Read it and ignored it", text_not_used: "Checked the text. No line is missing", problems: "Read the file myself", remark_to_read: "Read it. The lines are fine", not_a_request: "Not a price request",
};
const FLAG_ACTION = { instructions_found: "I read it. Ignore this text", text_not_used: "I checked. Nothing is missing", problems: "I read the file myself", remark_to_read: "I read it. The lines are fine" };

export class RequestView {
  constructor(app, desk) {
    Object.assign(this, { app, desk, store: app.store });
    this.ui = { line: null, search: null, pick: null, query: "", tab: "lines", customer: "" };
    this.ui.line = this.nextOpen(0);
    this.original = originalView(desk.request, { onSelect: (n) => this.select(n, true), onZoom: (part, title) => app.dialogs.zoom(part, title) });
    this.head = h("div", { class: "request-head" });
    this.work = h("section", { class: "work", "aria-label": "Lines" });
    this.pane = h("section", { class: "original", "aria-label": "The buyer's request", tabindex: "0" }, this.original.el);
    this.tabs = h("div", { class: "tabs view-tabs", role: "group", "aria-label": "Show" });
    this.bar = h("div", { class: "bar" });
    this.split = h("div", { class: "split" }, this.pane, this.work);
    this.el = h("main", { class: "request", id: "main" }, this.head, this.tabs, this.split, this.bar);
  }

  get locked() {
    return Boolean(this.desk.state.quote || this.desk.state.closed);
  }

  requestOf(id) {
    return this.store.desk(id)?.request ?? null;
  }

  nextOpen(after) {
    const open = this.desk.lines().filter((l) => this.desk.state.lines[l.n].state === "open").map((l) => l.n);
    return open.find((n) => n > after) ?? open[0] ?? null;
  }

  // -- what a person can do ---------------------------------------------------------------------

  /** Runs an action. A refused action says why, and nothing changes. */
  act(action, message, focus) {
    const wasApproved = Boolean(this.desk.state.approvedBy);
    let extra = "";
    try {
      extra = action() ?? "";
    } catch (e) {
      if (!(e instanceof NotAllowed)) throw e;
      this.app.say(e.message);
      return;
    }
    const spread = this.store.spread();
    const here = spread.find((x) => x.desk === this.desk)?.lines.length ?? 0;
    const places = [here > 0 && `${count(here, "other line")} here`, ...spread.filter((x) => x.desk !== this.desk).map((x) => `"${x.desk.request.subject}"`)].filter(Boolean);
    this.store.save();
    const unapproved = wasApproved && !this.desk.state.approvedBy && !this.locked ? " The approval was removed." : "";
    this.app.say(`${message}${extra}${places.length ? ` Also matched: ${places.join(", ")}.` : ""}${unapproved}`);
    this.app.render(typeof focus === "function" ? focus() : focus);
  }

  /** After a line is settled: the next open line, or the main button when nothing is open. */
  moveOn(n) {
    Object.assign(this.ui, { search: null, pick: null, query: "", line: this.nextOpen(n) });
    return this.ui.line === null ? (this.desk.state.flags.length ? "flag-0" : "bar-main") : `line-${this.ui.line}`;
  }

  select(n, focus = false) {
    Object.assign(this.ui, { line: n, search: null, pick: null, query: "" });
    if (focus) this.ui.tab = "lines";
    this.app.render(focus ? `line-${n}` : undefined);
  }

  openSearch(n) {
    Object.assign(this.ui, { line: n, search: n, pick: null, query: "" });
    this.app.render(`find-${n}`);
  }

  openPick(n, item) {
    Object.assign(this.ui, { line: n, search: null, pick: { n, item } });
    this.app.render(`qty-${n}`);
  }

  closeTool(n) {
    Object.assign(this.ui, { search: null, pick: null, query: "" });
    this.app.render(`line-${n}`);
  }

  pick(n, itemId) {
    const line = this.desk.line(n);
    if (this.desk.price(line, this.desk.catalog.byId[itemId]).problems.length) return this.openPick(n, itemId);
    return this.choose(n, itemId);
  }

  choose(n, itemId, how = {}) {
    this.act(() => (this.desk.choose(n, itemId, CLERK, how).remembered ? ` Remembered for ${withoutDot(this.desk.customer().name)}.` : ""),
      `Line ${n}: ${this.desk.catalog.byId[itemId]?.text}.`, () => this.moveOn(n));
  }

  ask(n) {
    this.act(() => this.desk.ask(n, CLERK), `Line ${n}: the question is in the email draft.`, () => this.moveOn(n));
  }

  leaveOut(n, note) {
    this.act(() => this.desk.remove(n, CLERK, note), `Line ${n} is left out. The quote will say so.`, () => this.moveOn(n));
  }

  reopen(n) {
    this.act(() => { this.desk.reopen(n, CLERK); Object.assign(this.ui, { line: n, search: null, pick: null }); }, `Line ${n} is open again.`, `line-${n}`);
  }

  settleFlag(code) {
    this.act(() => this.desk.dealWithFlag(code, CLERK, code === "new_customer" ? "Standard prices for a new customer" : code === "customer_unclear" ? "Standard prices, customer not decided" : FLAG_WHY[code]),
      "Noted.", () => this.afterFlag());
  }

  afterFlag() {
    const warnings = this.desk.state.flags.some((c) => c !== TO_READ);
    return warnings || (!this.ui.line && this.desk.state.flags.length) ? "flag-0" : this.ui.line ? `line-${this.ui.line}` : "bar-main";
  }

  setCustomer(id) {
    const again = this.desk.hasWork() ? " The lines start again." : "";
    this.act(() => { this.desk.setCustomer(id, CLERK); this.ui.line = this.nextOpen(0); }, `The prices of ${this.store.catalog.customerById[id].name} are used now.${again}`, () => this.afterFlag());
  }

  addLine(text) {
    this.act(() => { this.ui.line = this.desk.addLine(text, CLERK); this.desk.dealWithFlag("text_not_used", CLERK, "Added as a line"); }, "Added as a new line. Search for the item.", () => `find-${this.ui.line}`);
  }

  goToOpen() {
    const first = this.desk.missing()[0];
    this.ui.tab = "lines";
    if (first?.kind === "flag" || first?.kind === "read") return this.app.render("flag-0");
    if (first?.kind === "line") return this.select(first.n, true);
    return undefined;
  }

  approve() {
    this.act(() => this.desk.approve(CLERK), "Approved. You can still undo this until the quote is made.", "bar-main");
  }

  makeQuote() {
    this.act(() => { this.desk.makeQuote(this.store.quoteNumber(this.desk)); this.ui.line = null; }, "The quote is made. Nothing was sent.", "download");
    if (this.desk.state.quote) this.download();
  }

  download() {
    const { quote } = this.desk.state;
    saveFile(quotePdf(quote), `Northgate-quote-${quote.number}.pdf`, "application/pdf");
  }

  close(why) {
    this.act(() => this.desk.close(CLERK, why), "Closed without a quote.", "bar-main");
  }

  // -- drawing ----------------------------------------------------------------------------------

  draw() {
    const { desk, ui } = this;
    this.head.replaceChildren(...this.headParts());
    this.tabs.replaceChildren(...[["lines", `Lines (${desk.lines().length})`], ["original", "Original request"]].map(([id, label]) =>
      h("button", { type: "button", class: "tab", "aria-pressed": String(ui.tab === id), "data-focus": `view-${id}`, onclick: () => { ui.tab = id; this.app.render(`view-${id}`); } }, label)));
    this.split.dataset.tab = ui.tab;
    const lines = desk.lines();
    this.work.replaceChildren(...[
      desk.state.quote && this.madePanel(),
      desk.state.closed && h("div", { class: "notice" }, icon("dash"), h("div", {}, h("h2", {}, "Closed without a quote"), h("p", {}, `${desk.state.closed.by}, ${shortDate(desk.state.closed.at)} at ${clock(desk.state.closed.at)}. ${desk.state.closed.why}.`))),
      !desk.state.closed && desk.request.error && this.errorPanel(),
      !desk.state.closed && desk.request.status === "not_a_request" && h("div", { class: "notice" }, icon("email"), h("div", {}, h("h2", {}, "This email does not ask for a price"), h("p", {}, "No lines were made from it. Close it here and answer it in your mail program."))),
      this.flagList(),
      lines.length > 0 && h("div", { class: "line-head", "aria-hidden": "true" }, ["", "Buyer's words and our item", "Quantity", "Unit price", "Total", "State"].map((t) => h("span", {}, t))),
      lines.length > 0 && h("ol", { class: "lines", onkeydown: (e) => this.arrows(e) }, lines.map((l) => lineRow(this, l))),
      !desk.state.quote && this.drafts(),
    ].filter(Boolean));
    this.bar.replaceChildren(...this.barParts());
    this.original.select(ui.line);
    document.documentElement.style.setProperty("--bar", `${this.bar.offsetHeight}px`);
  }

  headParts() {
    const { request, state } = this.desk;
    const company = companyOf(this.desk);
    const next = this.store.inGroup("needs").find((d) => d !== this.desk);
    const list = this.desk.customer() ? `Price list ${state.list.replace(/^PL-/, "")}` : "Standard prices";
    const facts = [request.buyer_person, request.received && `Received ${receivedDay(request.received)}`, request.reply_by && `Reply by: ${request.reply_by}`, request.reference && `Reference ${request.reference}`, request.lines.length > 0 && list].filter(Boolean);
    return [h("nav", { class: "crumbs", "aria-label": "Requests" }, h("a", { href: "#/", class: "button plain", "data-focus": "back" }, icon("back"), h("span", {}, "All requests")),
      next && h("a", { href: `#/request/${encodeURIComponent(next.request.id)}`, class: "button plain", "data-focus": "next" }, h("span", {}, "Next open request"), icon("next"))),
    h("h1", { tabindex: "-1", "data-focus": "title" }, company),
    h("p", { class: "request-facts" }, h("strong", {}, request.subject || "No subject"), h("span", {}, icon(request.format), FORMATS[request.format]), facts.map((f) => h("span", {}, f))),
    request.notes.length > 0 && h("p", { class: "request-note" }, icon("alert"), request.notes.join(" "))].filter(Boolean);
  }

  errorPanel() {
    return h("div", { class: "notice bad" }, icon("alert"), h("div", {}, h("h2", {}, "This request could not be read"), h("p", {}, this.desk.request.error),
      h("p", {}, "Open the email in your mail program and make the quote by hand.")));
  }

  flagList() {
    const { desk } = this;
    if (desk.request.status === "error" || desk.request.status === "not_a_request" || this.locked) return null;
    const all = [...desk.request.flags, ...(desk.request.problems.length ? [{ code: "problems", quote: null, sentence: desk.request.problems.join(" ") }] : [])];
    all.sort((a, b) => (a.code === TO_READ) - (b.code === TO_READ));   // warnings first, the small one last
    let at = -1;
    return all.length ? h("ul", { class: "flags" }, all.map((flag) => {
      const open = desk.state.flags.includes(flag.code);
      if (!open) {
        return h("li", { class: "flag done" }, icon("check"), h("p", {}, h("strong", {}, flag.code === TO_READ ? "Extra text" : FLAG_TITLES[flag.code]), ` ${desk.state.dealt[flag.code]}`),
          button("Undo", () => this.act(() => desk.reopenFlag(flag.code, CLERK), flag.code === TO_READ ? "The text is marked as not read." : "The warning is open again.", "flag-0"), { kind: "small", icon: "undo", focus: `unflag-${flag.code}`, "aria-label": `Undo: ${FLAG_TITLES[flag.code]}` }));
      }
      at += 1;
      if (flag.code === TO_READ) return this.toRead(flag, `flag-${at}`);
      return h("li", { class: "flag" }, icon("alert"), h("div", {}, h("h2", {}, FLAG_TITLES[flag.code]), h("p", {}, flag.sentence), flag.quote && h("blockquote", {}, flag.quote), this.flagActions(flag, `flag-${at}`)));
    })) : null;
  }

  /** Text outside the lines that the rules could not place. Common and usually harmless, so it stays calm. */
  toRead(flag, focus) {
    return h("li", { class: "flag to-read" }, icon("email"), h("div", {}, h("h2", {}, FLAG_TITLES[flag.code]),
      h("p", {}, flag.quotes.length === 1 ? "The buyer also wrote this. Check that the lines agree with it. If not, open the line and change it."
        : "The buyer also wrote these texts. Check that the lines agree with them. If not, open the line and change it."),
      h("ul", { class: "quotes" }, flag.quotes.map((q) => h("li", {}, q))),
      h("div", { class: "flag-actions" }, button(FLAG_ACTION[flag.code], () => this.settleFlag(flag.code), { icon: "check", focus }))));
  }

  flagActions(flag, focus) {
    if (CUSTOMER_FLAGS.includes(flag.code)) return this.customerActions(flag, focus);
    const maybeLine = flag.code === "text_not_used";                // the unused text names a product, so a missed line is likely
    return h("div", { class: "flag-actions" }, maybeLine && button("Add it as a line", () => this.addLine(flag.quote), { kind: "main", focus }),
      button(FLAG_ACTION[flag.code], () => this.settleFlag(flag.code), { kind: maybeLine ? "plain" : "main", icon: "check", focus: maybeLine ? "flag-checked" : focus }));
  }

  customerActions(flag, focus) {
    const { catalog } = this.store;
    const possible = this.desk.request.possible.map((id) => catalog.customerById[id]);
    const others = catalog.customers.filter((c) => !possible.includes(c)).sort((a, b) => a.name.localeCompare(b.name));
    const select = h("select", { id: "customer", "data-focus": "customer" }, h("option", { value: "" }, "Pick a customer"), others.map((c) => h("option", { value: c.id }, c.name)));
    const use = button("Use this customer", () => (select.value ? this.setCustomer(select.value) : (this.app.say("Pick a customer from the list first."), select.focus())), { focus: "use-customer" });
    const why = (c) => (this.desk.request.sender.toLowerCase().includes(`@${c.domain}`) ? "from the email address" : "from the company name");
    return h("div", { class: "flag-customer" },
      possible.length > 0 && h("div", { class: "flag-actions" }, possible.map((c, i) => h("button", { type: "button", class: "button choice", "data-focus": i ? `customer-${c.id}` : focus, onclick: () => this.setCustomer(c.id) }, h("span", {}, c.name, h("small", {}, why(c)))))),
      flag.code === "new_customer" && h("div", { class: "flag-actions" }, button("Quote with standard prices", () => this.settleFlag(flag.code), { kind: "main", focus })),
      h("div", { class: "field-row" }, h("span", { class: "field grow" }, h("label", { for: "customer" }, possible.length ? "Or another customer" : "Or pick an existing customer"), select), use),
      possible.length > 0 && button("Not a known customer. Use standard prices", () => this.settleFlag(flag.code), { kind: "link", focus: "flag-standard" }));
  }

  draftBox(id, title, text) {
    const area = h("textarea", { id, readOnly: true, rows: String(Math.min(18, text.split("\n").length + 1)), value: text, "data-focus": id });
    return h("div", { class: "draft" }, h("div", { class: "draft-head" }, h("label", { for: id }, title), button("Copy", async (e) => {
      const done = await copyText(area);
      e.target.closest("button")?.focus();
      this.app.say(done ? `${title}: copied.` : "The browser did not allow copying. The text is selected, press Ctrl+C.");
    }, { icon: "copy", focus: `copy-${id}`, "aria-label": `Copy the ${title.toLowerCase()}` })), area);
  }

  log() {
    const entries = [...this.desk.state.log];
    return h("div", { class: "log" }, h("table", {}, h("thead", {}, h("tr", {}, ["Time", "Line", "Who", "What", "Why"].map((t) => h("th", { scope: "col" }, t)))),
      h("tbody", {}, entries.map((e) => h("tr", {}, h("td", {}, `${shortDate(e.at)}, ${clock(e.at)}`), h("td", {}, e.line === null ? "" : String(e.line)), h("td", {}, e.who === "system" ? "Matching rules" : e.who), h("td", {}, e.what), h("td", {}, e.why))))));
  }

  fold(id, title, content) {
    return h("details", { class: "fold", open: this.ui[id] || null, ontoggle: (e) => { this.ui[id] = e.target.open; } }, h("summary", { "data-focus": `fold-${id}` }, icon("down"), title), content);
  }

  drafts() {
    const { desk } = this;
    if (desk.request.status === "not_a_request" || desk.request.status === "error") return null;
    const questions = desk.questions().length;
    return h("div", { class: "folds" }, questions > 0 && this.fold("mail", `Question email (${count(questions, "question")})`, this.draftBox("question-draft", "Question email", desk.questionDraft(CLERK))),
      this.fold("history", "Decision log: who decided what, when and why", this.log()));
  }

  madePanel() {
    const { desk } = this;
    const { quote } = desk.state;
    const question = desk.questionDraft(quote.preparedBy);
    return h("div", { class: "made" }, h("h2", {}, `Quote ${quote.number} is made`),
      h("p", {}, `Approved by ${quote.preparedBy}. ${count(quote.lines.length, "line")}, total ${dollars(quote.total)}. Drafts only: nothing was sent.`),
      button("Download the quote PDF", () => { this.download(); this.app.say("The PDF is downloaded."); }, { kind: "main large", icon: "download", focus: "download" }),
      this.draftBox("reply-draft", "Reply email", desk.replyDraft(grouped(quote.total))), question && this.draftBox("question-draft", "Question email", question),
      h("div", { class: "folds" }, this.fold("history", "Decision log: who decided what, when and why", this.log())));
  }

  barParts() {
    const { desk } = this;
    const { state, request } = desk;
    const main = (text, action, name) => button(text, action, { kind: "main large", icon: name, focus: "bar-main" });
    const text = (strong, soft) => h("p", { class: "bar-text" }, h("strong", {}, strong), soft && h("span", {}, soft));
    if (state.closed) return [text("Closed", "Nothing was sent"), button("Open it again", () => this.act(() => desk.openAgain(CLERK), "The request is open again.", "bar-main"), { icon: "undo", focus: "bar-main" })];
    if (request.status === "not_a_request") return [text("Not a price request"), main("Close it", () => this.close("It asks for no price"), "check")];
    if (request.status === "error") return [text("No lines"), main("I handle it by hand. Close it", () => this.close("Handled by hand"), "check")];
    if (state.quote) {
      const next = this.store.inGroup("needs")[0];
      return [text(`Quote ${state.quote.number}`, "Drafts only, nothing sent"), next ? h("a", { class: "button large", href: `#/request/${encodeURIComponent(next.request.id)}`, "data-focus": "bar-main" }, h("span", {}, "Next open request"), icon("next"))
        : h("a", { class: "button large", href: "#/", "data-focus": "bar-main" }, h("span", {}, "Back to all requests"))];
    }
    const priced = Object.values(state.lines).filter((l) => l.lineTotal).length;
    const sum = text(dollars(desk.total()), `${priced} of ${count(desk.lines().length, "line")} priced`);
    if (state.approvedBy) return [sum, h("span", { class: "bar-note" }, icon("check"), `Approved by ${state.approvedBy} at ${clock(state.approvedAt)}`),
      button("Undo approval", () => this.act(() => desk.undoApproval(CLERK), "The approval is undone.", "bar-main"), { icon: "undo", focus: "undo-approval" }), main("Make quote", () => this.makeQuote(), "download")];
    const missing = desk.missing();
    if (!missing.length) return [sum, main("Approve quote", () => this.approve(), "check")];
    if (groupOf(desk) === "waiting") return [text("Waiting for the customer", "No line has a price yet"), main("Copy the question email", async () => {
      this.ui.mail = true;
      this.app.render("question-draft");
      const done = await copyText(document.getElementById("question-draft"));
      this.app.say(done ? "Question email: copied. Nothing was sent." : "The text is selected, press Ctrl+C.");
    }, "copy")];
    const open = missing.filter((m) => m.kind !== "none");
    if (!open.length) return [text("Nothing to quote", "Every line is left out"), main("Close without a quote", () => this.close("Every line was left out"), "check")];
    const flags = open.filter((m) => m.kind === "flag").length;
    const lines = open.filter((m) => m.kind === "line").length;
    const notes = textsToRead(desk);
    if (!flags && !lines) return [sum, button(`${count(notes, "note")} to read before you approve`, () => this.goToOpen(), { kind: "large", icon: "next", focus: "bar-main" })];
    const parts = [flags && count(flags, "warning"), lines && count(lines, "line"), notes && count(notes, "note")].filter(Boolean);
    const what = parts.length > 1 ? `${parts.slice(0, -1).join(", ")} and ${parts.at(-1)}` : parts[0];
    // Only a jump, not the main action: the work is in the open line.
    return [sum, button(`${what} still open. Go to ${open[0].kind === "flag" ? "the warning" : `line\u00a0${open[0].n}`}`, () => this.goToOpen(), { kind: "large", icon: "next", focus: "bar-main" })];
  }

  // -- keyboard ---------------------------------------------------------------------------------

  arrows(event) {
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    if (!event.target.classList.contains("line-row")) return;
    const rows = [...this.work.querySelectorAll(".line-row")];
    const to = rows[rows.indexOf(event.target) + (event.key === "ArrowDown" ? 1 : -1)];
    if (to) {
      event.preventDefault();
      to.focus();
    }
  }

  /** The keys 1, 2 and 3 choose an option of the open line. */
  key(event) {
    if (!["1", "2", "3"].includes(event.key) || event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.target.closest?.("input, select, textarea, dialog") || document.querySelector("dialog[open]")) return;
    const choice = this.work.querySelector(`.line-panel [aria-keyshortcuts="${event.key}"]`);
    if (choice) {
      event.preventDefault();
      choice.click();
    }
  }
}
