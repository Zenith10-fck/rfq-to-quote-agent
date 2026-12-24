// Quantity, unit and price. The same rules as src/rfq_agent/pricing.py; tests/test_web_rules.py compares both.
import { decimal, grouped, isWhole, sameNumber, times, toCents, trimmed } from "./money.mjs";

// Only the units we sell by. The page gets the names of all units from the engine (catalog.unitNames).
const UNIT_NAMES = { EA: "piece", BX: "box", CS: "case", PK: "pack", RL: "roll", FT: "foot", LB: "pound", PR: "pair", DZ: "dozen", BG: "bag", DP: "dispenser" };
const PLURALS = { box: "boxes", foot: "feet", dozen: "dozen" };
const NUMBER = /^(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+)$/;
const MAX_DIGITS = 9;

export function plural(name) {
  return PLURALS[name] ?? `${name}s`;
}

/** What a person types as a quantity: one plain number above zero, or null. */
export function typedQuantity(text) {
  const t = (text ?? "").trim();
  if (!NUMBER.test(t) || /^\d{1,3}\.\d{3}$/.test(t)) return null;
  const bare = t.replaceAll(",", "");
  if (bare.split(".")[0].length > MAX_DIGITS || !/[1-9]/.test(bare)) return null;
  return bare.startsWith(".") ? `0${bare}` : bare;
}

function forItem(catalog, unit, item) {
  return (catalog.onePiece[unit.code] ?? []).includes(item.family) ? { ...unit, code: "EA" } : unit;
}

function ourUnit(item) {
  if (item.pack) return UNIT_NAMES[item.pack[0]] + (item.pack[1] ? ` of ${item.pack[1]}` : "");
  return UNIT_NAMES[item.base];
}

/** [how many of our price unit one written unit is or null, why not] */
export function factorFor(catalog, item, unit) {
  const soldBy = `We sell it by the ${ourUnit(item)}.`;
  const { pack, base } = item;
  if (unit.text === null) return !pack && (base === "EA" || base === "RL") ? [1, ""] : [null, `No unit was written. ${soldBy}`];
  if (unit.code === null) return [null, `We do not know the unit "${unit.text}" for this item. ${soldBy}`];
  const name = catalog.unitNames[unit.code];
  if ((unit.also ?? []).some((c) => c !== base && c !== pack?.[0])) return [null, `The request names more than one unit. ${soldBy}`];
  const packSize = pack ? pack[1] : null;
  const repeatsOurPack = unit.size !== null && packSize !== null && sameNumber(unit.size, packSize);
  if (pack && unit.code === pack[0]) {
    return unit.size === null || repeatsOurPack ? [1, ""] : [null, `The request says ${name} of ${unit.size}, ours is a ${ourUnit(item)}.`];
  }
  const size = repeatsOurPack ? null : unit.size;
  if (!pack && unit.fromItem && size !== null) return [null, `It is not clear if the quantity counts pieces or a ${name} of ${size}.`];
  if (unit.code === base && !pack) {
    return size === null || size === item.roll ? [1, ""] : [null, `The size ${size} in the unit cannot be checked. ${soldBy}`];
  }
  let factor = item.units[unit.code] ?? null;
  if (unit.code === "DZ" && !pack && (base === "EA" || base === "PR")) factor = 12;
  if (factor === null) return [null, `We cannot change a ${name} into our unit for this item. ${soldBy}`];
  if (size !== null && !sameNumber(size, String(factor))) return [null, `The request says ${name} of ${size}, ours is a ${name} of ${factor}.`];
  return [factor, ""];
}

export function priceLine(catalog, item, priceList, qtyText, qty, writtenUnit) {
  const unit = forItem(catalog, writtenUnit, item);
  const [factor, whyNot] = factorFor(catalog, item, unit);
  const out = { uom: unit.code, factor, unitPrice: item.prices[priceList] ?? null, lineTotal: null, problems: [], messages: [] };
  const byMeasure = (item.base === "FT" || item.base === "LB") && unit.code === item.base;
  if (qty === null || (!isWhole(decimal(qty)) && !byMeasure)) {
    out.problems.push("quantity");
    out.messages.push(qtyText ? `"${qtyText}" is not one plain quantity.` : "No quantity was written.");
  }
  if (factor === null) {
    out.problems.push("unit");
    out.messages.push(whyNot);
  }
  if (out.unitPrice === null) out.messages.push("No price on file.");
  else if (!out.problems.length) out.lineTotal = toCents(times(times(decimal(qty), decimal(String(factor))), decimal(out.unitPrice)));
  return out;
}

function ownCode(item) {
  return item.pack ? item.pack[0] : item.base;
}

/** A person's unit: "EA" or "BX of 100". */
export function pickedUnit(text) {
  const m = /^([A-Z]+)(?: of (\d+))?$/.exec(text);
  return m ? { code: m[1], text, size: m[2] ?? null, fromItem: false, also: [] } : { code: null, text, size: null, fromItem: false, also: [] };
}

/** "box of 100" on a line where the buyer wrote another pack size: the person must say the size. The same check as QuoteDesk._amount in quote.py. */
export function answeredUnit(amount, item, qty, picked) {
  if (!picked) return amount.unit;
  const ownNumber = amount.marks.some(([number, size, ours]) => size || (number !== null && !ours.includes(item.family) && (qty === null || !sameNumber(number, qty))));
  if (amount.unit.code === null && ownNumber && !picked.size && amount.packs.includes(picked.code)) return amount.unit;
  return picked.size || picked.code !== amount.uom ? picked : amount.unit;
}

const PACKS = ["BX", "CS", "PK", "RL", "BG", "DP"];

/** The units a person can pick for an item, ours first. A pack always says its size, so nobody has to guess whose box it is. */
export function unitsOf(item) {
  const dozen = !item.pack && (item.base === "EA" || item.base === "PR") ? ["DZ"] : [];
  return [...new Set([ownCode(item), ...Object.keys(item.units), ...dozen])].map((code) => {
    const size = PACKS.includes(code) ? (code === item.pack?.[0] ? item.pack[1] : item.units[code] ?? null) : null;
    return { code, value: size ? `${code} of ${size}` : code, label: unitLabel(item, code) + (size ? ", our size" : "") };
  });
}

/** "box of 100" (pieces), "case of 10 bags" */
export function unitLabel(item, code, count = "1") {
  const say = (name) => (count === "1" ? name : plural(name));
  const own = ownCode(item);
  if (code === null || code === own || !UNIT_NAMES[code]) {
    return say(UNIT_NAMES[own]) + (item.pack?.[1] ? ` of ${item.pack[1]}` : "");
  }
  if (code === "DZ") return item.base === "PR" ? "dozen pairs" : "dozen";
  const factor = item.units[code];
  return say(UNIT_NAMES[code]) + (factor ? ` of ${factor}${own === "EA" ? "" : ` ${plural(UNIT_NAMES[own])}`}` : "");
}

export function quantityLabel(item, qty, code) {
  const q = trimmed(qty);
  return `${grouped(q)} ${unitLabel(item, code, q)}`;
}

/** "200 pcs" of an item we sell in packs of 100: "2", or null when it does not come out even. */
export function packsFor(item, qty, unitCode) {
  if (unitCode !== "EA" || !qty || !item.pack?.[1] || !isWhole(decimal(qty))) return null;
  const [pieces, size] = [BigInt(trimmed(qty)), BigInt(item.pack[1])];
  return pieces % size === 0n ? (pieces / size).toString() : null;
}

/** The unit our price is for: "piece", "box", "foot". */
export function perUnit(item) {
  return UNIT_NAMES[ownCode(item)];
}
