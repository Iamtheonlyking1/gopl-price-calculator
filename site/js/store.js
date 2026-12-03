// localStorage wrapper. Every access is guarded: private windows or blocked storage must never break the app.
import { financialYear } from "./format.js";

const mem = new Map();
export const store = {
  get(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw == null ? (mem.has(key) ? mem.get(key) : fallback) : JSON.parse(raw);
    } catch { return mem.has(key) ? mem.get(key) : fallback; }
  },
  set(key, value) {
    mem.set(key, value);
    try { localStorage.setItem(key, JSON.stringify(value)); return true; } catch { return false; }
  },
};

export const uid = () => Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);

/** GOPL/Q/2026-27/0001. The counter lives on this device, one per financial year. */
export function nextQuoteNo(date = new Date()) {
  const fy = financialYear(date);
  const counters = store.get("gopl.counters", {});
  counters[fy] = (counters[fy] || 0) + 1;
  store.set("gopl.counters", counters);
  return `GOPL/Q/${fy}/${String(counters[fy]).padStart(4, "0")}`;
}

export const emptyDraft = () => ({
  id: uid(), quoteNo: null, date: new Date().toISOString(), customer: { name: "", attn: "", phone: "", email: "", ref: "" },
  packing: true, shipping: "", lines: [], terms: null,
});

export const loadDraft = () => store.get("gopl.draft", null) || emptyDraft();
export const saveDraft = (d) => store.set("gopl.draft", d);
export const loadHistory = () => store.get("gopl.quotes", []);
export function saveToHistory(draft, totals) {
  const list = loadHistory().filter((q) => q.id !== draft.id);
  list.unshift({ ...JSON.parse(JSON.stringify(draft)), savedAt: new Date().toISOString(), total: totals.grand });
  return store.set("gopl.quotes", list.slice(0, 500));
}
export const deleteFromHistory = (id) => store.set("gopl.quotes", loadHistory().filter((q) => q.id !== id));
