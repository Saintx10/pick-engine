"""One learned model per market type.

Every market type the old score sheets can settle (101 types, 1,143
markets: result, double chance, over/under, both teams to score, halves,
handicaps, half-time/full-time, corners, cards, booking points...) gets its
own gradient-boosted model, trained directly on whether that market won in
241,000 real matches. Inside a type, which market it is (the line, the
side) is part of what the model sees, so "Over 1.5" and "Over 3.5" are
learned together but answered separately.

The normal rate: how often each market wins in an ordinary match of that
league (from the league's own history). A match is unusual for a market
when the model's chance is far from that normal rate.

Knowing something: on matches it was never shown (everything since July
2022), for each market type, how far from normal must a call be before the
Machine's calls of that kind actually landed far from normal too? That
distance is the type's own threshold, learned, not chosen. Types where no
distance ever proved itself are types the Machine does not know.

    python -m machine.v1.markets      # build (blind test, thresholds, final models)
"""
from __future__ import annotations

import gzip
import json
import pickle
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from ..brain import memory as BM

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "data" / "v1" / "market_models.pkl.gz"     # on the models branch, like the score model
REPORT = ROOT / "data" / "v1" / "market_report.json"
BLIND_MODELS = ROOT / "data" / "v1" / "market_models_blind.pkl.gz"   # gitignored
CUT = pd.Timestamp("2022-07-01")        # learn before, judged after
PER_MATCH = 2                            # markets of a type sampled per match for training
PARAMS = dict(objective="binary", n_estimators=180, learning_rate=0.06, num_leaves=31, min_child_samples=300,
              subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, verbose=-1, n_jobs=2)
DELTAS = [0.04, 0.06, 0.08, 0.10, 0.12, 0.15, 0.18, 0.22, 0.27]
MIN_N = 150
# knowing something: the call is at least 8 points away from an ordinary
# match even in its worst case, and on unseen matches this type's calls that
# far from normal kept at least 75% of the distance the model claimed
LIFT, KEEP = 0.08, 0.75


def families() -> dict[str, list[dict]]:
    fam = defaultdict(list)
    for e in BM.GRADEABLE:
        fam[BM.family(e["market"])].append(e)
    return dict(fam)


def encode(entries: list[dict]) -> pd.DataFrame:
    """Which market inside its type: the market's name, the selection's words,
    and its numbers (lines, margins, ranges)."""
    rows = []
    mk = {m: i for i, m in enumerate(sorted({e["market"] for e in entries}))}
    words = {w: i for i, w in enumerate(sorted({re.sub(r"[-+]?\d+(\.\d+)?", "#", e["selection"]) for e in entries}))}
    for e in entries:
        nums = [float(x) for x in re.findall(r"[-+]?\d+(?:\.\d+)?", e["selection"] + " " + e["market"])][:3]
        nums += [np.nan] * (3 - len(nums))
        rows.append({"m_market": mk[e["market"]], "m_words": words[re.sub(r"[-+]?\d+(\.\d+)?", "#", e["selection"])],
                     "m_n1": nums[0], "m_n2": nums[1], "m_n3": nums[2]})
    return pd.DataFrame(rows)


def actuals(df: pd.DataFrame) -> dict[str, np.ndarray]:
    """The score sheet of every match, as arrays (NaN where a stat wasn't kept)."""
    f = lambda c: df[c].to_numpy(dtype=float)
    hg, ag, hg1, ag1 = f("hg"), f("ag"), f("hg1"), f("ag1")
    A = {"hg": hg, "ag": ag, "tg": hg + ag, "hg1": hg1, "ag1": ag1, "tg1": hg1 + ag1, "hg2": hg - hg1,
         "ag2": ag - ag1, "tg2": hg + ag - hg1 - ag1, "hc": f("hc"), "ac": f("ac")}
    A["tc"] = A["hc"] + A["ac"]
    hy, ay = f("hy"), f("ay")
    hr, ar = np.minimum(np.nan_to_num(f("hr")), 1), np.minimum(np.nan_to_num(f("ar")), 1)
    hr, ar = np.where(np.isnan(hy), np.nan, hr), np.where(np.isnan(ay), np.nan, ar)
    A.update(hr=hr, ar=ar, rd=hr + ar, hbk=hy + 2 * hr, abk=ay + 2 * ar, hbp=10 * hy + 25 * hr, abp=10 * ay + 25 * ar,
             cd=hy + ay + hr + ar)
    A["bk"], A["bp"] = A["hbk"] + A["abk"], A["hbp"] + A["abp"]
    return A


def labels(e: dict, A: dict) -> tuple[np.ndarray, np.ndarray]:
    """-> (won 0/1, usable) for one market over every match."""
    names = e["_names"]
    ok = np.ones(len(A["hg"]), bool)
    for n in names:
        ok &= ~np.isnan(A[n])
    env = {"__builtins__": {}}
    S = A.get("_int")
    if S is None:
        S = A["_int"] = {k: np.nan_to_num(v).astype(int) for k, v in A.items() if k != "_int"}
    won = np.asarray(eval(e["_win"], env, S), bool)
    if e["_push"] is not None:
        ok &= ~np.asarray(eval(e["_push"], env, S), bool)
    return won.astype(np.int8), ok


def normal_rates(df: pd.DataFrame, entries: list[dict], A: dict, rows: np.ndarray) -> dict:
    """How often each market wins in an ordinary match, per league (and overall)."""
    out = {}
    lg = df["league"].to_numpy()
    for e in entries:
        y, ok = labels(e, A)
        ok = ok & rows
        if ok.sum() < 200:
            continue
        r = {"_all": float(y[ok].mean())}
        s = pd.Series(y[ok]).groupby(lg[ok])
        m, n = s.mean(), s.size()
        for k in m.index:
            # a league with few matches leans on the overall rate
            r[k] = float((m[k] * n[k] + r["_all"] * 300) / (n[k] + 300))
        out[e["id"]] = r
    return out


def _design(X: pd.DataFrame, idx: np.ndarray, enc: pd.DataFrame, which: np.ndarray) -> pd.DataFrame:
    D = X.iloc[idx].reset_index(drop=True)
    E = enc.iloc[which].reset_index(drop=True)
    return pd.concat([D, E], axis=1)


def _rows(entries, A, mask, rng, per_match):
    """Sample (match, market) pairs: per match, `per_match` markets of the type that it can settle."""
    Y, OK = zip(*(labels(e, A) for e in entries))
    Y, OK = np.stack(Y, 1), np.stack(OK, 1)      # OK: settleable at all (any date)
    use = OK & mask[:, None]
    idx, which, y = [], [], []
    for _ in range(per_match):
        pick = rng.integers(0, len(entries), size=len(mask))
        good = use[np.arange(len(mask)), pick]
        idx.append(np.where(good)[0]); which.append(pick[good]); y.append(Y[good, pick[good]])
    return np.concatenate(idx), np.concatenate(which), np.concatenate(y), Y, OK


def build(df: pd.DataFrame | None = None, X: pd.DataFrame | None = None) -> dict:
    from . import score as SC
    if df is None:
        df, X, *_ = SC.prepare()
    A = actuals(df)
    fam = families()
    rng = np.random.default_rng(13)
    train = (df["date"] < CUT).to_numpy()
    blind = ~train
    models, normal, report, blind_models, blind_normal = {}, {}, {}, {}, {}
    for k, (name, entries) in enumerate(sorted(fam.items())):
        enc = encode(entries)
        idx, which, y, Y, OK = _rows(entries, A, train, rng, PER_MATCH)
        if len(y) < 5000:
            continue
        m = lgb.LGBMClassifier(**PARAMS).fit(_design(X, idx, enc, which), y,
                                             categorical_feature=["m_market", "m_words"])
        nr = normal_rates(df, entries, A, train)
        blind_models[name] = {"model": m, "ids": [e["id"] for e in entries], "enc": enc}
        blind_normal.update(nr)
        # ---- judged blind: every market of the type on every unseen match
        rec = []
        bidx = np.where(blind)[0]
        lg = df["league"].to_numpy()
        for j, e in enumerate(entries):
            if e["id"] not in nr:
                continue
            ok = OK[bidx, j]
            ii = bidx[ok]
            if len(ii) < 100:
                continue
            p = m.predict_proba(_design(X, ii, enc, np.full(len(ii), j)))[:, 1]
            base = np.array([nr[e["id"]].get(l, nr[e["id"]]["_all"]) for l in lg[ii]])
            rec.append(pd.DataFrame({"d": p - base, "p": p, "base": base, "y": Y[ii, j]}))
        R = pd.concat(rec) if rec else pd.DataFrame(columns=["d", "p", "base", "y"])
        # the distance from normal at which this type's calls really landed far from normal too
        curve, threshold = [], None
        for t in DELTAS:
            s = R[R["d"] >= t]
            if len(s) < MIN_N:
                break
            said, landed = float((s["p"] - s["base"]).mean()), float((s["y"] - s["base"]).mean())
            curve.append({"from": t, "n": int(len(s)), "said_above_normal": round(said, 4),
                          "landed_above_normal": round(landed, 4), "hit": round(float(s["y"].mean()), 4)})
            if threshold is None and t >= LIFT and landed >= KEEP * said:
                threshold = t
        report[name] = {"markets": len(entries), "trained_rows": int(len(y)), "blind_rows": int(len(R)),
                        "blind_logloss": round(float(-np.mean(R["y"] * np.log(np.clip(R["p"], 1e-6, 1)) +
                                                          (1 - R["y"]) * np.log(np.clip(1 - R["p"], 1e-6, 1)))), 4) if len(R) else None,
                        "threshold": threshold, "curve": curve}
        # ---- the live model: everything it has seen
        idx2, which2, y2, _, _ = _rows(entries, A, np.ones(len(df), bool), rng, PER_MATCH)
        final = lgb.LGBMClassifier(**PARAMS).fit(_design(X, idx2, enc, which2), y2,
                                                 categorical_feature=["m_market", "m_words"])
        models[name] = {"model": final, "ids": [e["id"] for e in entries], "enc": enc, "threshold": threshold,
                        "reliability": (curve[[c["from"] for c in curve].index(threshold)]["landed_above_normal"] /
                                        max(curve[[c["from"] for c in curve].index(threshold)]["said_above_normal"], 1e-6))
                        if threshold is not None else 0.0}
        recent = (df["date"] >= pd.Timestamp(f"{date.today().year - 5}-07-01")).to_numpy()
        normal.update(normal_rates(df, entries, A, recent))
        print(f"[{k + 1}/{len(fam)}] {name}: threshold {threshold}", flush=True)
    art = {"families": models, "normal": normal, "columns": list(X.columns), "built": date.today().isoformat()}
    with gzip.open(MODEL, "wb", compresslevel=6) as fh:
        pickle.dump(art, fh)
    with gzip.open(BLIND_MODELS, "wb", compresslevel=1) as fh:   # for testing the whole picking process blind
        pickle.dump({"families": blind_models, "normal": blind_normal}, fh)
    known = sorted(n for n, r in report.items() if r["threshold"] is not None)
    REPORT.write_text(json.dumps({"built": art["built"], "types": len(report), "types_it_knows": known,
                                  "detail": report}, indent=1))
    print(f"knows {len(known)} of {len(report)} market types")
    return report


def retune() -> dict:
    """Re-derive every type's threshold from its blind curve (no retraining)."""
    art = load()
    rep = json.loads(REPORT.read_text())
    for name, r in rep["detail"].items():
        thr, rel = None, 0.0
        for c in r["curve"]:
            if c["from"] >= LIFT and c["landed_above_normal"] >= KEEP * c["said_above_normal"]:
                thr, rel = c["from"], c["landed_above_normal"] / max(c["said_above_normal"], 1e-6)
                break
        r["threshold"] = thr
        if name in art["families"]:
            art["families"][name]["threshold"], art["families"][name]["reliability"] = thr, rel
    rep["types_it_knows"] = sorted(n for n, r in rep["detail"].items() if r["threshold"] is not None)
    REPORT.write_text(json.dumps(rep, indent=1))
    with gzip.open(MODEL, "wb", compresslevel=6) as fh:
        pickle.dump(art, fh)
    print(f"knows {len(rep['types_it_knows'])} of {len(rep['detail'])} types")
    return rep


_ART = None


def load() -> dict | None:
    global _ART
    if _ART is None and MODEL.exists():
        with gzip.open(MODEL, "rb") as fh:
            _ART = pickle.load(fh)
    return _ART


def read(X: pd.DataFrame, league: str | None, art: dict | None = None) -> dict:
    """Every market's learned chance for one match row: {id: (p, normal, threshold, reliability)}."""
    art = art or load()
    out = {}
    for name, f in art["families"].items():
        n = len(f["ids"])
        D = pd.concat([pd.concat([X] * n, ignore_index=True), f["enc"].reset_index(drop=True)], axis=1)
        p = f["model"].predict_proba(D)[:, 1]
        for i, mid in enumerate(f["ids"]):
            nr = art["normal"].get(mid)
            if not nr:
                continue
            out[mid] = (float(p[i]), float(nr.get(league or "", nr["_all"])), f["threshold"], f["reliability"], name)
    return out


if __name__ == "__main__":
    import sys
    retune() if "retune" in sys.argv else build()
