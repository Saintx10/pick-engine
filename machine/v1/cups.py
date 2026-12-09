"""Cups and European club competitions: learned, and silent until proven.

History comes from Transfermarkt's public dataset (games and their events):
every Champions League, Europa League, Conference League and domestic cup
game whose two clubs the Machine already knows from league football.

    the score        the score after 90 minutes, rebuilt from the goal
                     minutes (betting markets settle at 90 minutes; extra
                     time and penalties are left out). Games whose goal
                     events don't add up to the final score are dropped.
    first half       goals in minutes 1-45 (stoppage time counts as 45)
    cards            yellow, second yellow and red cards in the 90 minutes
    corners, shots   not kept for cups: left empty, never guessed

What the model is told on top of a league match: which kind of competition
(league 0, domestic cup 1, Europe 2), whether it is a knockout tie, each
club's division, and how strong each club's league is (the average Elo of
its league, which European results tie together across countries).

A competition only speaks once the whole picking process, replayed blind on
its own past matches, proves itself there (selection.py). Until then its
matches are studied and graded, never picked.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from . import tm

# Transfermarkt id -> (the Machine's code, kind, home leagues of its clubs or None for Europe)
CUPS = {
    "CL": ("UCL", 2, None), "EL": ("UEL", 2, None), "UCOL": ("UECL", 2, None),
    "FAC": ("FAC", 1, ["E0", "E1", "E2", "E3", "EC"]), "CGB": ("EFLC", 1, ["E0", "E1", "E2", "E3"]),
    "CDR": ("CDR", 1, ["SP1", "SP2"]), "CIT": ("CIT", 1, ["I1", "I2"]), "DFB": ("DFB", 1, ["D1", "D2"]),
    "SFA": ("SFA", 1, ["SC0", "SC1"]), "NLP": ("KNVB", 1, ["N1"]),
}
CODES = {v[0]: v for v in CUPS.values()}
KIND = {code: kind for code, (_, kind, _) in CODES.items()}
HOME = {code: lgs for code, (_, _, lgs) in CODES.items()}
NAMES = {"UCL": "UEFA Champions League", "UEL": "UEFA Europa League", "UECL": "UEFA Conference League",
         "FAC": "FA Cup", "EFLC": "EFL Cup", "CDR": "Copa del Rey", "CIT": "Coppa Italia", "DFB": "DFB-Pokal",
         "SFA": "Scottish Cup", "KNVB": "KNVB Beker"}
# live feeds: API-Football-style league id -> (code, ESPN slug)
LIVE = {2: ("UCL", "uefa.champions"), 3: ("UEL", "uefa.europa"), 848: ("UECL", "uefa.europa.conf"),
        45: ("FAC", "eng.fa"), 48: ("EFLC", "eng.league_cup"), 143: ("CDR", "esp.copa_del_rey"),
        137: ("CIT", "ita.coppa_italia"), 81: ("DFB", "ger.dfb_pokal"), 181: ("SFA", "sco.tennents"),
        90: ("KNVB", "ned.cup")}
CODE_OF = {lid: code for lid, (code, _) in LIVE.items()}
GROUP_WORDS = ("group", "league phase", "league stage", "matchday", "spieltag")


def knockout(round_name: str | None) -> int:
    r = re.sub(r"[-_]", " ", str(round_name or "").lower())
    return 0 if any(w in r for w in GROUP_WORDS) else 1


def _clubs(fd: pd.DataFrame, club: dict, games: pd.DataFrame) -> dict:
    """Transfermarkt club id -> football-data name: the league mapping first,
    then (for lower-division clubs only seen in cups) the closest name among
    the clubs of that country's leagues."""
    out = dict(club)
    pool = {}
    for code, (_, _, lgs) in CODES.items():
        if lgs:
            pool[code] = sorted(set(fd.loc[fd["league"].isin(lgs), "home"]))
    known_names = set(out.values())
    for tmid, (code, _, lgs) in CUPS.items():
        if not lgs:
            continue
        g = games[games["competition_id"] == tmid]
        for cid, name in pd.concat([g[["home_club_id", "home_club_name"]].set_axis(["id", "n"], axis=1),
                                    g[["away_club_id", "away_club_name"]].set_axis(["id", "n"], axis=1)]).drop_duplicates("id").itertuples(index=False):
            if cid in out or not isinstance(name, str):
                continue
            best, s = None, 0.0
            for cand in pool[code]:
                v = tm._sim(name, cand)
                if v > s:
                    best, s = cand, v
            if best and s >= 0.85 and best not in known_names:
                out[cid] = best
    return out


def rows(games: pd.DataFrame, events: pd.DataFrame, club: dict, fd: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """-> (matches shaped like football-data rows, with game_id; mapping game_id -> row)."""
    names = _clubs(fd, club, games)
    g = games[games["competition_id"].isin(CUPS)].copy()
    g["date"] = pd.to_datetime(g["date"])
    g = g[g["date"] >= pd.Timestamp("2012-07-01")]
    g["home"], g["away"] = g["home_club_id"].map(names), g["away_club_id"].map(names)
    g = g.dropna(subset=["home", "away"])
    ev = events[events["game_id"].isin(g["game_id"])]
    last = ev.groupby("game_id")["minute"].max()
    goals = ev[ev["type"] == "Goals"]
    cards = ev[(ev["type"] == "Cards") & (ev["minute"] <= 90)]
    kind = cards["description"].str.extract(r"(Second yellow|Yellow|Red)", expand=False)
    out = []
    by_goal = {k: v for k, v in goals.groupby("game_id")}
    by_card = {k: (v, kind.loc[v.index]) for k, v in cards.groupby("game_id")}
    for r in g.itertuples():
        gl = by_goal.get(r.game_id)
        n_ev = 0 if gl is None else len(gl)
        if n_ev != r.home_club_goals + r.away_club_goals:
            continue                                  # the goal minutes don't add up: not trusted
        if r.game_id not in last.index:
            continue
        g90 = gl[gl["minute"] <= 90] if gl is not None else None
        side = lambda df_, cid: int((df_["club_id"] == cid).sum()) if df_ is not None else 0
        hg, ag = side(g90, r.home_club_id), side(g90, r.away_club_id)
        h1 = gl[gl["minute"] <= 45] if gl is not None else None
        hg1, ag1 = side(h1, r.home_club_id), side(h1, r.away_club_id)
        c, k = by_card.get(r.game_id, (None, None))
        cnt = lambda cid, what: int(((c["club_id"] == cid) & k.isin(what)).sum()) if c is not None else 0
        hy, ay = cnt(r.home_club_id, ["Yellow", "Second yellow"]), cnt(r.away_club_id, ["Yellow", "Second yellow"])
        hr, ar = cnt(r.home_club_id, ["Red", "Second yellow"]), cnt(r.away_club_id, ["Red", "Second yellow"])
        code = CUPS[r.competition_id][0]
        out.append({"league": code, "home": r.home, "away": r.away, "date": r.date, "season": int(r.season),
                    "hg": hg, "ag": ag, "hg1": hg1, "ag1": ag1, "hy": hy, "ay": ay, "hr": hr, "ar": ar,
                    "knockout": knockout(r.round), "game_id": r.game_id})
    C = pd.DataFrame(out)
    # a team can't play itself (two lower-division clubs matched to one name)
    C = C[C["home"] != C["away"]].sort_values("date", kind="stable").reset_index(drop=True)
    return C


def features(R, home: str, away: str, code: str, season, day: pd.Timestamp, ko: int) -> dict:
    """Pre-kickoff features of a cup tie: each side read in its own league."""
    from ..brain import ratings as RT
    lh, la = R.league_of.get(home), R.league_of.get(away)
    fh = R.features(home, away, lh or "__none__", R.season_of.get(home, season), day)
    fa = R.features(home, away, la or "__none__", R.season_of.get(away, season), day)
    f = {k: (fa.get(k) if k.endswith("_a") else fh.get(k)) for k in set(fh) | set(fa)}
    f.update(comp_kind=KIND.get(code, 1), knockout=ko, tier_h=RT.TIER.get(lh, 1), tier_a=RT.TIER.get(la, 1),
             lgelo_gap=league_elo(R, lh, day) - league_elo(R, la, day))
    return f


_LE: dict = {}


def league_elo(R, lg: str | None, day=None) -> float:
    """The average Elo of a league's clubs (what ties leagues together is Europe)."""
    if not lg:
        return 1500.0
    key = (id(R), lg, day)
    if key not in _LE:
        if len(_LE) > 20000:
            _LE.clear()
        v = [R.elo[t] for t, l in R.league_of.items() if l == lg]
        _LE[key] = float(np.mean(v)) if v else 1500.0
    return _LE[key]


def update(R, r) -> None:
    """What a cup result teaches: Elo (and so the strength of leagues) and
    tiredness. League tables, form and the per-league ratings stay league-only."""
    import math
    h, a, hg, ag, day = r.home, r.away, int(r.hg), int(r.ag), r.date
    exp_h = 1 / (1 + 10 ** ((R.elo[a] - R.elo[h] - 60) / 400))
    res = 1.0 if hg > ag else 0.5 if hg == ag else 0.0
    k = 20 * (1 + math.log1p(abs(hg - ag)))
    R.elo[h] += k * (res - exp_h)
    R.elo[a] -= k * (res - exp_h)
    R.dates[h].append(day)
    R.dates[a].append(day)


ROWS = Path(__file__).resolve().parents[2] / "data" / "v1" / "cup_rows.csv.gz"


def save_rows(C: pd.DataFrame) -> None:
    keep = ["league", "home", "away", "date", "season", "hg", "ag", "hg1", "ag1", "hy", "ay", "hr", "ar", "knockout"]
    C[[k for k in keep if k in C]].to_csv(ROWS, index=False, compression="gzip")


def with_cups(df: pd.DataFrame) -> pd.DataFrame:
    """League history plus the saved cup and European matches, in date order
    (exactly what the models were trained on), for the nightly team picture."""
    from ..brain import ratings as RT
    from ..feeds import leagues as LG
    base = set(df["home"]) | set(df["away"])               # the league history's own names: the canonical ones
    if not _LG:
        last = pd.concat([df[["home", "league", "date"]].rename(columns={"home": "t"}),
                          df[["away", "league", "date"]].rename(columns={"away": "t"})]).sort_values("date")
        _LG.update(last.groupby("t")["league"].last().to_dict())
    df = _one_name(LG.top_up(df), base)      # this week's league results from ESPN until football-data posts them
    if not ROWS.exists():
        return df
    C = pd.read_csv(ROWS, parse_dates=["date"])
    live = ROWS.with_name("cup_rows_live.csv.gz")          # this season's cups from ESPN (machine/feeds/cups.py)
    if live.exists():
        L = pd.read_csv(live, parse_dates=["date"])
        L = L[L["date"] > C["date"].max()][list(C.columns.intersection(L.columns))]
        C = pd.concat([C, L], ignore_index=True)
    C = RT._cards(C)
    C = _one_name(C, base)
    out = pd.concat([df.assign(knockout=0), C], ignore_index=True)
    return out.sort_values("date", kind="stable").reset_index(drop=True)


_ONE: dict = {}
_LG: dict = {}


def _LEAGUE_OF(base: set) -> dict:
    """club -> its latest league in the league history (filled once by with_cups)."""
    return _LG


def _one_name(rows: pd.DataFrame, base: set) -> pd.DataFrame:
    """One club, one name (9 Dec 2026): cup and European rows came with ESPN's spelling, so 'FC Nordsjælland'
    and 'Nordsjaelland', 'Heart of Midlothian' and 'Hearts' were two clubs, each with half a memory. Every
    name the league history doesn't know is mapped to its league name by the careful matcher, if it surely is one."""
    from ..teams import match
    names = (set(rows["home"]) | set(rows["away"])) - base
    todo = [n for n in names if n not in _ONE and isinstance(n, str)]
    if todo:
        pool = sorted(base)
        for n in todo:
            _ONE[n] = match(n, pool, strict=True, prefix=False)     # renaming history: no shortening
    # a domestic cup's club must be a club of that country's leagues
    country = {}
    if "league" in rows:
        for side in ("home", "away"):
            for n, lg in zip(rows[side], rows["league"]):
                if n in names and HOME.get(lg):
                    country.setdefault(n, set()).update(HOME[lg])
    lg_of = _LEAGUE_OF(base)
    ren = {n: _ONE[n] for n in names if _ONE.get(n) and _ONE[n] != n
           and (n not in country or lg_of.get(_ONE[n]) in country[n])}
    if not ren:
        return rows
    return rows.assign(home=rows["home"].replace(ren), away=rows["away"].replace(ren))
