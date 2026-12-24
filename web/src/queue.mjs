// The first screen: which requests need a person now.
import { TO_READ, senderName } from "./desk.mjs";
import { FORMATS, button, count, h, icon, receivedDay } from "./dom.mjs";
import { dollars } from "./money.mjs";
import { GROUPS, groupOf } from "./store.mjs";

/** "2 lines to choose, 1 question" */
export function waitingWords(desk) {
  const { request, state } = desk;
  if (state.closed) return "Closed without a quote";
  if (state.quote) return `${dollars(state.quote.total)}, made by ${state.quote.preparedBy}`;
  if (request.status === "not_a_request") return "Not a price request";
  if (request.status === "error") return "Could not be read";
  const open = desk.lines().filter((l) => state.lines[l.n].state === "open");
  const of = (decision) => open.filter((l) => l.decision === decision).length;
  const asked = Object.values(state.lines).filter((l) => l.state === "asked").length;
  const warnings = state.flags.filter((c) => c !== TO_READ).length;
  const parts = [warnings && count(warnings, "warning"), of("choose") && `${count(of("choose"), "line")} to choose`, of("ask") && `${count(of("ask"), "detail")} missing`,
    of("not_found") && `${of("not_found")} not in catalogue`, textsToRead(desk) && `${count(textsToRead(desk), "note")} to read`].filter(Boolean);
  if (parts.length) return parts.join(", ");
  if (state.approvedBy) return "Approved. The quote can be made";
  if (groupOf(desk) === "waiting") return `${count(asked, "question")} for the customer`;
  if (groupOf(desk) === "needs") return "No line has a price";
  return `All ${count(request.lines.length, "line")} settled, ${dollars(desk.total())}`;
}

/** Open texts outside the lines that a person still has to read. */
export function textsToRead(desk) {
  return desk.state.flags.includes(TO_READ) ? desk.request.flags.find((f) => f.code === TO_READ).quotes.length : 0;
}

export function companyOf(desk) {
  return desk.customer()?.name ?? desk.request.buyer_company ?? senderName(desk.request.sender);
}

function strip(desk) {
  const lines = desk.lines();
  if (!lines.length) return null;
  const settled = lines.filter((l) => desk.state.lines[l.n].state !== "open").length;
  return h("span", { class: "strip", role: "img", "aria-label": `${settled} of ${count(lines.length, "line")} settled` },
    lines.length <= 30 ? lines.map((l) => h("i", { class: desk.state.lines[l.n].state === "open" ? "open" : "" })) : h("i", { class: "part", style: { width: `${Math.round((settled / lines.length) * 100)}%` } }));
}

function row(desk) {
  const { request } = desk;
  const company = companyOf(desk);
  const person = request.buyer_person ?? senderName(request.sender);
  return h("li", {}, h("a", { class: "request-row", href: `#/request/${encodeURIComponent(request.id)}`, "data-focus": `request-${request.id}` },
    h("span", { class: "cell-from" }, h("strong", {}, company), person !== company && h("span", {}, person)),
    h("span", { class: "cell-subject" }, h("span", { class: "subject" }, request.subject || "No subject"),
      h("span", { class: "format" }, icon(request.format), FORMATS[request.format], request.lines.length ? `, ${count(desk.lines().length, "line")}` : "")),
    h("span", { class: "cell-waiting" }, h("span", { class: "waiting-words" }, waitingWords(desk)), strip(desk)),
    h("span", { class: "cell-date" }, h("span", {}, receivedDay(request.received)), request.reply_by && h("span", { class: "reply" }, `Reply by: ${request.reply_by}`))));
}

const EMPTY = {
  needs: ["Nothing needs you now", "New requests show up here when a person has to decide something."],
  ready: ["Nothing to approve yet", "A request moves here when every line and every warning is settled."],
  waiting: ["No open questions", "Requests that only wait for the customer's answer are listed here."],
  made: ["No quotes yet", "Open a request, settle its lines and approve it. The finished quote is listed here."],
  none: ["Nothing here", "Emails that ask for no price are listed here."],
};

export function queueView(app) {
  const { store, ui } = app;
  const groups = GROUPS.map((g) => ({ ...g, desks: store.inGroup(g.id) }));
  const needs = groups[0].desks;
  const tab = groups.find((g) => g.id === ui.tab);
  const matches = (desk) => {
    const wanted = ui.filter.trim().toLowerCase();
    return !wanted || [companyOf(desk), desk.request.sender, desk.request.subject, desk.request.reference ?? "", ...desk.lines().map((l) => l.text)].join("\n").toLowerCase().includes(wanted);
  };
  const list = h("div", { class: "queue-list" });
  const draw = () => {
    const desks = tab.desks.filter(matches);
    const elsewhere = ui.filter.trim() ? groups.filter((g) => g !== tab).map((g) => ({ ...g, found: g.desks.filter(matches).length })).filter((g) => g.found) : [];
    list.replaceChildren(desks.length ? h("ul", { class: "requests" }, desks.map(row))
      : h("div", { class: "empty" }, h("h2", {}, !store.desks.length ? "No requests yet" : ui.filter.trim() ? "No request matches" : EMPTY[tab.id][0]),
        h("p", {}, !store.desks.length ? "When a customer asks for prices, the request is listed here." : ui.filter.trim() ? `Nothing in "${tab.label}" has "${ui.filter.trim()}".` : EMPTY[tab.id][1]),
        ui.filter.trim() && button("Clear the search", () => { ui.filter = ""; app.render("filter"); }),
        !ui.filter.trim() && tab.id !== "needs" && needs.length > 0 && button("Show what needs you", () => { ui.tab = "needs"; app.render("tab-needs"); })));
    if (elsewhere.length) list.append(h("p", { class: "elsewhere" }, "Also found in ", elsewhere.map((g, i) => [i > 0 && ", ", button(`${g.label} (${g.found})`, () => { ui.tab = g.id; app.render(`tab-${g.id}`); }, { kind: "link" })])));
  };
  const search = h("input", { type: "search", id: "filter", value: ui.filter, autocomplete: "off", placeholder: "Company, subject or item", "data-focus": "filter" });
  search.addEventListener("input", () => { ui.filter = search.value; draw(); });
  draw();
  return h("main", { class: "queue", id: "main" },
    h("div", { class: "queue-head" }, h("div", {}, h("h1", { tabindex: "-1", "data-focus": "title" }, needs.length ? `${count(needs.length, "request needs", "requests need")} you` : "Nothing needs you now"),
      h("p", {}, needs.length ? "Oldest first. The clear lines are already matched. You decide the rest." : store.desks.length ? "Every request is settled." : "The queue is empty.")),
    needs.length > 0 && h("a", { class: "button main large", href: `#/request/${encodeURIComponent(needs[0].request.id)}`, "data-focus": "start" }, h("span", {}, "Start with the oldest"), icon("next"))),
    h("div", { class: "queue-tools" },
      h("div", { class: "tabs", role: "group", "aria-label": "Show" }, groups.filter((g) => g.id !== "waiting" || g.desks.length || ui.tab === "waiting").map((g) => h("button", { type: "button", class: "tab", "aria-pressed": String(g === tab), "data-focus": `tab-${g.id}`,
        onclick: () => { ui.tab = g.id; app.render(`tab-${g.id}`); } }, g.label, " ", h("span", { class: "tab-count" }, String(g.desks.length))))),
      h("div", { class: "search-field" }, h("label", { class: "sr", for: "filter" }, "Search requests"), icon("search"), search)),
    list);
}
