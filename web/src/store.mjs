// All requests, the remembered choices and what is kept in this browser.
import { Desk, Memory, openCatalog } from "./desk.mjs";

export const CLERK = "Rina Cole";
const STORAGE_KEY = "northgate-order-desk";

export const GROUPS = [
  { id: "needs", label: "Needs you" },
  { id: "ready", label: "Ready to approve" },
  { id: "waiting", label: "Waiting for customer" },
  { id: "made", label: "Quote made" },
  { id: "none", label: "No quote" },
];

export class Store {
  constructor(data) {
    this.data = data;
    this.catalog = openCatalog(data.catalog);
    this.storageWorks = true;
    const saved = this.load();
    this.memory = new Memory(saved?.memory ?? []);
    this.desks = data.requests.map((request) => new Desk(this.catalog, request, { memory: this.memory, saved: saved?.desks?.[request.id] ?? null }));
  }

  load() {
    try {
      const saved = JSON.parse(window.localStorage.getItem(STORAGE_KEY));
      return saved?.version === this.data.version ? saved : null;
    } catch {
      return null;                                  // storage is blocked or damaged: the page starts fresh
    }
  }

  save() {
    try {
      const desks = Object.fromEntries(this.desks.map((d) => [d.request.id, d.state]));
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ version: this.data.version, memory: this.memory.choices, desks }));
    } catch {
      this.storageWorks = false;
    }
  }

  reset() {
    try {
      window.localStorage.removeItem(STORAGE_KEY);
    } catch {
      this.storageWorks = false;
    }
    this.memory = new Memory();
    this.desks = this.data.requests.map((request) => new Desk(this.catalog, request, { memory: this.memory }));
  }

  desk(id) {
    return this.desks.find((d) => d.request.id === id) ?? null;
  }

  quoteNumber(desk) {
    return `Q-${2001 + this.desks.indexOf(desk)}`;
  }

  /** Uses the remembered choices in every open request. Returns the requests where a line was matched. */
  spread() {
    return this.desks.map((desk) => ({ desk, lines: desk.applyMemory() })).filter((x) => x.lines.length);
  }

  forget(choice) {
    this.memory.remove(choice.customer, choice.key);
    for (const desk of this.desks) if (desk.state.customer === choice.customer) desk.forget(choice.key);
  }

  inGroup(group) {
    return this.desks.filter((d) => groupOf(d) === group).sort((a, b) => receivedAt(a) - receivedAt(b));
  }
}

function receivedAt(desk) {
  return new Date(desk.request.received).getTime() || 0;
}

export function groupOf(desk) {
  if (desk.state.closed || desk.request.status === "not_a_request") return "none";
  if (desk.state.quote) return "made";
  const missing = desk.missing();
  if (!missing.length) return "ready";
  const nothingOpen = missing.every((m) => m.kind === "none");
  return nothingOpen && Object.values(desk.state.lines).some((l) => l.state === "asked") ? "waiting" : "needs";
}
