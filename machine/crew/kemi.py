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


def count(p: float) -> str:
    """A chance as a count, never a percentage: "7 times in 10", or out of 20 when it is small."""
    return f"{round(p * 10)} times in 10" if p >= 0.15 else f"{max(round(p * 20), 1)} in 20"


def story(D: dict, label: str | None, sides: tuple, reasons: list[str], seed: int) -> str:
    """Each match's story, from the very numbers that chose its answer (machine/cortex/pick.py): the answer, how
    often it lands against what its price asks, what each side should do, the likeliest score, and for a lean the
    one check it did not pass. Plain, short, the pick always named."""
    score = D.get("score") or ""
    if not label:
        return f"No pick here: every price on this match is too short, too long or too dear. Likeliest score: {score}."
    price, p = D.get("price") or 0, D.get("chance") or 0
    out = [f"The call: {label} at {price:.2f}." if D.get("call") else f"A lean, not a call: {label} at {price:.2f}."]
    if price:
        gap = p - 1 / price
        out.append(f"It should land about {count(p)}, " + ("a little more than the price asks." if gap > 0.01 else
                   "just what the price asks." if gap > -0.015 else "a little less than the price asks."))
    out += [r if r.endswith((".", "!", "?")) else r + "." for r in reasons[:3]]
    out.append(f"Likeliest score: {score}" + (", and the pick lands in it." if D.get("fits") else "."))
    if not D.get("call"):
        out.append("No bookmaker prices it yet, so it stays a lean." if not D.get("book") else
                   "Only one bookmaker prices it, so it stays a lean." if (D.get("books") or 0) < 2 else
                   "It wobbled when Tunde played the match again, so it stays a lean." if D.get("tunde") else
                   "The price is a little short, so it stays a lean.")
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
