"""The two tickets of the day (Michael, 11 December 2026).

CLIMB:  one ticket a day with total odds between 6 and 10.
ANCHOR: one ticket a day with total odds of 1.5 or more, as few legs as it takes.

How it thinks
- Every match on the day's board offers its options (results, goals, corners, cards, halves, handicaps...),
  each with the Machine's chance from its match simulations. Nothing comes from a bookmaker.
- A leg's chance is the cautious one: the lower of the main and the worst-case simulation, then corrected by
  the judge (machine/judge.py), which learns every night from every graded option how far each kind of
  option really lands against what was said.
- A leg's odds are the Machine's own price for it (0.95 / chance, the same price every call uses), and no leg
  is ever below 1.25.
- One leg per match. Among all the ways to reach the ticket's total, it takes the one with the highest
  chance that every leg lands (an exact search over every match and option, not a rule of thumb). With
  honest prices, fewer, surer legs usually beat many short ones, so the search finds the shape by itself.

How it learns
- The judge refits every night on everything graded so far (recent nights count most), and the school
  (machine/school.py) teaches it on 240,000 past matches it is shown blind. The tickets use whatever it
  knows on the night they are made, so a lesson learned tonight changes tomorrow's tickets.

A ticket is made once per day and never changed after (the record is only honest if nothing moves).
Graded from the same results as every option: a lost leg loses the ticket; a void leg counts as odds 1.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timedelta
from pathlib import Path

from . import judge as JG

ROOT = Path(__file__).resolve().parents[1]
PICKS = ROOT / "data" / "picks"
STATE = ROOT / "data" / "v1" / "tickets.json"
APP = ROOT / "app" / "tickets.json"

FLOOR = 1.25            # no leg below these odds (Michael, 11 Dec)
MARGIN = 0.95           # the Machine's own price: 0.95 / chance
STEP = 0.01             # the search works in steps of 1% of the total odds
KEEP_DAYS = 45          # days shown in the app

TICKETS = {
    "climb": {"name": "CLIMB", "low": 6.0, "high": 10.0, "max_legs": 10,
              "line": "Total odds between 6 and 10"},
    "anchor": {"name": "ANCHOR", "low": 1.5, "high": 2.2, "max_legs": 3,
               "line": "Total odds of 1.5 or more, as few legs as it takes"},
}


def _now():
    from .daily import TZ
    return datetime.now(TZ)


def legs(doc: dict, now: datetime | None = None) -> dict[int, list[dict]]:
    """Every option worth a place on a ticket, by match: not started yet, odds of 1.25 or more."""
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
            odds = round(MARGIN / p, 2)
            if odds < FLOOR or odds > 6.0:
                continue
            cautious = min(p, o.get("p_worst") if o.get("p_worst") is not None else p)
            chance = JG.judged(cautious, o.get("normal"), o.get("market") or "")
            if not chance or chance <= 0.05:
                continue
            out.setdefault(r["fixture_id"], []).append({
                "fixture_id": r["fixture_id"], "id": o["id"], "home": r["home"], "away": r["away"],
                "competition": r.get("competition"), "kickoff": r["kickoff"],
                "market": o["market"], "selection": o["selection"], "odds": odds,
                "chance": round(float(chance), 4), "live": live_rule(r, o)})
    return out


def search(by_match: dict[int, list[dict]], low: float, high: float, max_legs: int) -> list[dict] | None:
    """The legs (one per match) whose total odds sit in [low, high] with the highest chance that all land.
    An exact knapsack over the total odds in 1% steps: best[k][s] = the best log-chance with k legs and
    total log-odds bin s."""
    top = int(math.log(high) / STEP) + 1
    lo = math.ceil(math.log(low) / STEP - 1e-9)
    NEG = -1e18
    best = [[NEG] * (top + 1) for _ in range(max_legs + 1)]
    back: list[list[list | None]] = [[None] * (top + 1) for _ in range(max_legs + 1)]
    best[0][0], back[0][0] = 0.0, []
    for opts in by_match.values():
        for k in range(max_legs - 1, -1, -1):            # descending: each match is used at most once
            row, nxt = best[k], best[k + 1]
            for s in range(top + 1):
                if row[s] == NEG:
                    continue
                for o in opts:
                    t = s + int(round(math.log(o["odds"]) / STEP))
                    if t > top:
                        continue
                    v = row[s] + math.log(o["chance"])
                    if v > nxt[t]:
                        nxt[t] = v
                        back[k + 1][t] = back[k][s] + [o]
    found = None
    for k in range(1, max_legs + 1):
        for s in range(lo, top + 1):
            ls = back[k][s]
            if ls is None:
                continue
            tot = math.prod(o["odds"] for o in ls)
            if not low <= tot <= high:
                continue
            if found is None or best[k][s] > found[0]:
                found = (best[k][s], ls)
    return found[1] if found else None


def make(doc: dict, now: datetime | None = None) -> dict:
    by_match = legs(doc, now)
    day = {"date": doc.get("date"), "made_at": (now or _now()).isoformat(timespec="minutes"),
           "matches": len(by_match)}
    for key, t in TICKETS.items():
        ls = search(by_match, t["low"], t["high"], t["max_legs"])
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
        said = sum(t["chance"] for t in done if t.get("chance"))
        out[key] = {"played": len(done), "landed": len(won), "expected": round(said, 1),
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
    public = {"today": day, "tickets": {k: {"name": v["name"], "line": v["line"]} for k, v in TICKETS.items()},
              "days": [{**v, "date": k} for k, v in recent.items()], "record": summary(days)}
    APP.write_text(json.dumps(public, separators=(",", ":")))
    return {"days": len(days), "today": day, "made": day in days}


if __name__ == "__main__":
    print(run())
