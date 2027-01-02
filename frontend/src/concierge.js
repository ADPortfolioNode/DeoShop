// DeoShop concierge commands — pure parser, no DOM, unit-testable.
// Deo 2026-12-21: zero regression means data handoffs verified
// end-to-end; the concierge can use all app functions so voice
// commands work. Voice (SpeechRecognition) and typed text feed the
// SAME parser, and every action runs the same handler a tap runs —
// no separate concierge-only path that can drift from the buttons.

export const CONCIERGE_HELP =
  "Try: “next”, “back”, “where am I”, “more tools”, “simple view”, " +
  "“go to step 2”, “select all”, “select none”, “select <product words>”, " +
  "“add selected to flip cart”, “find buyers”, “filter source Poshmark”, " +
  "“all sources”, “search lens”, “clear filters”, “free only”, " +
  "“prepare flip”, “confirm flip”, “who are you”, “park <thought>”, “recall”, “what was i doing”, “open <product words>”, “who's looking for <product>”, “find buyers for <product>”, “wholesale outlets for <product>”, “wholesale buyers for <product>”, “franchise buyers for <product>”, “printful cost for <product>”, “bulk price for <product>”, “profit for <product>”, “sync printful costs”, “containers 11423”.";

const clean = (t) => String(t || "").toLowerCase().replace(/[“”"'.!?]/g, " ").replace(/\s+/g, " ").trim();

// items: [{id,title,source}], sources: [name,...]
// Returns {action, ...} or {action:"unknown", heard}.
export function parseCommand(text, items = [], sources = []) {
  const t = clean(text);
  if (!t) return { action: "unknown", heard: t };
  if (/^(help|what can you do|commands)$/.test(t)) return { action: "help" };
  // Chat inspection (NEXT_TOUCH 9): one concierge identity, park +
  // recall, distraction recovery, empty search asks never guesses.
  if (/^(who are you|your name|identify yourself)$/.test(t))
    return { action: "chat", reply: "I am the DeoShop concierge — one concierge for this retail shop. My clones report to me and I boil it down to one answer. Next: say where am I, or tap Next." };
  let park = String(text || "").match(/^\s*park\s+(.+)$/i);
  if (park) return { action: "park", thought: park[1].trim() };
  if (/^(recall|parked|my parked thoughts|what did i park)$/.test(t)) return { action: "recall" };
  if (/^(what was i doing|i m lost|im lost|lost|resume|where was i)$/.test(t)) return { action: "progress" };
  if (/^(search|find)$/.test(t)) return { action: "search-ask" };
  if (/^and free( only)?$/.test(t)) return { action: "free-only" };
  if (/^(hi|hello|hey|how are you|thanks|thank you)$/.test(t)) return { action: "chat", reply: "Hi Deo — friendly concierge here. Ask me who's looking for an item, say find buyers, or wholesale buyers for a product — I match items to buyers, wholesalers and franchise buyers from their metadata." };
  // Guided UI (Deo 2026-12-21): buttons + progress bar. Voice/typed
  // "next"/"back" run the exact big-button handlers in App.jsx.
  if (/^(next|continue|go next|next step)$/.test(t)) return { action: "next" };
  if (/^(back|go back|previous|previous step)$/.test(t)) return { action: "back" };
  if (/^(where am i|progress|what step|what next)$/.test(t)) return { action: "progress" };
  if (/^(more tools|show more|show all tools|advanced)$/.test(t)) return { action: "more-tools" };
  if (/^(simple view|simple|hide tools|fewer tools)$/.test(t)) return { action: "simple-view" };
  let m = t.match(/(?:go to |open |show )?step ([123])\b/);
  if (m) return { action: "step", step: Number(m[1]) };
  if (/^(sync printful costs|printful sync|sync printful|get printful costs)$/.test(t)) return { action: "sync-printful" };
  m = t.match(/^(?:shipping )?containers?(?: for sale)?(?: near| in| zip)? ?(\d{5})?$/);
  if (m) return { action: "containers", zip: m[1] || "11423" };
  m = t.match(/^(?:paypal|pay link|payment link)(?: for)? ?\$?(\d+(?:\.\d{1,2})?)?$/);
  if (m) return { action: "paylink", amount: m[1] ? Number(m[1]) : null };
  if (/^(money hub|hub|make money)$/.test(t)) return { action: "hub" };
  m = t.match(/^(?:printful cost for|buy in for|my cost for|vendor cost for|bulk price for|bulk for|profit for|margin for) (.+)$/);
  if (m) { const words=m[1].split(" "); const hit=items.find((i)=>words.every((w)=>clean(i.title).includes(w)||clean(i.category).includes(w)||(i.tags||[]).some((x)=>clean(x).includes(w))));
    return hit ? {action:"printful-cost",id:hit.id,title:hit.title} : {action:"search",query:m[1]}; }
  m = t.match(/^(?:wholesale outlets for|wholesale outlet for|outlets for|outlet buyers for|wholesale buyers for|franchise buyers for|wholesale for|franchise for|sell wholesale|pitch wholesale) (.+)$/);
  if (m) { const words=m[1].split(" "); const hit=items.find((i)=>words.every((w)=>clean(i.title).includes(w)||clean(i.category).includes(w)||(i.tags||[]).some((x)=>clean(x).includes(w))));
    return hit ? {action:"wholesale-match",id:hit.id,title:hit.title} : {action:"search",query:m[1]}; }
  m = t.match(/^(?:who s looking for|whos looking for|who is looking for|find buyers for|buyers for|match buyers for) (.+)$/);
  if (m) { const words=m[1].split(" "); const hit=items.find((i)=>words.every((w)=>clean(i.title).includes(w)||clean(i.category).includes(w)||(i.tags||[]).some((x)=>clean(x).includes(w))));
    return hit ? {action:"buyer-match",id:hit.id,title:hit.title} : {action:"search",query:m[1]}; }
  if (/^(find buyers|go to buyers)$/.test(t)) return { action: "find-buyers" };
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

// Thread (Deo 2026-12-31 next-touch): the concierge conversation
// renders as a scrolling thread over time. Entries APPEND in
// order, each with its own timestamp; labels are fixed ("You" /
// "Concierge") at append time and never change, and earlier
// entries are never mutated or relabelled by later ones.
export const THREAD_LABELS = ["You", "Concierge"];

export function appendThread(thread, label, text, now) {
  const fixed = THREAD_LABELS.includes(label) ? label : "Concierge";
  const at = now instanceof Date ? now.toISOString()
    : String(now || new Date().toISOString());
  const entry = { id: (thread?.length || 0) + 1, label: fixed,
                  text: String(text || ""), at };
  return [...(thread || []), entry];
}
