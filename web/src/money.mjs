// Exact decimals. A number is {n: BigInt, scale: digits after the point}. No floats anywhere.

export function decimal(text) {
  const m = /^(\d+)?(?:\.(\d+))?$/.exec(text ?? "");
  if (!m || (m[1] === undefined && m[2] === undefined)) throw new Error(`Not a plain number: ${text}`);
  const after = m[2] ?? "";
  return { n: BigInt((m[1] ?? "0") + after), scale: after.length };
}

export function times(a, b) {
  return { n: a.n * b.n, scale: a.scale + b.scale };
}

export function isWhole(a) {
  return a.n % 10n ** BigInt(a.scale) === 0n;
}

export function sameNumber(a, b) {
  const [x, y] = [decimal(a), decimal(b)];
  return x.n * 10n ** BigInt(y.scale) === y.n * 10n ** BigInt(x.scale);
}

/** Rounded half up to cents, as text: "57.50". */
export function toCents(a) {
  if (a.scale <= 2) return centsText(a.n * 10n ** BigInt(2 - a.scale));
  const unit = 10n ** BigInt(a.scale - 2);
  return centsText((a.n * 2n + unit) / (2n * unit));
}

function centsText(cents) {
  const digits = cents.toString().padStart(3, "0");
  return `${digits.slice(0, -2)}.${digits.slice(-2)}`;
}

export function sum(texts) {
  let total = 0n;
  for (const text of texts) {
    const d = decimal(text);
    if (d.scale > 2) throw new Error("An amount has more than two decimals.");
    total += d.n * 10n ** BigInt(2 - d.scale);
  }
  return centsText(total);
}

/** "1234.50" -> "1,234.50" */
export function grouped(text) {
  const [whole, after] = text.split(".");
  return whole.replace(/\B(?=(\d{3})+$)/g, ",") + (after === undefined ? "" : `.${after}`);
}

export function dollars(text) {
  return `$${grouped(text)}`;
}

/** "100.00" -> "100", "2.50" -> "2.5" */
export function trimmed(text) {
  return text.includes(".") ? text.replace(/0+$/, "").replace(/\.$/, "") : text;
}
