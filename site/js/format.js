// Number, money, date and words formatting. Indian conventions throughout (lakh / crore).
const grouping = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2, minimumFractionDigits: 0 });
const grouping2 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2, minimumFractionDigits: 2 });

export const round2 = (n) => Math.round((n + Number.EPSILON) * 100) / 100;

/** 123456 -> "1,23,456"; 1234.5 -> "1,234.50" (paise shown only when present). */
export function num(n) {
  const v = round2(n);
  return Number.isInteger(v) ? grouping.format(v) : grouping2.format(v);
}
export const inr = (n) => `₹${num(n)}`;

const ONES = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve",
  "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"];
const TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"];

function below100(n) {
  return n < 20 ? ONES[n] : TENS[Math.floor(n / 10)] + (n % 10 ? ` ${ONES[n % 10]}` : "");
}
function below1000(n) {
  const h = Math.floor(n / 100), r = n % 100;
  return [h ? `${ONES[h]} Hundred` : "", r ? below100(r) : ""].filter(Boolean).join(" ");
}
function wholeInWords(n) {
  if (n === 0) return "Zero";
  const parts = [];
  for (const [size, name] of [[1e7, "Crore"], [1e5, "Lakh"], [1e3, "Thousand"]]) {
    const q = Math.floor(n / size);
    if (q) parts.push(`${wholeInWords(q)} ${name}`);
    n %= size;
  }
  if (n) parts.push(below1000(n));
  return parts.join(" ");
}

/** 123456.78 -> "Rupees One Lakh Twenty Three Thousand Four Hundred Fifty Six and Paise Seventy Eight Only" */
export function amountInWords(amount) {
  const total = Math.round(round2(amount) * 100);
  const rupees = Math.floor(total / 100), paise = total % 100;
  return `Rupees ${wholeInWords(rupees)}${paise ? ` and Paise ${below100(paise)}` : ""} Only`;
}

/** Indian financial year label: 1 Apr 2026 .. 31 Mar 2027 -> "2026-27". */
export function financialYear(date = new Date()) {
  const start = date.getMonth() >= 3 ? date.getFullYear() : date.getFullYear() - 1;
  return `${start}-${String((start + 1) % 100).padStart(2, "0")}`;
}

export const formatDate = (d) => {
  const x = d instanceof Date ? d : new Date(d);
  return `${String(x.getDate()).padStart(2, "0")}/${String(x.getMonth() + 1).padStart(2, "0")}/${x.getFullYear()}`;
};
export const longDate = (d) =>
  new Date(d).toLocaleString("en-IN", { day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit" });

export const tons = (c) => `${num(c)} Ton`;
export const metres = (m) => `${num(m)} m`;

export const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
