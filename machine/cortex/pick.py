"""THE DECISION (Revamp 2, 23 Dec 2026): every market on the list, one answer per match, no clashes.

Built on the stats guide's five checks, in order, for every one of the 1,630 selections a bookmaker prices:
    PRICE        the best price, 1.30 to 10 (guide 01)
    PROBABILITY  the three readings (Ledger: the clubs' numbers; Story: after the story's threads; Echo: real matches
                 priced like this one) blended, corrected by how that market has really landed (calibration.json,
                 guide 05), then met halfway by the bookmaker's fair chance with its margin removed (guide 02, 04)
    EDGE         worth = chance x price + void; a CALL needs worth >= 1 + FEE even after the market's own error is
                 taken off the chance (guide 03). Each market's error is its own: wide for exotics, narrow for the result
    EVIDENCE     a call needs Echo (real matches) to have read it; readings that disagree by more than twice the
                 error mean the brain is split on it, and a split market is never said (guide 08, 17)
    AGREEMENT    the predicted score is the likeliest score of the match, and every market said (the pick and every
                 option on its ladder) must land in that score: nothing on a match contradicts anything else
With no call, the answer is the lean: the likeliest market that passes everything but the edge and is not
overpriced. audit() checks every finished record before it is published; one that fails is held, not shown.
"""
from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

import numpy as np

from . import sim

FLOOR, TOP = 1.30, 10.0            # the price range said
FEE, LEAN = 0.02, 0.93             # a call beats the stake by FEE after its error; a lean is not overpriced
ANCHOR, MARGIN = 0.5, 1.07         # meet the bookmakers halfway; a one-sided price's fair chance is the price less a margin
WEIGHT = {"story": 0.4, "ledger": 0.2, "echo": 0.4}
KAPPA = {"main": 0.06, "combo": 0.08, "correct score": 0.08, "exact": 0.08, "path / timing": 0.10, "player": 0.12}
SPLIT, FITS, SHRINK = 2.0, 0.5, 50  # split readings; P(lands | the predicted score) needed; calibration's prior weight
CATALOG = {e["id"]: e for e in sim.CATALOG}
CAL_PATH = Path(__file__).resolve().parents[2] / "data" / "cortex" / "calibration.json"
CALL = 1 + FEE                     # kept for the board's "pick_bar"


def load_cal() -> dict:
    return json.loads(CAL_PATH.read_text()) if CAL_PATH.exists() else {}


CAL = load_cal()


def bias(market: str) -> float:
    """How far this market has really landed above (+) or below (-) what the Machine said, shrunk toward none."""
    c = CAL.get(market)
    return (c["y"] - c["p"]) / (c["n"] + SHRINK) if c else 0.0


def calibrate(doc: dict, said: float, landed: bool, cid: str) -> None:
    """A settled option teaches its market (machine/cortex/run.py results)."""
    c = doc.setdefault(CATALOG[cid]["market"], {"n": 0, "p": 0.0, "y": 0.0})
    c["n"] += 1; c["p"] += said; c["y"] += float(landed)


def error(cid: str, p: float, spread: float) -> float:
    c = CATALOG[cid]
    k = KAPPA.get(c.get("complexity"), 0.10) + (c.get("penalty") or 0)
    return max(k * math.sqrt(max(p * (1 - p), 1e-4)), spread / 2) + abs(bias(c["market"]))


def _wins(F: dict, cid: str) -> np.ndarray:
    return np.asarray(eval(CATALOG[cid]["rule"]["win"], {"__builtins__": {}}, F), bool)


def score(F: dict) -> str:
    """The likeliest scoreline of the match (not of the pick: the pick must fit it, never the other way)."""
    (h, a), _ = Counter(zip(F["hg"].tolist(), F["ag"].tolist())).most_common(1)[0]
    return f"{h}-{a}"


def blend(cid: str, reads: dict) -> tuple[float, float, float]:
    """The Machine's chance for one selection: the readings weighed, corrected by the market's landing record.
    -> (chance it wins, chance it voids, how far apart the readings are)."""
    got = {k: v for k, v in reads.items() if v}
    ps, push = [v[0] for v in got.values()], reads["story"][1]
    p = sum(WEIGHT[k] * v[0] for k, v in got.items()) / sum(WEIGHT[k] for k in got)
    return min(max(p + bias(CATALOG[cid]["market"]), 0.0), 1 - push), push, max(ps) - min(ps)


INDEX = {e["id"]: i for i, e in enumerate(sim.CATALOG)}


def model(R_ledger: dict, R_story: dict, R_echo: dict) -> dict:
    """Every selection's chance for Finch (app/finch/model/<day>.json): w[i] = chance it wins in thousandths, by
    catalog order; v = the void chance where there is one."""
    w, v = [0] * len(INDEX), {}
    for cid, cs in R_story.items():
        p, push, _ = blend(cid, {"ledger": R_ledger.get(cid), "story": cs, "echo": R_echo.get(cid)})
        w[INDEX[cid]] = round(p * 1000)
        if push >= 0.0005:
            v[INDEX[cid]] = round(push * 1000)
    return {"w": w, "v": v}


def think(cid: str, reads: dict, q: dict | None, price: float, at: np.ndarray, F: dict) -> dict:
    """One selection through the five checks."""
    got = {k: v for k, v in reads.items() if v}
    p, push, spread = blend(cid, reads)
    err = error(cid, p, spread)
    if q:
        fair = q.get("novig") or 1 / (price * MARGIN)
        a = ANCHOR * p + (1 - ANCHOR) * fair * (1 - push)
    else:
        a = p
    w = _wins(F, cid)
    fits = float(w[at].mean()) if at.any() else 0.0
    t = {"id": cid, "price": round(float(price), 2), "book": q.get("book") if q else None, "chance": round(a, 4),
         "p": round(p, 4), "err": round(err, 4), "worth": round(a * price + push, 3),
         "low": round((a - err) * price + push, 3), "fits": round(fits, 3), "echo": "echo" in got,
         "split": spread > SPLIT * err}
    t["ok"] = t["fits"] >= FITS and not t["split"]                  # sayable at all
    t["agree"] = bool(t["ok"] and q and t["echo"] and t["low"] >= CALL)
    return t


def decide(R_ledger: dict, R_story: dict, R_echo: dict, quotes: dict | None, F_story: dict) -> dict:
    """-> {"call", "id", "price", "book", "chance", "score", "ladder", "thoughts", "considered"}."""
    sc = score(F_story)
    h, a = (int(x) for x in sc.split("-"))
    at = (F_story["hg"] == h) & (F_story["ag"] == a)
    thoughts = []
    for cid, cs in R_story.items():
        q = (quotes or {}).get(cid)
        if quotes and not q:
            continue                                                # a priced match: only priced markets
        price = q["best"] if q else (1 - cs[1]) / max(cs[0], 1e-9)  # unpriced: the Machine's own fair price
        if not FLOOR <= price <= TOP:
            continue
        thoughts.append(think(cid, {"ledger": R_ledger.get(cid), "story": cs, "echo": R_echo.get(cid)}, q, price, at, F_story))
    calls = [t for t in thoughts if t["agree"]]
    leans = [t for t in thoughts if t["ok"] and t["worth"] >= LEAN]
    best = max(calls or leans, key=lambda t: (t["chance"], t["low"]), default=None)
    if not best:
        return {"call": False, "id": None, "score": sc, "thoughts": [], "ladder": [], "considered": len(thoughts)}
    return {**best, "call": best["agree"], "score": sc, "considered": len(thoughts),
            "ladder": ladder(leans), "thoughts": sorted(leans, key=lambda t: -t["chance"])[:8]}


BANDS = ((1.30, 1.6), (1.6, 2.2), (2.2, 3.5), (3.5, TOP + 0.01))


def ladder(thoughts: list[dict], each: int = 3) -> list[dict]:
    """The match's other answers for slips of any size: in each price band, the likeliest sayable markets."""
    out = []
    for lo, hi in BANDS:
        band = [t for t in thoughts if lo <= t["price"] < hi and t.get("ok", True) and t["worth"] >= LEAN]
        out += sorted(band, key=lambda t: -t["p"])[:each]
    return out


def audit(rec: dict) -> str | None:
    """Why a finished record must not be published, or None. Run on every match before the board goes out."""
    c = rec.get("pick") or rec.get("lean")
    if not c:
        return None
    if c.get("id") not in CATALOG:
        return "unknown market"
    if not FLOOR <= (c.get("min_odds") or 0) <= TOP:
        return "price out of range"
    if (rec.get("classification") == "RELEVANT") != bool(rec.get("pick")):
        return "call and class disagree"
    if rec.get("fits") is not None and rec["fits"] < FITS:
        return "pick does not fit the predicted score"
    if any(o["id"] == c["id"] for o in rec.get("ladder") or []):
        return "pick repeated on its ladder"
    st, sc = rec.get("story") or "", (rec.get("prediction") or {}).get("score") or ""
    if (rec.get("label") or "") not in st or sc not in st or "%" in st:
        return "story does not tell the pick and its score"
    return None
