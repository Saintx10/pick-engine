"""The newest league results from ESPN (free), until football-data.co.uk posts its own.

football-data.co.uk is the deep record (odds, shots, corners) but posts a weekend's
results only on Monday or Tuesday, so the Machine's picture of every team ran a few
days behind. Every night this reads ESPN's scoreboards for the leagues the Machine
follows and keeps the finished matches football-data does not have yet in
data/v1/league_rows_live.csv.gz (score, half-time score, cards; no odds or shots).

They only top up the nightly team picture and the live state (v1/cups.with_cups),
the same path the ESPN cup results take; the history the brains train and are graded
on stays football-data's. As soon as football-data has a match, its row wins and the
ESPN row is ignored.

A club is only named when it is sure: first from matches both sources already have
(same day, same score), then from the conservative name matcher, and always only
among the clubs of that league this season. A match with a club it can't place is
left out rather than guessed.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from . import cups as CUPS

ROOT = Path(__file__).resolve().parents[2]
LIVE_ROWS = ROOT / "data" / "v1" / "league_rows_live.csv.gz"
# football-data code -> ESPN league, and the local hours from UTC (football-data dates are local)
SLUGS = {"E0": ("eng.1", 0), "E1": ("eng.2", 0), "E2": ("eng.3", 0), "E3": ("eng.4", 0), "EC": ("eng.5", 0),
         "SC0": ("sco.1", 0), "SC1": ("sco.2", 0), "D1": ("ger.1", 1), "D2": ("ger.2", 1), "I1": ("ita.1", 1),
         "I2": ("ita.2", 1), "SP1": ("esp.1", 1), "SP2": ("esp.2", 1), "F1": ("fra.1", 1), "F2": ("fra.2", 1),
         "N1": ("ned.1", 1), "B1": ("bel.1", 1), "P1": ("por.1", 0), "T1": ("tur.1", 3), "G1": ("gre.1", 2),
         "USA": ("usa.1", -5), "AUT": ("aut.1", 1), "DNK": ("den.1", 1), "NOR": ("nor.1", 1), "SWE": ("swe.1", 1),
         "ARG": ("arg.1", -3), "BRA": ("bra.1", -3), "JPN": ("jpn.1", 9), "MEX": ("mex.1", -6), "IRL": ("irl.1", 0),
         "FIN": ("fin.1", 2), "CHN": ("chn.1", 8)}
# Romania (ROU) and Switzerland (SWZ): ESPN lists the leagues but no matches (8 Dec 2026)
# ESPN spellings the matcher rightly won't guess (checked against football-data, 8 Dec 2026)
ALIAS = {
    ('ARG', 'Argentinos Juniors'): 'Argentinos Jrs',
    ('ARG', 'Independiente Rivadavia'): 'Ind. Rivadavia',
    ('ARG', "Newell's Old Boys"): 'Newells Old Boys',
    ('ARG', 'Gimnasia La Plata'): 'Gimnasia L.P.',
    ('AUT', 'Austria Lustenau'): 'A. Lustenau',
    ('B1', 'OH Leuven'): 'Oud-Heverlee Leuven',
    ('B1', 'Sint-Truidense'): 'St Truiden',
    ('B1', 'Cercle Brugge KSV'): 'Cercle Brugge',
    ('D2', 'Karlsruher SC'): 'Karlsruhe',
    ('DNK', 'AGF'): 'Aarhus',
    ('DNK', 'Brøndby IF'): 'Brondby',
    ('DNK', 'F.C. København'): 'FC Copenhagen',
    ('DNK', 'FC Nordsjælland'): 'Nordsjaelland',
    ('DNK', 'Sønderjyske Fodbold'): 'Sonderjyske',
    ('E1', 'Queens Park Rangers'): 'QPR',
    ('E1', 'West Bromwich Albion'): 'West Brom',
    ('E2', 'Peterborough United'): 'Peterboro',
    ('E2', 'Sheffield Wednesday'): 'Sheffield Weds',
    ('E3', 'Bristol Rovers'): 'Bristol Rvs',
    ('EC', 'Boston United'): 'Boston Utd',
    ('F2', 'Saint-Étienne'): 'St Etienne',
    ('F2', 'AS Nancy Lorraine'): 'Nancy',
    ('G1', 'Asteras Tripoli'): 'Asteras Tripolis',
    ('G1', 'Levadiakos'): 'Levadeiakos',
    ('JPN', 'Tokyo Verdy 1969'): 'Verdy',
    ('JPN', 'Urawa Red Diamonds'): 'Urawa Reds',
    ('MEX', 'Atlético de San Luis'): 'Atl. San Luis',
    ('N1', 'Fortuna Sittard'): 'For Sittard',
    ('NOR', 'Hamarkameratene'): 'HamKam',
    ('SC0', 'Heart of Midlothian'): 'Hearts',
    ('SC1', 'Inverness Caledonian Thistle'): 'Inverness C',
    ('SC1', "Queen's Park"): 'Queens Park',
    ('SC1', 'Raith Rovers'): 'Raith Rvs',
    ('SC1', 'Greenock Morton'): 'Morton',
    ('SP1', 'Deportivo'): 'La Coruna',
    ('SP1', 'Espanyol'): 'Espanol',
    ('SP2', 'RC Celta Fortuna'): 'Celta B',
    ('SP2', 'Real Sociedad II'): 'Sociedad B',
    ('SP2', 'Sporting Gijón'): 'Sp Gijon',
    ('SWE', 'Halmstads BK'): 'Halmstad',
    ('T1', 'Amed SFK'): 'Amedspor',
    ('T1', 'Erzurum BB'): 'Erzurumspor',
    ('T1', 'Goztepe'): 'Goztep',
    ('USA', 'LAFC'): 'Los Angeles FC',
}
LOOKBACK = 14           # days read each night (football-data is never further behind than this)
KEEP = 45                # days of ESPN rows kept in the file
SAME = 3                 # a pair met within this many days in both sources is the same match


def _day(slug: str, d: date) -> list[dict]:
    s = d.strftime("%Y%m%d")
    try:
        return CUPS._get(CUPS.SB.format(slug=slug, a=s, b=s).replace(f"{s}-{s}", s)).get("events", [])
    except Exception as exc:
        print("leagues", slug, s, repr(exc)[:80])
        return []


def fetch(since: date, until: date, leagues: dict | None = None) -> pd.DataFrame:
    """Every finished match in these leagues between the two days, day by day
    (ESPN refuses a date range for leagues). Scores and cards worked out as for the cups."""
    out = []
    for code, (slug, tz) in (leagues or SLUGS).items():
        d, seen = since - timedelta(days=1), set()     # a late kickoff is the next day in UTC
        while d <= until + timedelta(days=1):
            for ev in _day(slug, d):
                if ev.get("id") in seen:
                    continue
                seen.add(ev.get("id"))
                r = CUPS._event(code, ev)
                if not r:
                    continue
                r["date"] = (pd.Timestamp(ev["date"]).tz_convert(None) + pd.Timedelta(hours=tz)).normalize()
                if since <= r["date"].date() <= until:
                    r.pop("knockout", None)
                    out.append(r)
            d += timedelta(days=1)
    return pd.DataFrame(out)


def _names(new: pd.DataFrame, hist: pd.DataFrame) -> dict[tuple[str, str], str]:
    """(league, ESPN name) -> football-data name, only among that league's clubs this season."""
    from ..elo import resolve_all
    out = {}
    for lg, g in new.groupby("league"):
        h = hist[hist["league"] == lg]
        if h.empty:
            continue
        h = h[h["season"] == h["season"].max()]
        clubs = sorted(set(h["home"]) | set(h["away"]))
        # 1. matches both sources have: same local day (+-1), same score, one candidate only
        votes = defaultdict(Counter)
        for r in g.itertuples():
            m = h[(abs((h["date"] - r.date).dt.days) <= 1) & (h["hg"] == r.hg) & (h["ag"] == r.ag)]
            if len(m) == 1:
                votes[r.home_espn][m["home"].iloc[0]] += 1
                votes[r.away_espn][m["away"].iloc[0]] += 1
        taken = {en: fd for (l, en), fd in ALIAS.items() if l == lg and fd in clubs}
        for en, c in votes.items():
            if en in taken:
                continue
            (best, n), *rest = c.most_common() + [(None, 0)]
            if best and n >= 2 * rest[0][1] and best not in taken.values():
                taken[en] = best
        # 2. the rest by name, conservatively, among the clubs not already placed
        left = {n: 1 for n in set(g["home_espn"]) | set(g["away_espn"]) if n not in taken}
        free = [c for c in clubs if c not in taken.values()]
        for en, fd in (resolve_all(left, free) if left and free else {}).items():
            if fd in free:
                taken[en] = fd
        out.update({(lg, en): fd for en, fd in taken.items()})
    return out


def _fd_only(hist: pd.DataFrame) -> pd.DataFrame:
    return hist[hist["src"] != "espn"] if "src" in hist else hist


def update(hist: pd.DataFrame | None = None, today: date | None = None) -> dict:
    """Read the last LOOKBACK days from ESPN and keep what football-data doesn't have yet."""
    if hist is None:
        from ..brain import data as D
        hist = D.load()
    hist = _fd_only(hist)
    today = today or date.today()
    since, until = today - timedelta(days=LOOKBACK), today
    leagues = {lg: v for lg, v in SLUGS.items() if lg in set(hist["league"])}
    new = fetch(since, until, leagues)
    old = pd.read_csv(LIVE_ROWS, parse_dates=["date"]) if LIVE_ROWS.exists() else pd.DataFrame()
    if new.empty:
        unplaced = 0
    else:
        to = _names(new, hist)
        new["home"] = [to.get((lg, n)) for lg, n in zip(new["league"], new["home_espn"])]
        new["away"] = [to.get((lg, n)) for lg, n in zip(new["league"], new["away_espn"])]
        ok = new["home"].notna() & new["away"].notna() & (new["home"] != new["away"])
        unplaced = int((~ok).sum())
        for r in new[~ok].itertuples():
            print("leagues: can't place", r.league, r.home_espn, "v", r.away_espn)
        new = new[ok].copy()
        season = hist.groupby("league")["season"].max()
        new["season"] = new["league"].map(season).astype(int)
        new["espn_id"] = new["espn_id"].astype(str)
    if not old.empty:
        old["espn_id"] = old["espn_id"].astype(str)
    allr = pd.concat([old, new], ignore_index=True)
    if not allr.empty:
        allr = allr.drop_duplicates(subset=["espn_id"], keep="last")
        allr = allr[allr["date"] >= pd.Timestamp(today - timedelta(days=KEEP))].sort_values("date", kind="stable")
    LIVE_ROWS.parent.mkdir(parents=True, exist_ok=True)
    allr.to_csv(LIVE_ROWS, index=False, compression="gzip")
    waiting = missing(hist, allr)
    return {"read": int(len(new)), "unplaced": unplaced, "kept": int(len(allr)), "waiting": int(len(waiting)),
            "latest": None if waiting.empty else str(waiting["date"].max().date())}


def missing(hist: pd.DataFrame, live: pd.DataFrame) -> pd.DataFrame:
    """The ESPN rows football-data doesn't have yet (same league and pair within SAME days)."""
    if live is None or live.empty:
        return pd.DataFrame(columns=["league", "date", "home", "away"])
    h = _fd_only(hist)
    h = h[h["date"] >= live["date"].min() - pd.Timedelta(days=SAME)]
    idx = defaultdict(list)
    for r in h[["league", "home", "away", "date"]].itertuples(index=False):
        idx[(r.league, r.home, r.away)].append(r.date)
    keep = [not any(abs((d - r.date).days) <= SAME for d in idx.get((r.league, r.home, r.away), ()))
            for r in live.itertuples()]
    return live[keep]


def top_up(df: pd.DataFrame) -> pd.DataFrame:
    """The league history plus the ESPN results football-data hasn't posted yet (marked src=espn)."""
    if not LIVE_ROWS.exists():
        return df
    try:
        live = pd.read_csv(LIVE_ROWS, parse_dates=["date"])
    except Exception as exc:
        print("leagues: live rows unreadable", repr(exc)[:80])
        return df
    add = missing(df, live)
    if add.empty:
        return df
    add = add.drop(columns=[c for c in ("home_espn", "away_espn", "espn_id") if c in add]).assign(src="espn")
    if "hcards" in df:                             # the team picture counts cards as one number per side
        from ..brain import ratings as RT
        add = RT._cards(add)
    add = add[[c for c in add.columns if c in df.columns or c == "src"]]
    out = pd.concat([df, add], ignore_index=True)
    return out.sort_values("date", kind="stable").reset_index(drop=True)
