// Quotation output: print sheet (PDF), Word file, WhatsApp text. No DOM reads; callers pass data.
import { amountInWords, esc, formatDate, num } from "./format.js";
import { COMPANY, DEFAULT_TERMS, PLANTS } from "./terms.js";
import { lineNet, netUnit, quoteTotals } from "./pricing.js";

const LIBS = [
  ["https://cdn.jsdelivr.net/npm/pizzip@3.1.7/dist/pizzip.min.js", "sha384-3mvYicTS7UKJFuQYjm4TLHd0AEsGqivIvpOz05D1WC6EY0wjrdMXxlwRAdckMW73"],
  ["https://cdn.jsdelivr.net/npm/docxtemplater@3.47.4/build/docxtemplater.js", "sha384-9g1qA3JJ7daJkEwH5BRlTZ1pnDFmMuZ40lkDqrTKAkLeTMqEd956eUOmp2uZ5QVQ"],
];

/**
 * Terms for a quote. Untouched defaults follow the packing switch and the chosen plant;
 * anything the user has reworded is used as written.
 */
export function termsFor(draft) {
  const base = draft.terms || DEFAULT_TERMS.map((t) => (t.title === "PACKING" && !draft.packing ? { ...t, text: "No packing charges" } : t));
  const plant = PLANTS[draft.plant];
  if (!plant) return base;
  return base.map((t) => {
    const standard = Object.values(PLANTS).some((p) => p.terms[t.title] === t.text);
    return standard ? { ...t, text: plant.terms[t.title] } : t;
  });
}

const safeName = (no) => (no || "quotation").replace(/[^A-Za-z0-9-]+/g, "-");

/**
 * Everything a customer is allowed to see. All outputs (PDF, Word, WhatsApp) are built from this,
 * and it deliberately carries no discount and no pre-discount price: those are internal.
 */
export function customerQuote(draft, rules) {
  const { net, packing, shipping, gst, grand } = quoteTotals(draft.lines, draft, rules);
  const lines = draft.lines.map((l) => ({
    product: l.product, desc: l.desc, qty: l.qty, unitPrice: netUnit(l.unit, l.discountPct), amount: lineNet(l),
  }));
  return { lines, subtotal: net, packing, shipping, gst, grand };
}

export function printSheetHTML(draft, rules) {
  const t = customerQuote(draft, rules);
  const c = draft.customer;
  const rows = t.lines.map((l, i) => `<tr><td>${i + 1}</td><td><b>${esc(l.product)}</b></td>
    <td>${l.desc.map(esc).join("<br>")}</td><td class="r">${l.qty}</td><td class="r">${num(l.unitPrice)}</td>
    <td class="r">${num(l.amount)}</td></tr>`).join("");
  const money = (label, v, cls = "") => `<tr class="${cls}"><td>${label}</td><td class="r">Rs. ${num(v)}</td></tr>`;
  return `
  <div class="ps-head"><img src="assets/logo.jpg" alt=""><div><h1>${esc(COMPANY.name)}</h1><p>Manufacturers of material handling equipment</p></div></div>
  <div class="ps-meta"><div><b>Quotation No.:</b> ${esc(draft.quoteNo || "DRAFT")}<br><b>Date:</b> ${formatDate(draft.date)}</div>
    <div><b>M/S:</b> ${esc(c.name)}<br><b>Kind Attn:</b> ${esc(c.attn)}<br><b>E-mail:</b> ${esc(c.email)}${c.phone ? `<br><b>Phone:</b> ${esc(c.phone)}` : ""}</div></div>
  ${c.ref ? `<p><b>REF:</b> ${esc(c.ref)}</p>` : ""}
  <div class="ps-title">QUOTATION SHEET</div>
  <table><thead><tr><th>Sr.</th><th>Product</th><th>Description</th><th class="r">Qty</th><th class="r">Price / Unit (Rs.)</th><th class="r">Amount (Rs.)</th></tr></thead><tbody>${rows}</tbody></table>
  <table class="ps-totals"><tbody>${money("Sub total", t.subtotal)}
    ${draft.packing ? money("Packing @ " + rules.packingPercent + "%", t.packing) : ""}${t.shipping ? money("Shipping", t.shipping) : ""}${money("GST @ " + rules.gstPercent + "%", t.gst)}${money("TOTAL PAYABLE", t.grand, "g")}</tbody></table>
  <p class="ps-words">${esc(amountInWords(t.grand))}</p>
  <div class="ps-terms"><h3>Terms and Conditions</h3><table><tbody>${termsFor(draft).map((x, i) => `<tr><td>${i + 1}.</td><td>${esc(x.title)}</td><td>${esc(x.text)}</td></tr>`).join("")}</tbody></table></div>
  <div class="ps-sign"><p>Thanking you,</p><p>Yours faithfully,</p><p><b>${esc(COMPANY.signFor)}</b></p><div class="gap"></div><p>${esc(COMPANY.signatory)}</p></div>
  <div class="ps-foot">${COMPANY.footer.map(esc).join("<br>")}</div>`;
}

function loadScript([src, integrity]) {
  return new Promise((resolve, reject) => {
    if (document.querySelector(`script[src="${src}"]`)?.dataset.ready) return resolve();
    const s = document.createElement("script");
    Object.assign(s, { src, integrity, crossOrigin: "anonymous" });
    s.onload = () => { s.dataset.ready = "1"; resolve(); };
    s.onerror = () => reject(new Error("Could not load the Word library. Check your internet connection."));
    document.head.appendChild(s);
  });
}

/** Fill templates/quotation.docx and return a Blob. */
export async function buildDocx(draft, rules) {
  for (const lib of LIBS) await loadScript(lib);
  const res = await fetch("templates/quotation.docx");
  if (!res.ok) throw new Error("Word template not found");
  const zip = new window.PizZip(await res.arrayBuffer());
  const doc = new window.docxtemplater(zip, { paragraphLoop: true, linebreaks: true });
  const t = customerQuote(draft, rules);
  const c = draft.customer;
  doc.render({
    quoteNo: draft.quoteNo || "DRAFT", date: formatDate(draft.date), customer: c.name, email: c.email,
    attn: c.attn, ref: c.ref || "",
    items: t.lines.map((l) => ({
      name: l.product, description: l.desc.join("\n"), qty: l.qty, unitPrice: num(l.unitPrice), amount: num(l.amount),
    })),
    subtotal: num(t.subtotal),
    hasPacking: draft.packing, packingPercent: rules.packingPercent, packing: num(t.packing),
    hasShipping: t.shipping > 0, shipping: num(t.shipping), gst: num(t.gst), grandTotal: num(t.grand), words: amountInWords(t.grand),
    terms: termsFor(draft).map((x, i) => ({ n: i + 1, title: x.title, text: x.text })),
  });
  return doc.getZip().generate({
    type: "blob", compression: "DEFLATE",
    mimeType: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  });
}

export const docxFileName = (draft) => `${safeName(draft.quoteNo)}.docx`;

export function download(blob, name) {
  const url = URL.createObjectURL(blob);
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
}

/** Plain-text summary for WhatsApp. */
export function whatsappText(draft, rules) {
  const t = customerQuote(draft, rules);
  const lines = t.lines.map((l, i) => [`${i + 1}. *${l.product}* x ${l.qty} = Rs. ${num(l.amount)}`, ...l.desc.map((d) => `   ${d}`)].join("\n"));
  return [
    `*${COMPANY.name}*`, `Quotation ${draft.quoteNo || ""} | ${formatDate(draft.date)}`,
    draft.customer.name ? `For: ${draft.customer.name}` : null, "", ...lines, "",
    draft.packing ? `Packing ${rules.packingPercent}%: Rs. ${num(t.packing)}` : null,
    t.shipping ? `Shipping: Rs. ${num(t.shipping)}` : null,
    `GST ${rules.gstPercent}%: Rs. ${num(t.gst)}`, `*Total payable: Rs. ${num(t.grand)}*`, "",
    `${termsFor(draft).find((x) => x.title === "PRICES")?.text || ""}. Offer valid for 30 days.`,
  ].filter((x) => x !== null).join("\n"); // "" is a deliberate blank line, null a line that does not apply
}

export function whatsappUrl(phone, text) {
  const digits = String(phone || "").replace(/\D/g, "");
  const to = digits.length === 10 ? `91${digits}` : digits.length > 10 ? digits : "";
  return `https://wa.me/${to}?text=${encodeURIComponent(text)}`;
}
