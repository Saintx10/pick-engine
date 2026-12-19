"""The two tickets of the day (Michael, 11 December 2026).

CLIMB:  one ticket a day with total odds between 6 and 10.
ANCHOR: one ticket a day with total odds of 1.5 or more, as few legs as it takes.

How it thinks
- Every match on the day's board offers its options (results, goals, corners, cards, halves, handicaps...),
  each with the Machine's chance from its match simulations. Nothing comes from a bookmaker.
- A leg's chance is the cautious one: the lower of the main and the worst-case simulation, then put through
  the mirror (machine/mirror.py), which learns every night how often the Machine's calls land against how sure
  it said it was, the same for every kind of bet.
- A leg's odds are the Machine's own price for it (0.95 / chance, the same price every call uses), and no leg
  is ever below 1.25.
- One leg per match. Among all the ways to reach the ticket's total, it takes the one with the highest
  chance that every leg lands (an exact search over every match and option, not a rule of thumb). With
  honest prices, fewer, surer legs usually beat many short ones, so the search finds the shape by itself.

How it learns
- The mirror refits every night on everything graded so far (recent nights count most) and is used only
  when a blind test on the last week says it reads better than the Machine's own chances. The tickets use it
  as it stands on the night they are made.

A ticket is made once per day and never changed after (the record is only honest if nothing moves).
Graded from the same results as every option: a lost leg loses the ticket; a void leg counts as odds 1.
"""
from __future__ import annotations

import json
import math
import re
from datetime import datetime, timedelta
from pathlib import Path

from .agents import strategist as SG

ROOT = Path(__file__).resolve().parents[1]
PICKS = ROOT / "data" / "picks"
STATE = ROOT / "data" / "v1" / "tickets.json"
APP = ROOT / "app" / "tickets.json"

FLOOR = 1.30            # 19 Dec 2026: every leg at a real price of 1.30 or more
STEP = 0.01             # the search works in steps of 1% of the total odds
KEEP_DAYS = 45          # days shown in the app

TICKETS = {
    # 11 Dec 2026 (Michael): the old names are back. The keys stay climb and anchor, so the record carries on.
    "climb": {"name": "THE NUMBER", "low": 6.0, "high": 10.0, "max_legs": 10,
              "line": "Total odds between 6 and 10"},
    "anchor": {"name": "THE ONE", "low": 1.5, "high": 2.2, "max_legs": 3, "prefer_legs": 1,
               "line": "One pick at 1.50 or more (two or three only when no single pick fits)"},
}


def _now():
    from .daily import TZ
    return datetime.now(TZ)


def legs(doc: dict, now: datetime | None = None) -> dict[int, list[dict]]:
    """Every option that can go on a ticket, by match: not started yet, and priced by a real bookmaker for that exact
    market (19 Dec 2026: the odds must be real; never the Machine's own price shown as a bookmaker's)."""
    now = now or _now()
    from .finch import live_rule
    out: dict[int, list[dict]] = {}
    for r in doc.get("fixtures") or []:
        try:
            ko = datetime.fromisoformat(r["kickoff"])
        except Exception:
            continue
        if ko <= now + timedelta(minutes=5) or r.get("classification") not in (None, "RELEVANT"):
            continue
        for o in r.get("options") or []:
            p = o.get("p_said")
            if p is None or o.get("withdrawn") or "@" in (o.get("id") or "") or o.get("knows") is False:
                continue
            odds = o.get("odds_seen") if o.get("priced") else None
            if not odds or odds < FLOOR or odds > 6.0:
                continue
            cautious = min(p, o.get("p_worst") if o.get("p_worst") is not None else p)
            chance = SG.chance(cautious, None, o.get("normal"))
            if not chance or chance <= 0.05:
                continue
            out.setdefault(r["fixture_id"], []).append({
                "fixture_id": r["fixture_id"], "id": o["id"], "home": r["home"], "away": r["away"],
                "competition": r.get("competition"), "kickoff": r["kickoff"],
                "market": o["market"], "selection": o["selection"], "odds": round(float(odds), 2), "book": o.get("priced_by"),
                "label": _label(o, r), "kind": kind(o["market"]),
                "chance": round(float(chance), 4), "live": live_rule(r, o)})
    return out


SAME_KIND = 2      # 11 Dec 2026: at most two legs of one kind (corners, cards, goals, result) on a ticket
KINDS = ("corners", "cards", "goals", "result")


def _label(o: dict, r: dict) -> str | None:
    """The leg in plain words ("Wrexham Under 5.5 Corners")."""
    try:
        from .labels import _line
        return _line(o["market"], o["selection"], r["home"], r["away"])
    except Exception:
        return None


def kind(market: str) -> str:
    m = (market or "").lower()
    if "corner" in m:
        return "corners"
    if "booking" in m or "card" in m or "sending off" in m:
        return "cards"
    if re.search(r"1x2|handicap|draw no bet|double chance|win|res\b|\bor\b", m) and "goal" not in m:
        return "result"
    return "goals"


def search(by_match: dict[int, list[dict]], low: float, high: float, max_legs: int,
           same_kind: int = SAME_KIND) -> list[dict] | None:
    """The legs (one per match) whose total odds sit in [low, high] with the highest chance that all land,
    with no more than `same_kind` legs of one kind. An exact search over the total odds in 1% steps:
    state = (legs, total log-odds bin, legs of each kind) -> the best log-chance and its legs."""
    top = int(math.log(high) / STEP) + 1
    lo = math.ceil(math.log(low) / STEP - 1e-9)
    states: dict[tuple, tuple[float, list]] = {(0, 0, (0,) * len(KINDS)): (0.0, [])}
    for opts in by_match.values():
        add: dict[tuple, tuple[float, list]] = {}
        for (k, s, ks), (v, ls) in states.items():
            if k >= max_legs:
                continue
            for o in opts:
                t = s + int(round(math.log(o["odds"]) / STEP))
                if t > top:
                    continue
                i = KINDS.index(kind(o.get("market")))
                if ks[i] >= same_kind:
                    continue
                key = (k + 1, t, ks[:i] + (ks[i] + 1,) + ks[i + 1:])
                nv = v + math.log(o["chance"])
                cur = add.get(key) or states.get(key)
                if cur is None or nv > cur[0]:
                    add[key] = (nv, ls + [o])
        states.update(add)          # each match used at most once: new states only extend old ones
    found = None
    for (k, s, _), (v, ls) in states.items():
        if k == 0 or s < lo:
            continue
        tot = math.prod(o["odds"] for o in ls)
        if low <= tot <= high and (found is None or v > found[0]):
            found = (v, ls)
    return found[1] if found else None


def make(doc: dict, now: datetime | None = None) -> dict:
    by_match = legs(doc, now)
    day = {"date": doc.get("date"), "made_at": (now or _now()).isoformat(timespec="minutes"),
           "matches": len(by_match)}
    for key, t in TICKETS.items():
        ls = ((t.get("prefer_legs") and search(by_match, t["low"], t["high"], t["prefer_legs"]))
              or search(by_match, t["low"], t["high"], t["max_legs"])      # mixed kinds first
              or search(by_match, t["low"], t["high"], t["max_legs"], same_kind=t["max_legs"]))
        if not ls:
            day[key] = {"name": t["name"], "legs": [], "odds": None, "chance": None, "result": None,
                        "note": "Not enough matches on the board for this ticket today."}
            continue
        ls = sorted(ls, key=lambda o: o["kickoff"])
        day[key] = {"name": t["name"], "legs": ls, "odds": round(math.prod(o["odds"] for o in ls), 2),
                    "chance": round(math.prod(o["chance"] for o in ls), 4), "result": None}
    return day


def _settle(ticket: dict, doc: dict | None) -> None:
    if not ticket.get("legs") or ticket.get("result") or doc is None:
        return
    by_id = {r["fixture_id"]: r for r in doc.get("fixtures") or []}
    for l in ticket["legs"]:
        r = by_id.get(l["fixture_id"])
        o = next((c for c in (r or {}).get("options") or [] if c.get("id") == l["id"]), None) if r else None
        res = (o or {}).get("result")
        l["result"] = {"win": "win", "lose": "lose", "push": "void", "void": "void"}.get(res)
    rs = [l.get("result") for l in ticket["legs"]]
    if "lose" in rs:
        ticket["result"] = "lose"
    elif all(rs):
        ticket["result"] = "win" if any(x == "win" for x in rs) else "void"
        ticket["settled_odds"] = round(math.prod(l["odds"] for l in ticket["legs"] if l["result"] == "win"), 2)


def summary(days: dict) -> dict:
    out = {}
    for key in TICKETS:
        done = [d[key] for d in days.values() if d.get(key, {}).get("result") in ("win", "lose")]
        won = [t for t in done if t["result"] == "win"]
        out[key] = {"played": len(done), "landed": len(won),
                    "returned": round(sum(t.get("settled_odds") or t["odds"] for t in won), 2)}
    return out


def run(today: str | None = None, now: datetime | None = None) -> dict:
    days = json.loads(STATE.read_text()) if STATE.exists() else {}
    for d, t in days.items():                       # grade what was made before
        p = PICKS / f"{d}.json"
        doc = json.loads(p.read_text()) if p.exists() else None
        for key in TICKETS:
            if key in t:
                _settle(t[key], doc)
    lp = PICKS / "latest.json"
    doc = json.loads(lp.read_text()) if lp.exists() else {}
    day = today or doc.get("date")
    if day and day not in days and doc.get("date") == day:   # today's tickets, made once
        days[day] = make(doc, now)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(days, indent=1, sort_keys=True))
    recent = dict(sorted(days.items(), reverse=True)[:KEEP_DAYS])
    def bare(v, key=None):                          # the app shows odds and words, never a chance (11 Dec 2026)
        if not isinstance(v, dict):
            return v
        out = {k: ([{a: b for a, b in l.items() if a != "chance"} for l in x] if k == "legs" else x)
               for k, x in v.items() if k != "chance"}
        if key in TICKETS:
            out["name"] = TICKETS[key]["name"]     # past days read under today's names
        return out
    public = {"today": day, "tickets": {k: {"name": v["name"], "line": v["line"]} for k, v in TICKETS.items()},
              "days": [{**{k2: bare(v2, k2) for k2, v2 in v.items()}, "date": k} for k, v in recent.items()],
              "record": summary(days)}
    APP.write_text(json.dumps(public, separators=(",", ":")))
    return {"days": len(days), "today": day, "made": day in days}


if __name__ == "__main__":
    print(run())
