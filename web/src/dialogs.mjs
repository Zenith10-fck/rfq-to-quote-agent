// The small windows: how it works, remembered choices, start over, and a larger picture.
import { button, clock, count, h, icon, shortDate } from "./dom.mjs";

export class Dialogs {
  constructor(app) {
    this.app = app;
  }

  show(title, content, { wide = false } = {}) {
    const id = "dialog-title";
    const close = () => dialog.close();
    const opener = document.activeElement?.dataset?.focus;
    const dialog = h("dialog", { "aria-labelledby": id, class: wide ? "wide" : null, onclick: (e) => { if (e.target === dialog) close(); } },
      h("div", { class: "dialog-body" }, h("header", {}, h("h2", { id, tabindex: "-1" }, title), button("Close", close, { icon: "cross" })), content));
    dialog.addEventListener("close", () => {
      dialog.remove();
      if (opener) document.querySelector(`[data-focus="${CSS.escape(opener)}"]`)?.focus();
    });
    document.body.append(dialog);
    dialog.showModal();
    dialog.querySelector("h2").focus();
    return dialog;
  }

  how() {
    const step = (title, text) => h("li", {}, h("h3", {}, title), h("p", {}, text));
    this.show("How it works", h("div", {},
      h("ol", { class: "steps" },
        step("AI reads", "It copies each line from the email, PDF, Excel sheet or photo, exactly as written. It never picks an item or a price."),
        step("Rules match", "Fixed rules compare every written detail with the catalogue. A line is matched only when everything agrees and one item is left. Prices come from the price list."),
        step("A person decides", "Unclear lines wait for you: choose, ask the customer or leave out. No quote is made before you approve it.")),
      h("p", {}, "Your choice is remembered for the same customer and the same words. You can remove it at any time."),
      h("h3", {}, "Keys"), h("p", { class: "keys" }, h("kbd", {}, "1"), " ", h("kbd", {}, "2"), " ", h("kbd", {}, "3"), " choose an option. ", h("kbd", {}, "Tab"), " and ", h("kbd", {}, "Enter"), " do everything else. ", h("kbd", {}, "Up"), " and ", h("kbd", {}, "Down"), " move between lines."),
      h("p", { class: "soft" }, "This is a demo. All companies, people, items and prices are invented. The AI reading was recorded earlier, so the page makes no AI call. Nothing is sent. Your changes stay in this browser.")));
  }

  remembered() {
    const { store } = this.app;
    const box = h("div", {});
    const draw = () => {
      const choices = [...store.memory.choices].reverse();
      box.replaceChildren(...(choices.length ? [h("p", {}, "The next request from this customer with the same words is matched to your item."),
        h("ul", { class: "memory" }, choices.map((c) => h("li", {}, h("div", {}, h("p", { class: "words small" }, c.words), h("p", { class: "item" }, store.catalog.byId[c.item].text),
          h("p", { class: "soft" }, `${store.catalog.customerById[c.customer].name}, chosen by ${c.by} on ${shortDate(c.at)} at ${clock(c.at)}`)),
        button("Remove", () => {
          store.forget(c);
          store.save();
          this.app.render();
          this.app.say("Removed. These words are matched by the rules again.");
          draw();
          (box.querySelector("button") ?? box.closest("dialog").querySelector("button")).focus();
        }, { icon: "cross", "aria-label": `Remove the choice for ${c.words}` }))))]
        : [h("div", { class: "empty" }, h("h3", {}, "Nothing remembered yet"), h("p", {}, "When you choose an item for a line, the words are kept here for that customer."))]));
    };
    draw();
    this.show("Remembered choices", box);
  }

  reset() {
    const { store } = this.app;
    const made = store.desks.filter((d) => d.state.quote).length;
    const content = h("div", {}, h("p", {}, `This clears your decisions, ${count(made, "quote")} and ${count(store.memory.choices.length, "remembered choice")}. The example requests start fresh.`),
      h("div", { class: "field-row" }, button("Start over", () => { dialog.close(); this.app.reset(); }, { kind: "main" }), button("Keep my work", () => dialog.close())));
    const dialog = this.show("Reset the demo?", content);
  }

  zoom(part, title) {
    this.show(title, h("div", { class: "zoomed", tabindex: "0", role: "region", "aria-label": title }, h("img", { src: part.src, alt: `Larger view of ${title}` })), { wide: true });
  }
}

export function toast(text, close) {
  return h("div", { class: "toast-box" }, h("p", {}, text), h("button", { type: "button", class: "toast-close", "aria-label": "Close message", onclick: close }, icon("cross")));
}
