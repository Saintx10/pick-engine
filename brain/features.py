"""WHAT USERS GET, built only from what the brain stands behind. Add a feature here, then a screen for it in public/js/screens.js.

    Full Card     a pick for every match of the day, in every sport
    The Six       the six surest things to say today at 1.20 or more, no more than two of a kind; fewer when fewer stand, and it says so
    One Fifty     one bet a day at 1.50 or just above
    Tailor        a slip cut to what a user asks for: made on the phone (public/js/tailor.js) from each match's claims

Both are football's. Another sport steps in only for the places football can't fill that day.
A day's Six and One Fifty are set once and never changed. Matches found later in the day can only fill empty places.
"""
from __future__ import annotations

from datetime import datetime, timedelta

FLOOR = 1.10                                                  # the brain may say anything that pays at least this
SIX_PAYS, ALIKE = 1.20, 2                                     # The Six pay a little more, and no more than two of them are of one kind
SIX, FIFTY = 6, (1.50, 1.65)


def tray(picks: list[dict], now: datetime, day: str) -> list[tuple]:
    """(pick, claim) for everything still worth choosing today or tonight: not started, survived everything. The small hours of
    this morning are over before anyone is awake; the small hours of tomorrow are tonight."""
    out = []
    for r in picks:
        k = datetime.fromisoformat(r["kickoff"])
        if r["firm"] and k > now + timedelta(minutes=20) and (k.hour >= 6 or k.date().isoformat() > day):
            out += [(r, c) for c in r.get("claims") or []]
    return out


def leg(r: dict, c: dict) -> dict:
    return {"id": r["id"], "bet": c["bet"], "say": c["say"], "odds": c["odds"]}


def around(choices: list[tuple]) -> dict | None:
    """The surest single bet at One Fifty's price; with none there today, the surest pair that makes it"""
    top = sorted(choices, key=lambda z: z[1]["weight"])
    for r, c in top:
        if FIFTY[0] <= c["odds"] <= FIFTY[1]:
            return {"legs": [leg(r, c)], "odds": c["odds"]}
    two = [(a[1]["weight"] + b[1]["weight"], a, b) for i, a in enumerate(top[:400]) for b in top[i + 1:400]
           if a[0]["id"] != b[0]["id"] and FIFTY[0] <= a[1]["odds"] * b[1]["odds"] <= FIFTY[1]]
    if two:
        _, a, b = min(two, key=lambda z: z[0])
        return {"legs": [leg(*a), leg(*b)], "odds": round(a[1]["odds"] * b[1]["odds"], 2)}
    return None


def set_day(doc: dict, now: datetime, picks: list[dict]) -> dict:
    """`picks`: every sport's, today and tonight. What was chosen is written in the day's own page."""
    f, everyone = doc.setdefault("features", {}), tray(picks, now, doc["day"])
    football = lambda r: r.get("sport", "football") == "football"
    six = f.setdefault("six", [])
    used, kinds = {x["id"] for x in six}, {}
    for most in (ALIKE, SIX):                                                          # football fills it first, even if that takes a third of a kind
        for r, c in sorted((z for z in everyone if z[1]["odds"] >= SIX_PAYS and (football(z[0]) or most == SIX)), key=lambda z: (not football(z[0]), z[1]["weight"])):
            if len(six) < SIX and r["id"] not in used and kinds.get(k := c.get("about"), 0) < most:
                used.add(r["id"]); kinds[k] = kinds.get(k, 0) + 1; six.append(leg(r, c))
    if not f.get("fifty") and (one := around([z for z in everyone if football(z[0])]) or around(everyone)):
        f["fifty"] = one
    return doc
