"""DeoShop concierge brain architecture (NEXT_TOUCH standard 1).

Brain = concierge (one identity, retail only), body = server/API,
face = frontend chat + guided steps, nerves = API handlers shared
by taps, typed commands and voice. Information is food: sources are
consumed, digested into scored items/buyers, and inference blends
that evidence. A silent/zero-role concierge is a regression.
"""

CONCIERGE_IDENTITY = "DeoShop concierge"
SCOPE = "retail online products only — never real estate"

DESIGN_PILLARS = [
    "concierge brain, server body, frontend face, API nerves",
    "one concierge identity; clones report to her, one boiled answer",
    "typed = tapped = voice, same handlers, no concierge-only path",
    "always infer from cited evidence or say honest none, never dump",
    "ADD-proof: one obvious next step, where-am-I/resume, park a "
    "thought, completed collapsed, upcoming minimized",
    "REDUCTION: one clean workflow surface, options folded never deleted",
    "data hands off rendered end-to-end (find -> select -> cart -> buyers)",
    "money draft-only: nothing sent or paid without Deo's exact approval",
    "dynamic counts from the real data, never hardcoded literals",
    "verbose WiFi start: network link primary, 127.0.0.1 second",
]


def architecture() -> dict:
    return {
        "app": "DeoShop",
        "scope": SCOPE,
        "concierge": CONCIERGE_IDENTITY,
        "brain": "concierge: parses intent, infers, routes to clones",
        "body": "FastAPI server + JSON store + audit ledger",
        "face": "guided 3-step flip workflow with concierge chat on it",
        "nerves": "API endpoints; taps/typed/voice run the same handlers",
        "food": "retail sources consumed and digested into scored "
                "items, buyer matches, wholesale and hub evidence",
        "pillars": list(DESIGN_PILLARS),
        "next_step": "Ask the concierge, or tap the one big Next button.",
    }
