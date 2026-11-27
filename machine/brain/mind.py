"""The own brain: goals, corners and cards learned from the Machine's own
picture of the teams. It never sees a bookmaker price.

Learning (walk-forward, like living through history):
    for each season from 2012/13 on, train on everything before it, predict
    that season blind. Those blind predictions are the only ones used to judge
    the brain.

Trust (the Machine earns the right to disagree):
    on blind predictions, find the weight w that makes
        expected goals = market^(1-w) x own^w
    fit the real scores best. w = 0: the market knows better; w > 0: the own
    view adds something. w is measured per league, shrunk to the overall
    value where a league has little evidence, and only on seasons BEFORE the
    one it is applied to (so the trust itself is tested blind too).

Cheating versions are killed (Finch deleted the versions that lied):
    - shuffled results must teach nothing (if they do, something leaks)
    - a brain whose blind seasons are worse than the league average is not used
"""
from __future__ import annotations

import hashlib
import json
import math
import pickle
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import poisson
from sklearn.ensemble import HistGradientBoostingRegressor

from . import data as D
from . import ratings as RT

ROOT = Path(__file__).resolve().parents[2]
MIND = ROOT / "data" / "brain" / "mind.pkl"
REPORT = ROOT / "data" / "brain" / "mind_report.json"
BLIND = ROOT / "data" / "brain" / "blind.csv.gz"    # gitignored: blind predictions for memory.py
FIRST_TEST = 2012
SHRINK = 1500       # matches of evidence before a league's own trust outweighs the overall value
W_GRID = np.round(np.arange(0, 1.0001, 0.025), 3)
STATS_T = {"goals": ("hg", "ag"), "corners": ("hc", "ac"), "cards": ("hcards", "acards")}
GBM = dict(loss="poisson", learning_rate=0.05, max_iter=250, max_leaf_nodes=31, min_samples_leaf=300,
           l2_regularization=1.0, random_state=7)


# ------------------------------------------------------------ design matrix
def _perspective(F: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
    """Two rows per match: the home side attacking, then the away side."""
    def side(me: str, op: str, home: int) -> pd.DataFrame:
        X = pd.DataFrame(index=F.index)
        X["is_home"] = home
        for s in RT.STATS:
            X[f"own_{s}"] = F[f"r_{s}_{me}"]
            X[f"opp_{s}"] = F[f"r_{s}_{op}"]
            X[f"lg_{s}"] = F[f"lg_{s}"]
        X["lg_hadv"] = F["lg_hadv"]
        X["elo_own"], X["elo_opp"] = F[f"elo_{me}"], F[f"elo_{op}"]
        X["elo_diff"] = X["elo_own"] - X["elo_opp"] + (60 if home else -60)
        for k in ("form_pts", "form_gd", "rest", "cong", "moved", "played_frac", "ppg", "rank_frac", "gap_top",
                  "gap_safe", "games_left"):
            X[f"{k}_own"], X[f"{k}_opp"] = F[f"{k}_{me}"], F[f"{k}_{op}"]
        X["rest_gap"] = X["rest_own"] - X["rest_opp"]
        X["tier"] = df["league"].map(RT.TIER).fillna(1)
        return X
    return pd.concat([side("h", "a", 1), side("a", "h", 0)], keys=["h", "a"])


def _targets(df: pd.DataFrame, stat: str) -> pd.Series:
    ch, ca = STATS_T[stat]
    return pd.concat([df[ch], df[ca]], keys=["h", "a"]).astype(float)


def _fit(X: pd.DataFrame, y: pd.Series) -> HistGradientBoostingRegressor | None:
    ok = y.notna()
    if ok.sum() < 5000:
        return None
    m = HistGradientBoostingRegressor(**GBM)
    m.fit(X[ok].astype(float), y[ok])
    return m


def _pred(m, X: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    p = m.predict(X.astype(float))
    n = len(X) // 2
    return p[:n], p[n:]


# ------------------------------------------------------------- probabilities
def p1x2(lh: np.ndarray, la: np.ndarray) -> np.ndarray:
    g = np.arange(11)
    ph, pa = poisson.pmf(g[None, :], lh[:, None]), poisson.pmf(g[None, :], la[:, None])
    M = ph[:, :, None] * pa[:, None, :]
    i, j = np.indices((11, 11))
    out = np.stack([(M * (i > j)).sum((1, 2)), (M * (i == j)).sum((1, 2)), (M * (i < j)).sum((1, 2))], 1)
    return out / out.sum(1, keepdims=True)


def _res(df: pd.DataFrame) -> np.ndarray:
    return np.where(df["hg"] > df["ag"], 0, np.where(df["hg"] == df["ag"], 1, 2))


def goals_ll(lh, la, hg, ag) -> np.ndarray:
    return poisson.logpmf(hg, lh) + poisson.logpmf(ag, la)


def best_w(mh, ma, oh, oa, hg, ag) -> tuple[float, float]:
    """Trust weight maximising the blind goals likelihood; returns (w, gain per match vs w=0)."""
    lm, lo = np.log(np.stack([mh, ma])), np.log(np.stack([oh, oa]))
    base = None
    best = (0.0, -1e18)
    for w in W_GRID:
        lam = np.exp((1 - w) * lm + w * lo)
        ll = float(goals_ll(lam[0], lam[1], hg, ag).mean())
        if base is None:
            base = ll
        if ll > best[1]:
            best = (float(w), ll)
    return best[0], best[1] - base


# ----------------------------------------------------------------- training
def walk_forward(df: pd.DataFrame, F: pd.DataFrame, X: pd.DataFrame) -> pd.DataFrame:
    """Blind predictions, one July-June season at a time."""
    years = range(FIRST_TEST, date.today().year + (1 if date.today().month >= 7 else 0))
    out = []
    yg = _targets(df, "goals")
    for y in years:
        lo, hi = pd.Timestamp(f"{y}-07-01"), pd.Timestamp(f"{y + 1}-07-01")
        tr = (df["date"] < lo).to_numpy()
        te = ((df["date"] >= lo) & (df["date"] < hi)).to_numpy()
        if te.sum() == 0:
            continue
        trm = np.concatenate([tr, tr])
        m = _fit(X[trm], yg[trm])
        oh, oa = _pred(m, pd.concat([X.loc["h"][te], X.loc["a"][te]], keys=["h", "a"]))
        blk = df.loc[te, ["date", "league", "season", "home", "away", "hg", "ag", "hg1", "ag1", "hc", "ac", "hy", "ay",
                          "hr", "ar", "mk_h", "mk_a", "mkp_h", "mkp_a", "nv_h", "nv_d", "nv_a", "nv_o25", "odds_src"]].copy()
        blk["own_h"], blk["own_a"], blk["block"] = oh, oa, y
        # corners and cards: blind too, where the league keeps them
        for s in ("corners", "cards"):
            ys = _targets(df, s)
            ms = _fit(X[trm], ys[trm])
            if ms is not None:
                sh, sa = _pred(ms, pd.concat([X.loc["h"][te], X.loc["a"][te]], keys=["h", "a"]))
                blk[f"own_{s}_h"], blk[f"own_{s}_a"] = sh, sa
        out.append(blk)
        print(f"blind season {y}/{y + 1}: {te.sum()} matches")
    return pd.concat(out)


def trust(blind: pd.DataFrame) -> dict:
    """Per-league trust, fitted only on earlier blind seasons, then tested on
    the next one (so the trust itself is judged blind). The yardstick is the
    market on the morning of the match: the prices the Machine actually sees
    when it decides (closing prices only exist after the decision)."""
    b = blind.dropna(subset=["mkp_h", "mkp_a", "own_h", "own_a"]).copy()
    b["mk_h"], b["mk_a"] = b["mkp_h"], b["mkp_a"]
    rows = []
    for y in sorted(b["block"].unique()):
        past, now = b[b["block"] < y], b[b["block"] == y]
        if len(past) < 3000:
            continue
        wg, _ = best_w(past.mk_h, past.mk_a, past.own_h, past.own_a, past.hg, past.ag)
        for lg, g in now.groupby("league"):
            pl = past[past.league == lg]
            wl = best_w(pl.mk_h, pl.mk_a, pl.own_h, pl.own_a, pl.hg, pl.ag)[0] if len(pl) >= 200 else wg
            w = (len(pl) * wl + SHRINK * wg) / (len(pl) + SHRINK)
            lam_h = np.exp((1 - w) * np.log(g.mk_h) + w * np.log(g.own_h))
            lam_a = np.exp((1 - w) * np.log(g.mk_a) + w * np.log(g.own_a))
            r = _res(g)
            pb, pm = p1x2(lam_h.to_numpy(), lam_a.to_numpy()), p1x2(g.mk_h.to_numpy(), g.mk_a.to_numpy())
            po = p1x2(g.own_h.to_numpy(), g.own_a.to_numpy())
            idx = np.arange(len(g))
            rows.append({"block": int(y), "league": lg, "n": len(g), "w": round(w, 3),
                         "ll_market": float(-np.log(pm[idx, r]).sum()), "ll_own": float(-np.log(po[idx, r]).sum()),
                         "ll_blend": float(-np.log(pb[idx, r]).sum()),
                         "g_market": float(goals_ll(g.mk_h, g.mk_a, g.hg, g.ag).sum()),
                         "g_blend": float(goals_ll(lam_h, lam_a, g.hg, g.ag).sum())})
    T = pd.DataFrame(rows)
    # the live trust: fitted on every blind season
    wg, gain = best_w(b.mk_h, b.mk_a, b.own_h, b.own_a, b.hg, b.ag)
    per = {}
    for lg, g in b.groupby("league"):
        wl = best_w(g.mk_h, g.mk_a, g.own_h, g.own_a, g.hg, g.ag)[0]
        per[lg] = round((len(g) * wl + SHRINK * wg) / (len(g) + SHRINK), 3)
    # where blending lost on blind seasons, trust is withdrawn (the version that cheats is killed)
    verdict = {}
    if len(T):
        for lg, g in T.groupby("league"):
            d_ll = (g.ll_market.sum() - g.ll_blend.sum()) / g.n.sum()  # >0: blend beat the market
            verdict[lg] = {"blind_matches": int(g.n.sum()), "logloss_gain_per_match": round(float(d_ll), 5),
                           "earned": bool(d_ll > 0)}
            if d_ll <= 0:
                per[lg] = 0.0
    return {"w_overall": wg, "gain_overall": round(gain, 5), "w": per, "verdict": verdict,
            "table": T.to_dict("records")}


def leak_test(df: pd.DataFrame, X: pd.DataFrame) -> dict:
    """Train on shuffled results: a sound brain learns nothing from noise."""
    y = _targets(df, "goals")
    rng = np.random.default_rng(3)
    cut = pd.Timestamp(f"{date.today().year - 3}-07-01")
    tr = np.concatenate([(df["date"] < cut).to_numpy()] * 2)
    te = np.concatenate([((df["date"] >= cut) & (df["date"] < cut + pd.Timedelta(days=365))).to_numpy()] * 2)
    ys = y.copy()
    ys[tr] = rng.permutation(ys[tr].to_numpy())
    m = HistGradientBoostingRegressor(**{**GBM, "max_iter": 120}).fit(X[tr].astype(float), ys[tr].fillna(ys[tr].mean()))
    p = np.clip(m.predict(X[te].astype(float)), 0.05, 10)
    yt = y[te].to_numpy()
    ll_shuf = float(poisson.logpmf(yt, p).mean())
    ll_const = float(poisson.logpmf(yt, np.full(len(yt), yt.mean())).mean())
    return {"shuffled_ll": round(ll_shuf, 5), "constant_ll": round(ll_const, 5),
            "passed": bool(ll_shuf <= ll_const + 0.002)}


def build() -> dict:
    df = D.load()
    df = RT._cards(df).sort_values("date", kind="stable").reset_index(drop=True)
    F, R = RT.replay(df)
    RT.save_state(R)
    X = _perspective(F, df)
    leak = leak_test(df, X)
    print("leak test", leak)
    if not leak["passed"]:
        raise SystemExit("LEAK: the brain learned from shuffled results. Refusing to build.")
    blind = walk_forward(df, F, X)
    blind.to_csv(BLIND, index=False, compression="gzip")
    tr = trust(blind)
    models = {s: _fit(X, _targets(df, s)) for s in STATS_T}   # the live brain: everything it has seen
    art = {"models": models, "trust": tr, "built": date.today().isoformat(), "leak": leak,
           "features": list(X.columns)}
    MIND.parent.mkdir(parents=True, exist_ok=True)
    with open(MIND, "wb") as fh:
        pickle.dump(art, fh)
    rep = summary(blind, tr, leak)
    REPORT.write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: v for k, v in rep.items() if k != "leagues"}, indent=1))
    return rep


def summary(blind: pd.DataFrame, tr: dict, leak: dict) -> dict:
    b = blind.dropna(subset=["mk_h", "own_h"])
    r = _res(b)
    idx = np.arange(len(b))
    po, pm = p1x2(b.own_h.to_numpy(), b.own_a.to_numpy()), p1x2(b.mk_h.to_numpy(), b.mk_a.to_numpy())
    close = b.odds_src.astype(str).str.startswith("close").to_numpy()
    T = pd.DataFrame(tr["table"])
    bp = b.dropna(subset=["mkp_h"])
    rp, ip = _res(bp), np.arange(len(bp))
    pp = p1x2(bp.mkp_h.to_numpy(), bp.mkp_a.to_numpy())
    po2 = p1x2(bp.own_h.to_numpy(), bp.own_a.to_numpy())
    out = {"built": date.today().isoformat(), "blind_matches": int(len(b)), "leak_test": leak,
           "own_logloss_1x2": round(float(-np.log(po[idx, r]).mean()), 5),
           "market_logloss_1x2": round(float(-np.log(pm[idx, r]).mean()), 5),
           "own_vs_closing_market": round(float(-np.log(po[idx[close], r[close]]).mean()
                                                + np.log(pm[idx[close], r[close]]).mean()), 5),
           "morning_market_logloss_1x2": round(float(-np.log(pp[ip, rp]).mean()), 5),
           "own_logloss_1x2_morning_rows": round(float(-np.log(po2[ip, rp]).mean()), 5),
           "trust_overall": tr["w_overall"],
           "blend_beats_morning_market_blind": (None if not len(T) else
                                        round(float((T.ll_market.sum() - T.ll_blend.sum()) / T.n.sum()), 5)),
           "leagues_earned": sorted(k for k, v in tr["verdict"].items() if v["earned"]),
           "leagues": tr["verdict"]}
    return out


# ------------------------------------------------------------------- live
_ART = None


def load() -> dict | None:
    global _ART
    if _ART is None and MIND.exists():
        with open(MIND, "rb") as fh:
            _ART = pickle.load(fh)
    return _ART


def sha() -> str | None:
    return hashlib.sha256(MIND.read_bytes()).hexdigest() if MIND.exists() else None


def view(home: str, away: str, league: str, day: str, R: RT.Ratings | None = None) -> dict | None:
    """The own brain's expectation for a fixture (names as football-data spells them)."""
    art = load()
    R = R or RT.load_state()
    if not art or R is None or league not in R.mu["goals"]:
        return None
    if R.seen["goals"][home] < 3 or R.seen["goals"][away] < 3:
        return None
    season = R.cur_season.get(league) if hasattr(R, "cur_season") else None
    season = season if season is not None else max(s for (lg, s) in R.table if lg == league)
    f = R.features(home, away, league, season, pd.Timestamp(day))
    df = pd.DataFrame([{"league": league}])
    X = _perspective(pd.DataFrame([f]), df)[art["features"]]
    out = {}
    for s, m in art["models"].items():
        if m is None:
            continue
        h, a = _pred(m, X)
        out[s] = (float(h[0]), float(a[0]))
    w = art["trust"]["w"].get(league, 0.0)
    return {"goals": out.get("goals"), "corners": out.get("corners"), "cards": out.get("cards"), "trust": w,
            "earned": bool(art["trust"]["verdict"].get(league, {}).get("earned")), "elo": (f["elo_h"], f["elo_a"])}


if __name__ == "__main__":
    build()
