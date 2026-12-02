// Quick search: "2 ton 6m", "RB1", "wire rope 5t", "cpb", "hoist". Pure functions, unit-tested.
const ALIASES = {
  cpb: "chain pulley block", pulley: "chain pulley", ewrh: "wire rope hoist", wrh: "wire rope hoist",
  ech: "electric chain hoist", ewm: "electric winch", gbt: "trolley", ppt: "trolley", hwf: "worm gear winch",
  kcw: "crab winch", hcw: "crab winch", hjc: "floor crane", hst: "scissor table", hds: "scissor table",
};
const norm = (s) => String(s).toLowerCase().replace(/[^a-z0-9. ]+/g, " ").replace(/\s+/g, " ").trim();
const compact = (s) => s.replace(/[ .]/g, "");

export function buildIndex(prices) {
  const out = [];
  for (const family of prices.families) {
    for (const item of family.items) {
      const labels = item.choices.map((c) => c.label).join(" ");
      const text = norm(`${item.name} ${item.model} ${item.series} ${family.name} ${labels}`);
      out.push({ item, family, text, flat: compact(text) });
    }
  }
  return out;
}

export function parseQuery(q) {
  let rest = ` ${norm(q)} `;
  let lift = null, capacity = null;
  rest = rest.replace(/ (\d+(?:\.\d+)?) ?(?:m|mtr|mtrs|meter|meters|metre|metres)(?= )/, (_, n) => ((lift = Number(n)), " "));
  rest = rest.replace(/ (\d+(?:\.\d+)?) ?(?:t|ton|tons|tonne|tonnes)(?= )/, (_, n) => ((capacity = Number(n)), " "));
  const tokens = rest.split(" ").filter(Boolean).flatMap((t) => (ALIASES[t] ? ALIASES[t].split(" ") : [t]));
  return { tokens, lift, capacity };
}

export function search(index, query, limit = 8) {
  const { tokens, lift, capacity } = parseQuery(query);
  if (!tokens.length && capacity == null) return [];
  const results = [];
  for (const e of index) {
    if (capacity != null && e.item.capacity !== capacity) continue;
    let score = capacity != null ? 5 : 0;
    let ok = true;
    for (const t of tokens) {
      if (/^\d+(\.\d+)?$/.test(t) && capacity == null) {
        if (e.item.capacity === Number(t)) { score += 4; continue; }
      }
      const words = e.text.split(" ");
      if (words.some((w) => w === t)) score += 3;
      else if (words.some((w) => w.startsWith(t))) score += 2;
      else if (e.flat.includes(compact(t))) score += 1;
      else { ok = false; break; }
    }
    if (!ok) continue;
    if (e.item.priceOnRequest) score -= 1;
    results.push({ ...e, lift, score });
  }
  results.sort((a, b) => b.score - a.score || a.item.capacity - b.item.capacity);
  return results.slice(0, limit);
}
