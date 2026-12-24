// Searching the whole active catalogue for one line.
import { compare } from "./desk.mjs";

function wordsOf(text) {
  return text.toLowerCase().replaceAll('"', " in ").match(/[a-z0-9][a-z0-9./-]*/g) ?? [];
}

/** Items that hold every word come first. Without words: the items closest to what the buyer wrote. */
export function searchCatalog(catalog, line, query) {
  const wanted = wordsOf(query);
  const active = catalog.items.filter((i) => i.active);
  const scored = active.map((item) => {
    const own = wordsOf(`${item.text} ${catalog.families[item.family].label}`);
    const numbers = [item.id, item.old ?? ""].map((n) => n.toLowerCase());
    let hits = 0;
    for (const w of wanted) {
      if (numbers.some((n) => n && n.includes(w)) || own.includes(w)) hits += 1;
      else if (own.some((o) => o.startsWith(w) || (w.length > 3 && w.startsWith(o) && o.length > 2))) hits += 0.8;
    }
    return { item, hits };
  });
  const closeness = (item) => {
    const rows = compare(catalog, line, item);
    return rows.filter((r) => r.mark === "a").length * 2 - rows.filter((r) => r.mark === "d").length * 3;
  };
  if (!wanted.length) {
    const families = line.all?.families ?? [];
    const near = active.filter((i) => families.includes(i.family)).map((item) => ({ item, near: closeness(item) }));
    return { exact: true, items: near.sort((a, b) => b.near - a.near).map((x) => x.item) };
  }
  const best = Math.max(0, ...scored.map((s) => s.hits));
  const exact = best >= wanted.length * 0.8 && best > 0;
  const kept = scored.filter((s) => (exact ? s.hits >= wanted.length * 0.8 : s.hits > 0 && s.hits === best));
  return { exact, items: kept.map((s) => ({ ...s, near: closeness(s.item) })).sort((a, b) => b.hits - a.hits || b.near - a.near).map((s) => s.item) };
}

/** The items that agree with everything written, for a line that waits for a detail. */
export function candidates(catalog, line) {
  const families = line.all?.families ?? [];
  const fits = catalog.items.filter((i) => i.active && families.includes(i.family) && !compare(catalog, line, i).some((r) => r.mark === "d"));
  return fits.length ? fits : line.options.filter((o) => !o.notSame).map((o) => catalog.byId[o.item]);
}
