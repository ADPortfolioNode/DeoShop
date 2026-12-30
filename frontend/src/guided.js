// DeoShop guided workflow — pure helpers, no DOM, unit-testable.
// Deo 2026-12-21: simplify the UI, buttons and progress bars.
// One progress bar, three big step buttons, one big Next button.
// The bar shows where you are in the 3-step flip (Step X of 3) and
// the checkmarks show gates actually passed (items found, items
// selected) — progress is never claimed for work not done.

export const GUIDE_STEPS = [
  { n: 1, title: "Find items", short: "Find" },
  { n: 2, title: "Select items", short: "Select" },
  { n: 3, title: "Find buyers", short: "Buyers" },
];

export function workflowProgress({ step = 1, itemCount = 0, selectedCount = 0 } = {}) {
  const s = Math.max(1, Math.min(3, Number(step) || 1));
  const gates = {
    1: itemCount > 0,          // items actually found/loaded
    2: selectedCount > 0,      // items actually selected
    3: false,                  // buyers step completes on prepare/confirm, not arrival
  };
  return {
    step: s,
    total: 3,
    pct: Math.round((s / 3) * 100),
    label: `Step ${s} of 3: ${GUIDE_STEPS[s - 1].title}`,
    gates,
    plain:
      s === 1
        ? itemCount > 0
          ? `${itemCount} items ready. Tap Next to select what to flip.`
          : "Find items first — search above or load your store."
        : s === 2
          ? selectedCount > 0
            ? `${selectedCount} selected. Tap Next to find their buyers.`
            : "Tick at least one item, then tap Next."
          : selectedCount > 0
            ? `Buyers for your ${selectedCount} selected — add to flip cart, then prepare drafts. Nothing sends without your approval.`
            : "Nothing selected yet — go back to Step 2 and tick items.",
  };
}

// The one big Next button. Same action names the concierge parser
// returns, so voice/typed "next" runs the exact button handler.
export function nextAction({ step = 1, itemCount = 0, selectedCount = 0 } = {}) {
  if (step === 1)
    return itemCount > 0
      ? { action: "step", step: 2, label: "Next: Select items →", disabled: false }
      : { action: "step", step: 1, label: "Find items first", disabled: true };
  if (step === 2)
    return selectedCount > 0
      ? { action: "find-buyers", label: `Next: Find buyers for ${selectedCount} selected →`, disabled: false }
      : { action: "step", step: 2, label: "Tick at least one item first", disabled: true };
  return selectedCount > 0
    ? { action: "prepare", label: "Prepare flip drafts — nothing sent", disabled: false }
    : { action: "step", step: 2, label: "← Back to Step 2: Select items", disabled: false };
}

export function backAction({ step = 1 } = {}) {
  return step > 1
    ? { action: "step", step: step - 1, label: `← Back to Step ${step - 1}`, disabled: false }
    : { action: "step", step: 1, label: "← Back", disabled: true };
}

// Concierge task timeline (Deo 2026-12-22): every command lights
// heard -> understood -> worked -> next, rendered in the page.
export const TIMELINE_NODES = ["heard", "understood", "worked", "next"];
// Clone task names: exactly 5 characters (NEXT_TOUCH 10), derived
// from the task so the thread can be followed at a glance.
export function cloneName(task) {
  const words = String(task || "").toLowerCase().match(/[a-z0-9]+/g) || [];
  let letters = words.map((w) => w[0]).join("");
  if (letters.length < 4 && words[0]) letters += words[0].slice(1);
  return (letters.toUpperCase() + "SHOP").slice(0, 4) + "1";
}
export function timelineTask(text, action, reply, step) {
  return {
    clone: cloneName(action && action !== "unknown" ? action : text),
    text: String(text || ""), action: action || "unknown",
    reply: reply || "", step,
    nodes: TIMELINE_NODES.map((n) => ({ node: n, lit: true })),
    plain: `${cloneName(action && action !== "unknown" ? action : text)}: heard "${text}" -> understood ${action} -> worked -> next: step ${step}`,
  };
}
