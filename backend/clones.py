"""Administrative agentic clones (NEXT_TOUCH standards 2 + 10).

Every clone takes a name derived from its task, exactly 5
characters, so the thread can be followed at a glance. Full task
text stays in metadata; reports are ID-first; the timeline lights
up per step; reclaim only at a confirmed 100% checklist.
"""

import re


def clone_name(task: str, taken=()) -> str:
    """5-char task name, e.g. 'fix search trace' -> 'SRCH1' style.

    Letters/digits of the task's content words, padded/truncated to
    exactly 5; same-task clones disambiguate with a trailing digit
    inside the 5 chars, never by growing the name.
    """
    words = [w for w in re.findall(r"[a-z0-9]+", str(task or "").lower())
             if w not in {"the", "a", "an", "to", "for", "and", "of"}]
    letters = "".join(w[0] for w in words)
    if len(letters) < 4 and words:
        letters += re.sub(r"[^a-z0-9]", "", words[0])[1:]
    base = (letters.upper() + "SHOP")[:4]
    taken = {str(t).upper() for t in taken}
    for digit in "123456789":
        name = base + digit
        if name not in taken:
            return name
    return base + "0"


def make_clone(task: str, step: str = "", taken=()) -> dict:
    name = clone_name(task, taken)
    return {
        "id": name,
        "name": name,
        "task": str(task or ""),
        "step": step,
        "reports_to": "DeoShop concierge",
        "checklist": [],
        "timeline": [],
        "metadata": {"full_task": str(task or ""), "step": step},
    }


def clone_report(clone: dict, message: str, done: int, total: int) -> dict:
    """ID-first report; percent is dynamic from done/total."""
    total = max(int(total), 0)
    done = max(0, min(int(done), total)) if total else 0
    pct = round(100 * done / total) if total else 0
    return {
        "id": clone["id"],
        "report": f"{clone['id']}: {message}",
        "done": done,
        "total": total,
        "percent": pct,
        "reclaim": pct == 100 and total > 0,
        "timeline": [{"node": n, "lit": i < done}
                     for i, n in enumerate(
                         ["heard", "understood", "worked", "next"][:total]
                         or ["heard"])],
    }
