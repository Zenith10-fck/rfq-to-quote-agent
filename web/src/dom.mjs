// Small helpers to build the page. Text always goes in as text, never as HTML: the buyer's words are not trusted.

export function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props ?? {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else if (key === "style") for (const [name, v] of Object.entries(value)) el.style.setProperty(name, v);
    else if (["value", "checked", "disabled", "readOnly", "selected"].includes(key)) el[key] = value;
    else el.setAttribute(key, value === true ? "" : value);
  }
  el.append(...children.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false && c !== ""));
  return el;
}

const PATHS = {
  check: "M3.5 8.5l3 3 6-7",
  cross: "M4 4l8 8M12 4l-8 8",
  dash: "M4 8h8",
  question: "M5.6 6.1a2.4 2.4 0 1 1 3.5 2.1c-.8.4-1.1.8-1.1 1.6M8 12.2v.1",
  back: "M9.5 3.5L5 8l4.5 4.5",
  next: "M6.5 3.5L11 8l-4.5 4.5",
  down: "M4 6.2l4 4 4-4",
  search: "M7 11.5a4.5 4.5 0 1 1 0-9 4.5 4.5 0 0 1 0 9zM10.4 10.4l3.1 3.1",
  download: "M8 2.5v7.5M4.8 7L8 10.2 11.2 7M3 13.2h10",
  copy: "M5.5 5.5v-3h8v8h-3M2.5 5.5h8v8h-8z",
  undo: "M3 6.5h6.5a3.3 3.3 0 0 1 0 6.6H6M5.6 3.7L2.8 6.5l2.8 2.8",
  email: "M2.5 3.8h11v8.4h-11zM2.8 4.2L8 8.6l5.2-4.4",
  pdf: "M4 2.2h5.2L12.5 5.5v8.3H4zM9 2.4v3.3h3.3M6 8.4h4.4M6 10.9h4.4",
  excel: "M2.5 3h11v10h-11zM2.5 6.3h11M2.5 9.7h11M6.6 3v10",
  photo: "M2.5 4.2h2.7l1-1.5h3.6l1 1.5h2.7v8.4h-11zM8 10.6a2.3 2.3 0 1 0 0-4.6 2.3 2.3 0 0 0 0 4.6z",
  alert: "M8 2.6l5.9 10.6H2.1zM8 6.6v3M8 11.4v.1",
  zoom: "M9.5 2.8h3.7v3.7M6.5 13.2H2.8V9.5M13 3L9.2 6.8M3 13l3.8-3.8",
};

export function icon(name, label = null) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 16 16");
  svg.setAttribute("class", `icon icon-${name}`);
  if (label) {
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", label);
  } else svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", PATHS[name]);
  svg.append(path);
  return svg;
}

export function button(text, onclick, { kind = "plain", icon: iconName = null, focus = null, ...props } = {}) {
  return h("button", { type: "button", class: `button ${kind}`, "data-focus": focus, onclick, ...props }, iconName && icon(iconName), h("span", {}, text));
}

/** "1 line", "3 lines" */
export function count(n, one, many = `${one}s`) {
  return `${n} ${n === 1 ? one : many}`;
}

const SHORT_MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");

/** The day a request came in, in the sender's own time zone. */
export function receivedDay(received) {
  const m = /^\d{4}-(\d\d)-(\d\d)/.exec(received ?? "");
  return m ? `${Number(m[2])} ${SHORT_MONTHS[Number(m[1]) - 1]}` : "";
}

export function shortDate(value) {
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? "" : `${d.getDate()} ${SHORT_MONTHS[d.getMonth()]}`;
}

export function clock(value) {
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? "" : `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

export const FORMATS = { email: "Email", pdf: "PDF", excel: "Excel", photo: "Photo" };

export async function copyText(area) {
  try {
    await navigator.clipboard.writeText(area.value);
    return true;
  } catch {
    area.select();                                  // an older way, for browsers that refuse the first one
    return document.execCommand("copy");
  }
}

export function saveFile(bytes, name, type) {
  const url = URL.createObjectURL(new Blob([bytes], { type }));
  const link = h("a", { href: url, download: name });
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
