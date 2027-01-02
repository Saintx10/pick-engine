"""THE OTHER SPORTS: basketball, ice hockey, American football, tennis and rugby. What was played, what is next, what is on sale.

    python -m brain.games base          download everything since the beginning -> store/games/<sport>.csv.gz (once; kept in the project)
    python -m brain.games               only what is new since then

One table a sport, one row a game: who, where, when, the score of every period, what was counted, and what the bookmakers expected.
Free sources only: ESPN's public pages (scores, statistics, prices), nflverse (NFL prices), and Football.com's public pages for what
is on sale now. Nothing here is a judgement: that is brain/sense.py's work.
"""
from __future__ import annotations

import io
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

from . import tour
from .collect import RAW, STORE, TROUBLE, get

HOLD = STORE / "games"
ESPN, CORE = "https://site.api.espn.com/apis/site/v2/sports", "https://sports.core.api.espn.com/v2/sports"
# Men's competitions only, in every sport: that is what Nod is about.
# sport -> how many periods, the site's number for it, and its leagues: name -> (address, extra, first season held, first season with prices)
SPORTS = {
    "basketball": {"name": "Basketball", "periods": 4, "site": 2, "leagues": {"NBA": ("basketball/nba", "", 2001, 2015)}},
    "hockey": {"name": "Ice hockey", "periods": 3, "site": 4, "leagues": {"NHL": ("hockey/nhl", "", 2001, 2018)}},
    "gridiron": {"name": "American football", "periods": 4, "site": 16, "leagues": {"NFL": ("football/nfl", "", 2001, 2099), "College Football": ("football/college-football", "&groups=80", 2003, 2016)}},
    "tennis": {"name": "Tennis", "periods": 5, "site": 5, "leagues": {"ATP": ("tennis/atp", "", 2009, 2099)}},
    "rugby": {"name": "Rugby", "periods": 2, "site": 12, "leagues": {n: (f"rugby/{i}", "", y, 2099) for n, i, y in (("URC", 270557, 2008), ("Premiership", 267979, 2000), ("Top 14", 270559, 2008), ("Super Rugby", 242041, 2000),
              ("Champions Cup", 271937, 2008), ("Challenge Cup", 272073, 2008), ("Six Nations", 180659, 2000), ("Rugby Championship", 244293, 2012), ("World Cup", 164205, 2003), ("Test Match", 289234, 2012))}},
}
ON = ("basketball", "gridiron", "tennis")                      # what is picked. Hockey and rugby stay above only so that what was said about them can still be marked: they fell behind their prices and were taken out on 2 January 2027
SITE_NAMES = {"basketball": r"^USA/NBA\b", "hockey": r"^USA/NHL\b", "gridiron": r"^USA/(NFL|NCAA Division I, FBS)", "tennis": r"^(ATP|United Cup|Australian Open|French Open|Wimbledon|US Open|Grand Slam)",
              "rugby": r"^Rugby Union/(?!.*(Women|U20|U21))(United Rugby Championship|English Premiership|Premiership|Top 14|Super Rugby|Six Nations|.*Champions Cup|.*Challenge Cup|.*Rugby Championship|.*World Cup|.*Nations Championship|.*International)"}
SAW = {"rebounds": "reb", "assists": "ast", "fieldGoalsAttempted": "fga", "fieldGoalsMade": "fgm", "freeThrowsAttempted": "fta", "freeThrowsMade": "ftm", "threePointFieldGoalsAttempted": "tpa", "threePointFieldGoalsMade": "tpm", "saves": "sav"}
COLS = ["id", "ko", "comp", "season", "post", "neutral", "home", "away", "hs", "as", "bo", "quit"] + [f"p{i}{s}" for i in range(1, 6) for s in "ha"] + [f"{k}{s}" for k in SAW.values() for s in "ha"]


# ------------------------------------------------------------------ what was played
def _num(v) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _side(c: dict) -> tuple | None:
    s = {x.get("homeAway"): x for x in c.get("competitors") or []}
    return (s["home"], s["away"]) if "home" in s and "away" in s else None


def team(x: dict, league: str) -> dict:
    t, p = x.get("team") or {}, x.get("athlete") or {}
    if p:
        return {"name": p.get("displayName"), "short": p.get("shortName"), "logo": (p.get("flag") or {}).get("href"), "from": (p.get("flag") or {}).get("alt")}
    return {"name": t.get("displayName"), "short": t.get("shortDisplayName") or t.get("name"), "abbr": t.get("abbreviation"), "logo": t.get("logo")}


def rows(b: bytes | None, sport: str, league: str) -> tuple[list[dict], dict]:
    """One page of ESPN -> games, and who the sides are"""
    out, who = [], {}
    for e in (json.loads(b) if b else {}).get("events") or []:
        if sport == "tennis":
            comps = [(c, g["grouping"]["slug"]) for g in e.get("groupings") or [] for c in g.get("competitions") or [] if g["grouping"]["slug"] == "mens-singles"]
        else:
            if sport != "rugby" and (e.get("season") or {}).get("type") not in (2, 3):         # warm-up games and all-star nights mean nothing
                continue
            comps = [(c, "") for c in e.get("competitions") or []]
        for c, _ in comps:
            two = _side(c)
            if not two:
                continue
            st = (c.get("status") or e.get("status") or {}).get("type") or {}
            h, a = two
            ids = [f"{(x.get('team') or {}).get('id') or x.get('id')}" for x in two]
            if any(not i or i.startswith("-") or not team(x, league)["name"] or team(x, league)["name"] in ("TBD", "TBA") for i, x in zip(ids, two)):
                continue
            r = {"id": str(c["id"]), "ko": c.get("date") or e["date"], "comp": league, "season": (e.get("season") or {}).get("year"), "post": int((e.get("season") or {}).get("type") == 3), "neutral": int(bool(c.get("neutralSite"))),
                 "state": st.get("state"), "status": st.get("name"), "timed": bool(c.get("timeValid", True)), "round": (c.get("round") or {}).get("displayName") or "", "event": e.get("name")}
            if sport == "tennis":
                if int(ids[0]) > int(ids[1]):                             # the page tends to put winners first: put them in an order that says nothing
                    h, a, ids = a, h, ids[::-1]
                r |= {"comp": f"{league} {str(e['id']).split('-')[0]}", "bo": 5 if league == "ATP" and e.get("major") and "Qualif" not in r["round"] else 3, "quit": int("RETIRED" in str(st.get("name")) or "WALKOVER" in str(st.get("name"))), "neutral": 1}
            r["home"], r["away"] = (f"{'RU' if sport == 'rugby' else league}:{i}" for i in ids)      # a rugby club is the same club in its league and in the cups
            for s, x in (("h", h), ("a", a)):
                for i, z in enumerate((x.get("linescores") or [])):
                    v = z.get("value")
                    if v is None and str(z.get("displayValue", "")).isdigit():
                        v = float(z["displayValue"])
                    if v is None:
                        continue
                    n = SPORTS[sport]["periods"]
                    if i < n:
                        r[f"p{i + 1}{s}"] = v                             # anything past the last period is extra time: it is in the final score
                r[s + "s"] = sum(bool(z.get("winner")) for z in x.get("linescores") or []) if sport == "tennis" else _num(x.get("score"))
                for z in x.get("statistics") or []:
                    if z.get("name") in SAW:
                        r[SAW[z["name"]] + s] = _num(z.get("displayValue"))
                who[r["home"] if s == "h" else r["away"]] = team(x, league)
            out.append(r)
    return out, who


def _month(job) -> tuple[pd.DataFrame, dict]:
    sport, league, when, old = job
    p = RAW / "games" / f"{league.replace(' ', '')}-{when}.json"
    if old and p.exists():
        d = json.loads(p.read_text())
        return pd.DataFrame(d["rows"]), d["who"]
    slug, extra, *_ = SPORTS[sport]["leagues"][league]
    now = datetime.now(timezone.utc).date()
    if league == "College Football" and int(when) >= (now.year - (now.month < 8)) * 100 + 8:      # this season's months are never given whole
        a = date(int(when[:4]), int(when[4:]), 1)
        r, who = by_day(sport, league, [x for i in range(31) if (x := a + timedelta(days=i)).month == a.month and x <= now])
    else:
        r, who = rows(get(f"{ESPN}/{slug}/scoreboard?dates={when}&limit=500{extra}"), sport, league)
    if r:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"rows": r, "who": who}))
    return pd.DataFrame(r), who


def by_day(sport: str, league: str, days: list[date]) -> tuple[list[dict], dict]:
    slug, extra, *_ = SPORTS[sport]["leagues"][league]
    r, who = {}, {}
    for d in days:
        x, w = rows(get(f"{ESPN}/{slug}/scoreboard?dates={d:%Y%m%d}&limit=400{extra}"), sport, league)
        r |= {z["id"]: z for z in x}; who |= w
    return list(r.values()), who


def lately(sport: str, since: date) -> tuple[pd.DataFrame, dict]:
    """What was played since then, read day by day"""
    today = datetime.now(timezone.utc).date()
    days = [since + timedelta(days=i) for i in range((today - since).days + 1)]
    got = [by_day(sport, lg, days) for lg in SPORTS[sport]["leagues"]]
    r, who = [z for x, _ in got for z in x], {k: v for _, w in got for k, v in w.items()}
    return (_finish(pd.DataFrame(r), sport) if r else pd.DataFrame(columns=COLS)), who


def months(first: tuple[int, int], today: date) -> list[str]:
    y, m = first
    out = []
    while (y, m) <= (today.year, today.month):
        out.append(f"{y}{m:02d}")
        y, m = (y, m + 1) if m < 12 else (y + 1, 1)
    return out


def _finish(d: pd.DataFrame, sport: str) -> pd.DataFrame:
    """Only games really played to an end, each once, in order."""
    n = SPORTS[sport]["periods"]
    d = d[(d.state == "post") & ~d.status.astype(str).str.contains("CANCEL|POSTPON|WALKOVER|FORFEIT|SUSPEND|ABANDON")].drop_duplicates("id").copy()
    for c in COLS:
        if c not in d:
            d[c] = np.nan
    if sport == "tennis":
        done = (np.maximum(d.hs, d["as"]) == (d.bo + 1) // 2) & (d.quit != 1)
        d = d[done]
    else:
        reg = [f"p{i}{s}" for i in range(1, n + 1) for s in "ha"]
        # periods that don't add up to the score are not believed
        ok = d[reg].notna().all(axis=1) & (d[[c for c in reg if c[-1] == "h"]].sum(axis=1) <= d.hs) & (d[[c for c in reg if c[-1] == "a"]].sum(axis=1) <= d["as"])
        d.loc[~ok, reg] = np.nan
        d = d[(d.hs + d["as"]) > 0]
    d["ko"] = pd.to_datetime(d.ko, utc=True)
    return d.sort_values(["ko", "id"])[COLS].reset_index(drop=True)


def history(sport: str, say=lambda *a: None) -> tuple[pd.DataFrame, dict]:
    today = datetime.now(timezone.utc).date()
    jobs = []
    for lg, (_, _, y, _) in SPORTS[sport]["leagues"].items():
        for w in months((y, 1), today):
            # a month is closed once two weeks of the next have gone by
            closed = date(int(w[:4]), int(w[4:]), 1) + timedelta(days=45) < today
            jobs.append((sport, lg, w, closed))
    with ThreadPoolExecutor(5) as ex:
        got = list(ex.map(_month, jobs))
    who = {}
    for _, w in got:
        who |= w
    frames = [d for d, _ in got if len(d)]
    say(sport, len(jobs), "months", sum(map(len, frames)), "rows")
    return (_finish(pd.concat(frames, ignore_index=True), sport) if frames else pd.DataFrame(columns=COLS)), who


# ------------------------------------------------------------------ what the bookmakers expected
def _us(v) -> float:
    """American odds -> decimal"""
    try:
        v = float(str(v).replace("EVEN", "100"))
    except ValueError:
        return np.nan
    return np.nan if abs(v) < 100 else 1 + (v / 100 if v > 0 else 100 / -v)


def expected(items: list[dict]) -> dict | None:
    """Several bookmakers' prices for one game -> the middle one: chance for the home side (cut taken out), handicap, total"""
    win, hcp, tot = [], [], []
    for i in items:
        if "Live" in str((i.get("provider") or {}).get("name")):
            continue
        h, a = _us((i.get("homeTeamOdds") or {}).get("moneyLine")), _us((i.get("awayTeamOdds") or {}).get("moneyLine"))
        if h == h and a == a and 1.0 <= 1 / h + 1 / a <= 1.15:            # anything else is not a price on who wins
            win.append((1 / h) / (1 / h + 1 / a))
        if i.get("spread") not in (None, 0, 0.0):
            hcp.append(float(i["spread"]))
        if i.get("overUnder"):
            tot.append(float(i["overUnder"]))
    if not (win or hcp or tot):
        return None
    mid = lambda x: float(np.median(x)) if x else np.nan
    return {"win": mid(win), "hcp": mid(hcp), "tot": mid(tot)}


def _odds(job) -> dict | None:
    slug, i = job
    a, b = slug.split("/")
    d = get(f"{CORE}/{a}/leagues/{b}/events/{i}/competitions/{i}/odds?limit=50", tries=2)
    x = expected((json.loads(d) if d else {}).get("items") or [])
    return {"id": i, **(x or {})}


def nfl_prices(d: pd.DataFrame) -> pd.DataFrame:
    b = get("https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv")
    if not b:
        return pd.DataFrame(columns=["id", "win", "hcp", "tot"])
    x = pd.read_csv(io.BytesIO(b), low_memory=False)
    x = x[x.espn.notna()]
    h, a = x.home_moneyline.map(_us), x.away_moneyline.map(_us)
    return pd.DataFrame({"id": x.espn.astype("int64").astype(str), "win": (1 / h) / (1 / h + 1 / a), "hcp": -x.spread_line, "tot": x.total_line}).query("id in @d.id")


def odds(sport: str, d: pd.DataFrame, held: pd.DataFrame, say=lambda *a: None, limit: int | None = None) -> pd.DataFrame:
    """Prices for games we have none for. One page a game, so each is asked for once and kept."""
    have, jobs = set(held.id.astype(str)), []
    for lg, (slug, _, _, y) in SPORTS[sport]["leagues"].items():
        x = d[(d.comp == lg) & (d.ko.dt.year >= y) & ~d.id.isin(have)]
        jobs += [(slug, i) for i in x.id]
    jobs = jobs[-limit:] if limit else jobs
    with ThreadPoolExecutor(6) as ex:
        got = [x for x in ex.map(_odds, jobs) if x]
    say(sport, len(jobs), "price pages", sum("win" in x for x in got), "with prices")
    new = pd.DataFrame(got) if got else pd.DataFrame(columns=["id"])
    if sport == "gridiron":
        new = pd.concat([new, nfl_prices(d[~d.id.isin(have)])])
    out = pd.concat([held, new]).reindex(columns=["id", "win", "hcp", "tot"])
    return out.drop_duplicates("id", keep="last")


# ------------------------------------------------------------------ the tables
def base(sport: str) -> None:
    say = lambda *a: print(*a, flush=True)
    HOLD.mkdir(parents=True, exist_ok=True)
    d, who = history(sport, say=say)
    d.to_csv(HOLD / f"{sport}.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    (HOLD / f"{sport}_who.json").write_text(json.dumps(who, ensure_ascii=False, separators=(",", ":")))
    say(sport, len(d), "games,", len(who), "sides", d.ko.min(), d.ko.max())
    p = HOLD / f"{sport}_odds.csv.gz"
    held = pd.read_csv(p, dtype={"id": str}) if p.exists() else pd.DataFrame(columns=["id", "win", "hcp", "tot"])
    if sport != "tennis":
        o = odds(sport, d, held, say)
        o.round(4).to_csv(p, index=False, compression={"method": "gzip", "mtime": 0})
        say(sport, len(o), "price rows,", int(o.win.notna().sum()), "with a winner's price")


def load(sport: str, fresh: bool = False) -> tuple[pd.DataFrame, dict]:
    """Everything known about a sport: the base kept in the project, and what was played since."""
    d = pd.read_csv(HOLD / f"{sport}.csv.gz", dtype={"id": str}, low_memory=False)
    d["ko"] = pd.to_datetime(d.ko, utc=True)
    who, last = json.loads((HOLD / f"{sport}_who.json").read_text()), d.ko.max()
    p = HOLD / f"{sport}_new.csv.gz"
    new = pd.read_csv(p, dtype={"id": str}, low_memory=False) if p.exists() else pd.DataFrame(columns=COLS)
    if len(new):
        new["ko"] = pd.to_datetime(new.ko, utc=True)
    if fresh:
        held = max(last, new.ko.max()) if len(new) else last
        got, w = lately(sport, max(held.date() - timedelta(days=3), datetime.now(timezone.utc).date() - timedelta(days=60)))
        who |= w
        new = pd.concat([new, got]) if len(new) else got
        new = new[~new.id.isin(d.id)].drop_duplicates("id", keep="last").sort_values(["ko", "id"])
        if len(new):
            new.to_csv(p, index=False, compression={"method": "gzip", "mtime": 0})
        if sport == "tennis":
            tour.fresh(set(new.home) | set(new.away) if len(new) else ())
    d = pd.concat([d, new[~new.id.isin(d.id)]], ignore_index=True).sort_values(["ko", "id"]).reset_index(drop=True) if len(new) else d
    o = [pd.read_csv(q, dtype={"id": str}) for q in (HOLD / f"{sport}_odds.csv.gz", HOLD / f"{sport}_odds_new.csv") if q.exists()]
    if fresh and sport != "tennis":
        held = pd.concat(o) if o else pd.DataFrame(columns=["id", "win", "hcp", "tot"])
        more = odds(sport, d[d.ko > last], held, limit=400)
        more = more[more.id.isin(new.id) | (more.win.notna() & (sport == "rugby"))]
        if len(more):
            more.round(4).to_csv(HOLD / f"{sport}_odds_new.csv", index=False)
        o = [held, more]
    d = d.merge(pd.concat(o).drop_duplicates("id", keep="last"), "left", "id") if o else d.assign(win=np.nan, hcp=np.nan, tot=np.nan)
    d["day"] = (d.ko - pd.Timedelta(hours=9)).dt.tz_localize(None).dt.normalize()         # a night's games belong to one day, wherever they are played
    return d, who


if __name__ == "__main__":
    for s in [a for a in sys.argv[1:] if a in SPORTS] or SPORTS:
        if "base" in sys.argv:
            base(s)
        else:
            print(s, len(load(s, fresh=True)[0]))
    print(*TROUBLE[:10], sep="\n")
