"""Pick memory: the Machine learns where its own probabilities run hot or cold.

Seeded by replaying history blind: for tens of thousands of past matches,
the brain (as it stood before that season) simulates the match, prices every
market that the old score sheets can settle (goals, halves, handicaps,
corners, cards...), and the real result grades every price between 50% and
85%. Then, every week, the Machine's own graded picks are added on top, each
counting for more than a replayed one.

From that memory it learns, per market family, a correction:
    true chance = f(what I said)
so "my 65% corner calls in this kind of match win 58%" becomes a rule it
applies to itself. Families the score sheets can't settle (timing, players,
first corner...) have no memory yet: the self-model marks them unproven.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

from ..simulate import DEFAULT_STATS, MatchExpectation, simulate

ROOT = Path(__file__).resolve().parents[2]
MEM = ROOT / "data" / "brain" / "memory.json"
CATALOG = [e for e in json.loads((ROOT / "machine" / "catalog" / "markets.json").read_text())
           if "rule" in e and e.get("is_supported") and not e.get("live_only") and not e["rule"].get("player_slot")]
KNOWN = {"hg", "ag", "tg", "hg1", "ag1", "tg1", "hg2", "ag2", "tg2", "hc", "ac", "tc", "hr", "ar", "rd",
         "hbk", "abk", "bk", "hbp", "abp", "bp", "cd"}
BINS = np.round(np.arange(0.50, 0.851, 0.025), 3)
N_SIM = 2000
LIVE_WEIGHT = 5.0


def family(market: str) -> str:
    """Same grouping the daily run uses for variety."""
    return re.sub(r"\s*[-(].*$", "", market).strip() if not market.startswith(("1st Half", "2nd Half")) \
        else " ".join(market.split()[:2])


def _names(rule: dict) -> set:
    return set(re.findall(r"[a-z_][a-z_0-9]*", rule["win"] + rule.get("push", "")))


GRADEABLE = [e for e in CATALOG if _names(e["rule"]) <= KNOWN]
for _e in GRADEABLE:
    _e["_names"] = _names(_e["rule"])
    _e["_win"] = compile(_e["rule"]["win"], "<rule>", "eval")
    _e["_push"] = compile(_e["rule"]["push"], "<rule>", "eval") if "push" in _e["rule"] else None


def actual(r) -> dict:
    hg, ag, hg1, ag1 = int(r.hg), int(r.ag), int(r.hg1), int(r.ag1)
    F = {"hg": hg, "ag": ag, "tg": hg + ag, "hg1": hg1, "ag1": ag1, "tg1": hg1 + ag1,
         "hg2": hg - hg1, "ag2": ag - ag1, "tg2": hg + ag - hg1 - ag1}
    if not (pd.isna(r.hc) or pd.isna(r.ac)):
        F.update(hc=int(r.hc), ac=int(r.ac), tc=int(r.hc + r.ac))
    if not (pd.isna(r.hy) or pd.isna(r.ay)):
        hr, ar = min(int(r.hr or 0), 1), min(int(r.ar or 0), 1)
        F.update(hr=hr, ar=ar, rd=hr + ar, hbk=int(r.hy) + 2 * hr, abk=int(r.ay) + 2 * ar,
                 hbp=10 * int(r.hy) + 25 * hr, abp=10 * int(r.ay) + 25 * ar, cd=int(r.hy + r.ay) + hr + ar)
        F["bk"], F["bp"] = F["hbk"] + F["abk"], F["hbp"] + F["abp"]
    return {k: np.array([v]) for k, v in F.items()}


def context(lam_h: float, lam_a: float) -> str:
    """The kind of match: how lopsided and how open."""
    fav = max(lam_h, lam_a) / max(min(lam_h, lam_a), 0.05)
    side = "even" if fav < 1.35 else "clear" if fav < 2.2 else "lopsided"
    tot = lam_h + lam_a
    pace = "tight" if tot < 2.3 else "open" if tot > 3.0 else "normal"
    return f"{side}/{pace}"


def expectation(lam_h, lam_a, corners=None, cards=None) -> MatchExpectation:
    st = {}
    if corners and all(np.isfinite(corners)):
        st["corners"] = (corners[0], corners[1], DEFAULT_STATS["corners"][2], DEFAULT_STATS["corners"][3])
    if cards and all(np.isfinite(cards)):
        st["yellows"] = (max(cards[0] - 0.1, 0.2), max(cards[1] - 0.115, 0.2), 20.0, 0.33)
    return MatchExpectation(float(lam_h), float(lam_a), stats=st)


def replay(blind: pd.DataFrame, trust_table: list[dict], sample: int = 30000, seed: int = 5) -> dict:
    """Blind replay of past decisions -> aggregated memory {family: {ctx: {bin: [n, wins, sum_p]}}}."""
    w_of = {(t["block"], t["league"]): t["w"] for t in trust_table}
    b = blind.dropna(subset=["mk_h", "mk_a", "own_h", "own_a", "hg1", "ag1"])
    b = b[b["block"].isin({t["block"] for t in trust_table})]
    if len(b) > sample:
        b = b.sample(sample, random_state=seed)
    mem: dict = {}
    for i, r in enumerate(b.itertuples()):
        w = w_of.get((r.block, r.league), 0.0)
        mh, ma = (r.mkp_h, r.mkp_a) if np.isfinite(r.mkp_h) else (r.mk_h, r.mk_a)  # the morning market
        lh = math.exp((1 - w) * math.log(mh) + w * math.log(r.own_h))
        la = math.exp((1 - w) * math.log(ma) + w * math.log(r.own_a))
        corners = (getattr(r, "own_corners_h", np.nan), getattr(r, "own_corners_a", np.nan))
        cards = (getattr(r, "own_cards_h", np.nan), getattr(r, "own_cards_a", np.nan))
        F = simulate(expectation(lh, la, corners, cards), n=N_SIM, seed=i)
        A = actual(r)
        ctx = context(lh, la)
        env = {"__builtins__": {}}
        have = set(A)
        for e in GRADEABLE:
            if not e["_names"] <= have:
                continue
            win = np.asarray(eval(e["_win"], env, F), bool)
            push = np.asarray(eval(e["_push"], env, F), bool) if e["_push"] else np.zeros(N_SIM, bool)
            denom = 1 - push.mean()
            if denom <= 0:
                continue
            p = float((win & ~push).mean() / denom)
            if p < BINS[0] or p >= BINS[-1] + 0.025:
                continue
            if e["_push"] and bool(eval(e["_push"], env, A)[0]):
                continue
            won = bool(eval(e["_win"], env, A)[0])
            k = f"{BINS[np.searchsorted(BINS, p, side='right') - 1]:.3f}"
            cell = mem.setdefault(family(e["market"]), {}).setdefault(ctx, {}).setdefault(k, [0.0, 0.0, 0.0])
            cell[0] += 1; cell[1] += won; cell[2] += p
        if i % 2000 == 0:
            print(f"memory replay: {i}/{len(b)}")
    return mem


def fit(mem: dict) -> dict:
    """Per family: logit(true) = a + b*logit(said), plus a shrunk offset per
    kind of match. Families with little evidence stay close to identity."""
    out = {}
    for fam, ctxs in mem.items():
        rows = [(float(k), c, v) for c, bins in ctxs.items() for k, v in bins.items() if v[0] > 0]
        n = sum(v[0] for _, _, v in rows)
        if n < 300:
            continue
        x = np.array([math.log(v[2] / v[0] / (1 - v[2] / v[0])) for _, _, v in rows])
        y = np.array([(v[1] + 0.5) / (v[0] + 1) for _, _, v in rows])
        wt = np.array([v[0] for _, _, v in rows])
        ly = np.log(y / (1 - y))
        # weighted least squares on the logit scale, shrunk towards a=0, b=1
        lam = 2000.0
        A = np.stack([np.ones_like(x), x], 1)
        prior = np.array([0.0, 1.0])
        M = A.T @ (A * wt[:, None]) + lam * np.eye(2)
        coef = np.linalg.solve(M, A.T @ (wt * ly) + lam * prior)
        offs = {}
        for c in {c for _, c, _ in rows}:
            sel = np.array([cc == c for _, cc, _ in rows])
            nc = wt[sel].sum()
            resid = (wt[sel] * (ly[sel] - A[sel] @ coef)).sum() / max(nc, 1)
            offs[c] = round(float(resid * nc / (nc + 3000)), 4)
        said = float((wt * np.array([v[2] / v[0] for _, _, v in rows])).sum() / n)
        won = float(sum(v[1] for _, _, v in rows) / n)
        out[fam] = {"a": round(float(coef[0]), 4), "b": round(float(coef[1]), 4), "ctx": offs, "n": int(n),
                    "said": round(said, 4), "won": round(won, 4)}
    return out


def calibrate(p: float, market: str, lam: tuple[float, float], model: dict | None) -> tuple[float, bool]:
    """-> (calibrated probability, whether this family has a memory)."""
    if not model:
        return p, False
    m = model.get(family(market))
    if not m or p <= 0 or p >= 1:
        return p, False
    z = m["a"] + m["b"] * math.log(p / (1 - p)) + m["ctx"].get(context(*lam), 0.0)
    return 1 / (1 + math.exp(-z)), True


def live_cells() -> dict:
    """The Machine's own graded picks and Big 6 contenders, as memory cells."""
    import glob
    mem: dict = {}
    for f in sorted(glob.glob(str(ROOT / "data" / "picks" / "20*.json"))):
        doc = json.loads(Path(f).read_text())
        if doc.get("architecture") != "finch":
            continue
        for r in doc["fixtures"]:
            for key in ("pick", "contender"):
                c = r.get(key)
                if not c or c.get("result") not in ("win", "lose") or c.get("p_base") is None:
                    continue
                lam = (r.get("lam") or [1.3, 1.1])
                k = f"{BINS[max(0, np.searchsorted(BINS, c['p_base'], side='right') - 1)]:.3f}"
                cell = mem.setdefault(family(c["market"]), {}).setdefault(context(*lam), {}).setdefault(k, [0.0, 0.0, 0.0])
                cell[0] += LIVE_WEIGHT; cell[1] += LIVE_WEIGHT * (c["result"] == "win"); cell[2] += LIVE_WEIGHT * c["p_base"]
    return mem


def merge(a: dict, b: dict) -> dict:
    out = json.loads(json.dumps(a))
    for fam, ctxs in b.items():
        for c, bins in ctxs.items():
            for k, v in bins.items():
                cell = out.setdefault(fam, {}).setdefault(c, {}).setdefault(k, [0.0, 0.0, 0.0])
                for i in range(3):
                    cell[i] += v[i]
    return out


def build(sample: int = 30000) -> dict:
    from .mind import BLIND, load as load_mind
    blind = pd.read_csv(BLIND, parse_dates=["date"])
    art = load_mind()
    seed_mem = replay(blind, art["trust"]["table"], sample=sample)
    doc = {"replayed": seed_mem}
    save(doc)
    return doc


def save(doc: dict) -> None:
    total = merge(doc["replayed"], live_cells())
    doc["model"] = fit(total)
    doc["live_picks"] = int(sum(v[0] for ctx in live_cells().values() for bins in ctx.values()
                                for v in bins.values()) / LIVE_WEIGHT)
    MEM.write_text(json.dumps(doc))


def refresh() -> dict:
    """Weekly: add the Machine's newly graded picks and refit (no replay needed)."""
    doc = json.loads(MEM.read_text())
    save(doc)
    return doc


_MODEL = None


def model() -> dict | None:
    global _MODEL
    if _MODEL is None and MEM.exists():
        _MODEL = json.loads(MEM.read_text()).get("model")
    return _MODEL


if __name__ == "__main__":
    import sys
    (refresh if "refresh" in sys.argv else build)()
