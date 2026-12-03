// Click and change handlers. Each receives (ctx, element, event). State changes go through ctx.persist().
import { inr } from "./format.js";
import { describe, lineNet, productName, quoteTotals, redescribe } from "./pricing.js";
import { buildDocx, docxFileName, download, printSheetHTML, whatsappText, whatsappUrl } from "./quote.js";
import { deleteFromHistory, emptyDraft, loadHistory, nextQuoteNo, saveToHistory, store, uid } from "./store.js";
import { PLANTS } from "./terms.js";
import { selectionFromRoute, totalsHTML } from "./views.js";

const clone = (o) => JSON.parse(JSON.stringify(o));
const itemId = (ctx) => ctx.route.seg[1];
const lineOf = (ctx, el) => ctx.draft.lines.find((l) => l.id === el.closest("[data-line]")?.dataset.line);
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

function current(ctx) {
  return selectionFromRoute(ctx, itemId(ctx), ctx.route.q);
}

/** Nothing goes to a customer until the supplying plant has been chosen. */
function readyToSend(ctx) {
  if (!PLANTS[ctx.draft.plant]) {
    const box = document.getElementById("plant");
    box?.scrollIntoView({ block: "center" });
    box?.querySelector("button")?.focus({ preventScroll: true });
    ctx.toast("Choose Plant 1 (Bawana) or Plant 2 (Sampla) first");
    return false;
  }
  return saveQuote(ctx, true);
}

export function saveQuote(ctx, quiet = false) {
  const d = ctx.draft;
  if (!d.lines.length) return false;
  if (!d.quoteNo) d.quoteNo = nextQuoteNo(new Date());
  saveToHistory(d, quoteTotals(d.lines, d, ctx.rules));
  ctx.persist();
  if (!quiet) ctx.toast(`Saved as ${d.quoteNo}`);
  return true;
}

function refreshQuoteNumbers(ctx) {
  const t = quoteTotals(ctx.draft.lines, ctx.draft, ctx.rules);
  const head = document.getElementById("headtotal");
  if (head) head.textContent = inr(t.grand);
  const body = document.getElementById("totals-body");
  if (body) body.innerHTML = totalsHTML(ctx, t);
  for (const l of ctx.draft.lines) {
    const box = document.querySelector(`[data-line="${l.id}"] .right`);
    if (box) box.innerHTML = `<strong>${inr(lineNet(l))}</strong><div class="muted small">${inr(l.unit)} each</div>`;
  }
}

export const actions = {
  // ---- product list and configurator
  filter: (ctx, el) => ctx.setQuery({ [el.dataset.key]: el.dataset.val || null }),
  choose(ctx, el) {
    const s = current(ctx);
    const next = s.item.choices.find((c) => c.id === el.dataset.id);
    // keep the chosen lift when the new type offers it, otherwise fall back to that type's default
    const keep = s.item.lift?.mode === "tiers" ? next.tiers?.[String(s.sel.lift)] != null || (s.sel.lift > 12 && !!next.extraPerM) : s.item.lift?.mode === "per-metre" ? !!next.extraPerM : false;
    ctx.setQuery({ c: next.id, lift: keep ? s.sel.lift : null });
  },
  lift: (ctx, el) => ctx.setQuery({ lift: el.dataset.val }),
  liftstep(ctx, el) {
    const s = current(ctx);
    if (!s || s.opts.mode !== "perMetre") return;
    ctx.setQuery({ lift: clamp(s.sel.lift + Number(el.dataset.d), s.opts.min, s.opts.max) });
  },
  liftinput(ctx, el) {
    const s = current(ctx);
    const v = Number(el.value);
    if (s?.opts.beyond) {
      return ctx.setQuery({ lift: v > s.opts.beyond.from ? clamp(Math.round(v * 2) / 2, s.opts.beyond.from, s.opts.beyond.max) : s.opts.beyond.from });
    }
    if (!s || s.opts.mode !== "perMetre") return;
    ctx.setQuery({ lift: Number.isFinite(v) && v > 0 ? clamp(Math.round(v * 2) / 2, s.opts.min, s.opts.max) : s.opts.included });
  },
  addon(ctx, el) {
    const s = current(ctx);
    const set = new Set(s.sel.addons);
    set.has(el.dataset.id) ? set.delete(el.dataset.id) : set.add(el.dataset.id);
    ctx.setQuery({ a: [...set].join(",") || null });
  },
  qty: (ctx, el) => ctx.setQuery({ n: Math.max(1, (current(ctx).sel.qty || 1) + Number(el.dataset.d)) }),
  qtyinput: (ctx, el) => ctx.setQuery({ n: Math.max(1, Math.floor(Number(el.value)) || 1) }),
  discinput: (ctx, el) => ctx.setQuery({ d: clamp(Number(el.value) || 0, 0, ctx.rules.maxDiscountPercent) || null }),

  addline(ctx) {
    const s = current(ctx);
    if (!s?.price.ok) return;
    const { item, family, choice, sel, price } = s;
    const desc = describe(family, item, choice, { lift: price.lift, addons: price.addons.map((a) => a.id) });
    const line = {
      id: ctx.route.q.get("edit") || uid(), itemId: item.id, netPrice: !!item.netPrice, product: productName(family, item), desc, unit: price.unit,
      qty: sel.qty, discountPct: sel.discountPct, sel: { c: choice.id, lift: sel.lift, a: sel.addons.join(","), n: sel.qty, d: sel.discountPct },
      priceDate: ctx.prices.updatedAt,
    };
    const i = ctx.draft.lines.findIndex((l) => l.id === line.id);
    if (i >= 0) ctx.draft.lines[i] = line; else ctx.draft.lines.push(line);
    ctx.persist();
    if (i >= 0) { ctx.go("#/quote"); ctx.toast("Quote line updated"); }
    else ctx.toast(`${item.name} added to quote`, { label: "View quote", run: () => ctx.go("#/quote") });
    ctx.refreshNav();
  },

  // ---- quote lines
  lineqty(ctx, el) {
    const l = lineOf(ctx, el);
    l.qty = Math.max(1, l.qty + Number(el.dataset.d));
    el.parentElement.querySelector("input").value = l.qty;
    ctx.persist(); refreshQuoteNumbers(ctx);
  },
  lineqtyinput(ctx, el) { const l = lineOf(ctx, el); l.qty = Math.max(1, Math.floor(Number(el.value)) || 1); el.value = l.qty; ctx.persist(); refreshQuoteNumbers(ctx); },
  linedisc(ctx, el) { const l = lineOf(ctx, el); l.discountPct = clamp(Number(el.value) || 0, 0, ctx.rules.maxDiscountPercent); el.value = l.discountPct || ""; ctx.persist(); refreshQuoteNumbers(ctx); },
  alldisc(ctx, el) {
    const v = clamp(Number(el.value) || 0, 0, ctx.rules.maxDiscountPercent);
    ctx.draft.lines.forEach((l) => (l.discountPct = l.netPrice ? 0 : v));
    ctx.persist(); ctx.render();
  },
  editline(ctx, el) {
    const l = lineOf(ctx, el);
    const p = new URLSearchParams({ ...Object.fromEntries(Object.entries(l.sel).filter(([, v]) => v !== "" && v != null && v !== 0)), edit: l.id });
    ctx.go(`#/i/${l.itemId}?${p}`);
  },
  removeline(ctx, el) {
    const l = lineOf(ctx, el);
    const at = ctx.draft.lines.indexOf(l);
    ctx.draft.lines.splice(at, 1);
    ctx.persist(); ctx.render(); ctx.refreshNav();
    ctx.toast("Item removed", { label: "Undo", run: () => { ctx.draft.lines.splice(at, 0, l); ctx.persist(); ctx.render(); ctx.refreshNav(); } });
  },
  shipping(ctx, el) {
    const v = Math.max(0, Number(el.value) || 0);
    ctx.draft.shipping = v || "";
    el.value = ctx.draft.shipping;
    ctx.persist(); refreshQuoteNumbers(ctx);
  },
  packing(ctx, el) { ctx.draft.packing = el.checked; ctx.persist(); ctx.render(); },
  resetterms(ctx) { ctx.draft.terms = null; ctx.persist(); ctx.render(); },

  // ---- quote output
  plant(ctx, el) { ctx.draft.plant = el.dataset.id; ctx.persist(); ctx.render(true); },
  savequote: (ctx) => { if (saveQuote(ctx)) ctx.render(); },
  pdf(ctx) {
    if (!readyToSend(ctx)) return;
    const sheet = document.getElementById("print-sheet");
    sheet.innerHTML = printSheetHTML(ctx.draft, ctx.rules);
    const title = document.title;
    document.title = ctx.draft.quoteNo.replace(/[^A-Za-z0-9-]+/g, "-");
    window.addEventListener("afterprint", () => { document.title = title; }, { once: true });
    ctx.render();
    setTimeout(() => window.print(), 150);
  },
  async word(ctx, el) {
    if (!readyToSend(ctx)) return;
    el.disabled = true;
    try { download(await buildDocx(ctx.draft, ctx.rules), docxFileName(ctx.draft)); ctx.toast("Word file downloaded"); }
    catch (err) { ctx.toast(err.message || "Could not make the Word file"); }
    el.disabled = false;
    ctx.render();
  },
  whatsapp(ctx) {
    if (!readyToSend(ctx)) return;
    window.open(whatsappUrl(ctx.draft.customer.phone, whatsappText(ctx.draft, ctx.rules)), "_blank", "noopener");
    ctx.render();
  },
  async sharefile(ctx) {
    if (!readyToSend(ctx)) return;
    try {
      const blob = await buildDocx(ctx.draft, ctx.rules);
      const file = new File([blob], docxFileName(ctx.draft), { type: blob.type });
      await navigator.share({ files: [file], title: ctx.draft.quoteNo, text: whatsappText(ctx.draft, ctx.rules) });
    } catch (err) { if (err.name !== "AbortError") ctx.toast("Sharing is not available here. Use Download instead."); }
    ctx.render();
  },
  newquote(ctx) {
    if (ctx.draft.lines.length) saveQuote(ctx, true);
    const no = ctx.draft.quoteNo;
    ctx.draft = emptyDraft();
    ctx.persist(); ctx.go("#/"); ctx.refreshNav();
    ctx.toast(no ? `${no} saved. New quote started.` : "New quote started");
  },

  // ---- history
  find: (ctx, el) => ctx.setQuery({ find: el.value || null }),
  openquote(ctx, el) {
    const h = loadHistory().find((x) => x.id === el.closest("[data-id]").dataset.id);
    if (!h) return;
    if (ctx.draft.lines.length && ctx.draft.id !== h.id) saveQuote(ctx, true);
    ctx.draft = clone(h);
    redescribe(ctx.draft.lines, ctx.prices);
    ctx.persist(); ctx.go("#/quote"); ctx.refreshNav();
  },
  dupquote(ctx, el) {
    const h = loadHistory().find((x) => x.id === el.closest("[data-id]").dataset.id);
    if (!h) return;
    if (ctx.draft.lines.length) saveQuote(ctx, true);
    ctx.draft = { ...clone(h), id: uid(), quoteNo: null, date: new Date().toISOString() };
    redescribe(ctx.draft.lines, ctx.prices);
    ctx.persist(); ctx.go("#/quote"); ctx.refreshNav();
    ctx.toast("Copied. It gets a new number when you save it.");
  },
  delquote(ctx, el) {
    const id = el.closest("[data-id]").dataset.id;
    const h = loadHistory().find((x) => x.id === id);
    if (h && confirm(`Delete quote ${h.quoteNo}? This cannot be undone.`)) { deleteFromHistory(id); ctx.render(); }
  },
  backup() {
    const blob = new Blob([JSON.stringify({ quotes: loadHistory(), counters: store.get("gopl.counters", {}) }, null, 1)], { type: "application/json" });
    download(blob, `gopl-quotes-${new Date().toISOString().slice(0, 10)}.json`);
  },
  async restore(ctx, el) {
    try {
      const data = JSON.parse(await el.files[0].text());
      const incoming = Array.isArray(data) ? data : data.quotes;
      if (!Array.isArray(incoming) || incoming.some((q) => !q.id || !Array.isArray(q.lines))) throw new Error("bad file");
      const have = new Map(loadHistory().map((q) => [q.id, q]));
      incoming.forEach((q) => have.set(q.id, q));
      store.set("gopl.quotes", [...have.values()].sort((a, b) => (b.savedAt || "").localeCompare(a.savedAt || "")));
      if (data.counters) store.set("gopl.counters", Object.fromEntries(Object.entries({ ...store.get("gopl.counters", {}), ...data.counters }).map(([k, v]) => [k, Math.max(v, store.get("gopl.counters", {})[k] || 0)])));
      ctx.toast(`Restored ${incoming.length} quotes`); ctx.render();
    } catch { ctx.toast("That file is not a valid quotes backup"); }
  },
};
