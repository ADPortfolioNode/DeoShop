// DeoShop noir catalog — pure sort / filter / categorize logic.
// Deo 2026-12-18: sort, filter, categorize by category / title /
// description / meta / tags. Dynamic counts from the actual data,
// never hardcoded. No DOM here so it is unit-testable in Node.

export const SORTS = [
  { id: "likely", label: "Likely profit — highest first" },
  { id: "chance", label: "Chance it sells — highest first" },
  { id: "profit", label: "Profit — highest first" },
  { id: "price-low", label: "Sale price — lowest first" },
  { id: "price-high", label: "Sale price — highest first" },
  { id: "newest", label: "Newest first" },
  { id: "title", label: "Title A–Z" },
];

const num = (v) => (v === null || v === undefined || Number.isNaN(Number(v)) ? null : Number(v));

// Everything searchable about a product, one lowercase haystack:
// title, description, category, condition, location, source, notes,
// tags, and every meta key + value.
export function haystack(item) {
  const meta = item.meta && typeof item.meta === "object"
    ? Object.entries(item.meta).flatMap(([k, v]) => [k, String(v)])
    : [];
  return [
    item.title, item.description, item.category, item.condition,
    item.location, item.source, item.notes,
    ...(Array.isArray(item.tags) ? item.tags : []),
    ...meta,
  ].filter(Boolean).join(" ").toLowerCase();
}

export function matchesQuery(item, query) {
  const q = (query || "").trim().toLowerCase();
  if (!q) return true;
  const hay = haystack(item);
  return q.split(/\s+/).every((word) => hay.includes(word));
}

// The one source label every screen uses (Deo 2026-12-21: items
// visible from each source, filter works across all sources).
export function sourceOf(item) {
  const s = String(item.source || "").trim();
  if (s) return s;
  const sys = item.meta && item.meta.source_system;
  if (sys === "stainlessdeoism") return "StainlessDeoism.biz";
  if (sys === "deliverable_find") return "Deliverable find";
  return "No source named";
}

// Category + tag + source facets with live counts, derived from data.
export function facets(items) {
  const categories = new Map();
  const tags = new Map();
  const sources = new Map();
  for (const item of items) {
    const src = sourceOf(item);
    sources.set(src, (sources.get(src) || 0) + 1);
    const cat = (item.category || "").trim();
    if (cat) categories.set(cat, (categories.get(cat) || 0) + 1);
    for (const tag of Array.isArray(item.tags) ? item.tags : []) {
      const t = String(tag).trim();
      if (t) tags.set(t, (tags.get(t) || 0) + 1);
    }
  }
  const byCountThenName = (a, b) => b.count - a.count || a.name.localeCompare(b.name);
  return {
    categories: [...categories].map(([name, count]) => ({ name, count })).sort(byCountThenName),
    tags: [...tags].map(([name, count]) => ({ name, count })).sort(byCountThenName),
    sources: [...sources].map(([name, count]) => ({ name, count })).sort(byCountThenName),
  };
}

const COMPARATORS = {
  likely: (a, b) => (num(b.likely_profit) ?? -Infinity) - (num(a.likely_profit) ?? -Infinity),
  chance: (a, b) => (num(b.probability_pct) ?? -1) - (num(a.probability_pct) ?? -1),
  profit: (a, b) => (num(b.profit) ?? -Infinity) - (num(a.profit) ?? -Infinity),
  "price-low": (a, b) => (num(a.sale_price) ?? Infinity) - (num(b.sale_price) ?? Infinity),
  "price-high": (a, b) => (num(b.sale_price) ?? -Infinity) - (num(a.sale_price) ?? -Infinity),
  newest: (a, b) => String(b.created_at || "").localeCompare(String(a.created_at || "")),
  title: (a, b) => String(a.title || "").localeCompare(String(b.title || "")),
};

// filter: { query, category, tag, source, freeOnly } — empty = "all".
// Source filter works across every source in the catalog.
export function applyCatalog(items, { query = "", category = "", tag = "", source = "", freeOnly = false, sort = "likely" } = {}) {
  const out = items.filter((item) =>
    matchesQuery(item, query) &&
    (!source || sourceOf(item) === source) &&
    (!category || (item.category || "") === category) &&
    (!tag || (Array.isArray(item.tags) && item.tags.includes(tag))) &&
    (!freeOnly || !(num(item.buy_in) > 0))
  );
  const cmp = COMPARATORS[sort] || COMPARATORS.likely;
  return [...out].sort((a, b) => cmp(a, b) || String(a.title || "").localeCompare(String(b.title || "")));
}
