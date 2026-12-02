"""How good were the stated chances: proper scores, calibration, intervals.

    log loss     -[y log p + (1-y) log(1-p)]: punishes confident misses hard. Lower is better.
    Brier        (p - y)^2. Lower is better.
    calibration  calls grouped by what they said; did each group land that often?
    landed-said  how many points the real landing rate sits above (+) or below (-)
                 what the calls said, with a 90% bootstrap interval
Voids (pushes, withdrawn calls) are left out. Every figure carries its sample size.
"""
from __future__ import annotations

import numpy as np

RNG = np.random.default_rng(20261203)
B = 2000


def _ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot_mean(x, level: float = 0.90) -> dict:
    x = np.asarray(x, float)
    if len(x) == 0:
        return {"n": 0, "mean": None, "lo": None, "hi": None}
    m = RNG.choice(x, size=(B, len(x)), replace=True).mean(1)
    a = (1 - level) / 2
    return {"n": int(len(x)), "mean": round(float(x.mean()), 4),
            "lo": round(float(np.quantile(m, a)), 4), "hi": round(float(np.quantile(m, 1 - a)), 4)}


def boot_diff(a, b, level: float = 0.90) -> dict:
    """Paired: mean(a - b) with its interval (a, b: per-item losses on the same items)."""
    return boot_mean(np.asarray(a, float) - np.asarray(b, float), level)


def summary(rows: list[dict], key: str = "p_base") -> dict:
    """Score a set of graded calls on one stated chance."""
    g = [r for r in rows if r.get("y") is not None and r.get(key) is not None]
    if not g:
        return {"graded": 0}
    p = np.array([r[key] for r in g], float)
    y = np.array([r["y"] for r in g], float)
    out = {"graded": len(g), "said": round(float(p.mean()), 4), "landed": round(float(y.mean()), 4),
           "landed_minus_said": boot_mean(y - p),
           "log_loss": round(float(_ll(p, y).mean()), 4), "brier": round(float(((p - y) ** 2).mean()), 4)}
    bins = [0, .5, .6, .7, .8, .9, 1.01]
    cal = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (p >= lo) & (p < hi)
        if m.sum():
            cal.append({"said": f"{int(lo * 100)}-{min(int(hi * 100), 100)}%", "n": int(m.sum()),
                        "said_mean": round(float(p[m].mean()), 3), "landed": round(float(y[m].mean()), 3)})
    out["calibration"] = cal
    odds = np.array([r.get("odds") or np.nan for r in g], float)
    ok = ~np.isnan(odds)
    if ok.any():  # what a flat 1-unit stake at the stated odds would have returned (the price, not the point)
        out["return_per_unit"] = boot_mean(np.where(y[ok] >= 1, odds[ok] - 1, np.where(y[ok] <= 0, -1, y[ok] * odds[ok] - 1)))
    return out


def versus(rows: list[dict], other: str) -> dict:
    """Machine's p_base vs an outsider's chance on the same graded calls (log loss; negative = Machine better)."""
    g = [r for r in rows if r.get("y") is not None and r.get("p_base") is not None and r.get(other) is not None]
    if not g:
        return {"n": 0}
    p = np.array([r["p_base"] for r in g]); q = np.array([r[other] for r in g]); y = np.array([r["y"] for r in g])
    return {"n": len(g), "machine": round(float(_ll(p, y).mean()), 4), other: round(float(_ll(q, y).mean()), 4),
            "machine_minus_" + other: boot_diff(_ll(p, y), _ll(q, y)),
            "machine_said_more_than_" + other: round(float((p - q).mean()), 4)}


def slips(slips_: list[dict]) -> dict:
    """The Number as one bet: does it land as often as multiplying its legs says?"""
    done = []
    for s in slips_:
        res = [l["result"] for l in s["legs"]]
        if any(r is None for r in res) or not res:
            continue
        legs = [l for l in s["legs"] if l["result"] in ("win", "lose", "loss")]
        if not legs:
            continue
        landed = all(l["result"] == "win" for l in legs)
        said = float(np.prod([l["p_base"] or l["p_worst"] for l in legs]))
        done.append((said, landed, legs))
    if not done:
        return {"slips": 0}
    said = np.array([d[0] for d in done]); y = np.array([d[1] for d in done], float)
    # within a slip, do legs win and lose together more than chance would say?
    pairs = []
    for _, _, legs in done:
        r = [1.0 if l["result"] == "win" else 0.0 for l in legs]
        p = [l["p_base"] or l["p_worst"] for l in legs]
        for i in range(len(r)):
            for j in range(i + 1, len(r)):
                pairs.append((r[i] - p[i]) * (r[j] - p[j]))
    return {"slips": len(done), "said": round(float(said.mean()), 4), "landed": round(float(y.mean()), 4),
            "landed_minus_said": boot_mean(y - said),
            "legs_move_together": boot_mean(pairs) if pairs else None}


# ------------------------------------------------------------------ did it know first?
def knew_first(rows: list[dict]) -> dict:
    """Closing line value: after the Machine spoke, did the market move toward its call?
    clv = the closing price's chance minus the morning price's chance, for the same call.
    Above 0 means the market came round to the Machine: it knew first."""
    g = [r for r in rows if r.get("clv") is not None]
    if not g:
        return {"n": 0}
    c = np.array([r["clv"] for r in g])
    return {"n": len(g), "clv": boot_mean(c), "moved_toward": round(float((c > 0).mean()), 4)}


def waiting(rows: list[dict]) -> dict:
    """The value of waiting: the read an hour before kickoff (with the line-ups) against the
    01:05 read, on the same graded calls. Below 0 means waiting would have been sharper."""
    g = [r for r in rows if r.get("y") is not None and r.get("p_base") is not None and r.get("p_t60") is not None]
    if not g:
        return {"n": 0}
    p = np.array([r["p_base"] for r in g]); q = np.array([r["p_t60"] for r in g]); y = np.array([r["y"] for r in g])
    return {"n": len(g), "t60_minus_0105": boot_diff(_ll(q, y), _ll(p, y)),
            "confirmed_xi": round(float(np.mean([bool(r.get("confirmed_xi")) for r in g])), 3)}


def _kind(r: dict) -> str:
    m = (r.get("market") or "").lower()
    if "card" in m or "booking" in m:
        return "cards"
    if "corner" in m:
        return "corners"
    if "1st half" in m or "2nd half" in m or "half" in m:
        return "halves"
    return "goals and result"


def relevance_map(rows: list[dict], q: float = 0.10, min_n: int = 30) -> dict:
    """Where the Machine's calls beat the closing line: by competition and by kind of market.
    One-sided test per group (is the Machine's log loss lower than the closing line's?), then
    Benjamini-Hochberg at q so that testing many groups doesn't manufacture winners. Only groups
    with at least min_n calls are tested; only survivors are reported as found."""
    from scipy.stats import t as T
    g = [r for r in rows if r.get("y") is not None and r.get("p_base") is not None and r.get("p_close") is not None]
    groups = {}
    for r in g:
        d = float(_ll(r["p_base"], r["y"]) - _ll(r["p_close"], r["y"]))
        groups.setdefault(("competition", r.get("competition") or "?"), []).append(d)
        groups.setdefault(("kind", _kind(r)), []).append(d)
    tested = []
    for (axis, name), v in groups.items():
        if len(v) < min_n:
            continue
        v = np.array(v)
        se = v.std(ddof=1) / np.sqrt(len(v))
        p = float(T.cdf(v.mean() / se, len(v) - 1)) if se > 0 else 1.0
        tested.append({"axis": axis, "group": name, "n": len(v), "machine_minus_closing": round(float(v.mean()), 4), "p": p})
    tested.sort(key=lambda x: x["p"])
    m = len(tested)
    cut = 0
    for k, x in enumerate(tested, 1):
        if x["p"] <= q * k / m:
            cut = k
    for k, x in enumerate(tested, 1):
        x["survives"] = k <= cut
        x["p"] = round(x["p"], 4)
    return {"calls": len(g), "groups_tested": m, "found": [x for x in tested if x["survives"]], "all": tested,
            "min_calls_per_group": min_n, "false_discovery_rate": q}
