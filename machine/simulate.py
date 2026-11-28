"""Monte Carlo match simulator.

Simulates one fixture N times and returns per-simulation features
(goals by half and their timing, corners, cards, shots, shots on target,
fouls, offsides). Every catalog selection is settled against these
features, so a single simulation prices all ~2,000 selections at once.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.stats import poisson

MAX_GOALS = 10
PENALTY_SHARE = 0.10


@dataclass
class MatchExpectation:
    """Expected values for one fixture. Goals use a Dixon-Coles model;
    everything else is a negative binomial with dispersion k."""
    lam_h: float
    lam_a: float
    rho: float = -0.05            # Dixon-Coles low-score correlation
    goal_1h_share: float = 0.44   # share of goals in the 1st half
    stats: dict = field(default_factory=dict)
    # goalscorers: {"home": [(name, share_of_team_goals)], "away": [...]}; the
    # rest of each team's goals belong to "someone else" (incl. own goals)
    players: dict = field(default_factory=dict)
    # V1: a LEARNED scoreline distribution replaces Dixon-Coles when given:
    # 25 probabilities (home 0..4+ x away 0..4+), how "4+" splits (from
    # history), and when goals happen (a histogram of real goal minutes)
    score_probs: object = None
    tail: dict = field(default_factory=dict)
    minute_hist: object = None
    # stats keys -> (home_mean, away_mean, dispersion_k, first_half_share)
    # e.g. {"corners": (5.6, 4.4, 12.0, 0.47)}


DEFAULT_STATS = {
    "corners": (5.4, 4.5, 14.0, 0.47),
    "yellows": (1.9, 2.1, 20.0, 0.33),   # shares/rates measured on 6,732 ESPN timelines
    "reds": (0.10, 0.115, 50.0, 0.25),
    "shots": (13.5, 11.0, 12.0, 0.46),
    "sot": (4.7, 3.9, 10.0, 0.46),
    "fouls": (11.0, 11.5, 20.0, 0.48),
    "offsides": (1.9, 1.7, 6.0, 0.50),
}


def dixon_coles_matrix(lam_h: float, lam_a: float, rho: float) -> np.ndarray:
    g = np.arange(MAX_GOALS + 1)
    m = np.outer(poisson.pmf(g, lam_h), poisson.pmf(g, lam_a))
    m[0, 0] *= max(1 - lam_h * lam_a * rho, 1e-9)
    m[0, 1] *= max(1 + lam_h * rho, 1e-9)
    m[1, 0] *= max(1 + lam_a * rho, 1e-9)
    m[1, 1] *= max(1 - rho, 1e-9)
    return m / m.sum()


def _nb(rng, mean, k, size):
    mean = np.maximum(np.asarray(mean, dtype=float), 1e-6)
    return rng.negative_binomial(k, k / (k + mean), size=size)


def _goal_minutes(rng, hist, start, size):
    """Minutes for goals within a half. With a histogram of real goal minutes
    (V1), sampled from it; otherwise intensity rises through the half."""
    if hist is not None:
        h = np.asarray(hist[:45] if start == 0 else hist[45:90], float)
        h = h / h.sum()
        return start + 1 + rng.choice(45, size=size, p=h)
    # density on [0,1] proportional to (1 + a x); inverse CDF solves
    # x + a x^2 / 2 = u (1 + a / 2)
    a = 0.5
    c = rng.random(size) * (1 + a / 2)
    x = np.clip((-1 + np.sqrt(1 + 2 * a * c)) / a, 0, 0.9999)
    return start + 1 + np.floor(x * 45)


def simulate(exp: MatchExpectation, n: int = 20000, seed: int | None = None) -> dict:
    rng = np.random.default_rng(seed)
    F: dict[str, np.ndarray] = {}

    # ---- goals: sample full-time scores, then split into halves
    if exp.score_probs is not None:   # the learned distribution
        sp = np.asarray(exp.score_probs, float)
        cls = rng.choice(25, size=n, p=sp / sp.sum())
        hg, ag = np.divmod(cls, 5)
        if exp.tail:
            ks = np.array(sorted(exp.tail)); ps = np.array([exp.tail[k] for k in ks]); ps = ps / ps.sum()
            hg = np.where(hg == 4, rng.choice(ks, size=n, p=ps), hg)
            ag = np.where(ag == 4, rng.choice(ks, size=n, p=ps), ag)
    else:
        m = dixon_coles_matrix(exp.lam_h, exp.lam_a, exp.rho)
        idx = rng.choice(m.size, size=n, p=m.ravel())
        hg, ag = np.divmod(idx, MAX_GOALS + 1)
    hg1 = rng.binomial(hg, exp.goal_1h_share)
    ag1 = rng.binomial(ag, exp.goal_1h_share)
    F.update(hg=hg, ag=ag, tg=hg + ag, hg1=hg1, ag1=ag1, tg1=hg1 + ag1,
             hg2=hg - hg1, ag2=ag - ag1, tg2=(hg - hg1) + (ag - ag1))

    # ---- goal timeline: minutes + team for every goal, sorted
    K = int(max(F["tg"].max(), 1))
    minutes = np.full((n, K), np.inf)
    team = np.zeros((n, K), dtype=np.int8)
    slot = np.arange(K)[None, :]
    counts = [(hg1, 0, 1), (ag1, 0, 2), (hg - hg1, 45, 1), (ag - ag1, 45, 2)]
    offset = np.zeros(n, dtype=int)
    for c, start, t in counts:
        mask = (slot >= offset[:, None]) & (slot < (offset + c)[:, None])
        mins = _goal_minutes(rng, exp.minute_hist, start, (n, K))
        minutes = np.where(mask, mins, minutes)
        team = np.where(mask, t, team)
        offset = offset + c
    order = np.argsort(minutes, axis=1, kind="stable")
    minutes = np.take_along_axis(minutes, order, axis=1)
    team = np.take_along_axis(team, order, axis=1)
    valid = np.isfinite(minutes)
    step = np.where(team == 1, 1, np.where(team == 2, -1, 0))
    diff = np.cumsum(step, axis=1)
    F["mlh"] = np.maximum(np.where(valid, diff, 0).max(axis=1), 0)
    F["mla"] = np.maximum(np.where(valid, -diff, 0).max(axis=1), 0)
    F["trh"] = (np.where(valid, diff, 0).min(axis=1) < 0)   # home trailed
    F["tra"] = (np.where(valid, diff, 0).max(axis=1) > 0)   # away trailed
    F["fg"] = np.where(valid[:, 0], team[:, 0], 0)
    F["fgm"] = np.where(valid[:, 0], minutes[:, 0], 0)
    for w in (10, 30, 50):  # early goals: goals scored on or before minute w
        F[f"g{w}"] = (minutes <= w).sum(axis=1)
    last_idx = np.maximum(valid.sum(axis=1) - 1, 0)
    F["lg"] = np.where(F["tg"] > 0, team[np.arange(n), last_idx], 0)
    in1 = valid & (minutes <= 45)
    F["fg1"] = np.where(in1[:, 0], team[:, 0], 0)
    in2 = valid & (minutes > 45)
    first2 = np.argmax(in2, axis=1)
    F["fg2"] = np.where(in2.any(axis=1), team[np.arange(n), first2], 0)
    # longest run of consecutive goals by the same team
    runh = np.zeros(n, int); runa = np.zeros(n, int)
    cur = np.zeros(n, int); prev = np.zeros(n, np.int8)
    for j in range(K):
        t = np.where(valid[:, j], team[:, j], 0)
        cur = np.where(t == 0, cur, np.where(t == prev, cur + 1, 1))
        prev = np.where(t == 0, prev, t)
        runh = np.maximum(runh, np.where(prev == 1, cur, 0))
        runa = np.maximum(runa, np.where(prev == 2, cur, 0))
    F["runh"], F["runa"] = runh, runa
    F["pens"] = rng.binomial(F["tg"], PENALTY_SHARE)  # about 1 goal in 10 is a penalty

    # ---- goalscorers: every simulated goal is given to a player
    if exp.players:
        P = {}
        u = rng.random((n, K))
        pid = np.full((n, K), -1, dtype=np.int16)
        rows = np.arange(n)
        for t, side in ((1, "home"), (2, "away")):
            lst = exp.players.get(side) or []
            if not lst:
                continue
            cum = np.cumsum([sh for _, sh in lst])
            pick = np.searchsorted(cum, u)
            code = pick + (0 if t == 1 else 100)
            pid = np.where(valid & (team == t) & (pick < len(lst)), code, pid)
            first_t = np.argmax(valid & (team == t), axis=1)
            has_t = (valid & (team == t)).any(axis=1)
            for i, (name, _) in enumerate(lst):
                c = i + (0 if t == 1 else 100)
                m_ = pid == c
                pg = m_.sum(axis=1)
                pg1 = (m_ & (minutes <= 45)).sum(axis=1)
                P[f"{side}:{name}"] = {
                    "pg": pg, "pg1": pg1, "pg2": pg - pg1, "pg10": (m_ & (minutes <= 10)).sum(axis=1),
                    "pfirst": valid[:, 0] & (pid[:, 0] == c),
                    "plast": (F["tg"] > 0) & (pid[rows, last_idx] == c),
                    "pteamfirst": has_t & (pid[rows, first_t] == c)}
        F["_players"] = P

    # ---- other stats per team per half
    stats = {**DEFAULT_STATS, **exp.stats}
    def halves(key):
        mh, ma, k, s1 = stats[key]
        h1 = _nb(rng, mh * s1, k, n); h2 = _nb(rng, mh * (1 - s1), k, n)
        a1 = _nb(rng, ma * s1, k, n); a2 = _nb(rng, ma * (1 - s1), k, n)
        return h1, h2, a1, a2
    names = {"corners": ("hc", "ac", "hc1", "ac1", "hc2", "ac2"),
             "shots": ("hs", "as_", "hs1", "as1", "hs2", "as2"),
             "sot": ("hst", "ast", "hst1", "ast1", "hst2", "ast2"),
             "fouls": ("hf", "af", "hf1", "af1", "hf2", "af2"),
             "offsides": ("ho", "ao", "ho1", "ao1", "ho2", "ao2")}
    for key, (H, A, H1, A1, H2, A2) in names.items():
        h1, h2, a1, a2 = halves(key)
        if key == "sot":  # shots on target cannot exceed shots
            h1 = np.minimum(h1, F["hs1"]); h2 = np.minimum(h2, F["hs2"])
            a1 = np.minimum(a1, F["as1"]); a2 = np.minimum(a2, F["as2"])
        F[H1], F[A1], F[H2], F[A2] = h1, a1, h2, a2
        F[H], F[A] = h1 + h2, a1 + a2
    F["tc"], F["tc1"] = F["hc"] + F["ac"], F["hc1"] + F["ac1"]
    F["ts"], F["ts1"] = F["hs"] + F["as_"], F["hs1"] + F["as1"]
    F["tst"], F["tst1"] = F["hst"] + F["ast"], F["hst1"] + F["ast1"]
    F["tf"], F["tf1"] = F["hf"] + F["af"], F["hf1"] + F["af1"]
    F["to"], F["to1"] = F["ho"] + F["ao"], F["ho1"] + F["ao1"]

    hy1, hy2, ay1, ay2 = halves("yellows")
    hr1, hr2, ar1, ar2 = halves("reds")
    hr1, hr2, ar1, ar2 = [np.minimum(x, 1) for x in (hr1, hr2, ar1, ar2)]
    F["hr1"], F["ar1"] = hr1, ar1
    F["hr"], F["ar"] = np.minimum(hr1 + hr2, 1), np.minimum(ar1 + ar2, 1)
    F["rd"], F["rd1"] = F["hr"] + F["ar"], hr1 + ar1
    # Bookings count yellow = 1, red = 2. Booking points: yellow 10, red 25.
    F["hbk"] = hy1 + hy2 + 2 * F["hr"]; F["abk"] = ay1 + ay2 + 2 * F["ar"]
    F["hbk1"] = hy1 + 2 * hr1; F["abk1"] = ay1 + 2 * ar1
    F["bk"], F["bk1"] = F["hbk"] + F["abk"], F["hbk1"] + F["abk1"]
    F["hbp"] = 10 * (hy1 + hy2) + 25 * F["hr"]; F["abp"] = 10 * (ay1 + ay2) + 25 * F["ar"]
    F["bp"] = F["hbp"] + F["abp"]
    F["bp1"] = 10 * (hy1 + ay1) + 25 * (hr1 + ar1)
    F["cd"] = hy1 + hy2 + ay1 + ay2 + F["rd"]
    F["cd1"] = hy1 + ay1 + F["rd1"]
    F["cd2"] = F["cd"] - F["cd1"]

    # first/last corner and first booking: order is exchangeable, so the
    # chance a given event belongs to home = home share of the events.
    def first_team(h, a):
        tot = h + a
        p = np.where(tot > 0, h / np.maximum(tot, 1), 0)
        return np.where(tot == 0, 0, np.where(rng.random(n) < p, 1, 2))
    F["fc"], F["lc"] = first_team(F["hc"], F["ac"]), first_team(F["hc"], F["ac"])
    F["fc1"], F["lc1"] = first_team(F["hc1"], F["ac1"]), first_team(F["hc1"], F["ac1"])
    F["fb"] = first_team(F["hbk"], F["abk"])
    F["fb1"] = first_team(F["hbk1"], F["abk1"])
    return F


def settle(F: dict, rule: dict) -> tuple[float, float]:
    """Probability a selection wins, and probability it is refunded."""
    env = {"__builtins__": {}}
    win = eval(rule["win"], env, F)  # rules come only from our own catalog file
    push = eval(rule["push"], env, F) if "push" in rule else np.zeros_like(win, bool)
    win = np.asarray(win, bool) & ~np.asarray(push, bool)
    return float(win.mean()), float(np.asarray(push, bool).mean())


def price_all(F: dict, catalog: list[dict], include_locked: bool = False) -> list[dict]:
    out = []
    for e in catalog:
        if "rule" not in e or (e["licence"] == "locked" and not include_locked) or e["rule"].get("player_slot"):
            continue
        p, push = settle(F, e["rule"])
        fair = (1 - push) / p if p > 0 else None
        out.append({"id": e["id"], "market": e["market"], "selection": e["selection"],
                    "licence": e["licence"], "group": e.get("group", e.get("complexity")), "p": p, "push": push,
                    "fair_odds": fair})
    return out
