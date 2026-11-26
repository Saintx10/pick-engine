"""Relational behavioural model: no categories, no 0-100 scorecards, no human
weights.

Every fixture is a meeting of agents (two attacks, two defences, two squads
and their absentees, the referee, the stadium and its weather, the travel,
the news around each club, and the betting market). Each agent contributes
signals; the Machine learns, from point-in-time history only, how much each
signal and each PAIR of signals moves goals away from the market's own
expectation. A pair matters when two facts that mean little alone mean
something together (a tired team meeting a fresh one in the wind, a striker
missing while the market drifts...).

Model:  log(goals_side) = log(market_goals_side) + sum_j beta_j * z_j
        z = standardised signals + all pairwise products
Fitted by ridge-regularised Poisson regression; the ridge strength is chosen
on later, unseen matches. A signal with too little point-in-time history gets
no coefficient at all (it is logged until it has earned one).
"""
from __future__ import annotations

import hashlib
import itertools
import json
import math
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "data" / "models"
ROWS = ROOT / "data" / "state" / "train_rows.csv.gz"

# signal -> the feed (agent) it comes from; used by the adversary to cut feeds
GROUPS = {
    "perf_gap": "results history", "xg_gap": "xG feed", "form_gap": "recent form", "points_break": "recent form",
    "finishing_gap": "shot feed", "late_pressure": "table context", "late_nothing": "table context",
    "elo_gap": "Vigil Elo", "rest_gap": "fixture calendar", "travel": "travel",
    "xi_loss_own": "lineups", "xi_loss_opp": "lineups", "wind": "weather", "rain": "weather",
    "tone_z": "news sentiment", "market_move": "market movement", "ref_strict": "referee",
}
SIGNALS = list(GROUPS)
MIN_NONZERO = 300


# ------------------------------------------------------------ training rows
def _rest(df: pd.DataFrame) -> dict:
    last, out = {}, {}
    for r in df.sort_values("date").itertuples():
        for t in (r.home, r.away):
            prev = last.get(t)
            out[(r.date, t)] = min((r.date - prev).days, 14) if prev is not None else 7
            last[t] = r.date
    return out


def build_rows(seasons: list[str]) -> pd.DataFrame:
    """Point-in-time rows: each match's signals as known before kickoff."""
    from .calibrate import rows_for_season
    from .history import load
    from . import elo
    df = load()
    rows = []
    for s in seasons:
        rows += rows_for_season(df, s)
    res = pd.DataFrame(rows)
    res["date"] = pd.to_datetime(res["date"])
    st = elo.load_state()
    gm = st["goals"]["clubs"]
    ml = pd.read_csv(ROOT / "data" / "state" / "elo_matchlog.csv.gz", parse_dates=["date"])
    key = {(r.date, r.home, r.away): r.x for r in ml.itertuples()}
    rest = _rest(df[["date", "home", "away"]].dropna())
    pts = {}
    for lg, d in df.groupby("league"):
        d = d.sort_values("date")
        for t in set(d["home"]) | set(d["away"]):
            g = d[(d["home"] == t) | (d["away"] == t)]
            p = np.where(g["home"] == t, np.select([g.hg > g.ag, g.hg == g.ag], [3, 1], 0),
                         np.select([g.ag > g.hg, g.hg == g.ag], [3, 1], 0)).astype(float)
            last5 = pd.Series(p).shift(1).rolling(5, min_periods=4).mean()
            season = pd.Series(p).shift(1).expanding(min_periods=8).mean()
            for dt, a, b in zip(g["date"], last5, season):
                pts[(dt, t)] = (a - b) / 3 if not (np.isnan(a) or np.isnan(b)) else 0.0
    for side, team, opp in (("h", "home", "away"), ("a", "away", "home")):
        xs = [key.get((d, h, a)) for d, h, a in zip(res["date"], res["home"], res["away"])]
        lam_elo = [math.exp(gm["a_h"] + gm["b"] * x) if side == "h" else math.exp(gm["a_a"] - gm["b"] * x)
                   if x is not None else np.nan for x in xs]
        res[f"elo_gap_{side}"] = np.nan_to_num(np.log(np.array(lam_elo, float) / res[f"mk_{side}"]), nan=0.0)
        res[f"rest_gap_{side}"] = [(rest.get((d, t), 7) - rest.get((d, o), 7)) / 7
                                   for d, t, o in zip(res["date"], res[team], res[opp])]
        res[f"points_break_{side}"] = [pts.get((d, t), 0.0) for d, t in zip(res["date"], res[team])]
    return res


# ------------------------------------------------------------------- model
def _design(X: pd.DataFrame, live: list[str], pairs: list[tuple[str, str]], mu: dict, sd: dict) -> np.ndarray:
    Z = {k: (X[k].to_numpy(float) - mu[k]) / sd[k] for k in live}
    cols = [Z[k] for k in live] + [Z[a] * Z[b] for a, b in pairs]
    return np.column_stack(cols) if cols else np.zeros((len(X), 0))


def _stack(res: pd.DataFrame):
    sides = []
    for s, o in (("h", "a"), ("a", "h")):
        d = pd.DataFrame({k: res.get(f"{k}_{s}", pd.Series(0.0, index=res.index)) for k in SIGNALS})
        d["xi_loss_opp"] = res.get(f"xi_loss_own_{o}", 0.0)
        d["y"] = res["hg" if s == "h" else "ag"].astype(float)
        d["base"] = res[f"mk_{s}"]
        d["league"] = res["league"]
        d["date"] = res["date"]
        sides.append(d)
    return pd.concat(sides, ignore_index=True).fillna(0.0)


def fit(res: pd.DataFrame, holdout_days: int = 150) -> dict:
    S = _stack(res)
    cut = S["date"].max() - pd.Timedelta(days=holdout_days)
    live = [k for k in SIGNALS if np.count_nonzero(S[k]) >= MIN_NONZERO]
    mu = {k: float(S[k].mean()) for k in live}
    sd = {k: float(S[k].std() or 1.0) for k in live}
    pairs = [(a, b) for a, b in itertools.combinations(live, 2)
             if np.count_nonzero(S[a].to_numpy() * S[b].to_numpy()) >= MIN_NONZERO]

    def solve(T, alpha):
        X = _design(T, live, pairs, mu, sd)
        y, b0 = T["y"].to_numpy(), np.log(T["base"].to_numpy())

        def f(beta):
            eta = b0 + X @ beta
            mu_ = np.exp(eta)
            return (np.sum(mu_ - y * eta) + alpha * beta @ beta,
                    X.T @ (mu_ - y) + 2 * alpha * beta)
        return minimize(f, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B").x

    def nll(T, beta):
        X = _design(T, live, pairs, mu, sd)
        eta = np.log(T["base"].to_numpy()) + X @ beta
        return float(np.mean(np.exp(eta) - T["y"].to_numpy() * eta))

    train, test = S[S["date"] < cut], S[S["date"] >= cut]
    market = nll(test, np.zeros(len(live) + len(pairs)))
    # "no learned signal" is always a candidate: if nothing beats the market on
    # unseen matches, every coefficient stays at zero
    best = (market, float("inf"), np.zeros(len(live) + len(pairs)))
    for alpha in (1, 10, 100, 1000, 10000):
        b = solve(train, alpha)
        score = nll(test, b)
        if best is None or score < best[0]:
            best = (score, alpha, b)
    score, alpha, _ = best
    beta = solve(S, alpha) if math.isfinite(alpha) else np.zeros(len(live) + len(pairs))
    names = live + [f"{a}*{b}" for a, b in pairs]
    per_league = {}
    Xt = _design(test, live, pairs, mu, sd)
    for lg, idx in test.groupby("league").groups.items():
        T = test.loc[idx]
        per_league[lg] = {"n": int(len(T)), "market_nll": round(nll(T, np.zeros(len(names))), 5),
                          "model_nll": round(nll(T, best[2]), 5)}
    return {"signals": live, "pairs": pairs, "mu": mu, "sd": sd, "alpha": alpha if math.isfinite(alpha) else None,
            "coef": {n: round(float(b), 5) for n, b in zip(names, beta)},
            "oos": {"market_nll": round(market, 5), "model_nll": round(score, 5),
                    "gain_per_game": round(market - score, 5), "n": int(len(test))},
            "per_league": per_league, "trained": date.today().isoformat(), "rows": int(len(S))}


def fit_gbm(res: pd.DataFrame, holdout_days: int = 150) -> dict | None:
    """Pattern hunter: gradient-boosted trees over every signal (and the
    market's own expectation), free to find interactions no one specified.
    Judged only on later matches it never saw."""
    from sklearn.ensemble import HistGradientBoostingRegressor
    import base64
    import pickle
    S = _stack(res)
    live = [k for k in SIGNALS if np.count_nonzero(S[k]) >= MIN_NONZERO]
    if not live:
        return None
    cut = S["date"].max() - pd.Timedelta(days=holdout_days)
    cols = live + ["base"]
    tr, te = S[S["date"] < cut], S[S["date"] >= cut]

    def model():
        return HistGradientBoostingRegressor(loss="poisson", max_depth=3, learning_rate=0.04, max_iter=250,
                                             min_samples_leaf=80, l2_regularization=1.0)
    X = lambda T: T[cols].assign(base=np.log(T["base"])).to_numpy(float)
    m = model().fit(X(tr), tr["y"].to_numpy())
    mu_te = m.predict(X(te))
    y = te["y"].to_numpy()
    market = float(np.mean(te["base"] - y * np.log(te["base"])))
    gbm = float(np.mean(mu_te - y * np.log(mu_te)))
    final = model().fit(X(S), S["y"].to_numpy())
    return {"kind": "gbm", "signals": live, "pairs": [], "mu": {k: float(S[k].mean()) for k in live},
            "sd": {k: float(S[k].std() or 1.0) for k in live}, "coef": {},
            "model_b64": base64.b64encode(pickle.dumps(final)).decode(),
            "oos": {"market_nll": round(market, 5), "model_nll": round(gbm, 5), "gain_per_game": round(market - gbm, 5),
                    "n": int(len(te))}, "trained": date.today().isoformat(), "rows": int(len(S))}


_GBM = {}


def _gbm_model(art):
    import base64
    import pickle
    key = art["model_b64"][:64]
    if key not in _GBM:
        _GBM[key] = pickle.loads(base64.b64decode(art["model_b64"]))
    return _GBM[key]


def save(artifact: dict, version: str) -> tuple[Path, str]:
    MODELS.mkdir(parents=True, exist_ok=True)
    p = MODELS / f"{version}.json"
    text = json.dumps(artifact, indent=1, sort_keys=True)
    p.write_text(text)
    return p, hashlib.sha256(text.encode()).hexdigest()


# --------------------------------------------------------------- inference
def multiplier(art: dict, x: dict, drop: set[str] = frozenset()) -> float:
    """How far this side's goals move from the market's expectation, given its
    signals; signals from dropped feeds count as unknown (average)."""
    if art.get("kind") == "gbm":
        m = _gbm_model(art)
        row = [[art["mu"][k] if GROUPS.get(k) in drop else float(x.get(k, art["mu"][k]) or 0.0)
                for k in art["signals"]] + [0.0]]
        neutral = [[art["mu"][k] for k in art["signals"]] + [0.0]]
        r = float(m.predict(row)[0] / m.predict(neutral)[0])
        return max(math.exp(-0.35), min(math.exp(0.35), r))
    z = {k: 0.0 if GROUPS.get(k) in drop else (float(x.get(k, 0.0) or 0.0) - art["mu"][k]) / art["sd"][k]
         for k in art["signals"]}
    s = sum(art["coef"].get(k, 0.0) * z[k] for k in art["signals"])
    s += sum(art["coef"].get(f"{a}*{b}", 0.0) * z[a] * z[b] for a, b in art["pairs"])
    return math.exp(max(-0.35, min(0.35, s)))


def drivers(art: dict, x: dict) -> list[tuple[str, float]]:
    """Private: which signals moved this side most (kept inside the Machine)."""
    out = []
    for k in art["signals"]:
        z = (float(x.get(k, 0.0) or 0.0) - art["mu"][k]) / art["sd"][k]
        out.append((k, art["coef"].get(k, 0.0) * z))
    return sorted(out, key=lambda t: -abs(t[1]))[:5]
