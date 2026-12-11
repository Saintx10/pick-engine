"""The school: the Machine teaches itself on old matches, the way it would have seen them before kickoff.

For each of the last few seasons, brain v2 is taught only on the matches before that season began. It is then
shown every match of that season with only what was known before kickoff (form, meetings, the table, the
managers; never the score) and asked how likely each market is to win. Every answer is then checked against
what really happened. That is hundreds of thousands of matches and millions of market answers, each one a
test it could not have cheated on.

From those answers the judge (machine/judge.py) learns where the Machine's chances run high or low by kind of
market, and the school keeps its own record of the calls it would have made:
- the call: in each match, the market most likely to win at a price of 1.25 or more (the Machine's own price,
  its chance with a 5% margin), and
- the longer one: the strongest market whose chance sits between 45% and 58% (worth it at 1.72 to 2.22),
each judged only by a judge that learned from the seasons before it.

It runs on GitHub Actions (.github/workflows/school.yml, once a month and on demand), because it needs
PyTorch and the full match history; about an hour of the free runner. It writes data/v1/school.json and
app/school.json. The nightly judge then starts from what the school taught and keeps adjusting on the
Machine's real graded calls.

Honest limits: the school's calls are the brain's own, without the night run's 60,000 simulations, the team
news or the hearing, so they are a little rougher than the real calls. The data is football-data.co.uk's
free record of 34 leagues since 2000 (cups and internationals are not in it).

    python -m machine.school            # every season from SEASONS
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np

from . import judge as J

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "data" / "v1" / "school.json"
APP = ROOT / "app" / "school.json"

SEASONS = ["2022-07-01", "2023-07-01", "2024-07-01", "2025-07-01"]   # each one taught on everything before it
EPOCHS = 8
SEED = 7
BAND = (0.30, 0.97)       # answers it learns from: a chance of 30% to 97% (the rest are never close to a call)
FIT_ROWS = 1_500_000      # the judge learns from a random sample this big (all of them if fewer)
FLOOR = 1.25              # the call: the Machine's own price at least this (the Doctrine's floor)
MARGIN_FAIR = 0.95


def rows_from(P, won, ok, rr, markets, normal, match_ids, season):
    """One season's answers -> arrays for the judge. P (matches x markets) the brain's chance,
    won/ok what happened and whether the market settled (refunds excluded), rr each market's refund rate,
    normal each market's ordinary win rate in the seasons before."""
    pw = P * (1.0 - rr[None, :])                    # on the win scale, as live (R18)
    keep = ok.astype(bool) & (pw >= BAND[0]) & (pw <= BAND[1])
    i, j = np.nonzero(keep)
    kinds = np.array([J.KINDS.index(J.kind(m)) for m in markets], np.int8)
    return {"p": pw[i, j].astype(np.float32), "normal": normal[j].astype(np.float32), "kind": kinds[j],
            "won": won[i, j].astype(np.uint8), "match": match_ids[i], "market": j.astype(np.int32),
            "season": np.full(len(i), season, np.int8)}


def _cat(parts):
    return {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}


def _X(R):
    """The judge's features for array rows (same columns as machine/judge.py)."""
    lp = J._logit(R["p"])
    lift = lp - J._logit(R["normal"])
    X = np.column_stack([np.ones_like(lp), lp, lift] + [(R["kind"] == k).astype(float) for k in range(len(J.KINDS))])
    return lp, X


def teach(R, l2=J.L2, limit=FIT_ROWS, seed=0):
    idx = np.arange(len(R["p"]))
    if len(idx) > limit:
        idx = np.random.default_rng(seed).choice(idx, limit, replace=False)
    sub = {k: v[idx] for k, v in R.items()}
    off, X = _X(sub)
    return J._fit(off, X, sub["won"].astype(float), np.ones(len(idx)), l2=l2)


def judged(R, b):
    off, X = _X(R)
    q = 1 / (1 + np.exp(-(off + X @ b)))
    return np.clip(q, R["p"] - J.MAX_SHIFT, R["p"] + J.MAX_SHIFT)


def calls(R, q, allowed):
    """Per match: the call (most likely to win at the floor) by the brain's own chance and by the judge's,
    and the longer one by the judge's. -> {name: (said, won)} arrays."""
    out = {}
    can = allowed[R["market"]] & (R["p"] >= 0.5) & (MARGIN_FAIR / R["p"] >= FLOOR)
    for name, score, mask in (("call_brain", R["p"], can), ("call_judged", q, can),
                              ("longer", q, allowed[R["market"]] & (q >= J.STRETCH[0]) & (q <= J.STRETCH[1]))):
        m = np.nonzero(mask)[0]
        if not len(m):
            out[name] = (np.array([]), np.array([]))
            continue
        order = m[np.lexsort((-score[m], R["match"][m]))]           # by match, best first
        first = order[np.r_[True, R["match"][order][1:] != R["match"][order][:-1]]]
        said = (q if name != "call_brain" else R["p"])[first]
        out[name] = (said, R["won"][first])
    return out


def summary(said, won):
    if not len(said):
        return {"n": 0}
    return {"n": int(len(said)), "said": round(float(np.mean(said)), 4), "won": round(float(np.mean(won)), 4),
            "worth_at": round(float(np.mean(1 / np.clip(said, 1e-3, 1))), 2),
            "return_at_worth": round(float(np.mean(won / np.clip(said, 1e-3, 1)) - 1), 4)}


def grade(R, seasons, allowed) -> dict:
    """Season by season: a judge taught on the seasons before only, tested on this one."""
    report = []
    for s in range(1, len(seasons)):
        before, now = R["season"] < s, R["season"] == s
        if not before.any() or not now.any():
            continue
        b = teach({k: v[before] for k, v in R.items()})
        Rs = {k: v[now] for k, v in R.items()}
        q = judged(Rs, b)
        y = Rs["won"].astype(float)
        cs = calls(Rs, q, allowed)
        report.append({"season": seasons[s], "answers": int(now.sum()), "matches": int(len(np.unique(Rs["match"]))),
                       "loss_brain": round(J._ll(y, Rs["p"]), 5), "loss_judged": round(J._ll(y, q), 5),
                       **{k: summary(*v) for k, v in cs.items()}})
    return {"record": report}


def run(seasons=SEASONS, epochs=EPOCHS, write=True) -> dict:
    import torch  # noqa: F401  (the school needs PyTorch, as the self-upgrade does)
    from . import labels as LB
    from .blackbox import context as CX, feed as FD, live2 as L2, train2 as TR
    from .brain import memory as BM
    t0 = time.time()
    hist = L2.history(training=True)
    D = FD.build(hist)
    K = CX.build(D["frame"], D["step"], CX.managers(D["frame"]))
    D.update(ctx=K["now"], fixture=K["fixture"])
    ids = L2.market_ids()
    Y, OK = L2._labels(D["frame"], ids)
    L = {"Y": Y, "OK": OK}
    cat = {e["id"]: e for e in BM.GRADEABLE}
    markets = [cat[i]["market"] for i in ids]
    allowed = np.array([LB.allowed(cat[i]["market"], cat[i]["selection"]) for i in ids])
    rr = np.array([L2.refund_rates("club").get(i, 0.0) for i in ids], np.float32)
    when = D["frame"]["date"].to_numpy("datetime64[D]")
    ok = D["scored"] & (when >= np.datetime64("2002-01-01"))
    ends = [np.datetime64(s) for s in seasons[1:]] + [np.datetime64(str(date.today()))]
    parts, taught = [], []
    for s, (start, end) in enumerate(zip([np.datetime64(x) for x in seasons], ends)):
        pool = np.where(ok & (when < start))[0]
        test = np.where(ok & (when >= start) & (when < end))[0]
        if not len(test):
            continue
        last = pool[when[pool] >= when[pool].max() - np.timedelta64(365, "D")]
        stop = np.random.default_rng(0).choice(last, len(last) // 10, replace=False)
        model, _ = TR.fit(D, L, np.setdiff1d(pool, stop), stop, epochs=epochs, seed=SEED, log=lambda x: print(x, flush=True))
        P = TR.predict(model, D, L, test)[0]
        yt = (Y[pool] * OK[pool]).astype(float)
        normal = np.clip(yt.sum(0) / np.maximum(OK[pool].sum(0), 1) * (1 - rr), 0.02, 0.98)
        parts.append(rows_from(P, Y[test], OK[test], rr, markets, normal, test, s))
        taught.append({"season": str(start), "taught_on": int(len(pool)), "tested_on": int(len(test))})
        print(f"season {start}: taught on {len(pool):,}, tested on {len(test):,} matches ({time.time() - t0:.0f}s)", flush=True)
    R = _cat(parts)
    rep = grade(R, seasons, allowed)
    b = teach(R)
    out = {"schooled_at": datetime.now(timezone.utc).isoformat(timespec="minutes"), "seasons": taught,
           "matches": int(sum(t["tested_on"] for t in taught)), "answers": int(len(R["p"])),
           "weights": dict(zip(J.COLS, [round(float(v), 4) for v in b])), **rep,
           "minutes": round((time.time() - t0) / 60, 1)}
    out["lessons"] = J.lessons(_kinds(R, b), R["won"].astype(float), R["p"])
    if write:
        save(out)
    return out


def _kinds(R, b):
    q = judged(R, b)
    out = {}
    for k, K in enumerate(J.KINDS):
        m = R["kind"] == k
        if m.sum() >= 20:
            out[K] = {"n": int(m.sum()), "said": round(float(R["p"][m].mean()), 3),
                      "landed": round(float(R["won"][m].mean()), 3), "judged": round(float(q[m].mean()), 3)}
    return out


def save(out: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(out, indent=1))
    APP.write_text(json.dumps({k: out.get(k) for k in ("schooled_at", "matches", "answers", "seasons", "record",
                                                      "lessons")}, indent=1))


def prior() -> dict | None:
    """The school's weights, for the nightly judge to start from."""
    try:
        s = json.loads(STATE.read_text())
        return s.get("weights")
    except Exception:
        return None


if __name__ == "__main__":
    print(json.dumps(run(*(sys.argv[1:2] and [sys.argv[1].split(",")])), indent=1)[:4000])
