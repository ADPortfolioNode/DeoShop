"""Checklist gate (NEXT_TOUCH standards 5, 8, 11).

Every requested action, every Denise flag, live proof and
reclaim-last are boxes. Under 100% = not done, Denise not HAPPY,
no reclaim. Denise verbose ships with every delivery, inline.
"""

STANDARD_ACTIONS = [
    "1 concierge brain/body/face/nerves, one identity, retail only",
    "2 administrative clones: checklist + metadata, ID-first reports",
    "3 dynamic network start: bind-test 0.0.0.0 + 127.0.0.1 + ::1, "
    "busy + next port, holder untouched, network WiFi link primary, "
    "127.0.0.1 second, never the loopback name in a printed link",
    "4 concierge always infers: cited evidence or honest none",
    "5 checklist gate: flag = unchecked box, under 100% not done",
    "6 ADD-proof pillar in every workflow/reply, park + resume",
    "7 verbose start: numbered [step N] before every phase",
    "8 Denise verbose inline with every delivery, dynamic counts",
    "9 Denise chat inspection: every chat control + multi-turn dialogue",
    "10 clone task names exactly 5 characters everywhere they report",
    "11 optimized workflow: fresh main, design first, targeted then "
    "full suite once, preflight before the approval card, merge once",
]

DENISE_VERBOSE_ACTIONS = [
    "Denise verbose inline in chat text, never only a file",
    "controls + checks counted dynamically from the actual walk",
    "starting state is Deo's real state, mobile + desktop rendered",
    "every flag an unchecked box with fix + re-walk shown",
    "checklist percent + unchecked boxes named; HAPPY only at 100%",
]

WORKFLOW_ACTIONS = [
    "fresh main verified live first; diverged main = stop, redo fresh",
    "one repo, one batch dojo, accumulate, never piecemeal push/PR",
    "targeted tests while building, full suite once on final candidate",
    "dynamic counts only; hardcoded count = regression",
    "preflight READY before the approval card (one card suffices)",
    "merge once on Deo's go, blobs verified on main, tracker updated",
    "live proof exact Git Bash lines; Deo's screen is the verdict",
    "reclaim dojo last, only at confirmed 100%",
]


def checklist(actions, done=()) -> dict:
    done = set(done or ())
    boxes = [{"action": a, "done": a in done} for a in actions]
    total = len(boxes)
    checked = sum(1 for b in boxes if b["done"])
    return {
        "boxes": boxes,
        "checked": checked,
        "total": total,
        "percent": round(100 * checked / total) if total else 0,
        "unchecked": [b["action"] for b in boxes if not b["done"]],
        "denise_happy": total > 0 and checked == total,
        "reclaim": total > 0 and checked == total,
    }


def standard_checklist(done=()) -> dict:
    return checklist(STANDARD_ACTIONS, done)


def workflow_checklist(done=()) -> dict:
    return checklist(WORKFLOW_ACTIONS, done)
