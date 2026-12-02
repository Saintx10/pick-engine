"""The score model: the chance of every exact scoreline, plus corners and
cards per team, learned by gradient-boosted trees (LightGBM).

    scorelines   25 classes: home 0,1,2,3,4+ x away 0,1,2,3,4+ (what "4+"
                 becomes is read from the 4+ games in history)
    corners      expected corners per team (Poisson trees) + how spread
    cards        expected cards per team (Poisson trees) + how spread
    halves       how often goals, corners and cards fall in the first half,
                 per league, from history
    minutes      when goals happen, from 300,000+ real goals

Learning: walk-forward. For every season since 2015/16, train on everything
before it and predict it blind. Only blind predictions judge the model,
feed pick memory, and decide whether a new version may replace the old.

The ensemble: five models, each trained on a different 80% of history with
different features held back. Where they disagree, the Machine is unsure;
that disagreement is part of the adversary.
"""
from __future__ import annotations

import gzip
import json
import pickle
from datetime import date
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from ..brain import data as D
from ..brain import ratings as RT
from . import features as FE
from . import tm

ROOT = Path(__file__).resolve().parents[2]
# 60+ MB: kept on the repository's "models" branch (overwritten each version,
# so the main history stays small) and fetched by every run
MODEL = ROOT / "data" / "v1" / "score_model.pkl.gz"
REPORT = ROOT / "data" / "v1" / "score_report.json"
BLIND = ROOT / "data" / "v1" / "blind.csv.gz"     # gitignored
FIRST_TEST = 2015
ENSEMBLE = 5
CLS = dict(objective="multiclass", n_estimators=300, learning_rate=0.04, num_leaves=31, min_child_samples=200,
           subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, verbose=-1, n_jobs=2)
REG = dict(objective="poisson", n_estimators=300, learning_rate=0.04, num_leaves=31, min_child_samples=200,
           subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, verbose=-1, n_jobs=2)
STATS = {"hc": "corners_h", "ac": "corners_a", "hcards": "cards_h", "acards": "cards_a"}


def scoreline_class(hg, ag):
    return (np.minimum(hg, 4) * 5 + np.minimum(ag, 4)).astype(int)


def prepare():
    from . import cups as CU
    df = D.load()
    df = RT._cards(df).sort_values("date", kind="stable").reset_index(drop=True)
    t = tm.build()
    mapping, club = tm.map_games(df, t["games"])
    # cups and European nights, from Transfermarkt, for the clubs the leagues already know
    from ..doctrine.lang import current as doctrine
    C = CU.rows(t["games"], t["events"], club, df)
    if not doctrine().listens("cup_history"):     # the Doctrine may stop learning from cup ties
        C = C.iloc[0:0]
    C = RT._cards(C)
    CU.save_rows(C)        # the nightly team picture replays the same cup matches the models learned from
    C.index = range(len(df), len(df) + len(C))
    mapping = pd.concat([mapping, pd.DataFrame({"game_id": C["game_id"].to_numpy(), "fd_ix": C.index})], ignore_index=True)
    df = pd.concat([df.assign(knockout=0), C.drop(columns=["game_id"])])
    order = df.sort_values("date", kind="stable").index
    newpos = pd.Series(np.arange(len(order)), index=order)
    df = df.loc[order].reset_index(drop=True)
    mapping["fd_ix"] = newpos.reindex(mapping["fd_ix"].to_numpy()).to_numpy()
    print(f"history: {len(df) - len(C)} league matches + {len(C)} cup and European matches", flush=True)
    F, R = RT.replay(df)
    RT.save_state(R)
    T = FE.team_features(df, mapping, t["team"], t["games"])
    X = FE.matrix(F, FE.early_odds(df), T, df["league"])
    return df, X, t, mapping, club


def _cls(seed=0, **kw):
    return lgb.LGBMClassifier(**{**CLS, "random_state": seed, **kw})


def _reg(seed=0):
    return lgb.LGBMRegressor(**{**REG, "random_state": seed})


def fit_all(X, df, seed=0, rows=None):
    rows = np.ones(len(X), bool) if rows is None else rows
    y = scoreline_class(df["hg"].to_numpy(), df["ag"].to_numpy())
    m = {"score": _cls(seed).fit(X[rows], y[rows])}
    for col, name in STATS.items():
        ok = rows & df[col].notna().to_numpy()
        m[name] = _reg(seed).fit(X[ok], df.loc[ok, col])
    return m


def predict(models: dict, X: pd.DataFrame) -> dict:
    P = models["score"].predict_proba(X)
    full = np.zeros((len(X), 25))
    full[:, models["score"].classes_] = P
    return {"score": full, **{k: models[k].predict(X) for k in STATS.values()}}


def outcome_probs(S: np.ndarray) -> np.ndarray:
    H = S.reshape(-1, 5, 5)
    i, j = np.indices((5, 5))
    return np.stack([(H * (i > j)).sum((1, 2)), (H * (i == j)).sum((1, 2)), (H * (i < j)).sum((1, 2))], 1)


def constants(df: pd.DataFrame, minutes: list) -> dict:
    """Things counted, not modelled: the 4+ tail, first-half shares, spread."""
    out = {"minutes": minutes}
    g = pd.concat([df["hg"], df["ag"]])
    tail = g[g >= 4].value_counts(normalize=True).sort_index()
    out["tail"] = {int(k): float(v) for k, v in tail.items() if k <= 10}
    ok = df["hg1"].notna()
    share = (df.loc[ok, "hg1"] + df.loc[ok, "ag1"]).groupby(df.loc[ok, "league"]).sum() / \
            (df.loc[ok, "hg"] + df.loc[ok, "ag"]).groupby(df.loc[ok, "league"]).sum()
    out["goal_1h"] = {k: round(float(v), 4) for k, v in share.items()}
    return out


def dispersion(y, mu) -> float:
    y, mu = np.asarray(y, float), np.asarray(mu, float)
    ok = np.isfinite(y) & np.isfinite(mu)
    y, mu = y[ok], mu[ok]
    extra = ((y - mu) ** 2).mean() - mu.mean()
    return float(np.clip((mu ** 2).mean() / max(extra, 1e-6), 2.0, 200.0))


def leak_test(X, df) -> dict:
    """Shuffled results must teach nothing."""
    y = scoreline_class(df["hg"].to_numpy(), df["ag"].to_numpy())
    cut = pd.Timestamp(f"{date.today().year - 3}-07-01")
    tr = (df["date"] < cut).to_numpy()
    te = ((df["date"] >= cut) & (df["date"] < cut + pd.Timedelta(days=365))).to_numpy()
    ys = y.copy()
    ys[tr] = np.random.default_rng(3).permutation(ys[tr])
    m = _cls(n_estimators=120).fit(X[tr], ys[tr])
    P = np.zeros((te.sum(), 25)); P[:, m.classes_] = m.predict_proba(X[te])
    prior = np.bincount(y[tr], minlength=25) / tr.sum()
    ll_s = float(-np.log(np.clip(P[np.arange(te.sum()), y[te]], 1e-9, 1)).mean())
    ll_p = float(-np.log(np.clip(prior[y[te]], 1e-9, 1)).mean())
    return {"shuffled": round(ll_s, 4), "prior": round(ll_p, 4), "passed": bool(ll_s >= ll_p - 0.002)}


def walk_forward(X, df) -> pd.DataFrame:
    out = []
    end = date.today().year + (1 if date.today().month >= 7 else 0)
    for y in range(FIRST_TEST, end):
        lo, hi = pd.Timestamp(f"{y}-07-01"), pd.Timestamp(f"{y + 1}-07-01")
        tr = (df["date"] < lo).to_numpy()
        te = ((df["date"] >= lo) & (df["date"] < hi)).to_numpy()
        if not te.any():
            continue
        m = fit_all(X, df, rows=tr)
        p = predict(m, X[te])
        blk = df.loc[te, ["date", "league", "season", "home", "away", "hg", "ag", "hg1", "ag1", "hc", "ac", "hy",
                          "ay", "hr", "ar", "hcards", "acards"]].copy()
        for k in range(25):
            blk[f"s{k}"] = p["score"][:, k]
        for k in STATS.values():
            blk[k] = p[k]
        blk = blk.join(X.loc[te, ["odds_h", "odds_d", "odds_a", "odds_o25"]])
        blk["block"] = y
        out.append(blk)
        print(f"blind season {y}/{y + 1}: {te.sum()} matches", flush=True)
    return pd.concat(out)


def evaluate(blind: pd.DataFrame) -> dict:
    S = blind[[f"s{k}" for k in range(25)]].to_numpy()
    y = scoreline_class(blind["hg"].to_numpy(), blind["ag"].to_numpy())
    r = np.where(blind["hg"] > blind["ag"], 0, np.where(blind["hg"] == blind["ag"], 1, 2))
    O = outcome_probs(S)
    o = blind[["odds_h", "odds_d", "odds_a"]].to_numpy()
    ok = np.isfinite(o).all(1)
    idx = np.arange(len(blind))
    rep = {"blind_matches": int(len(blind)),
           "scoreline_logloss": round(float(-np.log(np.clip(S[idx, y], 1e-9, 1)).mean()), 4),
           "exact_score_hit_top1": round(float((S.argmax(1) == y).mean()), 4),
           "model_1x2_logloss": round(float(-np.log(O[idx[ok], r[ok]]).mean()), 4),
           "early_odds_1x2_logloss": round(float(-np.log(o[ok][np.arange(ok.sum()), r[ok]]).mean()), 4),
           "per_season": {}}
    from . import cups as CU
    rep["per_season_league"] = {}
    for b, g in blind[~blind["league"].isin(list(CU.CODES))].groupby("block"):   # like for like with league-only versions
        Sg = g[[f"s{k}" for k in range(25)]].to_numpy()
        yg = scoreline_class(g["hg"].to_numpy(), g["ag"].to_numpy())
        rep["per_season_league"][int(b)] = {"n": int(len(g)), "logloss": round(float(-np.log(np.clip(Sg[np.arange(len(g)), yg], 1e-9, 1)).mean()), 4)}
    cup = blind[blind["league"].isin(list(CU.CODES))]
    if len(cup):
        rep["cups"] = {lg: {"n": int(len(g)), "logloss": round(float(-np.log(np.clip(
            g[[f"s{k}" for k in range(25)]].to_numpy()[np.arange(len(g)), scoreline_class(g["hg"].to_numpy(), g["ag"].to_numpy())],
            1e-9, 1)).mean()), 4)} for lg, g in cup.groupby("league")}
    for b, g in blind.groupby("block"):
        Sg = g[[f"s{k}" for k in range(25)]].to_numpy()
        yg = scoreline_class(g["hg"].to_numpy(), g["ag"].to_numpy())
        rep["per_season"][int(b)] = {"n": int(len(g)), "exact_hit": round(float((Sg.argmax(1) == yg).mean()), 4),
                                     "logloss": round(float(-np.log(np.clip(Sg[np.arange(len(g)), yg], 1e-9, 1)).mean()), 4)}
    return rep


def build(blind_too: bool = True, return_ctx: bool = False):
    df, X, t, mapping, club = prepare()
    leak = leak_test(X, df)
    print("leak test", leak, flush=True)
    if not leak["passed"]:
        raise SystemExit("LEAK: the score model learned from shuffled results. Refusing to build.")
    rep = {"leak_test": leak}
    if blind_too:
        blind = walk_forward(X, df)
        blind.to_csv(BLIND, index=False, compression="gzip")
        rep.update(evaluate(blind))
        disp = {k: dispersion(blind[c], blind[k]) for c, k in STATS.items()}
    else:
        disp = json.loads(REPORT.read_text()).get("dispersion", {}) if REPORT.exists() else {}
    rng = np.random.default_rng(11)
    ens = []
    for k in range(ENSEMBLE):  # five minds, each from a different 80% of history
        rows = rng.random(len(X)) < 0.8
        ens.append(fit_all(X, df, seed=k, rows=rows))
        print(f"ensemble member {k + 1}/{ENSEMBLE}", flush=True)
    art = {"ensemble": ens, "columns": list(X.columns), "constants": constants(df, t["minutes"]),
           "dispersion": disp, "club_names": club, "built": date.today().isoformat()}
    rep["dispersion"] = disp
    rep["built"] = art["built"]
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(MODEL, "wb", compresslevel=6) as fh:
        pickle.dump(art, fh)
    REPORT.write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: v for k, v in rep.items() if k != "per_season"}, indent=1))
    if return_ctx:
        return rep, {"df": df, "t": t, "mapping": mapping, "X": X}
    return rep


_ART = None


def load() -> dict | None:
    global _ART
    if _ART is None and MODEL.exists():
        with gzip.open(MODEL, "rb") as fh:
            _ART = pickle.load(fh)
    return _ART


if __name__ == "__main__":
    build()
