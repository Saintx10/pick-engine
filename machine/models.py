"""Base team-strength models: the 'Team Performance' and 'Statistical'
backbone the six parameters adjust.

For each league and each stat (goals, corners, shots, shots on target,
fouls, yellows, reds) we fit a time-decayed Poisson model:

    log E[home stat] = base + home_adv + attack[home] + defence[away]
    log E[away stat] = base            + attack[away] + defence[home]

Recent matches count more (exponential decay); a ridge penalty pulls teams
with little data toward average.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from .simulate import MatchExpectation, dixon_coles_matrix

STATS = {  # stat -> (home column, away column)
    "goals": ("hg", "ag"), "corners": ("hc", "ac"), "shots": ("hs", "as_"),
    "sot": ("hst", "ast"), "fouls": ("hf", "af"), "yellows": ("hy", "ay"),
    "reds": ("hr", "ar"),
    "xg": ("hxg", "axg"),
}
HALF_LIFE_DAYS = 365
RIDGE = {"goals": 3.0, "corners": 3.0, "shots": 3.0, "sot": 3.0, "fouls": 3.0,
         "yellows": 4.0, "reds": 50.0, "xg": 3.0}
# Promoted / unseen teams start below average rather than at average.
NEW_TEAM_PRIOR = {"goals": (-0.20, 0.20), "shots": (-0.12, 0.12), "sot": (-0.15, 0.15),
                  "corners": (-0.10, 0.10)}


@dataclass
class StatModel:
    teams: list[str]
    base: float
    home: float
    att: np.ndarray
    dfn: np.ndarray
    k: float = 20.0          # negative-binomial dispersion
    half1: float = 0.45      # share in the first half (goals only, from data)
    n_matches: dict = field(default_factory=dict)

    def idx(self, t):
        return self.teams.index(t) if t in self.teams else None

    def means(self, home: str, away: str, stat: str = "goals") -> tuple[float, float]:
        ih, ia = self.idx(home), self.idx(away)
        new_a, new_d = NEW_TEAM_PRIOR.get(stat, (0.0, 0.0))
        ah = self.att[ih] if ih is not None else new_a
        dh = self.dfn[ih] if ih is not None else new_d
        aa = self.att[ia] if ia is not None else new_a
        da = self.dfn[ia] if ia is not None else new_d
        return (float(np.exp(self.base + self.home + ah + da)),
                float(np.exp(self.base + aa + dh)))


def fit_stat(df: pd.DataFrame, stat: str, as_of: pd.Timestamp) -> StatModel | None:
    hc, ac = STATS[stat]
    if hc not in df.columns or ac not in df.columns:
        return None
    d = df[(df["date"] < as_of)].dropna(subset=[hc, ac])
    d = d[d["date"] >= as_of - pd.Timedelta(days=3 * 365)]
    if len(d) < (60 if stat == "xg" else 100):
        return None
    teams = sorted(set(d["home"]) | set(d["away"]))
    ti = {t: i for i, t in enumerate(teams)}
    h = d["home"].map(ti).to_numpy(); a = d["away"].map(ti).to_numpy()
    yh = d[hc].to_numpy(float); ya = d[ac].to_numpy(float)
    age = (as_of - d["date"]).dt.days.to_numpy(float)
    w = 0.5 ** (age / HALF_LIFE_DAYS)
    T = len(teams); lam = RIDGE[stat]

    def nll(x):
        base, home = x[0], x[1]
        att, dfn = x[2:2 + T], x[2 + T:]
        eh = base + home + att[h] + dfn[a]
        ea = base + att[a] + dfn[h]
        mh, ma = np.exp(eh), np.exp(ea)
        f = np.sum(w * (mh - yh * eh)) + np.sum(w * (ma - ya * ea)) + lam * (att @ att + dfn @ dfn)
        rh, ra = w * (mh - yh), w * (ma - ya)
        g = np.zeros_like(x)
        g[0] = rh.sum() + ra.sum(); g[1] = rh.sum()
        g[2:2 + T] = np.bincount(h, rh, T) + np.bincount(a, ra, T) + 2 * lam * att
        g[2 + T:] = np.bincount(a, rh, T) + np.bincount(h, ra, T) + 2 * lam * dfn
        return f, g

    x0 = np.zeros(2 + 2 * T); x0[0] = np.log(max((yh.mean() + ya.mean()) / 2, 0.01))
    res = minimize(nll, x0, jac=True, method="L-BFGS-B")
    x = res.x
    m = StatModel(teams, x[0], x[1], x[2:2 + T], x[2 + T:])
    # dispersion via method of moments on recent residuals
    mh = np.exp(m.base + m.home + m.att[h] + m.dfn[a]); ma = np.exp(m.base + m.att[a] + m.dfn[h])
    mu = np.concatenate([mh, ma]); y = np.concatenate([yh, ya]); ww = np.concatenate([w, w])
    excess = np.sum(ww * ((y - mu) ** 2 - mu)) / ww.sum()
    m.k = float(np.clip(np.sum(ww * mu ** 2) / ww.sum() / max(excess, 1e-6), 2.0, 200.0))
    if stat == "goals" and "hg1" in d and d["hg1"].notna().any():
        dd = d.dropna(subset=["hg1", "ag1"])
        tot = (dd["hg"] + dd["ag"]).sum()
        m.half1 = float((dd["hg1"] + dd["ag1"]).sum() / tot) if tot else 0.45
    counts = pd.concat([d["home"], d["away"]]).value_counts()
    m.n_matches = counts.to_dict()
    return m


def fit_dc_rho(df: pd.DataFrame, gm: StatModel, as_of: pd.Timestamp) -> float:
    """Low-score correction, estimated by 1-D likelihood over recent matches."""
    d = df[(df["date"] < as_of) & (df["date"] >= as_of - pd.Timedelta(days=3 * 365))]
    d = d[d["home"].isin(gm.teams) & d["away"].isin(gm.teams)]
    lams = [gm.means(r.home, r.away) for r in d.itertuples()]
    hg = d["hg"].astype(int).to_numpy(); ag = d["ag"].astype(int).to_numpy()
    best, best_ll = 0.0, -np.inf
    for rho in np.linspace(-0.2, 0.1, 31):
        ll = 0.0
        for (lh, la), x, y in zip(lams, hg, ag):
            if x <= 1 and y <= 1:
                tau = {(0, 0): 1 - lh * la * rho, (0, 1): 1 + lh * rho,
                       (1, 0): 1 + la * rho, (1, 1): 1 - rho}[(x, y)]
                ll += np.log(max(tau, 1e-9))
        if ll > best_ll:
            best, best_ll = rho, ll
    return float(best)


@dataclass
class LeagueModel:
    league: str
    as_of: pd.Timestamp
    stats: dict
    rho: float

    def xg_means(self, home: str, away: str):
        m = self.stats.get("xg")
        if m is None or m.idx(home) is None or m.idx(away) is None:
            return None
        return m.means(home, away, "goals")

    def expectation(self, home: str, away: str) -> MatchExpectation:
        g = self.stats["goals"]
        lh, la = g.means(home, away, "goals")
        st = {}
        shares = {"corners": 0.47, "shots": 0.46, "sot": 0.46, "fouls": 0.48,
                  "yellows": 0.33, "reds": 0.25}
        for s, share in shares.items():
            m = self.stats.get(s)
            if m is not None:
                mh, ma = m.means(home, away, s)
                st[s] = (mh, ma, m.k, share)
        return MatchExpectation(lh, la, rho=self.rho, goal_1h_share=g.half1, stats=st)

    def coverage(self, home: str, away: str) -> float:
        """How much history backs this fixture (0-1)."""
        n = self.stats["goals"].n_matches
        return float(min(1.0, min(n.get(home, 0), n.get(away, 0)) / 38))


def fit_league(df: pd.DataFrame, league: str, as_of: pd.Timestamp, with_rho: bool = True) -> LeagueModel:
    d = df[df["league"] == league]
    stats = {s: fit_stat(d, s, as_of) for s in STATS}
    stats = {k: v for k, v in stats.items() if v is not None}
    rho = fit_dc_rho(d, stats["goals"], as_of) if with_rho else -0.05
    return LeagueModel(league, as_of, stats, rho)


def goal_probs(exp: MatchExpectation) -> dict:
    """Exact (non-simulated) probabilities for the main goal markets."""
    m = dixon_coles_matrix(exp.lam_h, exp.lam_a, exp.rho)
    g = np.arange(m.shape[0])
    tot = g[:, None] + g[None, :]
    return {"home": float(np.tril(m, -1).sum()), "draw": float(np.trace(m)),
            "away": float(np.triu(m, 1).sum()), "over25": float(m[tot > 2.5].sum()),
            "btts": float(m[1:, 1:].sum())}
