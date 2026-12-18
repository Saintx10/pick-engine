"""Strategist: strategy, game theory, decision-making.

1  LEARNING     THE LOOP (machine/loop.py): every night from scratch, the whole past lived again day by day,
                each day predicted blind; it learns how much of the brain's distance from an ordinary match is
                real (the echo) and takes the rest out. The same lesson for every kind of bet and every team.
2  PORTFOLIO    today's board read as a portfolio: how concentrated it is in one kind of market, how many
                picks share a match, the expected number landing, and a quarter-Kelly stake per pick where
                a bookmaker price exists (the edge is the calibrated chance against that price).
3  BLIND SPOTS  how loud the brain hears matches, named for the admin when it is far too loud.
"""
from __future__ import annotations

import json
import re
from collections import Counter

from . import ROOT, finding, status, today

STATE = ROOT / "data" / "v1" / "mind" / "strategy.json"
PICKS = ROOT / "data" / "picks"
_CACHE: dict = {}


def family(market: str) -> str:
    if re.search(r"Booking|Card|Sending Off", market):
        return "Cards"
    if "Corner" in market:
        return "Corners"
    if market.startswith(("1st Half", "2nd Half")):
        return " ".join(market.split()[:2])
    return re.sub(r"\s*[-(].*$", "", market).strip()


def learn(days: dict | None = None, write: bool = True) -> dict:
    """Every night the strategist hands learning to THE LOOP (machine/loop.py): the whole past lived again from
    scratch, each day predicted blind, one lesson for every kind of bet. The old per-family offsets are gone
    (18 Dec 2026): a correction for one kind of bet is a built-in leaning, and the Admin wants none."""
    from .. import loop as LP
    s = LP.live_again(days, write=write and days is None)
    out = {"learned_at": s.get("learned_at"), "rows": s.get("rows", 0), "how": "the loop",
           "adopted": "loop" if s.get("adopted") else "none", "lean": s.get("lean"), "echo": s.get("echo"),
           "blind": s.get("blind"), "why": s.get("why")}
    if write:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(out, indent=1))
        _CACHE.clear()
    return out


def state() -> dict:
    if "s" not in _CACHE:
        try:
            _CACHE["s"] = json.loads(STATE.read_text())
        except Exception:
            _CACHE["s"] = {"adopted": "none"}
    return _CACHE["s"]


def chance(p: float, market: str | None = None, normal: float | None = None) -> float:
    """The brain's chance with the loop's lesson applied: the echo taken out of how far it says this match is from
    an ordinary one. The market is never read (no favouritism); without a normal, the lean alone applies."""
    s = state()
    if s.get("adopted") != "loop":
        return float(p)
    from .. import loop as LP
    lean, echo = float(s.get("lean") or 0.0), float(s.get("echo") or 1.0)
    if normal is None:
        return float(min(0.97, max(0.03, LP._sig(float(LP._logit(p)) + lean))))
    return LP.honest(p, normal, lean, echo)


def portfolio(day: str) -> dict:
    try:
        doc = json.loads((PICKS / f"{day}.json").read_text())
    except Exception:
        return {}
    picks = [(r, r["pick"]) for r in doc.get("fixtures") or [] if r.get("pick")]
    fams = Counter(family(p["market"]) for _, p in picks)
    exp = sum(p.get("p_said") or 0 for _, p in picks)
    stakes = []
    for r, p in picks:
        q, o = p.get("p_said"), p.get("odds_seen")
        if q and o and o > 1:
            k = (q * o - 1) / (o - 1)
            stakes.append({"match": f"{r['home']} v {r['away']}", "pick": f"{p['market']}: {p['selection']}",
                           "chance": q, "odds": o, "edge": round(q * o - 1, 3), "quarter_kelly": round(max(0.0, k / 4), 4)})
    top = fams.most_common(1)[0] if fams else (None, 0)
    return {"picks": len(picks), "expected_landing": round(exp, 2), "families": dict(fams),
            "concentration": round(top[1] / len(picks), 2) if picks else 0, "top_family": top[0],
            "priced_stakes": stakes, "machine_priced": sum(1 for _, p in picks if not p.get("odds_seen"))}


def blind_spots(s: dict) -> list[dict]:
    e = s.get("echo")
    return [finding("watch", f"the brain hears matches {round((1 / e - 1) * 100)}% louder than they are", echo=e)] \
        if e and e < 0.8 else []


def run(ctx: dict | None = None) -> dict:
    s = learn()
    pf = portfolio(today())
    found = blind_spots(s)
    if pf.get("concentration", 0) > 0.5 and pf.get("picks", 0) >= 6:
        found.append(finding("watch", f"board leans on one kind of market ({pf['top_family']})", share=pf["concentration"]))
    if pf.get("picks") and pf.get("machine_priced") == pf.get("picks"):
        found.append(finding("watch", "no pick on today's board has a bookmaker price: value can't be measured"))
    return {"status": status(found), "findings": found, "calibration": s, "portfolio": pf,
            "summary": f"the loop: echo {s.get('echo')}, {s.get('adopted')}; {pf.get('picks', 0)} picks, ~{pf.get('expected_landing', 0)} expected to land"}
