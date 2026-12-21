"""THE MEMORY: every club's and nation's past, per competition, compact enough to live on a phone.

Sources (all free, no keys):
  football-data.co.uk     league results, half-times, cards, corners, shots, closing odds; 1993/94 to now
  engsoccerdata (GitHub)  FA Cup since 1871, League Cup since 1960, European Cup / Champions League 1955-2018
  ESPN (our own rows)     every cup and European match since 2012, this season's leagues, goal minutes
  martj42 (GitHub)        every men's international since 1872, with scorers and minutes
  Wikipedia (our feed)    the manager of every match since 2012 (data/v1/feeds/managers_*.csv*)

What a club holds (the legend is written into app/memory/index.json for the app):
  r     record: n, won, drawn, lost, goals for, goals against
  x     match habits: over 2.5, both scored, clean sheets, failed to score
  ht    half-time behaviour: led at HT [n, won], level [n, won], behind [n, not lost];
        goals in each half [for 1st, for 2nd, against 1st, against 2nd]
  dc    discipline and pressure per game: yellows, reds, corners for/against, shots for/against, on target for/against
  mk    against the bookmakers' closing price: [n, sum of (result - price)] (above 0: better than priced),
        as favourite [n, w, d, l], as underdog [n, w, d, l] (big games and small games)
  h/a   the same record at home and away
  comps one block per competition (league, FA Cup, League Cup, Champions League, Europa, Copa del Rey, ...)
  seasons  league table each season: [season, league, position, played, w, d, l, gf, ga, points]
  eras  every manager's spell since 2012: [manager, from, to, n, w, d, l, gf, ga]
  tm    timing from goal minutes (recent seasons): scored first [n, won], conceded first [n, not lost],
        goals for / against by 15 minutes (6 bins), late goals for / against (76+)
  form  the last 10 matches: [date, competition, opponent, H/A/N, for, against]
  h2h   every opponent met in the league: [n, w, d, l, gf, ga, last five results]
  pl    this season's scorers: [name, goals, matches, shots]
  club  Wikipedia: manager, manager since, ground, city, capacity, founded
  logo  the club's badge (ESPN)
  bh    behaviour, from every match: rest [3 days or fewer, 6 days or more] each [n, w, d, l, gf, ga];
        after a win / after a draw / after a loss, the next match [n, w, d, l, gf, ga];
        against the league's top third / middle third / bottom third (that season's final table);
        season phase (first, middle, last third of the league season), points a game;
        volatility: [spread of the goal difference, share of matches decided by one goal]
  st    game states since 2012 (Transfermarkt): [scored first n, won; conceded first n, not lost; led n, lost;
        trailed n, won; late goals for, late goals against]
  fm    formations since 2012: [shape, n, w, d, l]
  crowd average home crowd; value the squad's value in euros; age the squad's average age (July 2026)
  sq    the squad, each player's record since 2012 (see index.json "players")
Also written: managers.json (every manager with 20+ games: spells, home, away, big games, knockouts, game
states, formations, first change minute, cards) and referees.json (games, cards, reds, penalties a game,
home / draw / away, goals a game).
"""
from __future__ import annotations

import glob
from collections import Counter
import gzip
import hashlib
import json
import sys
import urllib.request
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from . import badges as BD
from . import history as H
from . import lore as LO
from . import teams as T

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "app" / "memory"
CACHE = H.CACHE
FIRST = 1993
GH = "https://raw.githubusercontent.com"
ENGSOCCER = {"FAC": "facup", "EFLC": "leaguecup", "UCL": "champs"}
NATIONS = f"{GH}/martj42/international_results/master/" + "{f}.csv"
CUPS = {"FAC": "FA Cup", "EFLC": "League Cup", "UCL": "Champions League", "UEL": "Europa League",
        "UECL": "Conference League", "CDR": "Copa del Rey", "CIT": "Coppa Italia", "DFB": "DFB-Pokal",
        "SFA": "Scottish Cup", "KNVB": "KNVB Cup", "CDF": "Coupe de France", "TP": "Taca de Portugal"}
TM = {"FAC": "FAC", "CL": "UCL", "EL": "UEL", "UCOL": "UECL", "CDR": "CDR", "CIT": "CIT", "DFB": "DFB",
      "SFA": "SFA", "NLP": "KNVB"}                 # Transfermarkt's code for a cup we already hold under our own
LEGEND = __doc__.split("What a club holds", 1)[1].split('"""')[0].strip()


FRAME = ["date", "season", "comp", "ko", "home", "away", "hg", "ag", "hg1", "ag1", "referee", "hs", "as_", "hst", "ast",
         "hf", "af", "hc", "ac", "hy", "ay", "hr", "ar", "avg_h", "avg_d", "avg_a", "ps_h", "ps_d", "ps_a", "avg_o25", "avg_u25"]
OFFLINE = "--offline" in sys.argv          # build from what is already downloaded (tests, local runs)


def _get(url: str, path: Path, refresh: bool = False) -> Path:
    if not OFFLINE and (refresh or not path.exists()):
        req = urllib.request.Request(url, headers={"User-Agent": "the-machine/1.0 (free data)"})
        with urllib.request.urlopen(req, timeout=90) as r:
            path.write_bytes(r.read())
    return path


def _num(df: pd.DataFrame, cols) -> pd.DataFrame:
    for c in cols:
        df[c] = pd.to_numeric(df[c], errors="coerce") if c in df else np.nan
    return df


# ---------------------------------------------------------------- the matches, one frame
def leagues(refresh: bool = False) -> pd.DataFrame:
    """Every league season football-data.co.uk keeps from 1993/94; only this season is fetched again."""
    now = date.today().year - (date.today().month < 7)
    frames = []
    for lg in H.LEAGUES:
        for y in range(FIRST, now + 1):
            if OFFLINE and not (CACHE / f"{lg}_{H.season_codes(y, y)[0]}.csv").exists():
                continue
            try:
                frames.append(H.fetch(lg, H.season_codes(y, y)[0], refresh=refresh and y == now).assign(season=y))
            except Exception:
                pass                                    # that league had no file that season
    for code in H.EXTRA:
        if OFFLINE and not (CACHE / f"{code}_all.csv").exists():
            continue
        try:
            d = H.fetch_extra(code, refresh=refresh, first=2000)
            frames.append(d.assign(season=d["season"].str[:4].astype(int)))
        except Exception:
            pass
    live = ROOT / "data" / "v1" / "league_rows_live.csv.gz"
    if live.exists():
        frames.append(pd.read_csv(live, parse_dates=["date"]).drop(columns=["home_espn", "away_espn", "espn_id"], errors="ignore"))
    df = pd.concat(frames, ignore_index=True)
    df["comp"], df["ko"] = df["league"], False
    return df


def cups(fd_names: list[str], refresh: bool = False) -> pd.DataFrame:
    """ESPN cup rows since 2012 (with half-times and cards), older seasons from engsoccerdata."""
    rows = [pd.read_csv(p, parse_dates=["date"]) for p in (ROOT / "data" / "v1").glob("cup_rows*.csv.gz")]
    new = pd.concat(rows, ignore_index=True).drop(columns=["home_espn", "away_espn", "espn_id"], errors="ignore")
    new["comp"], new["ko"] = new["league"], new["knockout"].astype(bool)
    eng = [n for n in fd_names if n]
    old, names = [], {}
    for comp, f in ENGSOCCER.items():
        try:
            d = pd.read_csv(_get(f"{GH}/jalapic/engsoccerdata/master/data-raw/{f}.csv", CACHE / f"es_{f}.csv", refresh))
        except Exception as exc:
            print("memory: no", f, repr(exc)[:80])
            continue
        d = d.rename(columns={"Date": "date", "visitor": "away", "hgoal": "hg", "vgoal": "ag", "Season": "season"})
        if "HT" in d:
            ht = d["HT"].astype(str).str.extract(r"(\d+)-(\d+)")
            d["hg1"], d["ag1"] = pd.to_numeric(ht[0], errors="coerce"), pd.to_numeric(ht[1], errors="coerce")
        d["date"] = pd.to_datetime(d["date"], errors="coerce")
        d = d[d["date"] < new["date"].min()]            # ESPN has it from 2012 with more detail
        for side in ("home", "away"):
            for n in d[side].dropna().unique():
                if n not in names:
                    names[n] = T.match(n, eng, strict=True) or n
            d[side] = d[side].map(names)
        d["comp"], d["ko"] = comp, True
        old.append(d[[c for c in ("date", "season", "home", "away", "hg", "ag", "hg1", "ag1", "comp", "ko") if c in d]])
    return pd.concat([*old, new], ignore_index=True)


def long(m: pd.DataFrame) -> pd.DataFrame:
    """Each match twice, once from each side."""
    m = _num(m.copy(), ["hg", "ag", "hg1", "ag1", "hy", "ay", "hr", "ar", "hc", "ac", "hs", "as_", "hst", "ast",
                        "avg_h", "avg_d", "avg_a", "ps_h", "ps_d", "ps_a"])
    for k in "hda":
        m[f"o{k}"] = m[f"avg_{k}"].fillna(m[f"ps_{k}"])
    inv = 1 / m[["oh", "od", "oa"]]
    fair = inv.div(inv.sum(axis=1), axis=0)          # the bookmakers' margin taken out
    neutral = m["neutral"].astype(str).str.upper().eq("TRUE") if "neutral" in m else False
    def side(me, op, v):
        return pd.DataFrame({
            "date": m["date"], "season": m["season"], "comp": m["comp"], "team": m[me], "opp": m[op],
            "v": np.where(neutral, "N", v), "gf": m[f"{me[0]}g"], "ga": m[f"{op[0]}g"],
            "gf1": m[f"{me[0]}g1"], "ga1": m[f"{op[0]}g1"], "yc": m[f"{me[0]}y"], "rc": m[f"{me[0]}r"],
            "cf": m[f"{me[0]}c"], "ca": m[f"{op[0]}c"],
            "sf": m["hs" if me == "home" else "as_"], "sa": m["as_" if me == "home" else "hs"],
            "tf": m["hst" if me == "home" else "ast"], "ta": m["ast" if me == "home" else "hst"],
            "pw": fair["oh" if me == "home" else "oa"], "pd": fair["od"]})
    out = pd.concat([side("home", "away", "H"), side("away", "home", "A")], ignore_index=True)
    out = out.dropna(subset=["team", "gf", "ga", "date"])
    out["res"] = np.sign(out["gf"] - out["ga"]).astype(int)
    return out.sort_values("date", kind="stable")


# ---------------------------------------------------------------- what a set of matches says
def _i(x) -> int:
    return int(x) if pd.notna(x) else 0


def rec(g: pd.DataFrame) -> dict:
    n = len(g)
    if not n:
        return {}
    w, d = _i((g.res > 0).sum()), _i((g.res == 0).sum())
    out = {"r": [n, w, d, n - w - d, _i(g.gf.sum()), _i(g.ga.sum())],
           "x": [_i((g.gf + g.ga > 2.5).sum()), _i(((g.gf > 0) & (g.ga > 0)).sum()), _i((g.ga == 0).sum()), _i((g.gf == 0).sum())]}
    h = g.dropna(subset=["gf1", "ga1"])
    if len(h):
        lead, level, trail = h[h.gf1 > h.ga1], h[h.gf1 == h.ga1], h[h.gf1 < h.ga1]
        out["ht"] = [len(lead), _i((lead.res > 0).sum()), len(level), _i((level.res > 0).sum()),
                     len(trail), _i((trail.res >= 0).sum()),
                     _i(h.gf1.sum()), _i((h.gf - h.gf1).sum()), _i(h.ga1.sum()), _i((h.ga - h.ga1).sum())]
    def per(a, b=None):
        k = g[a].notna() if b is None else g[a].notna() & g[b].notna()
        return [_i(k.sum()), round(float(g.loc[k, a].sum()), 0)] + ([] if b is None else [round(float(g.loc[k, b].sum()), 0)])
    dc = [per("yc"), per("rc"), per("cf", "ca"), per("sf", "sa"), per("tf", "ta")]
    if any(x[0] for x in dc):
        out["dc"] = [round(x[1] / x[0], 2) if x[0] else None for x in dc[:2]] + \
                    [v for x in dc[2:] for v in ((round(x[1] / x[0], 1), round(x[2] / x[0], 1)) if x[0] else (None, None))]
    p = g.dropna(subset=["pw"])
    if len(p):
        fav, dog = p[p.pw >= 0.5], p[p.pw <= 0.3]
        wdl = lambda s: [len(s), _i((s.res > 0).sum()), _i((s.res == 0).sum()), _i((s.res < 0).sum())]
        out["mk"] = [len(p), round(float(((p.res > 0) - p.pw).sum()), 1), wdl(fav), wdl(dog)]
    return out


def table(lg: pd.DataFrame) -> dict:
    """{(team, season, league): [position, played, w, d, l, gf, ga, pts]}"""
    out = {}
    for (s, c), g in lg.groupby(["season", "comp"]):
        t = g.groupby("team").agg(n=("res", "size"), w=("res", lambda r: (r > 0).sum()), d=("res", lambda r: (r == 0).sum()),
                                  gf=("gf", "sum"), ga=("ga", "sum"))
        t["l"], t["pts"] = t.n - t.w - t.d, t.w * 3 + t.d
        t = t.sort_values(["pts", "gf"], ascending=False)
        t["gd"] = t.gf - t.ga
        t = t.sort_values(["pts", "gd", "gf"], ascending=False)
        for pos, (team, r) in enumerate(t.iterrows(), 1):
            out[(team, int(s), c)] = [pos, *map(int, (r.n, r.w, r.d, r.l, r.gf, r.ga, r.pts))]
    return out


def wiki() -> dict:
    """Wikipedia's page for each club (our daily feed): manager and since when, ground, founded, other names."""
    p = ROOT / "data" / "v1" / "wiki" / "clubs.json"
    clubs = json.loads(p.read_text()) if p.exists() else {}
    return {v["fd_name"]: v for v in clubs.values() if v.get("fd_name")}


def eras(L: pd.DataFrame, wk: dict) -> dict:
    """Manager spells, from the manager named for every match since 2012, and Wikipedia's current one."""
    f = ROOT / "data" / "v1" / "feeds"
    mh = pd.read_csv(f / "managers_history.csv.gz", parse_dates=["date"]) if (f / "managers_history.csv.gz").exists() else pd.DataFrame()
    if mh.empty:
        return {}
    who = pd.concat([mh.rename(columns={"home": "team", "mgr_h": "mgr"})[["date", "team", "mgr"]],
                     mh.rename(columns={"away": "team", "mgr_a": "mgr"})[["date", "team", "mgr"]]]).dropna()
    x = L.merge(who.drop_duplicates(["date", "team"]), on=["date", "team"], how="left").sort_values("date")
    x["mgr"] = x.groupby("team")["mgr"].ffill(limit=6)
    for team, w in wk.items():
        since = pd.to_datetime(str(w.get("manager_since") or "").replace("-00", "-01"), errors="coerce")
        if w.get("manager") and pd.notna(since):  # Wikipedia sometimes knows only the month
            x.loc[(x.team == team) & (x.date >= since), "mgr"] = w["manager"]
    x = x.dropna(subset=["mgr"])
    out = {}
    for team, g in x.groupby("team"):
        run = (g.mgr != g.mgr.shift()).cumsum()
        spells = []
        for _, s in g.groupby(run):
            w, d = _i((s.res > 0).sum()), _i((s.res == 0).sum())
            spells.append([s.mgr.iloc[0], s.date.min().date().isoformat(), s.date.max().date().isoformat(),
                           len(s), w, d, len(s) - w - d, _i(s.gf.sum()), _i(s.ga.sum())])
        out[team] = [s for s in spells if s[3] >= 3][-8:]
    return out


def timing(alias: dict) -> tuple[dict, dict]:
    """From ESPN key events (goal minutes): scoring first, late goals, goals by quarter hour; and scorers."""
    tm, pl, ids = {}, {}, {}
    start = date(date.today().year - (date.today().month < 7), 7, 1).isoformat()
    for p in glob.glob(str(ROOT / "data" / "players" / "espn" / "*.json")):
        try:
            d = json.loads(Path(p).read_text())
            comp = d["header"]["competitions"][0]
            sides = {c["team"]["id"]: c["team"]["displayName"] for c in comp["competitors"]}
            score = {c["team"]["id"]: int(c.get("score") or 0) for c in comp["competitors"]}
        except Exception:
            continue
        ids.update(sides)
        goals = [(e["clock"]["value"] / 60, e["team"]["id"]) for e in d.get("keyEvents", [])
                 if e.get("scoringPlay") and e.get("team")]
        for tid, name in sides.items():
            me = alias.get(name, name)
            opp = next(o for o in sides if o != tid)
            t = tm.setdefault(me, {"n": 0, "first": [0, 0], "cfirst": [0, 0], "bf": [0] * 6, "ba": [0] * 6})
            t["n"] += 1
            res = np.sign(score[tid] - score[opp])
            if goals:
                if goals[0][1] == tid:
                    t["first"][0] += 1; t["first"][1] += int(res > 0)
                else:
                    t["cfirst"][0] += 1; t["cfirst"][1] += int(res >= 0)
            for m, who in goals:
                t["bf" if who == tid else "ba"][min(int(m // 15), 5)] += 1
    for p in glob.glob(str(ROOT / "data" / "players" / "matches" / "*.json")):
        try:
            d = json.loads(Path(p).read_text())
        except Exception:
            continue
        if (d.get("date") or "") < start:
            continue
        for r in d.get("rows", []):
            name = ids.get(str(r.get("team", ""))[-6:].lstrip("0")) or ids.get(str(int(r.get("team", 0)) - 9000000))
            if not name or not r.get("minutes"):
                continue
            k = pl.setdefault(alias.get(name, name), {}).setdefault(r["name"], [r["name"], 0, 0, 0])
            k[1] += r.get("goals") or 0; k[2] += 1; k[3] += r.get("shots") or 0
    return ({k: {"n": v["n"], "first": v["first"], "cfirst": v["cfirst"], "bf": v["bf"], "ba": v["ba"]} for k, v in tm.items()},
            {k: sorted(v.values(), key=lambda r: (-r[1], -r[3]))[:6] for k, v in pl.items()})


def _form(g: pd.DataFrame, k: int = 10) -> list:
    return [[r.date.date().isoformat(), r.comp, r.opp, r.v, _i(r.gf), _i(r.ga)] for r in g.tail(k).itertuples()]


def _h2h(g: pd.DataFrame, opps: set) -> dict:
    out = {}
    for o, s in g[g.opp.isin(opps)].groupby("opp"):
        w, d = _i((s.res > 0).sum()), _i((s.res == 0).sum())
        out[o] = [len(s), w, d, len(s) - w - d, _i(s.gf.sum()), _i(s.ga.sum()),
                  [f"{r.date.year} {r.v} {_i(r.gf)}-{_i(r.ga)}" for r in s.tail(5).itertuples()]]
    return out


def _r(s: pd.DataFrame) -> list:
    w, d = _i((s.res > 0).sum()), _i((s.res == 0).sum())
    return [len(s), w, d, len(s) - w - d, _i(s.gf.sum()), _i(s.ga.sum())]


def behaviour(g: pd.DataFrame, pos: dict) -> dict:
    """How a club behaves beyond its record: rest, reaction to the last result, opponent class, season phase,
    volatility. g is one club's matches in date order; pos {(team, season, league): position, of n}."""
    rest = g.date.diff().dt.days
    prev = g.res.shift()
    lg = g[~g.comp.isin(CUPS) & ~g.comp.astype(str).str.startswith("tm:")]
    tier = np.array([(lambda x: None if x is None else min(2, int(3 * (x[0] - 1) / x[1])))(pos.get((o, s, c))) for o, s, c in zip(lg.opp, lg.season, lg.comp)], dtype=object)
    k = lg.groupby(["season", "comp"]).cumcount() / lg.groupby(["season", "comp"]).res.transform("size")
    pts = np.where(lg.res > 0, 3, np.where(lg.res == 0, 1, 0))
    ppg = [round(float(pts[(k >= a) & (k < b)].mean()), 2) if ((k >= a) & (k < b)).any() else None for a, b in ((0, 1 / 3), (1 / 3, 2 / 3), (2 / 3, 1.01))]
    gd = g.gf - g.ga
    return {"rest": [_r(g[rest <= 3]), _r(g[rest >= 6])], "after": [_r(g[prev > 0]), _r(g[prev == 0]), _r(g[prev < 0])],
            "tier": [_r(lg[tier == t]) for t in (0, 1, 2)], "phase": ppg,
            "vol": [round(float(gd.std()), 2) if len(gd) > 1 else None, round(float((gd.abs() == 1).mean()), 3) if len(gd) else None]}


def base(L: pd.DataFrame) -> dict:
    """Each competition's ordinary match over the last ten seasons (home side's view)."""
    h = L[(L.v == "H") & (L.season >= L.season.max() - 10)]
    out = {}
    for c, g in h.groupby("comp"):
        if len(g) < 30:
            continue
        r = rec(g)
        out[c] = {"r": r["r"], "x": r["x"], "dc": r.get("dc"), "ht": r.get("ht")}
    return out


# ---------------------------------------------------------------- nations
CONF = [("CAF", "Africa"), ("UEFA", "UEFA|Euro"), ("CONMEBOL", "Copa Am|CONMEBOL"), ("AFC", "AFC|Asia"),
        ("CONCACAF", "CONCACAF|Gold Cup"), ("OFC", "Oceania|OFC")]


def _conf(g: pd.DataFrame) -> str | None:
    """The confederation, from the tournaments a nation has played in the last 20 years."""
    c = g[g.date >= g.date.max() - pd.Timedelta(days=20 * 365)].comp.astype(str)
    n = {k: int(c.str.contains(rx).sum()) for k, rx in CONF}
    best = max(n, key=n.get)
    return best if n[best] else None


def nations(refresh: bool = False) -> dict:
    res = pd.read_csv(_get(NATIONS.format(f="results"), CACHE / "nations_results.csv", refresh), parse_dates=["date"])
    gs = pd.read_csv(_get(NATIONS.format(f="goalscorers"), CACHE / "nations_goalscorers.csv", refresh), parse_dates=["date"])
    m = res.rename(columns={"home_team": "home", "away_team": "away", "home_score": "hg", "away_score": "ag"})
    m["season"], m["comp"] = m.date.dt.year, m.tournament
    L = long(m.dropna(subset=["hg", "ag"]))
    gs["minute"] = pd.to_numeric(gs["minute"], errors="coerce")
    first = gs.dropna(subset=["minute"]).sort_values("minute").drop_duplicates(["date", "home_team", "away_team"])
    first = dict(zip(zip(first.date, first.home_team, first.away_team), first.team))
    out, recent = {}, L.date.max() - pd.Timedelta(days=4 * 365)
    for team, g in L.groupby("team"):
        if len(g) < 20:
            continue
        top = [c for c, n in g.comp.value_counts().items() if n >= 3]     # every tournament it has played
        mine = gs[gs.team == team].dropna(subset=["minute"])
        bf = np.bincount(np.minimum(mine.minute // 15, 5).astype(int), minlength=6)[:6].tolist()
        theirs = gs[((gs.home_team == team) | (gs.away_team == team)) & (gs.team != team)].dropna(subset=["minute"])
        ba = np.bincount(np.minimum(theirs.minute // 15, 5).astype(int), minlength=6)[:6].tolist()
        fs = [first.get((r.date, r.team if r.v != "A" else r.opp, r.opp if r.v != "A" else r.team)) for r in g.itertuples()]
        sf = g[[f == team for f in fs]]; cf = g[[f not in (None, team) for f in fs]]
        top_s = mine[~mine.own_goal.astype(str).eq("True")].scorer.value_counts()
        out[team] = {"name": team, **rec(g), "first": int(g.date.min().year), "conf": _conf(g), "bh": behaviour(g, {}),
                     "comps": {c: rec(g[g.comp == c]) for c in top},
                     "years": [[int(y), *rec(s)["r"]] for y, s in g[g.date >= g.date.max() - pd.Timedelta(days=30 * 365)].groupby(g.date.dt.year)],
                     "tm": {"n": len(sf) + len(cf), "first": [len(sf), _i((sf.res > 0).sum())], "cfirst": [len(cf), _i((cf.res >= 0).sum())], "bf": bf, "ba": ba},
                     "form": _form(g), "h2h": dict(sorted(_h2h(g, set(g.opp.value_counts().index[:30])).items())),
                     "pl": [[k, int(v)] for k, v in top_s.head(6).items()],
                     "pl_now": [[k, int(v)] for k, v in mine[(mine.date >= recent) & ~mine.own_goal.astype(str).eq("True")].scorer.value_counts().head(5).items()]}
    return out


# ---------------------------------------------------------------- build
def build(refresh: bool = True) -> dict:
    CACHE.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    lg = leagues(refresh)
    fd = sorted(set(lg.home.dropna()) | set(lg.away.dropna()))
    lore = {}
    try:                                         # players, managers, referees, every cup since 2012 (CC0)
        lg["date"] = pd.to_datetime(lg["date"], errors="coerce")
        lore = LO.build(lg, refresh=False) if (OFFLINE and LO.ready()) or not OFFLINE else {}
    except Exception:
        import traceback
        print("memory: the lore did not load"); traceback.print_exc()
    tmm = lore.get("matches", pd.DataFrame())
    if len(tmm):
        tmm["comp"] = tmm["comp"].map(lambda c: TM.get(c[3:], c))
    m = pd.concat([tmm, lg, cups(fd, refresh)], ignore_index=True)
    m["date"] = pd.to_datetime(m["date"], errors="coerce")
    m = m.dropna(subset=["date"]).drop_duplicates(["date", "home", "away"], keep="last")
    m[[c for c in FRAME if c in m]].sort_values("date").to_csv(CACHE / "frame.csv.gz", index=False)   # the brain's (machine/cortex)
    L = long(m)
    L["season"] = pd.to_numeric(L["season"], errors="coerce").fillna(L.date.dt.year).astype(int)
    alias = {}
    for p in (ROOT / "data" / "v1").glob("*_rows_live.csv.gz"):
        r = pd.read_csv(p, usecols=["home_espn", "away_espn", "home", "away"]).dropna()
        alias.update(dict(zip(r.home_espn, r.home))); alias.update(dict(zip(r.away_espn, r.away)))
    tm, pl = timing(alias)
    wk = wiki()
    cupset = set(CUPS) | set(L.comp[L.comp.astype(str).str.startswith("tm:")].unique())
    tables, spells = table(L[~L.comp.isin(cupset)]), eras(L, wk)
    size = Counter((s, c) for (_, s, c) in tables)                  # (team, season, league): (position, of n)
    pos = {(t, s, c): (v[0], size[(s, c)]) for (t, s, c), v in tables.items()}
    logos, flags = BD.collect(fd, alias) if not OFFLINE else ({}, {})
    now = int(L.season.max())
    cur = L[(L.season >= now - 2) & ~L.comp.isin(cupset)]
    home_lg = cur.sort_values("date").groupby("team").comp.last()      # the league each club plays in now
    files, index = {}, {"built": date.today().isoformat(), "legend": LEGEND, "players": LO.PLAYER,
                        "cups": {**CUPS, **{k: v for k, v in (lore.get("comps") or {}).items() if k[3:] not in TM}},
                        "leagues": {**H.LEAGUES, **H.EXTRA}, "base": base(L), "clubs": {}}
    aka = {}
    for e, f in alias.items():
        aka.setdefault(f, set()).add(e)
    for team, g in L[L.team.isin(home_lg.index)].groupby("team"):
        lgc = home_lg[team]
        p = {"name": team, "lg": lgc, "first": int(g.season.min()), **rec(g),
             "h": rec(g[g.v == "H"]).get("r"), "a": rec(g[g.v == "A"]).get("r"),
             "now": rec(g[g.season == now]), "comps": {}}
        for c, s in g.groupby("comp"):
            b = rec(s)
            b["h"], b["a"], b["s"] = rec(s[s.v == "H"]).get("r"), rec(s[s.v == "A"]).get("r"), [int(s.season.min()), int(s.season.max())]
            p["comps"][c] = b
        p["seasons"] = sorted([[s, c, *v] for (t, s, c), v in tables.items() if t == team], reverse=True)
        p["eras"], p["tm"], p["pl"] = spells.get(team, []), tm.get(team), pl.get(team, [])
        p["form"] = _form(g)
        p["bh"] = behaviour(g, pos)
        p["logo"] = logos.get(team)
        p.update({k: v for k, v in ((lore.get("clubs") or {}).get(team) or {}).items() if v is not None})
        if (lore.get("players") or {}).get(team):
            p["sq"] = lore["players"][team]
        w = wk.get(team) or {}
        if w:
            p["club"] = {k: w.get(k) for k in ("manager", "manager_since", "ground", "city", "capacity", "league")}
            p["club"]["founded"] = (w.get("history") or {}).get("founded")
            aka.setdefault(team, set()).update(n for n in [w.get("en_page"), *(w.get("names") or [])] if n and len(n) > 3)
        p["h2h"] = _h2h(g, set(cur[cur.comp == lgc].team))
        files.setdefault(lgc, {})[team] = p
        index["clubs"][team] = [lgc, sorted(aka.get(team, set()) - {team}), logos.get(team)]
    sizes = {}
    for lgc, clubs in files.items():
        sizes[f"c-{lgc}.json"] = _write(OUT / f"c-{lgc}.json", clubs)
    nat = nations(refresh)
    sizes["nations.json"] = _write(OUT / "nations.json", nat)
    index["nations"] = sorted(nat)
    index["flags"] = {k: v for k, v in flags.items() if k in nat}
    for k, f in (("managers", "managers.json"), ("referees", "referees.json")):
        if lore.get(k):
            sizes[f] = _write(OUT / f, lore[k])
    index["files"] = sizes
    _write(OUT / "index.json", index)
    print("memory:", len(index["clubs"]), "clubs,", len(nat), "nations,", len(L) // 2, "matches,",
          f"{sum(v[1] for v in sizes.values()) / 1e6:.1f} MB")
    return index


def _write(path: Path, doc) -> list:
    raw = json.dumps(doc, separators=(",", ":"), ensure_ascii=False, sort_keys=True, default=_plain).encode()
    path.write_bytes(raw)
    return [hashlib.sha1(raw).hexdigest()[:10], len(raw), len(gzip.compress(raw))]


def _plain(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if np.isnan(o) else float(o)
    if isinstance(o, set):
        return sorted(o)
    raise TypeError(type(o))


if __name__ == "__main__":
    build(refresh=not OFFLINE)
