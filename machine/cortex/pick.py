"""THE DECISION (Revamp 2, 23 Dec 2026): every market on the list, one answer per match, no clashes.

What it stands on was measured on real matches the brain had not seen (data/cortex/backtest.json):
  - the bookmakers' fair price calls results and goals better than the Ledger or any mix with it, so the price sets
    the goals (machine/cortex/anchor.py) and every market is read from the same played matches;
  - said 5.75, 6.75 and 7.75 in 10, landed 5.77, 6.77 and 7.76, over 161 markets of 1,000 matches;
  - disagreeing with the price loses; getting a better price than the fair one is the only edge that held up.
So, for every one of the 1,630 selections with a real price from 1.30 to 10:
    PRICE        the best one a person can take, against the fair one (guide 01, 02)
    PROBABILITY  the played matches and Echo (real matches priced alike), corrected by how that market has landed
                 since (calibration.json), met by the bookmakers' own fair chance where they price both sides (04, 05)
    EDGE         worth = chance x price + void; low = the same after the market's own measured error (03)
    EVIDENCE     Echo must have read it, and the two readings must not be apart by more than twice the error (08, 17)
    AGREEMENT    the predicted score is the likeliest score of the likeliest result, and a goals or result answer
                 (the pick and every option on its ladder) must land in it: nothing on a match contradicts the rest
The answer is the likely market (LIKELY or more) that keeps the most of its worth after its error. It is a CALL when
two bookmakers or more price it, both sides of it, and the price taken is as good as the fair one or nearly (CALL):
on 70,000 past prices that roughly broke even, while ordinary prices lost 3 to 6 in every 100. One bookmaker's word needs a
price worth the whole stake. Everything else is a LEAN. audit() checks every record; one that fails is held, not shown.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from . import sim
from .story import about

FLOOR, TOP = 1.30, 10.0            # the price range said
CALL, LEAN = 0.98, 0.93            # a call's price gives back at least 0.98 of the stake; a lean is not overpriced
APART = 0.08                       # further than this from the bookmakers' fair chance, the brain is the one likely wrong
LIKELY = 0.55                      # the answer lands more often than not
ANCHOR, MARGIN = 0.35, 1.07        # the brain's say against a full fair price; a one-sided price less a margin
TIE = 0.02                         # answers this close are level: the one most bookmakers price is said
SPLIT, FITS, SHRINK = 2.0, 0.5, 150  # split readings; P(lands | the predicted score) needed; calibration's prior weight
CATALOG = {e["id"]: e for e in sim.CATALOG}
CAL_PATH = Path(__file__).resolve().parents[2] / "data" / "cortex" / "calibration.json"
BACK = json.loads((CAL_PATH.parent / "backtest.json").read_text())
ABOUT = {k: about(sim.names(e["rule"])) for k, e in CATALOG.items()}     # goals, corners, shots, fouls, cards

PLAIN = {k: -len(e["market"] + e["selection"]) // 12 - 2 * ("Odd" in e["market"]) for k, e in CATALOG.items()}   # said simply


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


def error(cid: str) -> float:
    """How far this market's said chances have missed: measured on real matches, or the wide end when it couldn't be."""
    m = CATALOG[cid]["market"]
    return BACK["markets"].get(m, BACK["default"]) + abs(bias(m))


def _wins(F: dict, cid: str) -> np.ndarray:
    return np.asarray(eval(CATALOG[cid]["rule"]["win"], {"__builtins__": {}}, F), bool)


def score(F: dict) -> str:
    """The likeliest scoreline of the likeliest result, so the score and the result always say the same thing."""
    side = np.sign(F["hg"] - F["ag"])
    at = side == max((1, -1, 0), key=lambda s: (side == s).sum())
    k = np.bincount(np.minimum(F["hg"][at], 19) * 20 + np.minimum(F["ag"][at], 19)).argmax()
    return f"{k // 20}-{k % 20}"


INDEX = {e["id"]: i for i, e in enumerate(sim.CATALOG)}


def blend(cid: str, played: tuple, echo: tuple | None) -> tuple[float, float, float]:
    """The brain's chance: the played matches and the real ones, half each (better than either alone, measured),
    corrected by the market's landing record. -> (wins, voids, how far apart the two are)."""
    p, push = played
    gap = abs(p - echo[0]) if echo else 0.0
    p = (p + echo[0]) / 2 if echo else p
    return min(max(p + bias(CATALOG[cid]["market"]), 0.0), 1 - push), push, gap


def model(R: dict, E: dict, quotes: dict | None = None) -> dict:
    """Every selection for Finch (app/finch/model/<day>.json), by catalog order: w[i] = the brain's chance it wins in
    thousandths; v = its void chance where there is one; q = {i: [real price, the fair chance in thousandths or 0,
    bookmaker]} from 1.20 up."""
    w, v, q = [0] * len(INDEX), {}, {}
    for cid, c in R.items():
        p, push, _ = blend(cid, c, E.get(cid))
        i = INDEX[cid]
        w[i] = round(p * 1000)
        if push >= 0.0005:
            v[i] = round(push * 1000)
        x = (quotes or {}).get(cid)
        if x and x["best"] >= 1.2 and p:
            q[i] = [x["best"], round((x.get("novig") or 0) * 1000), x["book"]]
    return {"w": w, "v": v, "q": q}


def think(cid: str, played: tuple, echo: tuple | None, q: dict | None, price: float, at: np.ndarray, F: dict) -> dict:
    """One selection through the five checks."""
    p, push, gap = blend(cid, played, echo)
    err, chance, apart = error(cid), p, 0.0
    if q and q.get("novig"):
        chance, apart = ANCHOR * p + (1 - ANCHOR) * q["novig"] * (1 - push), abs(p - q["novig"] * (1 - push))
    elif q:
        chance = (p + (1 - push) / (price * MARGIN)) / 2
    fits = float(_wins(F, cid)[at].mean()) if ABOUT[cid] == {"g"} and at.any() else None
    t = {"id": cid, "price": round(float(price), 2), "book": q.get("book") if q else None, "chance": round(chance, 4),
         "p": round(p, 4), "err": round(err, 4), "worth": round(chance * price + push, 3),
         "books": (q or {}).get("books") or 0, "low": round((chance - err) * price + push, 3), "fits": None if fits is None else round(fits, 3), "echo": echo is not None}
    t["ok"] = (fits is None or fits >= FITS) and gap <= SPLIT * max(err, 0.02) and apart <= APART
    t["agree"] = bool(t["ok"] and q and q.get("novig") and t["echo"] and chance >= LIKELY
                      and t["worth"] >= (CALL if (q.get("books") or 1) > 1 else 1.0))
    return t


def decide(R: dict, E: dict, quotes: dict | None, F: dict) -> dict:
    """R: every market read from the played matches F; E: from Echo's real ones; quotes: machine/market.parse_odds.
    -> {"call", "id", "price", "book", "chance", "score", "ladder", "thoughts", "considered"}."""
    sc = score(F)
    h, a = (int(x) for x in sc.split("-"))
    at = (F["hg"] == h) & (F["ag"] == a)
    thoughts = []
    for cid, c in R.items():
        q = (quotes or {}).get(cid)
        if quotes and not q:
            continue                                                # a priced match: only priced markets
        price = q["best"] if q else (1 - c[1]) / max(c[0], 1e-9)    # unpriced: the Machine's own fair price
        if FLOOR <= price <= TOP:
            thoughts.append(think(cid, c, E.get(cid), q, price, at, F))
    good = [t for t in thoughts if t["ok"] and t["worth"] >= LEAN]
    likely = [t for t in good if t["chance"] >= LIKELY] or good
    likely = [t for t in likely if t["agree"]] or likely
    top = max((t["low"] for t in likely), default=0)
    best = max((t for t in likely if t["low"] >= top - TIE), key=lambda t: (min(t["books"], 2), PLAIN[t["id"]], t["chance"]), default=None)
    if not best:
        return {"call": False, "id": None, "score": sc, "thoughts": [], "ladder": [], "considered": len(thoughts)}
    rungs = ladder(good)
    return {**best, "call": best["agree"], "score": sc, "considered": len(thoughts), "ladder": rungs,
            "thoughts": [best] + [t for t in rungs if t["id"] != best["id"]]}


BANDS = ((1.30, 1.6), (1.6, 2.2), (2.2, 3.5), (3.5, TOP + 0.01))


def ladder(thoughts: list[dict], each: int = 3) -> list[dict]:
    """The match's other answers for slips of any size: in each price band, the best-kept worth (the plainest
    when level), one per market."""
    out = []
    for lo, hi in BANDS:
        seen = {}
        for t in sorted((t for t in thoughts if lo <= t["price"] < hi), key=lambda t: (-round(t["low"] / TIE), -PLAIN[t["id"]])):
            seen.setdefault(CATALOG[t["id"]]["market"], t)
        out += list(seen.values())[:each]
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
