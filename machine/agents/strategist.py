"""Strategist: strategy, game theory, decision-making.

1  CALIBRATION  The brain says 71% on average and 67% lands. Each night the strategist blind-tests two
                corrections on the last 7 nights of graded options, learned without them:
                  global  the mirror's two-number correction (machine/mirror.py)
                  family  a per-market-family offset, shrunk toward the global one
                and adopts whichever lowers the blind log-loss, or neither. The adopted correction is what the
                pick selection uses (machine/sim/live.py: chance()), so displayed chances and the minimum
                price to take are honest.
2  PORTFOLIO    today's board read as a portfolio: how concentrated it is in one kind of market, how many
                picks share a match, the expected number landing, and a quarter-Kelly stake per pick where
                a bookmaker price exists (the edge is the calibrated chance against that price).
3  BLIND SPOTS  families that land clearly under what was said (the shrunk gap under -5 points), named for the
                admin; never silenced automatically on small numbers.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from datetime import datetime

from . import ROOT, TZ, finding, status, today

STATE = ROOT / "data" / "v1" / "mind" / "strategy.json"
PICKS = ROOT / "data" / "picks"
TEST_DAYS, SHRINK, MIN_ROWS = 7, 100, 400
_CACHE: dict = {}


def family(market: str) -> str:
    if re.search(r"Booking|Card|Sending Off", market):
        return "Cards"
    if "Corner" in market:
        return "Corners"
    if market.startswith(("1st Half", "2nd Half")):
        return " ".join(market.split()[:2])
    return re.sub(r"\s*[-(].*$", "", market).strip()


def graded() -> list[dict]:
    rows = []
    for f in sorted(PICKS.glob("20??-??-??.json")):
        try:
            doc = json.loads(f.read_text())
        except Exception:
            continue
        for r in doc.get("fixtures") or []:
            for o in r.get("options") or []:
                p = o.get("p_base") if o.get("p_base") is not None else o.get("p_said")
                if o.get("result") in ("win", "lose") and p is not None and 0.03 < p < 0.97 and o.get("market"):
                    rows.append({"day": f.stem, "fam": family(o["market"]), "p": float(p), "won": int(o["result"] == "win")})
    return rows


def _ll(rows, adj) -> float:
    s = 0.0
    for r in rows:
        q = min(0.98, max(0.02, adj(r)))
        s -= r["won"] * math.log(q) + (1 - r["won"]) * math.log(1 - q)
    return s / max(len(rows), 1)


def offsets(rows: list[dict], k: int = SHRINK) -> tuple[float, dict]:
    g = sum(r["won"] - r["p"] for r in rows) / max(len(rows), 1)
    by = defaultdict(list)
    for r in rows:
        by[r["fam"]].append(r["won"] - r["p"])
    return g, {f: (sum(v) + k * g) / (len(v) + k) for f, v in by.items()}


def learn(rows: list[dict] | None = None, write: bool = True) -> dict:
    from .. import mirror as MR
    rows = graded() if rows is None else rows
    days = sorted({r["day"] for r in rows})
    out = {"learned_at": datetime.now(TZ).isoformat(timespec="minutes"), "rows": len(rows), "adopted": "none"}
    if len(rows) < MIN_ROWS or len(days) <= TEST_DAYS:
        out["why"] = "not enough graded options yet"
    else:
        cut = days[-TEST_DAYS]
        train, test = [r for r in rows if r["day"] < cut], [r for r in rows if r["day"] >= cut]
        a, b = MR.fit([{"day": r["day"], "p": r["p"], "won": r["won"]} for r in train], datetime.fromisoformat(cut).date())
        g, fam = offsets(train)
        scores = {"none": _ll(test, lambda r: r["p"]),
                  "global": _ll(test, lambda r: MR.apply(a, b, r["p"])),
                  "family": _ll(test, lambda r: r["p"] + fam.get(r["fam"], g))}
        best = min(scores, key=scores.get)
        out.update({"test_rows": len(test), "scores": {k: round(v, 5) for k, v in scores.items()}, "adopted": best})
        a, b = MR.fit([{"day": r["day"], "p": r["p"], "won": r["won"]} for r in rows], datetime.fromisoformat(days[-1]).date())
        g, fam = offsets(rows)
        out.update({"a": round(a, 4), "b": round(b, 4), "global_offset": round(g, 4),
                    "family_offset": {k: round(v, 4) for k, v in sorted(fam.items())}})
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


def chance(p: float, market: str | None = None) -> float:
    """The brain's chance through the adopted, blind-tested correction (unchanged when none is adopted)."""
    s = state()
    how = s.get("adopted")
    if how == "global":
        from .. import mirror as MR
        q = MR.apply(float(s["a"]), float(s["b"]), float(p))
    elif how == "family" and market:
        q = p + s.get("family_offset", {}).get(family(market), s.get("global_offset", 0.0))
    else:
        return float(p)
    return float(min(0.97, max(0.03, q)))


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
    return [finding("watch", f"'{f}' lands {abs(v) * 100:.0f} points under what is said", family=f, offset=v)
            for f, v in (s.get("family_offset") or {}).items() if v < -0.05]


def run(ctx: dict | None = None) -> dict:
    s = learn()
    pf = portfolio(today())
    found = blind_spots(s)
    if pf.get("concentration", 0) > 0.5 and pf.get("picks", 0) >= 6:
        found.append(finding("watch", f"board leans on one kind of market ({pf['top_family']})", share=pf["concentration"]))
    if pf.get("picks") and pf.get("machine_priced") == pf.get("picks"):
        found.append(finding("watch", "no pick on today's board has a bookmaker price: value can't be measured"))
    return {"status": status(found), "findings": found, "calibration": s, "portfolio": pf,
            "summary": f"calibration: {s.get('adopted')}; {pf.get('picks', 0)} picks, ~{pf.get('expected_landing', 0)} expected to land"}
