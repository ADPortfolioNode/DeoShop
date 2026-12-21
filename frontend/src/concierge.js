// DeoShop concierge commands — pure parser, no DOM, unit-testable.
// Deo 2026-12-21: zero regression means data handoffs verified
// end-to-end; the concierge can use all app functions so voice
// commands work. Voice (SpeechRecognition) and typed text feed the
// SAME parser, and every action runs the same handler a tap runs —
// no separate concierge-only path that can drift from the buttons.

export const CONCIERGE_HELP =
  "Try: “go to step 2”, “select all”, “select none”, “select <product words>”, " +
  "“add selected to flip cart”, “find buyers”, “filter source Poshmark”, " +
  "“all sources”, “search lens”, “clear filters”, “free only”, " +
  "“prepare flip”, “confirm flip”, “open <product words>”.";

const clean = (t) => String(t || "").toLowerCase().replace(/[“”"'.!?]/g, " ").replace(/\s+/g, " ").trim();

// items: [{id,title,source}], sources: [name,...]
// Returns {action, ...} or {action:"unknown", heard}.
export function parseCommand(text, items = [], sources = []) {
  const t = clean(text);
  if (!t) return { action: "unknown", heard: t };
  if (/^(help|what can you do|commands)$/.test(t)) return { action: "help" };
  let m = t.match(/(?:go to |open |show )?step ([123])\b/);
  if (m) return { action: "step", step: Number(m[1]) };
  if (/^(find buyers|find buyers for.*|go to buyers)$/.test(t)) return { action: "find-buyers" };
  if (/add (selected|them|these|all selected)? ?(to )?(the )?flip cart/.test(t) ||
      /^(add to cart|put .* in (the )?cart)$/.test(t)) return { action: "add-selected" };
  if (/^select all/.test(t)) return { action: "select-all" };
  if (/^(select none|clear selection|deselect all)/.test(t)) return { action: "select-none" };
  if (/^(all sources|clear source|show all sources)/.test(t)) return { action: "filter-source", source: "" };
  m = t.match(/^(?:filter (?:by )?source|source|only|show only|from) (.+)$/);
  if (m) {
    const want = m[1].trim();
    const hit = sources.find((s) => clean(s) === want) ||
      sources.find((s) => clean(s).includes(want) || want.includes(clean(s)));
    if (hit) return { action: "filter-source", source: hit };
    return { action: "unknown-source", heard: want, sources };
  }
  if (/^clear filters?$/.test(t)) return { action: "clear-filters" };
  if (/^free only/.test(t)) return { action: "free-only" };
  if (/^prepare( flip| cart| it)?$/.test(t)) return { action: "prepare" };
  if (/^confirm( flip| it)?$/.test(t)) return { action: "confirm" };
  m = t.match(/^(?:search|find) (.+)$/);
  if (m) return { action: "search", query: m[1].trim() };
  m = t.match(/^select (.+)$/);
  if (m) {
    const words = m[1].split(" ");
    const hits = items.filter((i) => words.every((w) => clean(i.title).includes(w)));
    return hits.length ? { action: "select", ids: hits.map((i) => i.id), titles: hits.map((i) => i.title) }
                       : { action: "unknown", heard: t };
  }
  m = t.match(/^open (.+)$/);
  if (m) {
    const words = m[1].split(" ");
    const hit = items.find((i) => words.every((w) => clean(i.title).includes(w)));
    return hit ? { action: "open", id: hit.id, title: hit.title } : { action: "unknown", heard: t };
  }
  return { action: "unknown", heard: t };
}
