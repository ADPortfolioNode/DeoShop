"""Concierge always infers (NEXT_TOUCH standard 4).

Every response carries a conclusion drawn from cited evidence, or
an honest none / needs-key — never a raw dump, never a dead end.
Follow-on resources are named so the next step is one tap/word.
"""


def infer(topic: str, evidence=None, resources=None) -> dict:
    evidence = [str(e) for e in (evidence or []) if str(e).strip()]
    resources = [str(r) for r in (resources or []) if str(r).strip()]
    topic = str(topic or "this").strip() or "this"
    if evidence:
        conclusion = (f"For {topic}: {evidence[0]}"
                      + (f" Backed by {len(evidence)} piece"
                         f"{'s' if len(evidence) != 1 else ''} of evidence."
                         if len(evidence) > 1 else ""))
        return {
            "topic": topic,
            "inference": conclusion,
            "evidence": evidence,
            "evidence_count": len(evidence),
            "honest_none": False,
            "follow": resources,
            "next_step": (f"Follow {resources[0]}." if resources
                          else "Tap Next, or ask the concierge."),
        }
    return {
        "topic": topic,
        "inference": f"No evidence on file for {topic} yet — "
                     "nothing invented, no price or buyer guessed.",
        "evidence": [],
        "evidence_count": 0,
        "honest_none": True,
        "follow": resources,
        "next_step": (f"Open {resources[0]} by hand, or search Step 1."
                      if resources else "Search Step 1 to gather evidence."),
    }
