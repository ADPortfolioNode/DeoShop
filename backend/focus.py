"""ADD-proof pillar logic (NEXT_TOUCH standard 6).

Not a separate card/panel/mode — the philosophy every workflow,
page, concierge reply and checklist is built under: one obvious
next step in the surface, where-am-I/resume, completed collapsed,
upcoming minimized, distraction recovery, park a thought, and a
goal-completion metric from dynamic counts.
"""

STEPS = ["Find items", "Select items", "Find buyers"]


def focus_state(step: int = 1, item_count: int = 0,
                selected_count: int = 0, parked=None,
                last_action: str = "") -> dict:
    step = max(1, min(len(STEPS), int(step or 1)))
    parked = [str(p) for p in (parked or []) if str(p).strip()]
    if step == 1:
        nxt = ("Tap Next: Select items." if item_count
               else "Find items first — search or load your store.")
    elif step == 2:
        nxt = (f"Tap Next: Find buyers for {selected_count} selected."
               if selected_count else "Tick at least one item first.")
    else:
        nxt = ("Prepare flip drafts — nothing sent without approval."
               if selected_count else "Go back to Step 2 and tick items.")
    return {
        "where": f"Step {step} of {len(STEPS)}: {STEPS[step - 1]}",
        "step": step,
        "total_steps": len(STEPS),
        "percent": round(100 * step / len(STEPS)),
        "completed_collapsed": STEPS[:step - 1],
        "upcoming_minimized": STEPS[step:],
        "next_step": nxt,
        "one_instruction": nxt,
        "last_action": last_action or "nothing yet this session",
        "parked": parked,
        "parked_count": len(parked),
        "resume": (f"You were on {STEPS[step - 1]}"
                   + (f"; last action: {last_action}." if last_action else ".")
                   + f" {nxt}"),
    }


def goal_metric(started: int, completed: int) -> dict:
    started = max(int(started), 0)
    completed = max(0, min(int(completed), started)) if started else 0
    return {"started": started, "completed": completed,
            "completion_rate": round(completed / started, 3) if started else 0}
