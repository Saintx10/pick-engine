"""History backfill: every match football-data.co.uk has kept (free CSVs).

Main leagues (England 1-5, Scotland 1-2, Germany, Italy, Spain and France
1-2, Netherlands, Belgium, Portugal, Turkey, Greece) since 2000/01, with
shots, shots on target, corners, fouls and cards for most of them; the
"extra" leagues (MLS, Brazil, Argentina, Japan, Mexico, Scandinavia...)
since about 2012 with results and closing odds.

Every match also carries what the market thought just before kickoff
(closing odds when kept, else the last pre-match odds), turned into the
market's expected goals for each side. The own brain never trains on those
prices; they are only the yardstick it is judged against.
"""
from __future__ import annotations

import json
import sys
import urllib.request
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from scipy.stats import poisson

from ..history import read_any

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "brain" / "raw"          # gitignored: re-downloadable
OUT = ROOT / "data" / "brain"
MATCHES = OUT / "matches.csv.gz"               # gitignored: rebuilt from RAW
REPORT = OUT / "data_report.json"

MAIN = ["E0", "E1", "E2", "E3", "EC", "SC0", "SC1", "D1", "D2", "I1", "I2", "SP1", "SP2",
        "F1", "F2", "N1", "B1", "P1", "T1", "G1"]
EXTRA = ["USA", "AUT", "DNK", "NOR", "ROU", "SWE", "SWZ", "ARG", "BRA", "JPN", "MEX", "IRL", "FIN", "CHN"]
FIRST = 2000
# one club, two spellings in the files (found by the name audit below)
ALIASES = {"Raith": "Raith Rvs"}
URL = "https://www.football-data.co.uk/mmz4281/{s}/{lg}.csv"
EXTRA_URL = "https://www.football-data.co.uk/new/{lg}.csv"

STATS = {"FTHG": "hg", "FTAG": "ag", "HTHG": "hg1", "HTAG": "ag1", "HS": "hs", "AS": "as_", "HST": "hst",
         "AST": "ast", "HC": "hc", "AC": "ac", "HF": "hf", "AF": "af", "HY": "hy", "AY": "ay", "HR": "hr", "AR": "ar",
         "HG": "hg", "AG": "ag"}
# 1X2 odds in order of preference: closing Pinnacle, closing average,
# pre-match Pinnacle, pre-match average (two eras of names), Bet365
ODDS_1X2 = [("PSCH", "PSCD", "PSCA", "close_pin"), ("AvgCH", "AvgCD", "AvgCA", "close_avg"),
            ("PSH", "PSD", "PSA", "pre_pin"), ("AvgH", "AvgD", "AvgA", "pre_avg"),
            ("BbAvH", "BbAvD", "BbAvA", "pre_avg"), ("B365H", "B365D", "B365A", "pre_b365"),
            ("WHH", "WHD", "WHA", "pre_wh")]
# what the market thought on the morning of the match (the prices the Machine
# actually sees when it decides): pre-match odds only, never closing
PRE_1X2 = [("PSH", "PSD", "PSA"), ("AvgH", "AvgD", "AvgA"), ("BbAvH", "BbAvD", "BbAvA"), ("B365H", "B365D", "B365A"),
           ("WHH", "WHD", "WHA")]
PRE_OU = [("P>2.5", "P<2.5"), ("Avg>2.5", "Avg<2.5"), ("BbAv>2.5", "BbAv<2.5"), ("B365>2.5", "B365<2.5"),
          ("GB>2.5", "GB<2.5")]
ODDS_OU = [("PC>2.5", "PC<2.5"), ("AvgC>2.5", "AvgC<2.5"), ("P>2.5", "P<2.5"), ("Avg>2.5", "Avg<2.5"),
           ("BbAv>2.5", "BbAv<2.5"), ("B365>2.5", "B365<2.5"), ("GB>2.5", "GB<2.5")]


def season_code(y: int) -> str:
    return f"{y % 100:02d}{(y + 1) % 100:02d}"


def _download(url: str, path: Path, refresh: bool) -> Path | None:
    if path.exists() and not refresh:
        return path
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "vigil-machine/1.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
        if len(body) < 200:
            return None
        path.write_bytes(body)
        return path
    except Exception as exc:  # a season that does not exist (yet)
        print("skip", url, exc)
        return None


def _num(df: pd.DataFrame, col: str) -> pd.Series:
    return pd.to_numeric(df[col], errors="coerce") if col in df.columns else pd.Series(np.nan, index=df.index)


def _standardise(raw: pd.DataFrame, league: str, season_start) -> pd.DataFrame:
    raw = raw.rename(columns={"HomeTeam": "home", "AwayTeam": "away", "Home": "home", "Away": "away",
                              "Date": "date", "Time": "time", "Referee": "referee"})
    raw = raw.loc[:, ~raw.columns.duplicated()]
    out = pd.DataFrame({"league": league, "home": raw.get("home"), "away": raw.get("away"),
                        "time": raw.get("time"), "referee": raw.get("referee")})
    out["date"] = pd.to_datetime(raw.get("date"), dayfirst=True, errors="coerce", format="mixed")
    for src, dst in STATS.items():
        if src in raw.columns and dst not in out.columns:
            out[dst] = _num(raw, src)
    for c in ("hg", "ag", "hg1", "ag1", "hs", "as_", "hst", "ast", "hc", "ac", "hf", "af", "hy", "ay", "hr", "ar"):
        if c not in out.columns:
            out[c] = np.nan
    oh = od = oa = pd.Series(np.nan, index=raw.index)
    src = pd.Series(None, index=raw.index, dtype=object)
    for h, d_, a, name in ODDS_1X2:
        H, D, A = _num(raw, h), _num(raw, d_), _num(raw, a)
        ok = H.gt(1) & D.gt(1) & A.gt(1) & oh.isna()
        oh, od, oa = oh.where(~ok, H), od.where(~ok, D), oa.where(~ok, A)
        src = src.where(~ok, name)
    out["o_h"], out["o_d"], out["o_a"], out["odds_src"] = oh, od, oa, src
    oo = ou = pd.Series(np.nan, index=raw.index)
    osrc = pd.Series(None, index=raw.index, dtype=object)
    for k, (o, u) in enumerate(ODDS_OU):
        O, U = _num(raw, o), _num(raw, u)
        ok = O.gt(1) & U.gt(1) & oo.isna()
        oo, ou = oo.where(~ok, O), ou.where(~ok, U)
        osrc = osrc.where(~ok, "close" if k < 2 else "pre")       # PC / AvgC are the closing prices
    out["o_o25"], out["o_u25"], out["ou_src"] = oo, ou, osrc
    for cols, names in ((PRE_1X2, ("p_h", "p_d", "p_a")), (PRE_OU, ("p_o25", "p_u25"))):
        acc = [pd.Series(np.nan, index=raw.index) for _ in names]
        for c in cols:
            S = [_num(raw, x) for x in c]
            ok = np.logical_and.reduce([s.gt(1) for s in S]) & acc[0].isna()
            acc = [a.where(~ok, s) for a, s in zip(acc, S)]
        for nm, a in zip(names, acc):
            out[nm] = a
    if isinstance(season_start, (int, np.integer)):
        out["season"] = int(season_start)
    else:  # extra leagues: "2012/2013" or "2013"
        out["season"] = pd.to_numeric(raw["Season"].astype(str).str[:4], errors="coerce").astype("Int64")
    return out.dropna(subset=["date", "home", "away", "hg", "ag"])


def backfill(refresh_current: bool = True) -> pd.DataFrame:
    RAW.mkdir(parents=True, exist_ok=True)
    today = date.today()
    cur = today.year if today.month >= 7 else today.year - 1
    frames = []
    for lg in MAIN:
        for y in range(2005 if lg == "EC" else FIRST, cur + 1):  # the National League's files start in 2005
            p = _download(URL.format(s=season_code(y), lg=lg), RAW / f"{lg}_{season_code(y)}.csv",
                          refresh=refresh_current and y == cur)
            if p:
                try:
                    frames.append(_standardise(read_any(p), lg, y))
                except Exception as exc:
                    print("unreadable", p.name, exc)
    for lg in EXTRA:
        p = _download(EXTRA_URL.format(lg=lg), RAW / f"{lg}_all.csv", refresh=refresh_current)
        if p:
            frames.append(_standardise(read_any(p), lg, None))
    df = pd.concat(frames, ignore_index=True)
    df["home"], df["away"] = df["home"].astype(str).str.strip(), df["away"].astype(str).str.strip()
    df["home"], df["away"] = df["home"].replace(ALIASES), df["away"].replace(ALIASES)
    df = df.sort_values(["date", "league", "home"]).reset_index(drop=True)
    return df


# ------------------------------------------------- what the market thought
def _dc_grid(step: float = 0.025, lo: float = 0.05, hi: float = 4.6, rho: float = -0.05):
    lam = np.arange(lo, hi + 1e-9, step)
    LH, LA = np.meshgrid(lam, lam, indexing="ij")
    lh, la = LH.ravel(), LA.ravel()
    g = np.arange(11)
    ph, pa = poisson.pmf(g[None, :], lh[:, None]), poisson.pmf(g[None, :], la[:, None])
    M = ph[:, :, None] * pa[:, None, :]
    tau = np.ones_like(M)
    tau[:, 0, 0] = 1 - lh * la * rho
    tau[:, 0, 1] = 1 + lh * rho
    tau[:, 1, 0] = 1 + la * rho
    tau[:, 1, 1] = 1 - rho
    M = M * tau
    M /= M.sum(axis=(1, 2), keepdims=True)
    i, j = np.indices((11, 11))
    pH = (M * (i > j)).sum(axis=(1, 2))
    pA = (M * (i < j)).sum(axis=(1, 2))
    pO = (M * ((i + j) > 2)).sum(axis=(1, 2))
    return lh, la, pH, pA, pO


def _logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def market_lambdas(df: pd.DataFrame, prefix: str = "o_", out: str = "mk") -> pd.DataFrame:
    """The market's expected goals per side from de-margined 1X2 (+ over/under
    2.5 when kept). Matches without over/under use a slow league average for
    the total (seen only from earlier matches)."""
    lh, la, pH, pA, pO = _dc_grid()
    P = prefix
    inv = np.stack([1 / df[f"{P}h"], 1 / df[f"{P}d"], 1 / df[f"{P}a"]], axis=1)
    nv = inv / inv.sum(axis=1, keepdims=True)
    ou = np.stack([1 / df[f"{P}o25"], 1 / df[f"{P}u25"]], axis=1)
    nvo = (ou / ou.sum(axis=1, keepdims=True))[:, 0]
    df = df.copy()
    if out == "mk":
        df["nv_h"], df["nv_d"], df["nv_a"], df["nv_o25"] = nv[:, 0], nv[:, 1], nv[:, 2], nvo
    has1, haso = np.isfinite(nv).all(axis=1), np.isfinite(nvo)
    tree3 = cKDTree(np.stack([_logit(pH), _logit(pA), _logit(pO)], axis=1))
    q = np.stack([_logit(nv[:, 0]), _logit(nv[:, 2]), _logit(nvo)], axis=1)
    m3 = has1 & haso
    mk_h, mk_a = np.full(len(df), np.nan), np.full(len(df), np.nan)
    if m3.any():
        _, idx = tree3.query(q[m3])
        mk_h[m3], mk_a[m3] = lh[idx], la[idx]
    # 1X2 only: total goals from the league's earlier matches
    m2 = has1 & ~haso
    if m2.any():
        tot = (df["hg"] + df["ag"]).astype(float)
        prior = tot.groupby(df["league"]).transform(lambda s: s.shift(1).ewm(halflife=300, min_periods=30).mean())
        prior = prior.fillna(2.65).to_numpy()
        tree2 = cKDTree(np.stack([_logit(pH), _logit(pA), 3 * np.log(lh + la)], axis=1))
        _, idx = tree2.query(np.stack([q[m2, 0], q[m2, 1], 3 * np.log(prior[m2])], axis=1))
        mk_h[m2], mk_a[m2] = lh[idx], la[idx]
    df[f"{out}_h"], df[f"{out}_a"] = mk_h, mk_a
    return df


# --------------------------------------------------------------- checks
def check(df: pd.DataFrame) -> dict:
    """There must not be a mistake here: duplicates, impossible scores, team
    names that appear too rarely (a misspelling splits one club in two),
    and coverage per league."""
    rep = {"matches": int(len(df)), "leagues": int(df["league"].nunique()),
           "first": str(df["date"].min().date()), "last": str(df["date"].max().date())}
    dup = df.duplicated(subset=["date", "home", "away"], keep="first")
    rep["duplicates_removed"] = int(dup.sum())
    bad = (df["hg"] > 13) | (df["ag"] > 13) | (df["hg"] < 0) | (df["ag"] < 0) | \
          (df["hg1"] > df["hg"]) | (df["ag1"] > df["ag"])
    rep["impossible_scores_removed"] = int(bad.sum())
    df = df[~dup & ~bad]
    rare = []
    for (lg, s), g in df.groupby(["league", "season"]):
        cnt = pd.concat([g["home"], g["away"]]).value_counts()
        if len(cnt) >= 8:
            med = cnt.median()
            for team, k in cnt.items():
                if k < 0.25 * med:
                    rare.append(f"{lg} {s}: {team} ({k} games, median {int(med)})")
    rep["rare_team_names"] = rare[:200]
    rep["rare_team_names_count"] = len(rare)
    cov = {}
    for lg, g in df.groupby("league"):
        cov[lg] = {"matches": int(len(g)), "from": str(g["date"].min().date()),
                   "with_shots": round(float(g["hst"].notna().mean()), 3),
                   "with_corners": round(float(g["hc"].notna().mean()), 3),
                   "with_cards": round(float(g["hy"].notna().mean()), 3),
                   "with_market": round(float(g["mk_h"].notna().mean()), 3) if "mk_h" in g else 0.0,
                   "closing_odds": round(float(g["odds_src"].astype(str).str.startswith("close").mean()), 3)}
    rep["coverage"] = cov
    return df, rep


def build(refresh_current: bool = True) -> pd.DataFrame:
    df = backfill(refresh_current)
    df = market_lambdas(df)                       # the market at kickoff (closing when kept)
    df = market_lambdas(df, "p_", "mkp")          # the market on the morning (what the Machine sees)
    df, rep = check(df)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(MATCHES, index=False, compression="gzip")
    REPORT.write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: v for k, v in rep.items() if k not in ("coverage", "rare_team_names")}))
    return df


def load() -> pd.DataFrame:
    df = pd.read_csv(MATCHES, parse_dates=["date"], low_memory=False)
    return df


if __name__ == "__main__":
    build(refresh_current="--no-refresh" not in sys.argv)
