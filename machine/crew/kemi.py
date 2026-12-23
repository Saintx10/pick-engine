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


def out_of(p: float, other: float) -> int:
    """The count to say chances in (never a percentage): 10, or 20 / 50 when p is small or reads the same as other."""
    return next((d for d in (10, 20) if round(p * d) >= 2 and round(p * d) != round(other * d)), 50)


def count(p: float, d: int) -> str:
    return f"{max(round(p * d), 1)} in {d}"


def story(D: dict, label: str | None, sides: tuple, reasons: list[str], seed: int) -> str:
    """Each match's story, from the very numbers that chose its answer (machine/cortex/pick.py): the answer, how
    often it lands, what each side should do, the likeliest score (which the answer always fits), and for a lean
    the one check it did not pass. Plain, short, the pick always named."""
    score = D.get("score") or ""
    if not label:
        return f"No pick: nothing on this match passed every check. Likeliest score {score}."
    price, p = D.get("price") or 0, D.get("chance") or 0
    d = out_of(p, 1 / price) if price else 10
    out = [f"The call: {label} at {price:.2f}." if D.get("call") else f"A lean, not a call: {label} at {price:.2f}.",
           f"It lands about {count(p, d)} times; the price needs {count(1 / price, d)}." if price else ""]
    out += [r if r.endswith((".", "!", "?")) else r + "." for r in reasons[:3]]
    out.append(f"Likeliest score: {score}, and the pick lands in it.")
    if not D.get("call"):
        out.append("No bookmaker prices it yet, so it stays a lean." if not D.get("book") else
                   "Real matches have not checked this market, so it stays a lean." if not D.get("echo") else
                   "The price is fair, not generous, so it stays a lean.")
    elif random.Random(seed).random() < 0.25:
        out.append(random.Random(seed).choice(ODD))
    return " ".join(x for x in out if x)


def morning(board: dict) -> dict:
    """The note that wakes the phones: how many calls, and the one that leads the day."""
    calls = board.get("fixtures") or []
    if not calls:
        return {"title": "Today's board is up", "body": "No calls today, only leans. Some days the best bet is no bet."}
    lead = max(calls, key=lambda c: (c.get("p") or 0) * (c.get("odds") or 0))
    n = len(calls)
    return {"title": f"Good morning. {n} {'call' if n == 1 else 'calls'} today",
            "body": f"Leading the day: {lead['home']} v {lead['away']}, {lead['label']} at {lead['odds']:.2f}."}
