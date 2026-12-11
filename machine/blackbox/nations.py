"""National teams (Admin, 9 Dec 2026: internationals in the breaks): their own history and their own brain.

The history: every international since 1872 (github.com/martj42/international_results, CC0), refreshed each
night. It has scores and goal times, not corners or cards: a national team's calls are goal calls only.

Each match is filed under a kind of competition, home or neutral ground, so the brain learns that a
friendly is not a qualifier and a World Cup is neither:

    INTF friendlies   INTQ qualifiers   INTN Nations Leagues   INTT the tournaments themselves   (+N: neutral)

    python -m machine.blackbox.nations refresh        # the night run: the latest results from GitHub
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "data" / "v1" / "nations"
RESULTS, SCORERS = DIR / "results.csv.gz", DIR / "goalscorers.csv.gz"
REPO = "https://github.com/martj42/international_results.git"
SINCE = "1994-01-01"
# what ESPN calls them -> the history's name (only where they differ)
ALIAS = {"USA": "United States", "Korea Republic": "South Korea", "South Korea": "South Korea", "IR Iran": "Iran",
         "Czechia": "Czech Republic", "Türkiye": "Turkey", "Turkiye": "Turkey", "Côte d'Ivoire": "Ivory Coast",
         "Cote d'Ivoire": "Ivory Coast", "Republic of Ireland": "Republic of Ireland", "Ireland": "Republic of Ireland",
         "Bosnia-Herzegovina": "Bosnia and Herzegovina", "North Macedonia": "North Macedonia",
         "Cape Verde Islands": "Cape Verde", "Cabo Verde": "Cape Verde", "China PR": "China", "Korea DPR": "North Korea",
         "Congo DR": "DR Congo", "DR Congo": "DR Congo", "Curacao": "Curaçao", "Kyrgyz Republic": "Kyrgyzstan",
         "Chinese Taipei": "Taiwan", "St. Kitts and Nevis": "Saint Kitts and Nevis", "St. Lucia": "Saint Lucia",
         "St. Martin": "Saint Martin", "St. Vincent and the Grenadines": "Saint Vincent and the Grenadines"}


def refresh() -> int:
    """The latest results from GitHub (the night run); returns how many matches the history now holds."""
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["git", "clone", "-q", "--depth", "1", REPO, tmp + "/r"], check=True, timeout=120)
        r = pd.read_csv(tmp + "/r/results.csv")
        g = pd.read_csv(tmp + "/r/goalscorers.csv")
    if len(r) < 45000:                       # a broken download never replaces a good history
        raise RuntimeError(f"only {len(r)} results downloaded")
    DIR.mkdir(parents=True, exist_ok=True)
    r.to_csv(RESULTS, index=False)
    g.to_csv(SCORERS, index=False)
    return len(r)


def kind(tournament: str) -> str:
    t = (tournament or "").lower()
    if t == "friendly":
        return "INTF"
    if "qualification" in t:
        return "INTQ"
    if "nations league" in t:
        return "INTN"
    return "INTT"


def frame(since: str = SINCE) -> pd.DataFrame:
    """Every international since `since`, as the brain's feed reads a league (date, home, away, hg, ag, hg1, ag1,
    league, knockout)."""
    r = pd.read_csv(RESULTS, parse_dates=["date"])
    r = r[(r["date"] >= since) & r["home_score"].notna()].copy()
    r["league"] = r["tournament"].map(kind) + np.where(r["neutral"].astype(str).str.upper() == "TRUE", "N", "")
    r["knockout"] = (r["league"].str[:4] == "INTT").astype(float)
    out = r.rename(columns={"home_team": "home", "away_team": "away", "home_score": "hg", "away_score": "ag"})
    out = out[["date", "home", "away", "hg", "ag", "league", "knockout", "tournament"]].reset_index(drop=True)
    # half-time scores where the goal times are complete (every goal has a minute)
    try:
        g = pd.read_csv(SCORERS, parse_dates=["date"])
        g = g[g["date"] >= since]
        g["first"] = pd.to_numeric(g["minute"], errors="coerce") <= 45
        key = ["date", "home_team", "away_team"]
        g["is_home"] = g["team"] == g["home_team"]
        agg = g.groupby(key).agg(n=("team", "size"), timed=("minute", lambda m: pd.to_numeric(m, errors="coerce").notna().sum()),
                                 hg1=("first", lambda s: int((s & g.loc[s.index, "is_home"]).sum())),
                                 ag1=("first", lambda s: int((s & ~g.loc[s.index, "is_home"]).sum()))).reset_index()
        agg = agg.rename(columns={"home_team": "home", "away_team": "away"})
        out = out.merge(agg, on=["date", "home", "away"], how="left")
        full = (out["n"] == out["hg"] + out["ag"]) & (out["timed"] == out["n"])
        nil = (out["hg"] + out["ag"]) == 0
        out.loc[nil, ["hg1", "ag1"]] = 0
        out.loc[~(full | nil), ["hg1", "ag1"]] = np.nan
        out = out.drop(columns=["n", "timed"])
    except Exception as exc:
        print("goal times unavailable:", repr(exc))
        out["hg1"], out["ag1"] = np.nan, np.nan
    for c in ("hs", "as_", "hst", "ast", "hc", "ac", "hy", "ay", "hr", "ar"):   # not kept for national teams
        out[c] = np.nan
    out["season"] = out["date"].dt.year
    return out


def name(espn_name: str) -> str:
    return ALIAS.get(espn_name, espn_name)


# ------------------------------------------------------------------ its brain: taught on every international since 1994
SEEDS = (7, 11)


def mind_path(seed: int) -> Path:
    return ROOT / "data" / "v1" / "blackbox" / f"nat-mind-{seed}.pt"


def retrain(epochs: int = 20, judge_days: int = 120, force: bool = False) -> dict:
    """The national brain's daily duel (every morning, .github/workflows/upgrade.yml): a challenger taught on
    everything but the last `judge_days` days, judged on those against the brain in charge; it takes over only
    if it reads them better (the clubs' rule). With too few internationals in that time, no duel. Blind test: machine/evidence/nations_blind.py."""
    import json
    import torch
    from . import context as CX
    from . import feed as FD
    from . import live2 as L2
    from . import train2 as TR
    torch.set_num_threads(2)
    f = frame()
    D = FD.build(f)
    K = CX.build(D["frame"], D["step"], None)
    D.update(ctx=K["now"], fixture=K["fixture"])
    ids = L2.market_ids()
    Y, OK = L2._labels(D["frame"], ids)
    L = {"Y": Y, "OK": OK}
    when = D["frame"]["date"].to_numpy("datetime64[D]")
    end = when[D["scored"]].max()
    judge = np.where(D["scored"] & (when > end - np.timedelta64(judge_days, "D")))[0]
    pool = np.where(D["scored"] & (when <= end - np.timedelta64(judge_days, "D")))[0]
    last = pool[when[pool] >= when[pool].max() - np.timedelta64(365, "D")]
    stop = np.random.default_rng(0).choice(last, len(last) // 10, replace=False)
    tr = np.setdiff1d(pool, stop)
    ok_, y_ = OK[D["scored"]].astype(bool), Y[D["scored"]].astype(bool)
    normal = ((y_ & ok_).sum(0) / np.maximum(ok_.sum(0), 1)).astype(float)
    known = ok_.any(0)
    n_now = D["now"].shape[1] + D["ctx"].shape[1]

    def loss(ms):
        if not ms:
            return float("inf")
        P = np.clip(np.mean([TR.predict(m, D, L, judge)[0] for m in ms], 0), 1e-6, 1 - 1e-6)
        y, o = L["Y"][judge].astype(float), L["OK"][judge].astype(bool)
        return float(-np.mean((y * np.log(P) + (1 - y) * np.log(1 - P))[o]))

    new = [TR.fit(D, L, tr, stop, epochs=epochs, seed=s, log=lambda x: print(x, flush=True))[0] for s in SEEDS]
    cur, meta = L2.minds("nat")
    same = meta is not None and meta.get("ids") == ids and meta.get("leagues") == D["leagues"]
    l_new, l_cur = loss(new), (loss(cur) if same else float("inf"))
    cur_ok = bool(cur) and same
    if len(judge) < 100 and cur_ok and not force:      # too few internationals to judge: the brain stays
        adopt = False
    else:
        adopt = force or (bool(np.isfinite(l_new)) and l_new < l_cur)
    if adopt:
        for s, m in zip(SEEDS, new):
            torch.save({"state": m.state_dict(), "leagues": D["leagues"], "ids": ids, "n_now": n_now,
                        "normal": dict(zip(ids, normal.tolist())), "answerable": [i for i, k in zip(ids, known) if k],
                        "trained_until": str(end - np.timedelta64(judge_days, "D"))}, mind_path(s))
        L2._M.pop("nat", None)
    log_p = ROOT / "data" / "v1" / "blackbox" / "versions_nat.json"
    log = json.loads(log_p.read_text()) if log_p.exists() else []
    entry = {"date": str(np.datetime64("today")), "challenger_loss": round(l_new, 5),
             "current_loss": round(l_cur, 5) if np.isfinite(l_cur) else None, "judged_on": int(len(judge)),
             "adopted": bool(adopt)}
    log.append(entry)
    log_p.write_text(json.dumps(log, indent=1))
    return entry


if __name__ == "__main__":
    if sys.argv[1:2] == ["refresh"]:
        print("internationals:", refresh(), "matches")
    elif sys.argv[1:2] == ["retrain"]:
        print(retrain())
