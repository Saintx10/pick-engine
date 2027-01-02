"""BOOM: the same odds for less. Nothing here changes a pick of Nod's; it is a feature of its own.

A bookmaker keeps a cut of every price, and not the same cut everywhere. On who wins, or on a big total, it gives back nearly everything; on many other questions it keeps
a quarter. Every match on a slip pays that cut once more, so two slips at the same odds are not equally likely to land. The site also tells us what it really thinks of each
answer, before its cut, and from that comes the FAIR price. Boom reads every question of every match and keeps, for prices short and long, the answers that are sold
closest to their fair price, and only those the brain finds at least as likely as the site does.

  find      for one match: the best-paid answers, from 1.10 up to the longest price there is. Kept beside the day's picks (every.py) under b0, b1..., so a slip, a climb,
            a booking code and the marking all know them.
  choose    five a day, one from a match: the best paid of all. Boom's own picks, with a record of their own in store/boom.
  write     boom.json, what the app makes any odds from (public/js/boom.js).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np

from . import every
from . import markets as K
from .collect import STORE

TZ = ZoneInfo("Africa/Lagos")

HOLD, PUBLIC = STORE / "boom", every.MORE.parent
STEPS = (1.1, 1.2, 1.3, 1.45, 1.6, 1.8, 2, 2.3, 2.7, 3.3, 4.2, 6, 10, 20, 50, 1e9)               # a slip of any odds needs short prices and long ones
FIVE, BAND = 5, (1.5, 3.5)                                                            # Boom's own: prices a person would take one by one


def sure(fair: np.ndarray, trust: np.ndarray) -> np.ndarray:
    """What puts the brain's own claims in order, the surest first, for everything that is made from them. The brain decides what may be said about a match; which of those
    is likeliest to land, the price before its cut knows better: on 18,743 old picks and on the first 1,290 live ones the brain's own sureness added nothing to it."""
    return np.where((fair > 0) & (fair < 1), fair, trust)


def pays(q: dict) -> float:
    """What comes back of each naira in the long run, if the site is right about the match"""
    return q["odds"] / q["fair"]


def find(sale: dict, chance, cat: dict, names: tuple, each: int = 2) -> list[dict]:
    """`sale`: (market, line, word) -> (price, the site's own chance before its cut). `chance`: how likely the brain finds it, or None"""
    steps = [{} for _ in STEPS]
    for k, (price, p) in sale.items():
        if k[0] in every.SHY | {"14"} or price < STEPS[0] or not 0 < p < 1 or not .7 < price * p < 1.1 or (c := chance(k)) is None or c < p:       # far more than fair is a mistake on the page, not a gift; far less is no use to anybody
            continue
        at = steps[sum(price >= s for s in STEPS) - 1]
        if k[0] not in at or price * p > at[k[0]][0]:                                 # one answer to a question is enough
            at[k[0]] = (price * p, k, price, p)
    out = []
    for at in steps:
        for _, k, price, p in sorted(at.values(), reverse=True)[:each]:
            m = cat.get(k[0]) or {}
            out.append({"key": list(k), "n": every.tidy(m.get("name") or "", *names), "say": every.worded(k[2], *names), "odds": round(price, 2), "was": round(price, 2), "fair": round(1 / p, 3)})
    return out


def prices(rows: list[dict]) -> dict:
    """Everything on sale on a match right now: (market, line, word) -> (price, the site's own chance)"""
    return {(str(m["id"]), m.get("specifier") or "", o["desc"]): (float(o["odds"]), float(o.get("probability") or 0)) for m in rows for o in m.get("outcomes") or [] if str(o.get("isActive")) == "1"}


def fair(x: dict, now: dict) -> None:
    """Beside everything else Nod says: what it should pay"""
    for _, q in every.everything(x):
        p = now.get(tuple(q["key"]), (0, 0))[1]
        if 0 < p < 1:
            q["fair"] = round(1 / p, 3)


def again(l: list[dict], now: dict) -> None:
    """The prices as they are now, and what would be fair now. What is no longer sold is not offered, but stays: somebody may have it on a slip"""
    for q in l:
        price, p = now.get(tuple(q["key"]), (0, 0))
        if 0 < p < 1:
            q["odds"], q["fair"] = round(price, 2), round(1 / p, 3); q.pop("gone", None)
        else:
            q["gone"] = 1


# ------------------------------------------------------------------ five a day, and how they did
def read(day: str) -> dict:
    p = HOLD / f"{day}.json"
    return json.loads(p.read_text()) if p.exists() else {"day": day, "five": []}


def choose(day: str, matches: list[dict], side: dict, now: datetime) -> dict:
    """The best paid answers of the day, one from a match. What is chosen stays; empty places are filled as long as there is something to fill them with"""
    doc = read(day); have = {z["id"] for z in doc["five"]}
    able = [(pays(q), r, i, q) for r in matches if r["id"] not in have and r["kickoff"][:10] >= day and datetime.fromisoformat(r["kickoff"]) > now + timedelta(minutes=20)
            for i, q in enumerate(side.get(r["id"], {}).get("b") or []) if BAND[0] <= q["odds"] <= BAND[1] and not q.get("gone") and not q.get("r")]
    for _, r, i, q in sorted(able, key=lambda z: -z[0]):
        if len(doc["five"]) >= FIVE:
            break
        if r["id"] not in have:
            have.add(r["id"]); doc["five"].append({"id": r["id"], "bet": f"b{i}", "n": q["n"], "say": q["say"], "odds": q["odds"], "fair": q["fair"], "sport": r["sport"], "home": r["home"], "away": r["away"], "kickoff": r["kickoff"]})
    return doc


def follow(doc: dict, side: dict) -> None:
    """The last price before it began, and how it ended"""
    for z in doc["five"]:
        q = next((q for i, q in every.everything(side.get(z["id"], {})) if i == z["bet"]), None)
        if q and not z.get("result"):
            z["last"] = q["odds"]
            if q.get("r"):
                z["result"] = q["r"]


def write(day: str, matches: list[dict], ready: bool = True) -> None:
    """`matches`: the day as people live it. `ready`: the night's football is in, so the five can be chosen"""
    now = datetime.now(TZ); days = sorted({r["kickoff"][:10] for r in matches}); side = {i: x for d in days for i, x in every.read(d).items()}
    HOLD.mkdir(exist_ok=True); done = []
    for p in sorted(HOLD.glob("20*.json"))[-4:]:                                       # the last few days may still be waiting for a result
        doc = read(p.stem)
        if p.stem < day and any(not z.get("result") for z in doc["five"]):
            follow(doc, {i: x for d in {z["kickoff"][:10] for z in doc["five"]} for i, x in every.read(d).items()}); p.write_text(json.dumps(doc, indent=1, ensure_ascii=False))
    doc = choose(day, matches, side, now) if ready else read(day); follow(doc, side)
    if doc["five"]:
        (HOLD / f"{day}.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False))
    for p in sorted(HOLD.glob("20*.json"))[-60:]:
        done += [{"day": p.stem, **{k: z.get(k) for k in ("odds", "last", "result")}} for z in read(p.stem)["five"] if z.get("result")]
    lean = lambda q: {k: q[k] for k in ("n", "say", "odds", "fair", "r", "gone") if k in q}
    (PUBLIC / "boom.json").write_text(json.dumps({"day": day, "five": [{k: z.get(k) for k in ("id", "bet", "odds")} for z in doc["five"]], "done": done,
                                                  "m": {r["id"]: [lean(q) for q in side[r["id"]]["b"]] for r in matches if side.get(r["id"], {}).get("b")}}, ensure_ascii=False, separators=(",", ":")))
