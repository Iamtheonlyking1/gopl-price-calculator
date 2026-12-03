// App shell: loads prices, routes between screens, wires events. Screens live in views.js, handlers in actions.js.
import { esc, longDate } from "./format.js";
import { icon } from "./icons.js";
import { buildIndex, search } from "./search.js";
import { loadDraft, saveDraft, store } from "./store.js";
import { actions } from "./actions.js";
import { termsFor } from "./quote.js";
import { redescribe } from "./pricing.js";
import { notFound, renderFamily, renderHistory, renderHome, renderItem, renderQuote, findItem } from "./views.js";

const $ = (s) => document.querySelector(s);
const DEFAULT_RULES = { gstPercent: 18, maxDiscountPercent: 30, packingPercent: 5 };

const ctx = {
  prices: null, index: [], changes: [], rules: DEFAULT_RULES, draft: loadDraft(), route: { seg: [], q: new URLSearchParams() },
  canShareFiles: typeof navigator.canShare === "function" && (() => { try { return navigator.canShare({ files: [new File([""], "a.docx")] }); } catch { return false; } })(),
};

// ---- routing
function parseRoute() {
  const [path, qs] = (location.hash.slice(1) || "/").split("?");
  return { seg: path.split("/").filter(Boolean), q: new URLSearchParams(qs || "") };
}
ctx.go = (hash) => { if (location.hash === hash) ctx.render(); else location.hash = hash; };
ctx.setQuery = (patch) => {
  const { seg, q } = parseRoute();
  for (const [k, v] of Object.entries(patch)) (v == null || v === "") ? q.delete(k) : q.set(k, v);
  const qs = q.toString();
  history.replaceState(null, "", `#/${seg.join("/")}${qs ? `?${qs}` : ""}`);
  ctx.render(true);
};
ctx.persist = () => saveDraft(ctx.draft);

// ---- toast and dialogs
let toastTimer;
ctx.toast = (msg, action) => {
  const el = $("#toast");
  el.innerHTML = `<span>${esc(msg)}</span>${action ? `<button type="button">${esc(action.label)}</button>` : ""}`;
  el.hidden = false;
  el.querySelector("button")?.addEventListener("click", () => { action.run(); el.hidden = true; });
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (el.hidden = true), action ? 6000 : 3500);
};

// ---- rendering
ctx.render = function render(keepScroll = false) {
  if (!ctx.prices) return;
  ctx.route = parseRoute();
  const { seg, q } = ctx.route;
  const view = $("#view");
  let html, title = "GOPL Price Calculator", bar = false, tab = "calc";
  try {
    switch (seg[0]) {
      case undefined: html = renderHome(ctx); break;
      case "f": html = renderFamily(ctx, seg[1], q); title = ctx.prices.families.find((f) => f.id === seg[1])?.name || title; break;
      case "i": {
        html = renderItem(ctx, seg[1], q);
        const found = findItem(ctx.prices, seg[1]);
        bar = !!found && !found.item.priceOnRequest;
        title = found?.item.name || title;
        break;
      }
      case "quote": html = renderQuote(ctx); tab = "quote"; title = "Quote"; break;
      case "history": html = renderHistory(ctx, q); tab = "history"; title = "Saved quotes"; break;
      default: html = notFound("That page does not exist.");
    }
  } catch (err) {
    console.error(err);
    html = notFound("Something went wrong showing this page. Go back and try again.");
  }
  const y = scrollY, active = document.activeElement?.id;
  view.innerHTML = html;
  document.body.classList.toggle("has-bar", bar);
  document.title = `${title} | GOPL`;
  renderNav(tab);
  if (keepScroll) { scrollTo(0, y); if (active) document.getElementById(active)?.focus({ preventScroll: true }); }
  else { scrollTo(0, 0); view.focus({ preventScroll: true }); }
};

function renderNav(active) {
  const n = ctx.draft.lines.length;
  const link = (id, href, ico, label, badge = 0) =>
    `<a href="${href}" ${active === id ? 'aria-current="page"' : ""}>${icon(ico)}<span>${label}</span>${badge ? `<span class="badge" aria-label="${badge} items">${badge}</span>` : ""}</a>`;
  $("#nav").innerHTML = link("calc", "#/", "calc", "Calculator") + link("quote", "#/quote", "file", "Quote", n) + link("history", "#/history", "clock", "Saved");
}
ctx.refreshNav = () => renderNav(ctx.route.seg[0] === "quote" ? "quote" : ctx.route.seg[0] === "history" ? "history" : "calc");

// ---- events
document.addEventListener("click", (e) => {
  const el = e.target.closest("[data-action]");
  if (el && actions[el.dataset.action]) { e.preventDefault(); actions[el.dataset.action](ctx, el, e); }
});
document.addEventListener("change", (e) => {
  const el = e.target.closest("[data-action-change]");
  if (el && actions[el.dataset.actionChange]) actions[el.dataset.actionChange](ctx, el, e);
});
let saveTimer;
document.addEventListener("input", (e) => {
  const t = e.target;
  if (t.dataset.bind) { ctx.draft.customer[t.dataset.bind] = t.value; clearTimeout(saveTimer); saveTimer = setTimeout(ctx.persist, 300); }
  if (t.dataset.term != null) {
    ctx.draft.terms ||= termsFor(ctx.draft).map((x) => ({ ...x }));
    ctx.draft.terms[Number(t.dataset.term)].text = t.value;
    clearTimeout(saveTimer); saveTimer = setTimeout(ctx.persist, 300);
  }
});
window.addEventListener("hashchange", () => ctx.render());

// ---- search
const input = $("#q"), box = $("#results");
let hits = [], hi = -1;
function showResults() {
  const term = input.value.trim();
  if (!term) return hideResults();
  hits = search(ctx.index, term);
  box.hidden = false; input.setAttribute("aria-expanded", "true");
  box.innerHTML = hits.length ? hits.map((h, i) => `<button type="button" role="option" aria-selected="${i === hi}" data-i="${i}"><span><strong>${esc(h.item.name)}</strong><br><span class="muted small">${esc(h.family.name)}${h.item.series ? ` · ${esc(h.item.series)}` : ""}${h.lift ? ` · ${h.lift} m lift` : ""}</span></span><span class="muted small">${h.item.priceOnRequest ? "On request" : icon("right")}</span></button>`).join("")
    : `<div class="empty">No match for "${esc(term)}". Try a model (RB1), a size (2 ton) or a type (wire rope).</div>`;
}
const hideResults = () => { box.hidden = true; input.setAttribute("aria-expanded", "false"); hi = -1; };
function pick(i) {
  const h = hits[i];
  if (!h) return;
  const lift = h.lift && h.item.lift && (h.item.lift.mode !== "tiers" || h.item.lift.tiers.includes(h.lift)) ? `?lift=${h.lift}` : "";
  hideResults(); input.value = ""; input.blur();
  ctx.go(`#/i/${h.item.id}${lift}`);
}
input.addEventListener("input", () => { hi = -1; showResults(); });
input.addEventListener("keydown", (e) => {
  if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); hi = (hi + (e.key === "ArrowDown" ? 1 : -1) + hits.length) % Math.max(1, hits.length); showResults(); }
  else if (e.key === "Enter") { e.preventDefault(); pick(hi >= 0 ? hi : 0); }
  else if (e.key === "Escape") { hideResults(); input.value = ""; }
});
box.addEventListener("click", (e) => { const b = e.target.closest("[data-i]"); if (b) pick(Number(b.dataset.i)); });
document.addEventListener("click", (e) => { if (!e.target.closest(".search")) hideResults(); });

// ---- theme, data checks
function applyTheme(t) {
  if (t) document.documentElement.dataset.theme = t; else delete document.documentElement.dataset.theme;
  const dark = t ? t === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  $("#theme").innerHTML = icon(dark ? "sun" : "moon");
  $("#theme").setAttribute("aria-label", dark ? "Switch to light theme" : "Switch to dark theme");
}
applyTheme(store.get("gopl.theme", null));
$("#theme").addEventListener("click", () => {
  const dark = document.documentElement.dataset.theme ? document.documentElement.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
  const next = dark ? "light" : "dark"; store.set("gopl.theme", next); applyTheme(next);
});
$("#checks").addEventListener("click", () => {
  const w = ctx.prices?.warnings || [];
  const dlg = $("#dlg");
  dlg.innerHTML = `<h2>Data checks</h2><p class="muted small">Prices are read automatically from the cost sheet. These notes show anything the sync could not use.</p>
    ${w.length ? `<ul>${w.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : "<p>All checks passed.</p>"}<button class="btn primary" type="button" id="dlg-close">Close</button>`;
  dlg.showModal();
  $("#dlg-close").addEventListener("click", () => dlg.close());
});

// ---- boot
async function loadPrices() {
  let fresh = null;
  try {
    const r = await fetch("data/prices.json", { cache: "no-cache" });
    if (!r.ok) throw new Error(r.status);
    fresh = await r.json();
    store.set("gopl.prices", fresh);
  } catch {
    fresh = store.get("gopl.prices", null);
    if (fresh) $("#status").innerHTML = `<div class="note warn">${icon("alert")}<span>You are offline. Showing prices saved on ${esc(longDate(fresh.updatedAt))}.</span></div>`;
  }
  if (!fresh) throw new Error("no prices");
  try { ctx.changes = await (await fetch("data/changes.json", { cache: "no-cache" })).json(); } catch { ctx.changes = []; }
  return fresh;
}

try {
  ctx.prices = await loadPrices();
  ctx.rules = { ...DEFAULT_RULES, ...ctx.prices.rules };
  ctx.index = buildIndex(ctx.prices);
  redescribe(ctx.draft.lines, ctx.prices);
  ctx.persist();
  $("#updated").textContent = `${ctx.prices.priceList || `Prices dated ${longDate(ctx.prices.updatedAt)}`}. Ex-works prices, excluding GST.`;
  ctx.render();
} catch {
  $("#view").innerHTML = `<div class="card empty-state">${icon("alert")}<h1>Prices could not be loaded</h1><p class="muted">Check your internet connection and try again.</p><button class="btn primary" onclick="location.reload()">Try again</button></div>`;
}
if ("serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost")) navigator.serviceWorker.register("sw.js").catch(() => {});
