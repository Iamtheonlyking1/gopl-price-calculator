import test from "node:test";
import assert from "node:assert/strict";
import { amountInWords, financialYear, num, inr } from "../site/js/format.js";
import { priceLine, quoteTotals, liftOptions, describe, redescribe } from "../site/js/pricing.js";
import { buildIndex, search, parseQuery } from "../site/js/search.js";
import { customerQuote, printSheetHTML, termsFor, whatsappText } from "../site/js/quote.js";

const RULES = { gstPercent: 18, maxDiscountPercent: 30, packingPercent: 5 };
const cpb = {
  id: "cpb-robo-1t", name: "RB1, 1 Ton", model: "RB1", series: "Robo", capacity: 1, priceOnRequest: false, addons: [],
  lift: { mode: "per-metre", included: 3, min: 1, max: 30, presets: [3, 4.5, 6] },
  choices: [{ id: "standard", label: "Standard", price: 11302, includedLift: 3, extraPerM: 553 },
            { id: "spark", label: "Spark proof", price: 39526, includedLift: 3 }],
};
const ewrh = {
  id: "ewrh-m1-1t", name: "M1, 1 Ton", model: "M1", series: "M series", capacity: 1, priceOnRequest: false,
  lift: { mode: "tiers", tiers: [6, 9, 12], max: 12 },
  addons: [{ id: "ct", label: "CT brake", price: 8121, appliesTo: ["aoe"] }, { id: "vfd", label: "VFD", price: 27421, appliesTo: ["fix", "aoe"] }],
  choices: [{ id: "fix", label: "Fixed type", tiers: { 6: 108644, 9: 128703, 12: 134079 } },
            { id: "aoe", label: "All operation electric", tiers: { 6: 157410, 12: 188814 } }],
};

test("Indian number format", () => {
  assert.equal(num(123456), "1,23,456");
  assert.equal(num(1234.5), "1,234.50");
  assert.equal(inr(10000000), "₹1,00,00,000");
});
test("amount in words, Indian system", () => {
  assert.equal(amountInWords(123456.78), "Rupees One Lakh Twenty Three Thousand Four Hundred Fifty Six and Paise Seventy Eight Only");
  assert.equal(amountInWords(10000000), "Rupees One Crore Only");
  assert.equal(amountInWords(35342), "Rupees Thirty Five Thousand Three Hundred Forty Two Only");
  assert.equal(amountInWords(0), "Rupees Zero Only");
});
test("financial year rolls over on 1 April", () => {
  assert.equal(financialYear(new Date(2026, 2, 31)), "2025-26");
  assert.equal(financialYear(new Date(2026, 3, 1)), "2026-27");
  assert.equal(financialYear(new Date(2026, 11, 2)), "2026-27");
});
test("lift up to included length costs nothing extra", () => {
  const p = priceLine(cpb, { choiceId: "standard", lift: 3, qty: 1 }, RULES);
  assert.equal(p.unit, 11302);
  assert.equal(p.liftExtra, 0);
});
test("extra lift is charged per metre and included in the total (old app bug)", () => {
  const p = priceLine(cpb, { choiceId: "standard", lift: 6, qty: 1 }, RULES);
  assert.equal(p.liftExtra, 1659);
  assert.equal(p.unit, 11302 + 1659);
  assert.equal(priceLine(cpb, { choiceId: "standard", lift: 4.5 }, RULES).unit, 11302 + 829.5);
});
test("a choice without a per-metre rate has a fixed lift", () => {
  assert.equal(liftOptions(cpb, cpb.choices[1]).mode, "fixed");
  assert.equal(priceLine(cpb, { choiceId: "spark", lift: 9 }, RULES).unit, 39526);
});
test("wire rope hoist price comes from the lift tier; missing tier is on request", () => {
  assert.equal(priceLine(ewrh, { choiceId: "fix", lift: 9 }, RULES).unit, 128703);
  const missing = priceLine(ewrh, { choiceId: "aoe", lift: 9 }, RULES);
  assert.equal(missing.ok, false);
  assert.match(missing.reason, /on request/);
});
test("wire rope hoist longer than 12 m adds the per-metre rate to the 12 m price", () => {
  const item = { ...ewrh, choices: [{ id: "fix", label: "Fixed type", tiers: { 6: 100, 12: 1000 }, extraPerM: 50 }] };
  const p = priceLine(item, { choiceId: "fix", lift: 15 }, RULES);
  assert.deepEqual([p.base, p.liftExtra, p.unit], [1000, 150, 1150]);
  assert.equal(priceLine(item, { choiceId: "fix", lift: 9 }, RULES).ok, false);
});
test("add-ons only apply to the choices they are listed for", () => {
  const fix = priceLine(ewrh, { choiceId: "fix", lift: 6, addons: ["ct", "vfd"] }, RULES);
  assert.deepEqual(fix.addons.map((a) => a.id), ["vfd"]);
  assert.equal(fix.unit, 108644 + 27421);
});
test("discount is capped at 30% and applies to the line", () => {
  const p = priceLine(cpb, { choiceId: "standard", lift: 3, qty: 2, discountPct: 80 }, RULES);
  assert.equal(p.discountPct, 30);
  assert.equal(p.gross, 22604);
  assert.equal(p.net, 15822.8);
});
test("price on request items cannot be priced", () => {
  assert.equal(priceLine({ priceOnRequest: true, choices: [] }, {}, RULES).ok, false);
});
test("quote totals: discount, packing 5% then GST 18% on the taxable amount", () => {
  const t = quoteTotals([{ unit: 10000, qty: 2, discountPct: 10 }, { unit: 5000, qty: 1, discountPct: 0 }], { packing: true }, RULES);
  assert.deepEqual(t, { subtotal: 25000, discount: 2000, net: 23000, packing: 1150, shipping: 0, taxable: 24150, gst: 4347, grand: 28497 });
  assert.equal(quoteTotals([{ unit: 100, qty: 1 }], { packing: false }, RULES).packing, 0);
});

test("customer outputs never reveal a discount or the pre-discount price", () => {
  const draft = {
    quoteNo: "Q1", date: "2026-12-03", packing: true, terms: null, customer: { name: "A", attn: "", phone: "", email: "", ref: "" },
    lines: [{ product: "Chain Pulley Block", desc: ["Model : RB1"], unit: 7685, qty: 3, discountPct: 7.5 }],
  };
  const c = customerQuote(draft, RULES);
  assert.equal(c.lines[0].unitPrice, 7108.63);
  assert.equal(c.lines[0].amount, 21325.89);
  assert.equal(c.subtotal, 21325.89);
  assert.equal(c.grand, quoteTotals(draft.lines, draft, RULES).grand);
  for (const out of [printSheetHTML(draft, RULES), whatsappText(draft, RULES), JSON.stringify(c)]) {
    assert.doesNotMatch(out, /discount|7\.5%|7,685|23,055|1,729/i);
  }
});

test("quote lines carry the exact model name and part number, also in WhatsApp and old quotes", () => {
  const item = { id: "x", model: "M2", capacity: 3, lift: { mode: "tiers" }, addons: [],
    choices: [{ id: "fix", label: "Fixed type", listName: "M2/3TON", listSuffix: " (Fixed Type)", partNos: { 9: "AM203TEWHFB" } }] };
  const family = { id: "wire-rope-hoist", name: "Electric Wire Rope Hoists", items: [item] };
  const desc = describe(family, item, item.choices[0], { lift: 9 });
  assert.deepEqual(desc.slice(2), ["Capacity : 3 Ton", "Type : Electric Wire Rope Hoist (Fixed type)", "Lift : 9 Mtr."]);
  assert.deepEqual(desc.slice(0, 2), ["Model : M2/3TON - 9 Mtr (Fixed Type)", "Part No. : AM203TEWHFB"]);
  assert.ok(!describe(family, item, item.choices[0], { lift: 15 }).some((d) => d.startsWith("Part No.")));
  const [line] = redescribe([{ itemId: "x", desc: ["Model : M2"], sel: { c: "fix", lift: 9, a: "" }, unit: 5, qty: 1, product: "Hoist" }],
    { families: [family] });
  assert.equal(line.unit, 5);
  const draft = { quoteNo: "Q", date: "2026-12-03", packing: false, customer: {}, lines: [line] };
  for (const want of [/M2\/3TON - 9 Mtr \(Fixed Type\)/, /Part No\. : AM203TEWHFB/, /Capacity : 3 Ton/, /Type : Electric Wire Rope Hoist/, /Lift : 9 Mtr/]) assert.match(whatsappText(draft, RULES), want);
  assert.match(printSheetHTML({ ...draft, customer: { name: "" }, terms: [] }, RULES), /AM203TEWHFB/);
});

test("the chosen plant sets the ex-works line and billing address, but keeps reworded terms", () => {
  const draft = { quoteNo: "Q", date: "2026-12-03", packing: true, terms: null, plant: "bawana", customer: { name: "" }, lines: [] };
  const text = (d, title) => termsFor(d).find((t) => t.title === title).text;
  assert.match(text(draft, "PRICES"), /Bawana \(DELHI\)/);
  assert.match(text(draft, "BILLING ADDRESS"), /F-76/);
  assert.match(text(draft, "CORRESPONDENCE ADDRESS"), /Mangolpuri/);
  assert.match(whatsappText(draft, RULES), /Ex-our Works, Bawana/);
  assert.doesNotMatch(whatsappText(draft, RULES), /Sampla/);
  const edited = { ...draft, terms: termsFor(draft).map((t) => (t.title === "DELIVERY" ? { ...t, text: "7 days" } : t)), plant: "sampla" };
  assert.match(text(edited, "PRICES"), /Sampla/);
  assert.equal(text(edited, "DELIVERY"), "7 days");
  edited.terms[0] = { title: "PRICES", text: "FOR destination" };
  assert.equal(text(edited, "PRICES"), "FOR destination");
});

test("shipping is a typed amount, separate from packing, and GST applies to it", () => {
  const lines = [{ product: "Hoist", desc: ["Model : X"], unit: 1000, qty: 1, discountPct: 0 }];
  const t = quoteTotals(lines, { packing: true, shipping: "500" }, RULES);
  assert.deepEqual([t.packing, t.shipping, t.taxable, t.gst, t.grand], [50, 500, 1550, 279, 1829]);
  assert.equal(quoteTotals(lines, { packing: false, shipping: "" }, RULES).grand, 1180);
  const draft = { quoteNo: "Q", date: "2026-12-03", packing: false, shipping: 500, terms: null, customer: { name: "" }, lines };
  assert.match(whatsappText(draft, RULES), /Shipping: Rs\. 500/);
  assert.doesNotMatch(whatsappText(draft, RULES), /Packing/);
  assert.match(printSheetHTML(draft, RULES), />Shipping</);
  assert.doesNotMatch(printSheetHTML({ ...draft, shipping: "" }, RULES), />Shipping</);
});

test("a printed lift price is used exactly, other lifts use the per-metre rate; net-price goods get no discount", () => {
  const item = { ...cpb, choices: [{ id: "standard", label: "Standard", price: 11262, includedLift: 3, extraPerM: 553, liftPrices: { "4.5": 12091, 6: 12921 } }] };
  assert.equal(priceLine(item, { lift: 4.5 }, RULES).unit, 12091);
  assert.equal(priceLine(item, { lift: 6 }, RULES).unit, 12921);
  assert.equal(priceLine(item, { lift: 9 }, RULES).unit, 11262 + 6 * 553);
  assert.equal(priceLine({ ...item, netPrice: true }, { lift: 3, discountPct: 20 }, RULES).net, 11262);
});

const prices = { families: [{ id: "a", name: "Chain Pulley Blocks", items: [cpb] }, { id: "b", name: "Electric Wire Rope Hoists", items: [ewrh] }] };
const idx = buildIndex(prices);
test("search parses capacity and lift", () => {
  assert.deepEqual(parseQuery("2 ton 6m rb1"), { tokens: ["rb1"], lift: 6, capacity: 2 });
});
test("search finds by model, alias, and capacity", () => {
  assert.equal(search(idx, "rb1")[0].item.id, "cpb-robo-1t");
  assert.equal(search(idx, "cpb 1 ton")[0].item.id, "cpb-robo-1t");
  assert.equal(search(idx, "wire rope 1t 9m")[0].lift, 9);
  assert.equal(search(idx, "ewrh")[0].item.id, "ewrh-m1-1t");
  assert.equal(search(idx, "2 ton").length, 0);
  assert.equal(search(idx, "").length, 0);
});
