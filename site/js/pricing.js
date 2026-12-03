// Pure pricing rules. No DOM, no storage: everything here is unit-tested.
import { round2 } from "./format.js";

export const choiceOf = (item, id) => item.choices.find((c) => c.id === id) || item.choices[0];

/** What lift controls does this item + choice offer? */
export function liftOptions(item, choice) {
  const cfg = item.lift;
  if (!cfg || !choice) return { mode: "none" };
  if (cfg.mode === "tiers") {
    const tiers = cfg.tiers.map((t) => ({ value: t, available: choice.tiers?.[String(t)] != null }));
    const top = Math.max(...cfg.tiers);
    // longer than the top tier: top-tier price plus the per-metre rate
    const beyond = choice.extraPerM && choice.tiers?.[String(top)] != null ? { from: top, max: cfg.max, extraPerM: choice.extraPerM } : null;
    return { mode: "tiers", tiers, beyond };
  }
  if (choice.extraPerM) {
    return { mode: "perMetre", included: choice.includedLift ?? cfg.included, min: cfg.min, max: cfg.max, presets: cfg.presets, extraPerM: choice.extraPerM, listed: choice.liftPrices || {} };
  }
  return { mode: "fixed", included: choice.includedLift ?? null };
}

export const defaultLift = (item, choice) => {
  const o = liftOptions(item, choice);
  if (o.mode === "tiers") return (o.tiers.find((t) => t.available) || o.tiers[0]).value;
  if (o.mode === "perMetre") return o.included;
  return null;
};

/** Unit price after the (internal) discount. This is the only price a customer ever sees. */
export const netUnit = (unit, discountPct) => round2(unit * (1 - (discountPct || 0) / 100));
export const lineNet = (l) => round2(netUnit(l.unit, l.discountPct) * l.qty);

export const addonsFor = (item, choice) => item.addons.filter((a) => !a.appliesTo || a.appliesTo.includes(choice.id));

/**
 * Price one configured product.
 * sel = { choiceId, lift, addons: [ids], qty, discountPct }
 * Returns { ok, reason, unit, base, liftExtra, addons, qty, gross, discountPct, discountAmt, net }
 */
export function priceLine(item, sel, rules) {
  if (item.priceOnRequest || !item.choices.length) return { ok: false, reason: "Price on request" };
  const choice = choiceOf(item, sel.choiceId);
  const opts = liftOptions(item, choice);
  const qty = Math.max(1, Math.floor(Number(sel.qty) || 1));
  const discountPct = item.netPrice ? 0 : Math.min(rules.maxDiscountPercent, Math.max(0, Number(sel.discountPct) || 0));

  let base, liftExtra = 0, lift = null;
  if (opts.mode === "tiers") {
    lift = Number(sel.lift ?? defaultLift(item, choice));
    const long = opts.beyond && lift > opts.beyond.from;
    base = choice.tiers?.[String(long ? opts.beyond.from : lift)];
    if (base == null) return { ok: false, reason: `${lift} m lift: price on request` };
    if (long) liftExtra = round2((lift - opts.beyond.from) * opts.beyond.extraPerM);
  } else {
    base = choice.price;
    if (base == null) return { ok: false, reason: "Price on request" };
    if (opts.mode === "perMetre") {
      lift = Math.max(opts.min, Number(sel.lift ?? opts.included) || opts.included);
      // a lift printed in the price list uses that exact price; others are base + metres x rate
      liftExtra = opts.listed[String(lift)] != null ? round2(opts.listed[String(lift)] - base) : round2(Math.max(0, lift - opts.included) * opts.extraPerM);
    } else if (opts.mode === "fixed") {
      lift = opts.included;
    }
  }

  const chosen = addonsFor(item, choice).filter((a) => (sel.addons || []).includes(a.id));
  const addonTotal = chosen.reduce((s, a) => s + a.price, 0);
  const unit = round2(base + liftExtra + addonTotal);
  const gross = round2(unit * qty);
  const net = lineNet({ unit, qty, discountPct });
  return {
    ok: true, unit, base, liftExtra, lift, addons: chosen.map((a) => ({ id: a.id, label: a.label, price: a.price })),
    qty, gross, discountPct, discountAmt: round2(gross - net), net, choice,
  };
}

/** Quote totals from stored lines ({unit, qty, discountPct}). */
export function quoteTotals(lines, { packing, shipping }, rules) {
  const subtotal = round2(lines.reduce((s, l) => s + l.unit * l.qty, 0));
  const net = round2(lines.reduce((s, l) => s + lineNet(l), 0));
  const discount = round2(subtotal - net);
  const packingAmt = packing ? round2((net * rules.packingPercent) / 100) : 0;
  const shippingAmt = round2(Math.max(0, Number(shipping) || 0)); // typed in per quote
  const taxable = round2(net + packingAmt + shippingAmt);
  const gst = round2((taxable * rules.gstPercent) / 100);
  return { subtotal, discount, net, packing: packingAmt, shipping: shippingAmt, taxable, gst, grand: round2(taxable + gst) };
}

/** The kind of machine, in the singular: "Electric Chain Hoist", "Worm gear winch". */
export const productName = (family, item) =>
  family.id === "manual-winch" || family.id === "hydraulics" ? item.series : family.name.replace(/s$/, "");

/** Description printed on a quote line. Model, capacity, machine type and lift (where it lifts by chain or rope). */
export function describe(family, item, choice, { lift, addons = [] }) {
  const tiered = item.lift?.mode === "tiers";
  const model = choice.listName
    ? `${choice.listName}${tiered && lift ? ` - ${lift} Mtr` : ""}${choice.listSuffix || ""}`
    : item.model;
  const part = tiered ? choice.partNos?.[String(lift)] : choice.partNo;
  const extras = addonsFor(item, choice).filter((a) => addons.includes(a.id)).map((a) => a.label);
  return [
    `Model : ${model}`,
    part && part !== model ? `Part No. : ${part}` : null,
    `Capacity : ${item.capacity} Ton`,
    `Type : ${productName(family, item)}${choice.label === "Standard" ? "" : ` (${choice.label})`}`,
    lift ? `Lift : ${lift} Mtr.` : null,
    extras.length ? `Add-ons : ${extras.join(", ")}` : null,
  ].filter(Boolean);
}

/** Bring the descriptions of saved quote lines up to date (prices are left exactly as quoted). */
export function redescribe(lines, prices) {
  const items = new Map(prices.families.flatMap((f) => f.items.map((i) => [i.id, [f, i]])));
  for (const line of lines) {
    const [family, item] = items.get(line.itemId) || [];
    const choice = item?.choices.find((c) => c.id === line.sel?.c);
    if (choice) line.desc = describe(family, item, choice, { lift: Number(line.sel.lift) || null, addons: String(line.sel.a || "").split(",") });
  }
  return lines;
}

/** Cheapest price shown on product cards ("from ₹…"). */
export function fromPrice(item) {
  const prices = item.choices.flatMap((c) => (c.price != null ? [c.price] : Object.values(c.tiers || {})));
  return prices.length ? Math.min(...prices) : null;
}
