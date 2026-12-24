// Runs the page's own rules in node, so the tests can compare them with the Python engine.
//   node web/parity.mjs <job.json>    the answer is JSON on stdout
import { readFileSync } from "node:fs";
import { Desk, Memory, openCatalog } from "./src/desk.mjs";
import { sum } from "./src/money.mjs";
import { priceLine, typedQuantity } from "./src/pricing.mjs";

const job = JSON.parse(readFileSync(process.argv[2], "utf8"));
const catalog = openCatalog(job.catalog);
const clock = () => "2026-12-24T10:00:00.000Z";

function attempt(action) {
  try {
    action();
    return null;
  } catch (e) {
    return e.constructor.name;
  }
}

const jobs = {
  prices: () => job.items.flatMap((id) => job.units.flatMap(([code, text, size, fromItem, also]) => job.quantities.flatMap((qty) => job.lists.map((list) => {
    const p = priceLine(catalog, catalog.byId[id], list, qty, qty, { code, text, size, fromItem, also });
    return [p.uom, p.factor, p.unitPrice, p.lineTotal, p.problems.join(), p.messages.join(" ")];
  })))),
  sums: () => job.sums.map(sum),
  quantities: () => job.texts.map(typedQuantity),
  /** Every option of every line, priced by the page. */
  options: () => job.requests.map((request) => {
    const desk = new Desk(catalog, request, { now: clock });
    return request.lines.map((line) => line.options.map((o) => {
      const p = desk.price(line, catalog.byId[o.item]);
      return [p.unitPrice, p.lineTotal, p.factor, p.problems];
    }));
  }),
  /** Settles a request with a fixed plan and tries every shortcut around the approval on the way. */
  desks: () => job.requests.map((request, i) => {
    const desk = new Desk(catalog, request, { now: clock });
    const early = [attempt(() => desk.makeQuote("Q-1")), attempt(() => { desk.state.approvedBy = "Rina"; if (desk.missing().length) desk.makeQuote("Q-1"); else throw new Error("nothing open"); })];
    desk.state.approvedBy = null;
    const errors = job.plans[i].map(([n, what, item]) => attempt(() => (what === "choose" ? desk.choose(n, item, "Rina") : what === "ask" ? desk.ask(n, "Rina") : desk.remove(n, "Rina"))));
    for (const code of [...desk.state.flags]) desk.dealWithFlag(code, "Rina", "ok");
    const nobody = attempt(() => desk.approve(""));
    const approve = attempt(() => desk.approve("Rina"));
    const before = approve ? null : attempt(() => { const copy = new Desk(catalog, request, { now: clock, saved: structuredClone(desk.state) }); copy.undoApproval("Rina"); copy.makeQuote("Q-1"); });
    const made = approve ? null : desk.makeQuote("Q-1");
    return { early, errors, nobody, approve, before, quote: made, again: made && attempt(() => desk.makeQuote("Q-2")), late: made && attempt(() => desk.remove(request.lines[0].n, "Rina")),
      questions: desk.questions(), reply: made && desk.replyDraft(made.total) };
  }),
  /** One request where only text to read is open: no way around reading it. */
  gate: () => {
    const desk = new Desk(catalog, job.request, { now: clock });
    const unread = attempt(() => desk.approve("Rina"));
    desk.state.approvedBy = "Rina";
    const forged = attempt(() => desk.makeQuote("Q-1"));
    desk.state.approvedBy = null;
    desk.dealWithFlag("remark_to_read", "Rina", "read");
    const read = attempt(() => desk.approve("Rina"));
    desk.reopenFlag("remark_to_read", "Rina");
    const unreadAgain = attempt(() => desk.makeQuote("Q-1"));
    desk.dealWithFlag("remark_to_read", "Rina", "read");
    desk.approve("Rina");
    return { unread, forged, read, unreadAgain, total: desk.makeQuote("Q-1").total };
  },
  /** A person picks an item with a quantity and a unit. */
  choices: () => job.trials.map(({ request, n, item, qty, uom }) => {
    const desk = new Desk(catalog, job.requests[request], { now: clock });
    const state = desk.state.lines[n];
    const refused = attempt(() => desk.choose(n, item, "Rina", { qty, uom }));
    return refused ?? [state.uom, state.lineTotal];
  }),
  /** Which lines are matched when one choice is remembered. */
  memory: () => job.trials.map(({ request, n, item }) => {
    const source = job.requests[request];
    const line = source.lines.find((l) => l.n === n);
    const memory = new Memory([{ customer: source.customer, key: line.key, item, by: "Rina", at: clock(), request: "another", line: 1 }]);
    const desk = new Desk(catalog, source, { memory, now: clock });
    desk.applyMemory();
    const state = desk.state.lines[n];
    return state.state === "accepted" && state.item === item ? state.lineTotal : null;
  }),
  /** The customer is picked by hand: every line gets the prices the engine gives for that customer. */
  customers: () => job.requests.map((request) => job.customers.map((id) => {
    const desk = new Desk(catalog, request, { now: clock });
    desk.remove(request.lines[0].n, "Rina");                       // work that a change of customer starts again
    desk.setCustomer(id, "Rina");
    return { flags: desk.state.flags, lines: desk.lines().map((l) => [l.decision, desk.state.lines[l.n].state, desk.state.lines[l.n].lineTotal, l.options.map((o) => desk.price(l, catalog.byId[o.item]).lineTotal)]) };
  })),
};
process.stdout.write(JSON.stringify(jobs[job.job]()));
