"""The detective file: everything around a match, known before kick-off.

    the fixture      the last meetings of these two clubs (any ground), as a third memory,
                     read by the brain like a club's own matches
    runs & records   each club's current runs (unbeaten, winless, scoring, clean sheets,
                     conceding, both teams scoring, 3+ goals; overall and at this kind of
                     ground) and how close each is to the club's own record in our history
    the manager      who is in charge (Transfermarkt), how long, how his teams have done
                     under him here, and his record against tonight's opponent
    the situation    this season's table (points per game, position), rest, games in the
                     last 14 days, a knockout tie

All of it is facts. What any of it means is left to the black box.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd

H2H = 8
RUNS = ["unbeaten", "winless", "scored", "clean", "conceded", "btts", "over", "venue_unbeaten", "venue_winless"]
SIDE = [f"{r}_{k}" for r in RUNS for k in ("now", "rec")] + \
       ["mgr_known", "mgr_games", "mgr_ppg", "mgr_new", "mgr_vs_n", "mgr_vs_ppg",
        "ppg", "pos", "played", "games14"]
NOW = [f"{s}_{x}" for x in ("h", "a") for s in SIDE] + ["h2h_n", "h2h_ground_n", "h2h_days"]


def _runs(team_rows):
    """For one club's matches in date order: its runs going into each match, and its records so far."""
    out = np.zeros((len(team_rows), len(RUNS) * 2), dtype="float32")
    cur = defaultdict(int)
    rec = defaultdict(int)
    for k, (gf, ga, home) in enumerate(team_rows):
        for j, r in enumerate(RUNS):
            out[k, 2 * j] = cur[(r, None)] if not r.startswith("venue") else cur[(r, home)]
            key = (r, None) if not r.startswith("venue") else (r, home)
            out[k, 2 * j + 1] = rec[key]
        if np.isnan(gf):
            continue
        res = {"unbeaten": gf >= ga, "winless": gf <= ga, "scored": gf > 0, "clean": ga == 0, "conceded": ga > 0,
               "btts": gf > 0 and ga > 0, "over": gf + ga >= 3}
        for r, hit in res.items():
            cur[(r, None)] = cur[(r, None)] + 1 if hit else 0
            rec[(r, None)] = max(rec[(r, None)], cur[(r, None)])
        for r, hit in (("venue_unbeaten", gf >= ga), ("venue_winless", gf <= ga)):
            cur[(r, home)] = cur[(r, home)] + 1 if hit else 0
            rec[(r, home)] = max(rec[(r, home)], cur[(r, home)])
    return out


HISTORY = __import__("pathlib").Path(__file__).resolve().parents[2] / "data" / "v1" / "feeds" / "managers_history.csv.gz"


def managers(frame: pd.DataFrame) -> pd.DataFrame | None:
    """Manager names per match side: the packed history (data/v1/feeds/managers_history.csv.gz, from
    Transfermarkt to July 2026), or Transfermarkt itself where its raw files are present."""
    if HISTORY.exists():
        m = pd.read_csv(HISTORY, parse_dates=["date"])
        key = frame[["date", "home", "away"]].reset_index()
        j = key.merge(m, on=["date", "home", "away"], how="left").drop_duplicates("index").set_index("index")
        return j.reindex(frame.index)[["mgr_h", "mgr_a"]].astype(object).where(lambda x: x.notna(), None)
    try:
        from ..v1 import tm
        t = tm.build()
        mapping, _ = tm.map_games(frame[["date", "league", "home", "away", "hg", "ag"]], t["games"])
        g = pd.read_csv(tm.RAW / "games.csv.gz", usecols=["game_id", "home_club_manager_name", "away_club_manager_name"])
        m = mapping.merge(g, on="game_id")
        out = pd.DataFrame(index=frame.index, columns=["mgr_h", "mgr_a"], dtype=object)
        out.loc[m["fd_ix"].to_numpy(), "mgr_h"] = m["home_club_manager_name"].to_numpy()
        out.loc[m["fd_ix"].to_numpy(), "mgr_a"] = m["away_club_manager_name"].to_numpy()
        return out
    except Exception as exc:
        print("managers unavailable:", repr(exc))
        return None


def build(frame: pd.DataFrame, step: np.ndarray, mgr: pd.DataFrame | None = None, live_mgr: dict | None = None) -> dict:
    """frame: matches sorted by date (feed.build's frame); step: the per-(match, side) rows feed.build made.
    Returns now-features [M, len(NOW)] and the fixture memory [M, H2H, step width + 2]."""
    M = len(frame)
    date = frame["date"].to_numpy("datetime64[D]")
    hg, ag = frame["hg"].to_numpy(float), frame["ag"].to_numpy(float)
    home, away = frame["home"].to_numpy(), frame["away"].to_numpy()
    season = frame["season"].to_numpy() if "season" in frame else np.zeros(M)
    league = frame["league"].to_numpy()
    side = {s: np.zeros((M, len(SIDE)), dtype="float32") for s in ("h", "a")}

    # every club's own life, in order
    life = defaultdict(list)                       # team -> [(match, 'h'/'a')]
    for i in range(M):
        life[home[i]].append((i, "h"))
        life[away[i]].append((i, "a"))
    mgr_h = mgr["mgr_h"].to_numpy() if mgr is not None else np.full(M, None)
    mgr_a = mgr["mgr_a"].to_numpy() if mgr is not None else np.full(M, None)
    live_mgr = live_mgr or {}
    for team, rows in life.items():
        seq = [((hg[i] if s == "h" else ag[i]), (ag[i] if s == "h" else hg[i]), s == "h") for i, s in rows]
        R = _runs(seq)
        # the manager: games and points under him with this club, and against each opponent, so far
        cur_m, m_games, m_pts, vs = None, 0, 0.0, defaultdict(lambda: [0, 0.0])
        last_m = None
        played14 = []
        for k, (i, s) in enumerate(rows):
            S = side[s]
            S[i, :len(RUNS) * 2] = np.log1p(R[k]) / 3
            name = (mgr_h[i] if s == "h" else mgr_a[i])
            if (name is None or (isinstance(name, float) and np.isnan(name))) and np.isnan(hg[i]):
                name = live_mgr.get(team, last_m)          # tonight: the latest manager we know of
            known = isinstance(name, str) and bool(name)
            if known and name != cur_m:
                cur_m, m_games, m_pts, vs = name, 0, 0.0, defaultdict(lambda: [0, 0.0])
            opp = away[i] if s == "h" else home[i]
            base = len(RUNS) * 2
            S[i, base:base + 6] = [float(known), np.log1p(m_games) / 5, (m_pts / m_games / 3) if m_games else 0.45,
                                   float(known and m_games < 6), np.log1p(vs[opp][0]) / 3,
                                   (vs[opp][1] / vs[opp][0] / 3) if vs[opp][0] else 0.45]
            # rest and congestion
            played14 = [d for d in played14 if (date[i] - d).astype(int) <= 14]
            S[i, base + 9] = len(played14) / 5
            if not np.isnan(hg[i]):
                gf, ga = (hg[i], ag[i]) if s == "h" else (ag[i], hg[i])
                pts = 3.0 if gf > ga else 1.0 if gf == ga else 0.0
                if known:
                    m_games += 1
                    m_pts += pts
                    vs[opp][0] += 1
                    vs[opp][1] += pts
                    last_m = name
                played14.append(date[i])

    # this season's table, point in time (only games before the day count)
    for (lg, se), idx in pd.Series(np.arange(M)).groupby([league, season]).groups.items():
        idx = np.asarray(idx)
        pts, n = defaultdict(float), defaultdict(int)
        days = date[idx]
        for d in np.unique(days):
            today = idx[days == d]
            ppg = {t: pts[t] / n[t] for t in n if n[t]}
            order = sorted(ppg, key=lambda t: -ppg[t])
            pos = {t: r for r, t in enumerate(order)}
            size = max(len(order), 1)
            for i in today:
                for s, t in (("h", home[i]), ("a", away[i])):
                    base = len(RUNS) * 2
                    side[s][i, base + 6] = ppg.get(t, 1.35) / 3
                    side[s][i, base + 7] = pos[t] / size if t in pos else 0.5
                    side[s][i, base + 8] = np.log1p(n[t]) / 4
            for i in today:
                if np.isnan(hg[i]):
                    continue
                for t, gf, ga in ((home[i], hg[i], ag[i]), (away[i], ag[i], hg[i])):
                    pts[t] += 3 if gf > ga else 1 if gf == ga else 0
                    n[t] += 1

    # the fixture's own memory: these two clubs' last meetings, from tonight's home club's side
    pair = defaultdict(list)
    width = step.shape[1]
    fx = np.zeros((M, H2H, width + 2), dtype="float32")
    extra = np.zeros((M, 3), dtype="float32")
    for i in range(M):
        key = tuple(sorted((home[i], away[i])))
        past = [p for p in pair[key] if date[p] < date[i]][-H2H:]
        for k, p in enumerate(past):
            row = step[p] if home[p] == home[i] else step[p + M]      # the meeting as tonight's home club lived it
            pos = H2H - len(past) + k
            fx[i, pos, :width] = row
            fx[i, pos, width] = np.log1p((date[i] - date[p]).astype(int)) / 7
            fx[i, pos, width + 1] = 1.0
        extra[i] = [len(past) / H2H, sum(1 for p in past if home[p] == home[i]) / H2H,
                    np.log1p((date[i] - date[past[-1]]).astype(int)) / 7 if past else 1.0]
        pair[key].append(i)
    now = np.concatenate([side["h"], side["a"], extra], 1)
    return {"now": now, "fixture": fx}
