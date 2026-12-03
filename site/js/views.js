// Screen renderers. Each returns an HTML string; app.js mounts it and actions.js handles the clicks.
import { esc, inr, num, tons, formatDate, amountInWords } from "./format.js";
import { icon } from "./icons.js";
import { addonsFor, choiceOf, defaultLift, fromPrice, lineNet, liftOptions, priceLine, quoteTotals } from "./pricing.js";
import { termsFor } from "./quote.js";
import { PLANTS } from "./terms.js";
import { loadHistory } from "./store.js";

export const findItem = (prices, id) => {
  for (const family of prices.families) {
    const item = family.items.find((i) => i.id === id);
    if (item) return { item, family };
  }
  return null;
};

const crumbs = (parts) => `<nav class="crumbs" aria-label="Breadcrumb">${parts
  .map(([label, href], i) => (href ? `<a href="${href}">${esc(label)}</a>` : `<span aria-current="page">${esc(label)}</span>`) + (i < parts.length - 1 ? icon("right") : ""))
  .join("")}</nav>`;

const isRecent = (date) => Date.now() - new Date(date).getTime() < 21 * 864e5;

// ---------------------------------------------------------------- home
export function renderHome(ctx) {
  const { prices, changes, draft } = ctx;
  const cards = prices.families.filter((f) => f.items.length).map((f) => {
    const priced = f.items.filter((i) => !i.priceOnRequest).length;
    const sub = priced ? `${priced} product${priced === 1 ? "" : "s"}` : "Price on request";
    return `<a class="card family" href="#/f/${f.id}"><span class="ico">${icon(f.icon, 26)}</span><strong>${esc(f.name)}</strong><span>${esc(f.blurb)}</span><span class="tag ${priced ? "" : "req"}">${sub}</span></a>`;
  }).join("");
  const recent = changes.filter((c) => isRecent(c.date) && c.id).slice(0, 5);
  return `
  <h1>What do you need a price for?</h1>
  <p class="muted">Pick a product, or type a model or size in the search box above.</p>
  ${draft.lines.length ? `<a class="card item section" href="#/quote"><span><strong>Continue your quote</strong><br><span class="muted small">${draft.lines.length} item${draft.lines.length === 1 ? "" : "s"} added</span></span><span class="price">${inr(quoteTotals(draft.lines, draft, ctx.rules).grand)}<small>incl. GST</small></span></a>` : ""}
  <div class="grid section">${cards}</div>
  ${recent.length ? `<h2>Recently changed prices</h2><div class="list section">${recent.map((c) => `<a class="card item" href="#/i/${esc(c.id)}"><span><strong>${esc(c.item)}</strong><br><span class="muted small">${formatDate(c.date)}</span></span><span class="price">${inr(c.new)}<small>was ${inr(c.old)}</small></span></a>`).join("")}</div>` : ""}`;
}

// ---------------------------------------------------------------- family
export function renderFamily(ctx, fid, q) {
  const family = ctx.prices.families.find((f) => f.id === fid);
  if (!family) return notFound("That product group was not found.");
  const cap = q.get("cap") ? Number(q.get("cap")) : null;
  const series = q.get("s");
  const caps = [...new Set(family.items.map((i) => i.capacity))].sort((a, b) => a - b);
  const seriesList = [...new Set(family.items.map((i) => i.series))];
  const items = family.items.filter((i) => (cap == null || i.capacity === cap) && (!series || i.series === series));
  const chip = (label, key, val, on) => `<button class="chip" type="button" aria-pressed="${on}" data-action="filter" data-key="${key}" data-val="${esc(val ?? "")}">${esc(label)}</button>`;
  const allPriced = family.items.every((i) => i.priceOnRequest);
  return `${crumbs([["Home", "#/"], [family.name]])}
  <h1>${esc(family.name)}</h1><p class="muted">${esc(family.blurb)}</p>
  ${allPriced ? `<div class="note warn section">${icon("info")}<span>There is no list price for this range yet. Prices are on request: call ${esc("011-46802215 / 9811628456")}.</span></div>` : ""}
  ${seriesList.length > 1 ? `<div class="section"><div class="chips" role="group" aria-label="Series">${chip("All series", "s", "", !series)}${seriesList.map((s) => chip(s, "s", s, series === s)).join("")}</div></div>` : ""}
  ${caps.length > 1 ? `<div class="section"><h2>Capacity</h2><div class="chips" role="group" aria-label="Capacity">${chip("All", "cap", "", cap == null)}${caps.map((c) => chip(`${c} T`, "cap", c, cap === c)).join("")}</div></div>` : ""}
  <div class="list section">${items.map((i) => itemCard(ctx, i)).join("") || `<p class="muted">No products match this filter.</p>`}</div>`;
}

function itemCard(ctx, item) {
  const from = fromPrice(item);
  const recent = ctx.changes.some((c) => c.id === item.id && isRecent(c.date));
  const sub = item.priceOnRequest ? item.specs.slice(1, 4).map((s) => `${s[0]}: ${s[1]}`).join(" · ") : `${item.series} · ${tons(item.capacity)}${item.choices.length > 1 ? ` · ${item.choices.length} types` : ""}`;
  return `<a class="card item" href="#/i/${esc(item.id)}"><span><strong>${esc(item.name)}</strong>${recent ? ` <span class="tag new">Price updated</span>` : ""}<br><span class="muted small">${esc(sub)}</span></span>
    <span class="price">${item.priceOnRequest || from == null ? `<span class="tag req">Price on request</span>` : `${item.choices.length > 1 || item.lift?.mode === "tiers" ? "<small>from</small>" : ""}${inr(from)}`}</span></a>`;
}

// ---------------------------------------------------------------- configurator
export function selectionFromRoute(ctx, itemId, q) {
  const found = findItem(ctx.prices, itemId);
  if (!found) return null;
  const { item, family } = found;
  const choice = choiceOf(item, q.get("c"));
  const opts = liftOptions(item, choice);
  let lift = q.get("lift") != null && q.get("lift") !== "" ? Number(q.get("lift")) : defaultLift(item, choice);
  if (opts.mode === "tiers" && !opts.tiers.some((t) => t.value === lift) && !(opts.beyond && lift > opts.beyond.from && lift <= opts.beyond.max)) lift = defaultLift(item, choice);
  const valid = new Set(addonsFor(item, choice || {}).map((a) => a.id));
  const addons = (q.get("a") || "").split(",").filter((id) => valid.has(id));
  const sel = { choiceId: choice?.id, lift, addons, qty: Math.max(1, Number(q.get("n")) || 1), discountPct: Number(q.get("d")) || 0 };
  return { item, family, choice, opts, sel, price: priceLine(item, sel, ctx.rules) };
}

export function renderItem(ctx, itemId, q) {
  const s = selectionFromRoute(ctx, itemId, q);
  if (!s) return notFound("That product was not found. Prices may have been updated.");
  const { item, family, choice, opts, sel, price } = s;
  const editing = q.get("edit");
  const head = crumbs([["Home", "#/"], [family.name, `#/f/${family.id}`], [item.name]]);
  const specs = item.specs.map(([k, v]) => `<span class="tag">${esc(k)}: ${esc(v)}</span>`).join("");

  if (item.priceOnRequest) {
    return `${head}<h1>${esc(item.name)}</h1><div class="section">${specs}</div>
      <div class="card"><h2>Price on request</h2><p>There is no list price for this product yet. Call us for a quotation.</p>
      <a class="btn primary" href="tel:+911146802215">${icon("phone")} Call 011-46802215</a></div>`;
  }

  const typeSection = item.choices.length > 1 ? `<section class="section"><h2><span class="step">1</span> Type</h2><div class="choices" role="radiogroup" aria-label="Type">${item.choices.map((c) => {
    const p = c.price ?? Math.min(...Object.values(c.tiers || { x: 0 }));
    return `<button class="choice" type="button" role="radio" aria-checked="${c.id === choice.id}" data-action="choose" data-id="${esc(c.id)}"><span class="mark">${icon("check")}</span><span class="grow">${esc(c.label)}</span><span class="p num">${c.tiers ? "from " : ""}${inr(p)}</span></button>`;
  }).join("")}</div></section>` : "";

  let lift = "";
  if (opts.mode === "tiers") {
    lift = `<section class="section"><h2><span class="step">2</span> Lift height</h2><div class="chips" role="radiogroup" aria-label="Lift height">${opts.tiers.map((t) =>
      `<button class="chip" type="button" role="radio" aria-checked="${t.value === sel.lift}" aria-pressed="${t.value === sel.lift}" ${t.available ? "" : "disabled"} data-action="lift" data-val="${t.value}">${t.value} m${t.available ? "" : " (on request)"}</button>`).join("")}</div>
      ${opts.beyond ? `<div class="field" style="margin-top:12px"><label for="lift">Longer lift (metres)</label><input id="lift" type="number" inputmode="decimal" min="${opts.beyond.from}" max="${opts.beyond.max}" step="0.5" value="${sel.lift > opts.beyond.from ? sel.lift : ""}" placeholder="above ${opts.beyond.from} m" data-action-change="liftinput" style="max-width:180px"><span class="hint">${opts.beyond.from} m price plus ${inr(opts.beyond.extraPerM)} for each extra metre.</span></div>` : `<p class="muted small" style="margin-top:8px">Need more than 12 m? Call us for a price.</p>`}</section>`;
  } else if (opts.mode === "perMetre") {
    lift = `<section class="section"><h2><span class="step">2</span> Lift height</h2>
      <div class="actions" style="align-items:center"><div class="stepper"><button type="button" aria-label="Reduce lift by half a metre" data-action="liftstep" data-d="-0.5">${icon("minus")}</button>
      <input id="lift" type="number" inputmode="decimal" min="${opts.min}" max="${opts.max}" step="0.5" value="${sel.lift}" aria-label="Lift in metres" data-action-change="liftinput"><button type="button" aria-label="Increase lift by half a metre" data-action="liftstep" data-d="0.5">${icon("plus")}</button></div><span>metres</span></div>
      <div class="chips" style="margin-top:10px">${opts.presets.map((p) => `<button class="chip" type="button" aria-pressed="${p === sel.lift}" data-action="lift" data-val="${p}">${p} m</button>`).join("")}</div>
      <p class="muted small" style="margin-top:8px">Price includes ${opts.included} m of lift. Each extra metre adds ${inr(opts.extraPerM)}.</p></section>`;
  } else if (opts.mode === "fixed" && opts.included) {
    lift = `<section class="section"><div class="note">${icon("info")}<span>This type is supplied with a standard lift of ${opts.included} m. For a longer lift, call us.</span></div></section>`;
  }

  const addons = addonsFor(item, choice);
  const addonSection = addons.length ? `<section class="section"><h2><span class="step">3</span> Optional add-ons</h2><div class="choices">${addons.map((a) =>
    `<button class="choice check" type="button" aria-pressed="${sel.addons.includes(a.id)}" data-action="addon" data-id="${esc(a.id)}"><span class="mark">${icon("check")}</span><span class="grow">${esc(a.label)}</span><span class="p num">+ ${inr(a.price)}</span></button>`).join("")}</div></section>` : "";

  const qtySection = `<section class="section"><h2><span class="step">${addons.length ? 4 : 3}</span> Quantity and discount</h2><div class="actions">
    <div class="field"><label for="qty">Quantity</label><div class="stepper"><button type="button" aria-label="One less" data-action="qty" data-d="-1">${icon("minus")}</button><input id="qty" type="number" inputmode="numeric" min="1" value="${sel.qty}" data-action-change="qtyinput"><button type="button" aria-label="One more" data-action="qty" data-d="1">${icon("plus")}</button></div></div>
    ${item.netPrice ? `<div class="note">${icon("info")}<span>Net price: no discount.</span></div>` : `<div class="field"><label for="disc">Discount %</label><input id="disc" type="number" inputmode="decimal" min="0" max="${ctx.rules.maxDiscountPercent}" step="0.5" value="${sel.discountPct || ""}" placeholder="0" data-action-change="discinput" style="width:120px"><span class="hint">Up to ${ctx.rules.maxDiscountPercent}%</span></div>`}</div></section>`;

  return `${head}<h1>${esc(item.name)}</h1><div class="section">${specs}</div>
  <div class="layout"><div>${typeSection}${lift}${addonSection}${qtySection}</div>
  <aside><div class="card summary">${summaryHTML(ctx, price, sel)}<div class="desk-only" style="margin-top:16px">${addButton(price, editing)}</div></div></aside></div>
  <div class="bar"><div class="in"><div class="amt num">${price.ok ? inr(price.net * (1 + ctx.rules.gstPercent / 100)) : "-"}<small>${price.ok ? "incl. 18% GST" : ""}</small></div>${addButton(price, editing)}</div></div>`;
}

const addButton = (price, editing) =>
  `<button class="btn primary block" type="button" data-action="addline" ${price.ok ? "" : "disabled"}>${icon("plus")} ${editing ? "Update quote line" : "Add to quote"}</button>`;

function summaryHTML(ctx, p, sel) {
  if (!p.ok) return `<h2>Price</h2><div class="note warn">${icon("alert")}<span>${esc(p.reason)}. Call 011-46802215 or choose another option.</span></div>`;
  const gst = (p.net * ctx.rules.gstPercent) / 100;
  const row = (k, v, cls = "") => `<div class="row ${cls}"><dt>${k}</dt><dd class="num">${v}</dd></div>`;
  return `<h2>Price breakdown</h2><dl>${row(esc(p.choice.label) + (p.lift ? ` (${p.lift} m)` : ""), inr(p.base))}
    ${p.liftExtra ? row(`Extra lift`, "+ " + inr(p.liftExtra)) : ""}${p.addons.map((a) => row(esc(a.label), "+ " + inr(a.price))).join("")}
    ${p.qty > 1 ? row(`Unit price`, inr(p.unit)) + row(`Quantity`, `× ${p.qty}`) : ""}
    ${p.discountAmt ? row(`Discount ${p.discountPct}%`, "- " + inr(p.discountAmt)) : ""}
    ${row("Price before GST", inr(p.net))}${row(`GST ${ctx.rules.gstPercent}%`, "+ " + inr(gst))}${row("Total payable", inr(p.net + gst), "total")}</dl>
    <p class="muted small" style="margin:10px 0 0">Ex-works price. Packing and forwarding is added on the quote.</p>`;
}

// ---------------------------------------------------------------- quote
export function renderQuote(ctx) {
  const d = ctx.draft, c = d.customer;
  if (!d.lines.length) {
    return `<div class="card empty-state">${icon("file")}<h1>Your quote is empty</h1><p class="muted">Pick a product, set the options, then press <b>Add to quote</b>.</p><a class="btn primary" href="#/">${icon("calc")} Start with a product</a></div>${historyHint()}`;
  }
  const t = quoteTotals(d.lines, d, ctx.rules);
  const f = (id, label, key, type = "text", ph = "") => `<div class="field"><label for="${id}">${label}</label><input id="${id}" type="${type}" value="${esc(c[key])}" placeholder="${ph}" data-bind="${key}" autocomplete="off"${type === "tel" ? ' inputmode="tel"' : ""}></div>`;
  return `<h1>Quotation ${d.quoteNo ? esc(d.quoteNo) : `<span class="tag">Draft</span>`}</h1>
  <p class="muted">${formatDate(d.date)} · ${d.lines.length} item${d.lines.length === 1 ? "" : "s"} · <strong id="headtotal" class="num" style="color:var(--price)">${inr(t.grand)}</strong> incl. GST</p>
  <div class="layout"><div>
    <section class="section"><h2>Items</h2><div class="list">${d.lines.map((l, i) => lineCard(l, i)).join("")}</div>
      <div class="actions" style="margin-top:12px"><a class="btn" href="#/">${icon("plus")} Add another product</a>
      <div class="field" style="flex-direction:row;align-items:center;gap:8px"><label for="alldisc" style="white-space:nowrap">Discount for all</label><input id="alldisc" type="number" min="0" max="${ctx.rules.maxDiscountPercent}" step="0.5" placeholder="%" style="width:90px" data-action-change="alldisc"></div></div></section>
    <section class="section card"><h2>Customer</h2><div class="fields">${f("c-name", "Company (M/S)", "name", "text", "Customer name")}${f("c-attn", "Kind attention", "attn", "text", "MR. / MS.")}${f("c-phone", "Phone / WhatsApp", "phone", "tel", "10-digit mobile")}${f("c-email", "E-mail", "email", "email")}</div>
      <div class="field" style="margin-top:12px">${f("c-ref", "Reference", "ref", "text", "e.g. Phone enquiry 02/12/2026")}</div></section>
    <details class="card terms section"><summary>Terms and conditions (editable)</summary><div style="margin-top:12px">${termsFor(d).map((x, i) => `<div class="term"><div class="field"><label for="t${i}">${i + 1}. ${esc(x.title)}</label><textarea id="t${i}" data-term="${i}">${esc(x.text)}</textarea></div></div>`).join("")}
      <button class="btn sm" type="button" data-action="resetterms">Restore standard terms</button></div></details>
  </div><aside><div class="card totals"><div id="totals-body">${totalsHTML(ctx, t)}</div>
    <label class="choice check" style="margin-top:12px;min-height:48px"><input type="checkbox" class="sr-only" data-action-change="packing" ${d.packing ? "checked" : ""}><span class="mark" aria-hidden="true" style="${d.packing ? "background:var(--primary);border-color:var(--primary);color:var(--on-primary)" : ""}">${icon("check")}</span><span class="grow">Add packing ${ctx.rules.packingPercent}%</span></label>
    <div class="field" style="margin-top:12px"><label for="shipping">Shipping charges (₹)</label><input id="shipping" type="number" inputmode="decimal" min="0" step="any" value="${esc(d.shipping ?? "")}" data-action-change="shipping"><span class="hint">Leave blank if none. GST ${ctx.rules.gstPercent}% applies to it.</span></div>
    <div id="plant" style="margin-top:16px"><h3 id="plant-h">Prices are ex-works from <span class="muted small">(required)</span></h3>
      <div class="choices" role="radiogroup" aria-labelledby="plant-h" style="margin-top:8px">${Object.entries(PLANTS).map(([id, p]) =>
        `<button class="choice" type="button" role="radio" aria-checked="${d.plant === id}" data-action="plant" data-id="${id}"><span class="mark">${icon("check")}</span><span class="grow">${esc(p.label)}<br><span class="muted small">${esc(p.place)}</span></span></button>`).join("")}</div></div>
    <div class="actions" style="margin-top:16px;flex-direction:column">
      <button class="btn primary block" type="button" data-action="pdf">${icon("print")} Download PDF</button>
      <button class="btn block" type="button" data-action="word">${icon("word")} Download Word file</button>
      <button class="btn block" type="button" data-action="whatsapp">${icon("chat")} Send on WhatsApp</button>
      ${ctx.canShareFiles ? `<button class="btn block" type="button" data-action="sharefile">${icon("share")} Share Word file</button>` : ""}
      <button class="btn block" type="button" data-action="savequote">${icon("check")} Save quote</button>
      <button class="btn block ghost" type="button" data-action="newquote">New quote</button></div>
  </div></aside></div>`;
}

export function totalsHTML(ctx, t) {
  const r = (k, v, cls = "") => `<div class="row ${cls}"><span>${k}</span><span class="num">${v}</span></div>`;
  return `<h2>Totals</h2>${r("Sub total", inr(t.subtotal))}${t.discount ? r("Discount", "- " + inr(t.discount)) : ""}${r("Net amount", inr(t.net))}
    ${ctx.draft.packing ? r(`Packing ${ctx.rules.packingPercent}%`, inr(t.packing)) : ""}${t.shipping ? r("Shipping", inr(t.shipping)) : ""}${r(`GST ${ctx.rules.gstPercent}%`, inr(t.gst))}${r("Total payable", inr(t.grand), "grand")}
    <p class="words">${esc(amountInWords(t.grand))}</p>${t.discount ? `<p class="words">Discount is for your reference only. The customer sees the prices after discount.</p>` : ""}`;
}

function lineCard(l, i) {
  return `<div class="card line" data-line="${esc(l.id)}"><div class="top"><div><strong>${i + 1}. ${esc(l.product)}</strong><p class="desc">${esc(l.desc.join("\n"))}</p></div>
    <div class="right num"><strong>${inr(lineNet(l))}</strong><div class="muted small">${inr(l.unit)} each</div></div></div>
    <div class="ctrls"><div class="field"><label>Quantity</label><div class="stepper"><button type="button" aria-label="One less" data-action="lineqty" data-d="-1">${icon("minus")}</button><input type="number" inputmode="numeric" min="1" value="${l.qty}" aria-label="Quantity" data-action-change="lineqtyinput"><button type="button" aria-label="One more" data-action="lineqty" data-d="1">${icon("plus")}</button></div></div>
    ${l.netPrice ? `<span class="tag">Net price, no discount</span>` : `<div class="field"><label>Discount %</label><input type="number" inputmode="decimal" min="0" step="0.5" value="${l.discountPct || ""}" placeholder="0" aria-label="Discount percent" data-action-change="linedisc"></div>`}
    <button class="btn sm" type="button" data-action="editline">${icon("edit")} Change</button><button class="btn sm danger" type="button" data-action="removeline" aria-label="Remove ${esc(l.product)}">${icon("trash")} Remove</button></div></div>`;
}
const historyHint = () => (loadHistory().length ? `<p style="text-align:center;margin-top:16px"><a href="#/history">Open a saved quote</a></p>` : "");

// ---------------------------------------------------------------- history
export function renderHistory(ctx, q) {
  const term = (q.get("find") || "").toLowerCase();
  const list = loadHistory().filter((h) => !term || `${h.quoteNo} ${h.customer.name}`.toLowerCase().includes(term));
  if (!loadHistory().length) {
    return `<div class="card empty-state">${icon("clock")}<h1>No saved quotes yet</h1><p class="muted">Quotes you save appear here, with their number, customer and total.</p></div>${backupRow(false)}`;
  }
  return `<h1>Saved quotes</h1><div class="field section"><label for="find">Search by customer or number</label><input id="find" type="search" value="${esc(q.get("find") || "")}" data-action-change="find" placeholder="Type to search"></div>
  <div class="list section">${list.map((h) => `<div class="card hist" data-id="${esc(h.id)}"><div><strong>${esc(h.customer.name || "No customer name")}</strong><br><span class="muted small">${esc(h.quoteNo)} · ${formatDate(h.date)} · ${h.lines.length} item${h.lines.length === 1 ? "" : "s"}</span></div>
    <div class="actions" style="align-items:center"><strong class="num">${inr(h.total)}</strong><button class="btn sm" type="button" data-action="openquote">Open</button><button class="btn sm" type="button" data-action="dupquote" aria-label="Duplicate ${esc(h.quoteNo)}">${icon("copy")}</button><button class="btn sm danger" type="button" data-action="delquote" aria-label="Delete ${esc(h.quoteNo)}">${icon("trash")}</button></div></div>`).join("") || `<p class="muted">Nothing matches "${esc(term)}".</p>`}</div>${backupRow(true)}`;
}
const backupRow = (any) => `<p class="muted small">Quotes are saved on this device only. ${any ? "Make a backup before changing phone or clearing browser data." : "You can restore a backup file here."}</p>
  <div class="actions section">${any ? `<button class="btn sm" type="button" data-action="backup">${icon("download")} Back up quotes</button>` : ""}<label class="btn sm" style="cursor:pointer">${icon("upload")} Restore backup<input type="file" accept="application/json" class="sr-only" data-action-change="restore"></label></div>`;

export const notFound = (msg) => `<div class="card empty-state">${icon("alert")}<h1>Not found</h1><p class="muted">${esc(msg)}</p><a class="btn primary" href="#/">Back to home</a></div>`;
