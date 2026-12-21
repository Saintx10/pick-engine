"""Kemi: the human touch. Until the chat comes back her work is the words people read: she tells each match's
story in a person's voice (warm, plain, now and then a smile, never pushing anyone to bet) and writes the morning
note every phone with alerts gets when the day's board is ready.
"""
from __future__ import annotations

import random

ODD = ["Football rarely reads the script, but this one has a strong outline.",
       "On paper it looks simple. Paper has never kicked a ball.",
       "The numbers have spoken; the players still have to agree.",
       "Nothing is certain on a football pitch, which is why we watch."]


def story(reasons: list[str], label: str | None, score: str, call: bool, seed: int) -> str:
    """Each match's story: the reasons, then how it plays out, said the way a person would."""
    rnd = random.Random(seed)
    out = list(reasons)
    if label:
        out.append(f"My read: it ends {score}, and {label} lands." if call else
                   f"Only a lean, not a call: {label}. I see it ending {score}.")
    else:
        out.append(f"I see it ending {score}.")
    if call and rnd.random() < 0.25:
        out.append(rnd.choice(ODD))
    return " ".join(s if s.endswith((".", "!", "?")) else s + "." for s in out)


def morning(board: dict) -> dict:
    """The note that wakes the phones: how many calls, and the one that leads the day."""
    calls = board.get("fixtures") or []
    if not calls:
        return {"title": "Today's board is up", "body": "No calls today, only leans. Some days the best bet is no bet."}
    lead = max(calls, key=lambda c: (c.get("p") or 0) * (c.get("odds") or 0))
    n = len(calls)
    return {"title": f"Good morning. {n} {'call' if n == 1 else 'calls'} today",
            "body": f"Leading the day: {lead['home']} v {lead['away']}, {lead['label']} at {lead['odds']:.2f}."}
