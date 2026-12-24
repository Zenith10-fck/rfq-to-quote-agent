// Starts the page: header, navigation, messages.
import { Dialogs, toast } from "./dialogs.mjs";
import { button, h, icon } from "./dom.mjs";
import { queueView } from "./queue.mjs";
import { RequestView } from "./request.mjs";
import { Store } from "./store.mjs";

const MESSAGE_MS = 9000;

export class App {
  constructor(data) {
    this.store = new Store(data);
    this.ui = { tab: "needs", filter: "" };
    this.dialogs = new Dialogs(this);
    this.request = null;
    this.message = document.getElementById("message");
    this.root = document.getElementById("app");
    this.nav = document.getElementById("nav");
    document.getElementById("how").addEventListener("click", () => this.dialogs.how());
    document.getElementById("skip").addEventListener("click", (e) => { e.preventDefault(); this.focus("title"); });
    window.addEventListener("hashchange", () => this.open());
    document.addEventListener("keydown", (e) => this.request?.key(e));
  }

  /** Shows the screen for the address: the queue or one request. */
  open() {
    const id = /^#\/request\/(.+)$/.exec(window.location.hash)?.[1];
    let desk = null;
    try {
      desk = id ? this.store.desk(decodeURIComponent(id)) : null;
    } catch {
      desk = null;                                  // a damaged address opens the queue
    }
    this.request = desk ? new RequestView(this, desk) : null;
    this.clearMessage();
    if (id && !desk) this.say("This request does not exist. Here are all requests.");
    window.scrollTo(0, 0);
    this.render("title");
    window.scrollTo(0, 0);
  }

  render(focus = document.activeElement?.dataset?.focus) {
    const { store } = this;
    const kept = store.memory.choices.length;
    this.nav.replaceChildren(button(`Remembered choices${kept ? ` (${kept})` : ""}`, () => this.dialogs.remembered(), { kind: "bare", focus: "remembered" }),
      button("Reset demo", () => this.dialogs.reset(), { kind: "bare", focus: "reset" }));
    if (this.request) {
      const { el } = this.request;
      if (this.root.firstElementChild !== el) this.root.replaceChildren(el);
      this.request.draw();
      document.title = `${this.request.head.querySelector("h1").textContent} | Northgate Supply order desk`;
    } else {
      this.root.replaceChildren(queueView(this));
      document.documentElement.style.setProperty("--bar", "0px");
      document.title = "Requests | Northgate Supply order desk";
    }
    if (focus) this.focus(focus);
  }

  focus(name) {
    const el = document.querySelector(`[data-focus="${CSS.escape(name)}"]`);
    if (!el) return;
    el.focus({ preventScroll: true });
    const line = el.closest(".line.is-selected, .made, .flag");
    const box = (line ?? el).getBoundingClientRect();
    const [top, bottom] = [70, window.innerHeight - 110];
    if (box.top < top || (box.bottom > bottom && box.top > top + 20)) {
      const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      window.scrollBy({ top: Math.min(box.top - top, line ? Infinity : Math.max(box.top - top, box.bottom - bottom)), behavior: calm ? "auto" : "smooth" });
    }
  }

  say(text) {
    clearTimeout(this.timer);
    this.message.replaceChildren(toast(text, () => this.clearMessage()));
    this.timer = setTimeout(() => this.clearMessage(), MESSAGE_MS);
  }

  clearMessage() {
    clearTimeout(this.timer);
    this.message.replaceChildren();
  }

  reset() {
    this.store.reset();
    this.ui = { tab: "needs", filter: "" };
    if (window.location.hash && window.location.hash !== "#/") window.location.hash = "#/";
    else this.open();
    setTimeout(() => this.say("The demo starts fresh."), 0);
  }
}

export function start() {
  try {
    const app = new App(JSON.parse(document.getElementById("data").textContent));
    app.open();
  } catch (error) {
    console.error(error);
    document.getElementById("app").replaceChildren(h("main", { class: "queue", id: "main" }, h("div", { class: "empty" }, icon("alert"), h("h1", {}, "The page could not start"),
      h("p", {}, "The saved work in this browser may be damaged. Start over to fix it."), button("Start over", () => {
        try {
          window.localStorage.clear();
        } catch { /* storage is blocked, a reload is enough */ }
        window.location.reload();
      }, { kind: "main" }))));
  }
}
