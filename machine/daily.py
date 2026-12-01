"""The 9am run: observe today's fixtures, research them, decide, publish.

    python -m machine.daily            # live (needs API_FOOTBALL_KEY)
    python -m machine.daily --date 2026-11-22
"""
from __future__ import annotations

import argparse
import json
import math
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from . import parameters as P
from .apifootball import ApiFootball, BudgetExceeded
from .config import (COMPETITIONS, GATES, MAX_FIXTURES, MLS, MLS_MAX, MLS_MIN, OVERNIGHT_UNTIL,
                     RESERVED_REQUESTS, TIMEZONE, WEIGHTS)
from . import elo
from . import players as PL
from .simulate import MatchExpectation
from .statlines import anchor_stats
from .anomaly import calls, scan
from .decide import accumulator, evaluate, pick_of_the_day
from .history import load
from .market import anchor_goals, market_probs, parse_odds
from .models import fit_league
from .teams import match

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "data" / "state"
PICKS = ROOT / "data" / "picks"
APP_LATEST = ROOT / "app" / "latest.json"
CATALOG = json.loads((ROOT / "machine" / "catalog" / "markets.json").read_text())
TZ = ZoneInfo(TIMEZONE)


def load_state() -> dict:
    """Learned weights and gates; falls back to the starting beliefs."""
    path = STATE / "brain.json"
    if path.exists():
        return json.loads(path.read_text())
    return {"weights": WEIGHTS, "gates": GATES, "performance_shrink": None, "version": 0}


# ------------------------------------------------------------------ observe
ALL_COMPS = {**COMPETITIONS, **MLS}


def window_end(day: str) -> datetime:
    h, m = map(int, OVERNIGHT_UNTIL.split(":"))
    return datetime.fromisoformat(day).replace(hour=h, minute=m, tzinfo=TZ) + timedelta(days=1)


def choose_fixtures(all_fixtures: list, now: datetime, until: datetime, comps: dict, limit: int,
                    size=None) -> list:
    """By competition priority, spreading the slots across leagues
    (round-robin). Equal value: no club is favoured, not even ours."""
    keep, seen = [], set()
    for f in all_fixtures:
        lid = f["league"]["id"]
        if lid not in comps or f["fixture"]["status"]["short"] != "NS" or f["fixture"]["id"] in seen:
            continue
        ko = datetime.fromisoformat(f["fixture"]["date"])
        if not (now < ko <= until):
            continue
        seen.add(f["fixture"]["id"])
        keep.append((comps[lid][1], ko, f))
    rest, chosen = keep, []
    for prio in sorted({x[0] for x in rest}):
        by_league = {}
        # within a league the biggest match first (both teams' points per game)
        rank = (lambda x: (-size(x[2]), x[1])) if size else (lambda x: x[1])
        for x in sorted((x for x in rest if x[0] == prio), key=rank):
            by_league.setdefault(x[2]["league"]["id"], []).append(x[2])
        while any(by_league.values()) and len(chosen) < limit:
            for lid in list(by_league):
                if by_league[lid] and len(chosen) < limit:
                    chosen.append(by_league[lid].pop(0))
        if len(chosen) >= limit:
            break
    return chosen[:limit]


def weather(city: str | None, country: str | None, kickoff: datetime) -> dict | None:
    if not city:
        return None
    try:
        q = urllib.parse.urlencode({"name": city, "count": 1})
        with urllib.request.urlopen(f"https://geocoding-api.open-meteo.com/v1/search?{q}", timeout=20) as r:
            g = json.loads(r.read()).get("results") or []
        if not g:
            return None
        lat, lon = g[0]["latitude"], g[0]["longitude"]
        q = urllib.parse.urlencode({"latitude": lat, "longitude": lon, "timezone": "UTC",
                                    "hourly": "precipitation,wind_speed_10m,temperature_2m",
                                    "start_date": kickoff.date().isoformat(),
                                    "end_date": kickoff.date().isoformat()})
        with urllib.request.urlopen(f"https://api.open-meteo.com/v1/forecast?{q}", timeout=20) as r:
            h = json.loads(r.read())["hourly"]
        i = min(kickoff.astimezone(ZoneInfo("UTC")).hour, len(h["time"]) - 1)
        return {"rain_mm": h["precipitation"][i] or 0.0, "wind_kmh": h["wind_speed_10m"][i] or 0.0,
                "temp_c": h["temperature_2m"][i] or 0.0}
    except Exception:
        return None


def form_from(fixtures: list, team_id: int) -> dict | None:
    rows = sorted(fixtures, key=lambda f: f["fixture"]["date"], reverse=True)[:5]
    if not rows:
        return None
    gf = ga = 0; rec = ""
    for f in rows:
        home = f["teams"]["home"]["id"] == team_id
        a, b = (f["goals"]["home"], f["goals"]["away"]) if home else (f["goals"]["away"], f["goals"]["home"])
        if a is None or b is None:
            continue
        gf += a; ga += b
        rec += "W" if a > b else "D" if a == b else "L"
    return {"n": len(rec), "gf": gf, "ga": ga, "record": rec,
            "last_date": rows[0]["fixture"]["date"], "last_fixture_id": rows[0]["fixture"]["id"]}


def table_from_history(history: pd.DataFrame, code: str, day: str) -> list[dict]:
    """League table computed from this season's results (football-data)."""
    d = history[(history["league"] == code) & (history["date"] < pd.Timestamp(day))]
    if d.empty:
        return []
    d = d[d["season"] == d["season"].max()]
    pts, gp, gd = {}, {}, {}
    for r in d.itertuples():
        for t, f, a in ((r.home, r.hg, r.ag), (r.away, r.ag, r.hg)):
            pts[t] = pts.get(t, 0) + (3 if f > a else 1 if f == a else 0)
            gp[t] = gp.get(t, 0) + 1
            gd[t] = gd.get(t, 0) + f - a
    order = sorted(pts, key=lambda t: (-pts[t], -gd[t]))
    return [{"rank": i + 1, "team": t, "points": pts[t], "played": gp[t]} for i, t in enumerate(order)]


def form_from_history(history: pd.DataFrame, code: str, team: str, day: str) -> dict | None:
    d = history[(history["league"] == code) & (history["date"] < pd.Timestamp(day)) &
                ((history["home"] == team) | (history["away"] == team))].tail(5)
    if d.empty:
        return None
    gf = ga = 0; rec = ""
    for r in d.itertuples():
        f, a = (r.hg, r.ag) if r.home == team else (r.ag, r.hg)
        gf += int(f); ga += int(a); rec += "W" if f > a else "D" if f == a else "L"
    return {"n": len(rec), "gf": gf, "ga": ga, "record": rec,
            "last_date": d["date"].iloc[-1].strftime("%Y-%m-%dT%H:%M:%S+00:00")}


RESULTS = ROOT / "data" / "results"


def archive_results(api: ApiFootball, day: str, days_back: int = 1) -> list[dict]:
    """Keep a compact archive of finished top-competition fixtures (all
    competitions, including Europe and internationals). One request per day
    not yet archived; later runs reuse the archive."""
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = []
    for k in range(1, days_back + 1):
        dd = (datetime.fromisoformat(day) - timedelta(days=k)).date().isoformat()
        path = RESULTS / f"{dd}.json"
        if not path.exists():
            try:
                fx = api.get("fixtures", date=dd, timezone=TIMEZONE)
            except Exception as exc:
                print("results archive:", dd, exc)
                continue
            keep = [{"id": f["fixture"]["id"], "date": f["fixture"]["date"], "league": f["league"]["id"],
                     "status": f["fixture"]["status"]["short"],
                     "home": f["teams"]["home"]["id"], "away": f["teams"]["away"]["id"],
                     "home_name": f["teams"]["home"]["name"], "away_name": f["teams"]["away"]["name"],
                     "hg": f["goals"]["home"], "ag": f["goals"]["away"],
                     "hg1": f["score"]["halftime"]["home"], "ag1": f["score"]["halftime"]["away"]}
                    for f in fx if f["league"]["id"] in ALL_COMPS]
            path.write_text(json.dumps(keep))
        out += json.loads(path.read_text())
    return out


def pressure(table: list, row: dict) -> str | None:
    n = len(table)
    pts = {r["rank"]: r["points"] for r in table}
    p, rank = row["points"], row["rank"]
    if rank <= 3 and pts.get(1, p) - p <= 6:
        return "title"
    if 4 <= rank <= 8 and abs(p - pts.get(4 if rank > 4 else 5, p)) <= 4:
        return "European places"
    if rank >= n - 5 and abs(p - pts.get(n - 2, p)) <= 5:
        return "relegation"
    return None


def build_lineups(d: dict, api=None, fd_code=None, lid=None) -> None:
    """Predicted XI per side from the player memory (ESPN first, free)."""
    from .espn import remember_team
    d["lineup"] = {}
    for side in ("home", "away"):
        t = d[side]
        code = fd_code or d.get("league_code") or t.get("fd_league")
        try:
            t["espn"] = remember_team(t["id"], t["name"], code, lid or d["competition"]["id"])
        except Exception as exc:
            t["espn"] = {"found": False, "error": str(exc)[:80]}
        last = (d.get("form", {}).get(side) or {}).get("last_fixture_id")
        if not t["espn"].get("matches") and last and api is not None and api.remaining > RESERVED_REQUESTS + 2:
            PL.remember_match(api, last)  # fallback: one API request
        out_names = {p["name"] for p in (d.get("injuries") or {}).get(side, []) if p["type"] == "Missing Fixture"}
        pred = PL.predicted_xi(t["id"], out_names)
        keep = ("name", "pos", "share90", "avg_minutes", "pens", "apps", "starts", "w", "id")
        slim = lambda ps: [{k: p[k] for k in keep} for p in ps]
        d["lineup"][side] = {
            "known": pred["known"], "matches": pred["profile"]["matches"],
            "xi": slim(pred["xi"]), "out": slim(pred["out"]), "in": slim(pred["in"]),
            "bench": slim([p for p in pred["profile"]["players"].values()
                           if p["id"] not in {x["id"] for x in pred["xi"]} and p["apps"] > p["starts"]]),
            "importance_out": PL.importance_out(pred) if pred["known"] else 0.0}


NATIONAL_COMPS = {1, 4, 5, 6, 9, 10, 29, 32, 34}
NEUTRAL_COMPS = {1, 4, 6, 9}


def apply_elo(d: dict, models: dict | None = None) -> None:
    """Cross-league / international research: base expectation from the
    Vigil Elo, each club's own domestic model for style, and the European
    league-phase table for context."""
    if d.get("league_code") or (d.get("base") and d.get("base_source") != "elo"):
        return
    lid = d["competition"]["id"]
    if models:
        d["side_models"] = {s: models[d[s]["fd_league"]] for s in ("home", "away")
                            if d[s].get("fd_league") in models and d[s].get("fd_name")}
    if not d.get("standings"):
        table = elo.league_phase(lid, d["kickoff"][:10])
        if table:
            st = {"games_per_team": table[0]["games"], "kind": "league phase"}
            for s in ("home", "away"):
                r = elo.find(d[s]["name"], table)
                if r:
                    st[s] = {**r, "pressure": elo.phase_pressure(table, r)}
            if "home" in st or "away" in st:
                d["standings"] = st
    nat = lid in NATIONAL_COMPS
    e = elo.expectation(d["home"]["name"], d["away"]["name"], national=nat, neutral=nat and lid in NEUTRAL_COMPS)
    if not e:
        return
    d["base"] = MatchExpectation(e["lam_h"], e["lam_a"])
    d["base_source"] = "elo"
    d["history_coverage"] = 0.85 * e["coverage"]
    d["elo"] = {"home": round(e["home"][1]["r"]), "away": round(e["away"][1]["r"]),
                "home_as": e["home"][0], "away_as": e["away"][0]}


def gather(api: ApiFootball, day: str, now: datetime, models: dict, history: pd.DataFrame,
           existing: dict | None = None, fixtures: list | None = None, lineup_api: bool = True) -> list[dict]:
    until = window_end(day)
    pool = [] if fixtures is not None else api.get("fixtures", date=day, timezone=TIMEZONE)
    try:  # matches after midnight up to 06:00 (e.g. MLS) live on tomorrow's list
        if fixtures is None:
            pool = pool + api.get("fixtures", date=(until.date()).isoformat(), timezone=TIMEZONE)
    except Exception as exc:
        print("tomorrow's fixtures:", exc)
    ppg = {}
    def size(f):
        code = ALL_COMPS.get(f["league"]["id"], (None, None, None))[2]
        if not code:  # Europe/internationals: rank by Vigil Elo
            nat = f["league"]["id"] in NATIONAL_COMPS
            rs = [elo.lookup(f["teams"][s]["name"], nat) for s in ("home", "away")]
            return sum((r[1]["r"] if r else 1450.0) for r in rs) / 400
        if code not in ppg:
            table = table_from_history(history, code, day)
            ppg[code] = {r["team"]: r["points"] / max(r["played"], 1) for r in table}
        names = list(ppg[code])
        get = lambda n: ppg[code].get(match(n, names), 1.3) if names else 1.3
        return get(f["teams"]["home"]["name"]) + get(f["teams"]["away"]["name"])
    if fixtures is not None:
        main, mls = fixtures, []
    else:
        main = choose_fixtures(pool, now, until, COMPETITIONS, MAX_FIXTURES, size)
        mls = choose_fixtures(pool, now, until, MLS, MLS_MAX)
    recent = archive_results(api, day)
    dossiers, tables = [], {}
    existing = existing or {}
    for f in main + mls:
        corner = "mls" if f["league"]["id"] in MLS else "main"
        if f["fixture"]["id"] in existing:  # already researched today: reuse
            dossiers.append(existing[f["fixture"]["id"]])
            continue
        # MLS research is skipped only if the budget can't cover its minimum
        if api.remaining <= RESERVED_REQUESTS:
            print("Budget reserve reached: stopping research early")
            break
        lid, season = f["league"]["id"], f["league"]["season"]
        name, _, fd_code = ALL_COMPS[lid]
        home, away = f["teams"]["home"], f["teams"]["away"]
        ko = datetime.fromisoformat(f["fixture"]["date"])
        d = {"fixture_id": f["fixture"]["id"], "kickoff": f["fixture"]["date"], "corner": corner,
             "league_code": fd_code,
             "competition": {"id": lid, "name": name,
                             "knockout": any(w in (f["league"].get("round") or "") for w in ("Final", "Round of", "Play-off"))},
             "round": f["league"].get("round"), "venue": f["fixture"].get("venue", {}),
             "home": {"id": home["id"], "name": home["name"], "logo": home.get("logo")},
             "away": {"id": away["id"], "name": away["name"], "logo": away.get("logo")}}
        gaps = []
        def attempt(label, fn):
            try:
                fn()
            except BudgetExceeded as exc:
                gaps.append(f"{label}: request budget reached"); raise
            except Exception as exc:
                gaps.append(f"{label}: {exc}"); print(d["home"]["name"], "v", d["away"]["name"], label, exc)
        lm = models.get(fd_code) if fd_code else None
        try:
            def names():
                if lm:
                    teams = lm.stats["goals"].teams
                    d["home"]["fd_name"] = match(home["name"], teams)
                    d["away"]["fd_name"] = match(away["name"], teams)
                    d["league_model"] = lm
                    if d["home"]["fd_name"] and d["away"]["fd_name"]:
                        d["base"] = lm.expectation(d["home"]["fd_name"], d["away"]["fd_name"])
                        d["history_coverage"] = lm.coverage(d["home"]["fd_name"], d["away"]["fd_name"])
                else:  # Europe/internationals: look each team up in every domestic model
                    from .v1 import cups as CU
                    first = CU.HOME.get(CU.CODE_OF.get(lid)) or []     # a domestic cup: its own country's leagues first
                    order = sorted(models.items(), key=lambda kv: kv[0] not in first)
                    for side, t in (("home", home), ("away", away)):
                        for code, m in order:
                            nm = match(t["name"], m.stats["goals"].teams)
                            if nm:
                                d[side]["fd_name"], d[side]["fd_league"] = nm, code
                                break
                    apply_elo(d, models)  # ...and put both on one scale with the Vigil Elo
            attempt("history", names)

            def mkt():
                d["quotes"] = parse_odds(api.get("odds", fixture=d["fixture_id"]))
                d["fair"] = market_probs(d["quotes"])
                rho = lm.rho if lm else -0.05
                half1 = lm.stats["goals"].half1 if lm else 0.45
                prior = (d["base"].lam_h, d["base"].lam_a) if d.get("base") else (1.45, 1.15)
                d["anchored"], d["anchor_error"] = anchor_goals(d["fair"], rho, half1, prior)
                d["anchored"].stats = d["base"].stats if d.get("base") else {}
            attempt("odds", mkt)

            def standings():
                if not (fd_code and d["home"].get("fd_name")):
                    return
                if fd_code not in tables:
                    tables[fd_code] = table_from_history(history, fd_code, day)
                table = tables[fd_code]
                by = {r["team"]: r for r in table}
                d["standings"] = {"games_per_team": 2 * (len(table) - 1)}
                for side in ("home", "away"):
                    r = by.get(d[side].get("fd_name"))
                    if r:
                        d["standings"][side] = {**r, "pressure": pressure(table, r)}
            attempt("standings", standings)

            def squad():
                inj = api.get("injuries", fixture=d["fixture_id"])
                d["injuries"] = {"home": [], "away": []}
                for i in inj:
                    side = "home" if i["team"]["id"] == home["id"] else "away"
                    d["injuries"][side].append({"name": i["player"]["name"], "type": i["player"].get("type", ""),
                                                "reason": i["player"].get("reason", "")})
            attempt("injuries", squad)

            def form():
                d["form"], d["rest_days"] = {}, {}
                for side, t in (("home", home), ("away", away)):
                    code = fd_code or d[side].get("fd_league")
                    fm = form_from_history(history, code, d[side]["fd_name"], day) if code and d[side].get("fd_name") else None
                    # the results archive also sees cup, European and international games
                    played = [r for r in recent if t["id"] in (r["home"], r["away"]) and r["status"] in ("FT", "AET", "PEN")]
                    if played:
                        last = max(played, key=lambda r: r["date"])
                        if not fm or last["date"] > fm["last_date"]:
                            fm = dict(fm or {"n": 0, "gf": 0, "ga": 0, "record": ""})
                            fm["last_date"] = last["date"]
                        fm["last_fixture_id"] = last["id"]
                    if fm:
                        d["form"][side] = fm
                        d["rest_days"][side] = (ko - datetime.fromisoformat(fm["last_date"])).days
            attempt("form", form)

            def lineups():
                build_lineups(d, api if lineup_api else None, fd_code, lid)
            attempt("lineups", lineups)

            def ext():
                ref = f["fixture"].get("referee")
                if ref and fd_code == "E0":
                    surname = ref.split(",")[0].split()[-1]
                    h = history[(history["league"] == "E0") & history["referee"].fillna("").str.contains(surname)]
                    lg = history[history["league"] == "E0"]
                    if len(h) >= 10:
                        ratio = (h["hy"] + h["ay"]).mean() / (lg["hy"] + lg["ay"]).mean()
                        shrunk = 1 + (ratio - 1) * len(h) / (len(h) + 30)
                        d["referee"] = {"name": ref, "cards_ratio": shrunk, "games": len(h)}
            attempt("external", ext)
        except BudgetExceeded:
            d["incomplete"] = True
        d["data_gaps"] = gaps
        dossiers.append(d)
    return dossiers


# ---------------------------------------------------------- understand+decide
def catalog_for(state: dict) -> list[dict]:
    """The catalog with licences the Machine has earned since."""
    granted = state.get("licences", {})
    return [{**e, "licence": granted[e["market"]]} if e["market"] in granted and "rule" in e
            and not e.get("assumed") else e for e in CATALOG
            if not (e.get("rule") or {}).get("player_slot")]  # per-player markets live in machine.funnel


def analyse(dossiers: list[dict], state: dict) -> list[dict]:
    out = []
    catalog = catalog_for(state)
    for d in dossiers:
        apply_elo(d)
        if d.get("anchored") and d.get("quotes"):
            d["anchored"], d["stat_anchor"] = anchor_stats(d["anchored"], d["quotes"])
        d["anomalies"] = scan(d)  # noticed and logged; no influence until proven
        if not d.get("anchored"):
            out.append({"verdict": "NO BET", "reasons": ["Not enough data was gathered for this fixture"]})
            continue
        results = {name: (fn(d, state.get("performance_shrink")) if name == "performance" else fn(d))
                   for name, fn in P.ALL.items()}
        dec = evaluate(d, results, catalog, state["weights"], state["gates"])
        an = d["anomalies"]
        dec["anomalies"] = {"gap": an.get("gap"), "flags": [t for _, t in an["flags"]],
                            "home": an["home"], "away": an["away"]}
        out.append(dec)
    return out


def _exp_to_dict(e):
    return None if e is None else {"lam_h": e.lam_h, "lam_a": e.lam_a, "rho": e.rho,
                                   "goal_1h_share": e.goal_1h_share, "stats": e.stats}


def _exp_from_dict(x):
    from .simulate import MatchExpectation
    if not x:
        return None
    return MatchExpectation(x["lam_h"], x["lam_a"], x["rho"], x["goal_1h_share"],
                            {k: tuple(v) for k, v in x["stats"].items()})


def save_dossiers(day: str, dossiers: list[dict]) -> None:
    out = []
    for d in dossiers:
        x = {k: v for k, v in d.items() if k not in ("league_model", "side_models", "base", "anchored")}
        x["base"], x["anchored"] = _exp_to_dict(d.get("base")), _exp_to_dict(d.get("anchored"))
        out.append(x)
    path = ROOT / "data" / "dossiers"
    path.mkdir(parents=True, exist_ok=True)
    (path / f"{day}.json").write_text(json.dumps(out, default=float))


def load_dossiers(day: str, models: dict | None = None) -> list[dict]:
    path = ROOT / "data" / "dossiers" / f"{day}.json"
    if not path.exists():
        return []
    out = []
    for d in json.loads(path.read_text()):
        d["base"], d["anchored"] = _exp_from_dict(d.get("base")), _exp_from_dict(d.get("anchored"))
        code = ALL_COMPS.get(d["competition"]["id"], (None, None, None))[2]
        if models and code in models:
            d["league_model"] = models[code]
        apply_elo(d, models)
        out.append(d)
    return out


def load_challenger() -> dict | None:
    path = STATE / "challenger.json"
    return json.loads(path.read_text()) if path.exists() else None


def publish(day: str, dossiers: list[dict], decisions: list[dict], used: int, state: dict) -> Path:
    rows = []
    for d, dec in zip(dossiers, decisions):
        rows.append({"fixture_id": d["fixture_id"], "kickoff": d["kickoff"],
                     "corner": d.get("corner", "main"), "league_code": d.get("league_code"),
                     "competition": d["competition"]["name"], "round": d.get("round"),
                     "home": d["home"]["name"], "away": d["away"]["name"],
                     "home_fd": d["home"].get("fd_name"), "away_fd": d["away"].get("fd_name"),
                     "home_logo": d["home"].get("logo"), "away_logo": d["away"].get("logo"), **dec})
    main = [r for r in rows if r["corner"] == "main"]
    mls = [r for r in rows if r["corner"] == "mls"]
    potd = pick_of_the_day(main)
    for i, r in enumerate(main):
        r["pick_of_the_day"] = i == potd
    acca = accumulator(main)
    if acca:
        acca["legs"] = [main[i]["fixture_id"] for i in acca["legs"]]
    fixtures = main + mls
    doc = {"date": day, "generated_at": datetime.now(TZ).isoformat(timespec="minutes"),
           "brain_version": state.get("version", 0), "requests_used": used,
           "pick_of_the_day": potd, "accumulator": acca, "fixtures": fixtures}
    PICKS.mkdir(parents=True, exist_ok=True)
    path = PICKS / f"{day}.json"
    text = json.dumps(doc, indent=1, default=float)
    path.write_text(text)
    (PICKS / "latest.json").write_text(text)
    if PICKS == ROOT / "data" / "picks":  # never from tests or previews
        from .feed import build_history, write_public
        write_public(doc)  # the app only ever sees the number
        (ROOT / "app" / "calls.json").write_text(json.dumps(
            {"date": day, "calls": calls(dossiers, decisions, day)}, indent=1))
        build_history()
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date")
    ap.add_argument("--replay", action="store_true",
                    help="re-decide from saved research without using API requests")
    ap.add_argument("--refresh", action="store_true",
                    help="re-select today's matches; research only the ones not done yet")
    a = ap.parse_args()
    now = datetime.now(TZ)
    day = a.date or now.date().isoformat()
    state = load_state()
    history = load(refresh_current=True)
    as_of = pd.Timestamp(day)
    models = {code: fit_league(history, code, as_of)
              for code in {c[2] for c in ALL_COMPS.values() if c[2]}}
    if a.replay:
        dossiers = load_dossiers(day, models)
        for d in dossiers:  # fill lineups from the free ESPN memory if missing
            if not all((d.get("lineup") or {}).get(s_, {}).get("known") for s_ in ("home", "away")):
                build_lineups(d)
        save_dossiers(day, dossiers)
        old = json.loads((PICKS / f"{day}.json").read_text()) if (PICKS / f"{day}.json").exists() else {}
        decisions = analyse(dossiers, state)
        before = {f["fixture_id"]: f for f in old.get("fixtures", [])}
        keep = 0
        for i, d in enumerate(dossiers):  # never change a pick after kickoff
            f = before.get(d["fixture_id"])
            if f and datetime.fromisoformat(d["kickoff"]) <= now:
                decisions[i] = {k: v for k, v in f.items() if k not in (
                    "fixture_id", "kickoff", "corner", "league_code", "competition", "round", "home", "away",
                    "home_fd", "away_fd", "home_logo", "away_logo", "pick_of_the_day")}
                keep += 1
        path = publish(day, dossiers, decisions, old.get("requests_used", 0), state)
        print(f"{day}: replayed {len(dossiers)} fixtures ({keep} already started kept as published) -> {path}")
        return
    api = ApiFootball(day=day)
    existing = {d["fixture_id"]: d for d in load_dossiers(day, models)} if a.refresh else None
    dossiers = gather(api, day, now, models, history, existing)
    save_dossiers(day, dossiers)
    decisions = analyse(dossiers, state)
    path = publish(day, dossiers, decisions, api.used, state)
    challenger = load_challenger()
    if challenger:  # the challenger brain decides in the shadows, same data
        shadow = analyse(dossiers, challenger)
        cdir = ROOT / "data" / "journal" / "challenger"
        cdir.mkdir(parents=True, exist_ok=True)
        (cdir / f"{day}.json").write_text(json.dumps(
            [{"fixture_id": d["fixture_id"], **x} for d, x in zip(dossiers, shadow)], default=float))
    try:  # weekly: current coaches for the Clubs tab (4 requests)
        from .hubs import refresh
        if refresh(api):
            print("Clubs tab: coaches refreshed")
    except Exception as exc:
        print("Clubs tab coaches:", exc)
    n = sum(1 for x in decisions if x["verdict"] == "PICK")
    print(f"{day}: {len(dossiers)} fixtures, {n} picks, {api.used} requests -> {path}")


if __name__ == "__main__":
    main()
