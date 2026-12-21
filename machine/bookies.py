"""Real bookmaker prices, free and keyless: Nigerian bookmakers first, then European ones (21 Dec 2026).

    1  SportyBet (Nigeria)   its own website's JSON: every market it prices for a match (hundreds), named exactly as
                             the 800+ market list was written (machine/catalog/markets.json)
    2  1xBet (Nigeria)       its own website's JSON: the main markets
    3  ESPN                  DraftKings and Bet365 (machine/espnodds.py), read by the night run already
    4  football-data.co.uk   fixtures.csv: Bet365, Pinnacle and the market average for this week's league games

These are unofficial (what the bookmakers' own pages load), so any one can change or block without warning: each
failure is recorded and the next source carries on. Only when no bookmaker prices a market does the Machine show
its own price, and it says so.

Each source returns matches in API-Football's shape, so machine.market.parse_odds reads them all the same way. A
market already named as in the catalog arrives as "@<market>" and maps by name.

    python -m machine.bookies probe     (which sources answer, from here, today)
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from . import market as M
from . import teams as T

UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36",
      "Accept": "application/json, text/plain, */*"}
SPORTY = "https://www.sportybet.com/api/ng/factsCenter"
XBET = "https://1xbet.ng/LineFeed"
FD = "https://www.football-data.co.uk/fixtures.csv"
STATUS: dict = {}            # source -> "ok N" / "failed: why" (the night run records it for Bisi)


def _get(url: str, timeout: int = 25):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
    return json.loads(raw) if raw[:1] in (b"{", b"[") else raw.decode("utf-8", "replace")


def _ms(t) -> datetime:
    return datetime.fromtimestamp(int(t) / 1000, tz=timezone.utc)


# ---------------------------------------------------------------- SportyBet names -> the catalog's
STOP = {"team", "the", "number", "of", "-", "goals", "total", "first", "half", "ht", "second"}
ALIAS = {                                  # SportyBet name (line stripped) -> catalog market
    "1st Goal": "Next Goal", "1st Half - 1st Goal": "1st Half - Next Goal",
    "Asian Handicap": "Handicap", "1st Half - Asian Handicap": "1st Half - Handicap", "2nd Half - Asian Handicap": "2nd Half - Handicap",
    "2nd Half - Handicap": "2nd Half - Handicap X:Y",
    "Home Team Over/Under": "Home O/U", "Away Team Over/Under": "Away O/U",
    "1st half - Home Team Over/Under": "1st Half - Home O/U", "1st half - Away Team Over/Under": "1st Half - Away O/U",
    "2nd Half - Home Team Over/Under": "2nd Half - Home Team Total", "2nd Half - Away Team Over/Under": "2nd Half - Away Team Total",
    "Excluded Number of Goals - First Half": "Excluded Goals - 1st Half",
    "Half Time/Full Time": "Halftime/Fulltime", "Half Time/Full Time Correct Score": "Halftime/fulltime correct score",
    "1st Half - 1X2 & Over/Under": "1st Half - 1X2 & Total", "2nd Half - 1X2 & Over/Under": "2nd Half - 1X2 & Total",
    "Halftime/Fulltime & Over/Under": "Halftime/Fulltime & Total", "Halftime/Fulltime & 1st Half Over/Under": "HT/FT & 1st Half Total",
    "Halftime/Fulltime & Exact Goals": "HT/FT & Exact Goals",
    "Double Chance & Over/Under": "Double Chance & Total", "Half-time Double Chance & Total Goals": "HT DC and Over/Under",
    "2nd Half Double Chance & Total Goals": "2nd Half DC and Over/Under",
    "1st Half - Double Chance & GG/NG": "1st Half - DC & GG/NG", "2nd Half -  Double Chance & GG/NG": "2nd Half - DC & GG/NG",
    "1st Goal & 1X2": "Xth Goal & 1X2", "Home Team Goals": "Home Team Exact Goals", "Away Team Goals": "Away Team Exact Goals",
    "Teams to Score": "Which Team To Score", "Goal in Both Halves": "Both Halves Over 0.5",
    "When will the 1st goal be scored (10 min interval)": "Xth Goal Scored (10 Min)",
    "When will the 1st goal be scored (15 min interval)": "Xth Goal Scored (15 Min)",
    "1st Half Result or Match Result": "1st H Res Or Match Res", "Corners - 1X2": "Corners 1X2", "Offsides 1X2": "1X2 Offsides",
    "1st Half Offsides 1X2": "First Half Offsides 1X2", "1st Half - Bookings 1X2": "1st Half - Booking 1X2",
    "Booking Points-Over/Under": "Total Booking Points", "Home Exact Bookings": "Home Team Exact Bookings",
    "Away Exact Bookings": "Away Team Exact Bookings", "Home Sending Off": "Home Team Sending Off",
    "Away Sending Off": "Away Team Sending Off", "1st Half - Home Sending Off": "1st Half - Home Team Sending Off",
    "1st Booking": "Xth Booking", "1st Half - 1st Booking": "1st Half - Xth Booking", "1st Corner": "Xth Corner",
    "1st Half - 1st Corner": "1st Half - Xth Corner", "Home Corner Range": "Home Team Corner Range",
    "Away Corner Range": "Away Team Corner Range", "1st Half Corners - Over/Under": "1st Half - Total Corners",
    "1st Half Home Team Corners": "1st Half - Home Total Corners", "1st Half Away Team Corners": "1st Half - Away Total Corners",
    "1st Half Home Team Total Bookings": "1st Half - Home Total Bookings", "1st Half Away Team Total Bookings": "1st Half - Away Total Bookings",
    "1st Half Bookings - Over/Under": "1st Half - Total Bookings",
    "1st Half Home Team Shots on Target Over/Under": "1st H Home Shots on Target O/U",
    "1st Half Away Team Shots on Target Over/Under": "1st H Away Shots on Target O/U",
    "Home Team Shots on Target Over/Under": "Home Team Shots on Target O/U", "Away Team Shots on Target Over/Under": "Away Team Shots on Target O/U",
    "1st Half Home Team Shots Over/Under": "1st Half Home Team Shots O/U", "1st Half Away Team Shots Over/Under": "1st Half Away Team Shots O/U",
    "1st Half Home Team Offsides Over/Under": "1st Half Home Offsides O/U", "1st Half Away Team Offsides Over/Under": "1st Half Away Offsides O/U",
    "Home Team Offsides Over/Under": "Home Offsides Over/Under", "Away Team Offsides Over/Under": "Away Offsides Over/Under",
    "1st Half Home Team Fouls Over/Under": "1st Half Home Team Fouls Total", "1st Half Away Team Fouls Over/Under": "1st Half Away Team Fouls Total",
    "1st Half Shots On Target Over/Under": "1st Half Shots On Target Total",
    "Home Multigoals": "Home Team Multigoals", "Away Multigoals": "Away Team Multigoals",
    "Home Team or Any Clean Sheet": "Home Or Any Clean Sheet", "Away Team or Any Clean Sheet": "Away Or Any Clean Sheet",
    "No Draw Both Teams To Score Yes/No": "No Draw Both Teams To Score Y/N", "Both Teams to Score in Both Halves Yes/No": "GG in Both Halves Yes/No",
    "Home Team to Win to Nil": "Home Team Win To Nil", "Away Team to Win to Nil": "Away Team Win To Nil",
    "1st Half Home Team to Win to Nil": "HT Home to Win to Nil Yes/No", "1st Half Away Team to Win to Nil": "HT Away to Win to Nil Yes/No",
    "2nd Half Home Team to Win to Nil": "2nd Half Home to Win to Nil Y/N", "2nd Half Away Team to Win to Nil": "2nd Half Away to Win to Nil Y/N",
    "Half-time Home Team Total Goals Odd or Even": "HT Home Total Odd/Even", "Half-time Away Team Total Goals Odd or Even": "HT Away Total Odd/Even",
    "2nd Half Home Team Total Goals Odd or Even": "2nd Half Home Total Odd/Even", "2nd Half Away Team Total Goals Odd or Even": "2nd Half Away Total Odd/Even",
    "2nd Half - 1st Goal": "2nd Half - Xth Goal", "Double Chance & 1st Half GG/NG": "DC & 1st Half Both Teams Score",
    "Double Chance & 2nd Half GG/NG": "DC & 2nd Half Both Teams Score",
    "1st Half -Home Exact Corners": "1st Half - Home Exact Corners", "1st Half -Away Exact Corners": "1st Half - Away Exact Corners",
}
def _key(s):
    s = re.sub(r"\bHT\b|Half[- ]time", "1st Half", s, flags=re.I)
    s = re.sub(r"Over/Under|O/U|Total", " total ", s, flags=re.I)
    toks = re.findall(r"[a-z0-9/]+", s.lower())
    return " ".join(t for t in toks if t not in STOP)

NAMES = {m for m, _ in M.BY}
KEYS: dict = {}
for _n in NAMES:
    KEYS.setdefault(_key(_n), []).append(_n)


def canon(desc, home="", away=""):
    """SportyBet's market name -> the catalog's, or None."""
    s = desc
    for name, side in ((home, "Home Team"), (away, "Away Team")):
        if name and name in s:
            s = s.replace(name, side)
    s = re.sub(r" at any time$", "", s)
    s = re.sub(r"\s*\[[^\]]*\]$", "", s)
    s = re.sub(r" -?\+?\d+(\.\d+)?$| \d+:\d+$", "", s)
    if s in ALIAS:
        return ALIAS[s]
    if s in NAMES:
        return s
    s2 = s.replace("Excluded Number of Goals", "Excluded Goals").replace("Home Team to", "Home To").replace("Away Team to", "Away To")
    if s2 in NAMES:
        return s2
    c = KEYS.get(_key(s2)) or []
    return c[0] if len(c) == 1 else None


# ---------------------------------------------------------------- 1 SportyBet
def sportybet(days: int = 2, pages: int = 12) -> list[dict]:
    """Every football match SportyBet lists for the next `days`, with every market it prices."""
    out, seen = [], set()
    for page in range(1, pages + 1):
        q = urllib.parse.urlencode({"sportId": "sr:sport:1", "marketId": "1", "pageSize": 100, "pageNum": page,
                                    "option": 1, "timeline": 24 * days})
        d = _get(f"{SPORTY}/pcUpcomingEvents?{q}")
        tours = ((d or {}).get("data") or {}).get("tournaments") or []
        evs = [e for t in tours for e in t.get("events") or []]
        STATUS.setdefault("SportyBet pages", []).append(len(evs))
        if not evs:
            break
        for e in evs:
            if e["eventId"] in seen:
                continue
            seen.add(e["eventId"])
            out.append({"id": e["eventId"], "home": e.get("homeTeamName"), "away": e.get("awayTeamName"),
                        "kickoff": _ms(e.get("estimateStartTime", 0)), "league": ((e.get("sport") or {}).get("category") or {}).get("tournament", {}).get("name")})
    return out


def sportybet_markets(event_id: str, home: str = "", away: str = "") -> list[dict]:
    """One match's every market, renamed as the catalog names it (unknown ones keep SportyBet's name)."""
    d = _get(f"{SPORTY}/event?" + urllib.parse.urlencode({"eventId": event_id, "productId": 3}))
    bets = []
    for m in ((d or {}).get("data") or {}).get("markets") or []:
        vals = [{"value": o.get("desc"), "odd": o.get("odds")} for o in m.get("outcomes") or []
                if o.get("isActive", 1) and o.get("odds")]
        if vals:
            desc = str(m.get("desc") or "").strip()
            bets.append({"name": "@" + (canon(desc, home, away) or desc), "values": vals})
    return bets


# ---------------------------------------------------------------- 2 1xBet
XMARKETS = {(1, 1): ("@1X2", "Home"), (1, 2): ("@1X2", "Draw"), (1, 3): ("@1X2", "Away"),
            (8, 4): ("@Double Chance", "Home or Draw"), (8, 5): ("@Double Chance", "Home or Away"),
            (8, 6): ("@Double Chance", "Draw or Away"), (19, 180): ("@GG/NG", "Yes"), (19, 181): ("@GG/NG", "No")}


def onexbet() -> list[dict]:
    d = _get(f"{XBET}/Get1x2_VZip?sports=1&count=1000&lng=en&mode=4&country=132&getEmpty=true")
    out = []
    for g in (d or {}).get("Value") or []:
        bets: dict = {}
        for e in g.get("E") or []:
            k = XMARKETS.get((e.get("G"), e.get("T")))
            if k:
                bets.setdefault(k[0], []).append({"value": k[1], "odd": str(e.get("C"))})
            elif e.get("G") == 17 and e.get("T") in (9, 10) and e.get("P"):          # total goals over / under
                bets.setdefault("@Over/Under", []).append({"value": f"{'Over' if e['T'] == 9 else 'Under'} {e['P']:g}", "odd": str(e.get("C"))})
        out.append({"id": g.get("I"), "home": g.get("O1"), "away": g.get("O2"), "kickoff": datetime.fromtimestamp(g.get("S", 0), tz=timezone.utc),
                    "league": g.get("L"), "bets": [{"name": k, "values": v} for k, v in bets.items()]})
    return out


# ---------------------------------------------------------------- 4 football-data.co.uk fixtures
def football_data() -> list[dict]:
    text = _get(FD, timeout=40)
    out = []
    for r in csv.DictReader(io.StringIO(text.lstrip("\ufeff"))):
        try:
            ko = datetime.strptime(f"{r['Date']} {r.get('Time') or '15:00'}", "%d/%m/%Y %H:%M").replace(tzinfo=timezone.utc)
        except (KeyError, ValueError):
            continue
        books = []
        for name, p in (("Bet365", "B365"), ("Pinnacle", "PS"), ("market average", "Avg")):
            bets = [{"name": "@1X2", "values": [{"value": v, "odd": r.get(f"{p}{k}")} for v, k in (("Home", "H"), ("Draw", "D"), ("Away", "A")) if r.get(f"{p}{k}")]},
                    {"name": "@Over/Under", "values": [{"value": v, "odd": r.get(f"{p}{k}")} for v, k in (("Over 2.5", ">2.5"), ("Under 2.5", "<2.5")) if r.get(f"{p}{k}")]}]
            books.append({"name": name, "bets": [b for b in bets if b["values"]]})
        out.append({"id": f"{r.get('Div')}:{r.get('HomeTeam')}:{r.get('AwayTeam')}", "home": r.get("HomeTeam"), "away": r.get("AwayTeam"),
                    "kickoff": ko, "league": r.get("Div"), "books": books})
    return out


# ---------------------------------------------------------------- matching a fixture
def find(home: str, away: str, kickoff: datetime, events: list[dict], minutes: int = 90) -> dict | None:
    """The bookmaker's event for our fixture: kick-off within `minutes` and both clubs matching strictly."""
    for e in events:
        if abs((e["kickoff"] - kickoff).total_seconds()) > minutes * 60:
            continue
        if T.match(e["home"] or "", [home], strict=True) and T.match(e["away"] or "", [away], strict=True):
            return e
    return None


SOURCES = (("SportyBet", sportybet), ("1xBet", onexbet), ("football-data", football_data))
_LISTS: dict = {}


def _lists() -> dict:
    """Each source's match list, fetched once a run; a failing source is recorded and skipped."""
    for name, fn in SOURCES:
        if name not in _LISTS:
            try:
                _LISTS[name] = fn()
                STATUS[name] = f"ok {len(_LISTS[name])}"
            except Exception as exc:
                _LISTS[name], STATUS[name] = [], f"failed: {repr(exc)[:120]}"
    return _LISTS


def books(home: str, away: str, kickoff: datetime, deep: bool = True) -> list[dict]:
    """Every bookmaker that prices this match, Nigerian first: SportyBet (every market), 1xBet, then
    football-data's Bet365 / Pinnacle / average. [] when none lists it."""
    ls, out = _lists(), []
    e = find(home, away, kickoff, ls["SportyBet"])
    if e and deep:
        try:
            out.append({"name": "SportyBet", "bets": sportybet_markets(e["id"], e["home"], e["away"])})
            time.sleep(0.3)
        except Exception as exc:
            STATUS["SportyBet markets"] = f"failed: {repr(exc)[:120]}"
    e = find(home, away, kickoff, ls["1xBet"])
    if e:
        out.append({"name": "1xBet", "bets": e["bets"]})
    e = find(home, away, kickoff, ls["football-data"], minutes=24 * 60)
    if e:
        out += e["books"]
    return out


def probe() -> dict:
    """Which sources answer from here, and a sample of what they give."""
    rep = {}
    for name, fn in SOURCES:
        t = time.time()
        try:
            ev = fn()
            rep[name] = {"ok": True, "events": len(ev), "secs": round(time.time() - t, 1), "status": dict(STATUS),
                         "sample": {k: str(v) for k, v in (ev[0] if ev else {}).items() if k != "books" and k != "bets"}}
            if name == "SportyBet" and ev:
                from .market import parse_odds
                bets = sportybet_markets(ev[0]["id"], ev[0]["home"], ev[0]["away"])
                q = parse_odds([{"bookmakers": [{"name": "SportyBet", "bets": bets}]}])
                lines = sum(len(b["values"]) for b in bets)
                rep[name].update({"markets": len(bets), "lines": lines, "mapped": len(q), "leagues": len({e["league"] for e in ev}),
                                  "days": sorted({str(e["kickoff"])[:10] for e in ev})})
                miss: dict = {}
                for b in bets:
                    if not any(k for k in parse_odds([{"bookmakers": [{"name": "S", "bets": [b]}]}])):
                        miss.setdefault(b["name"], [v["value"] for v in b["values"]][:4])
                rep[name]["unmapped"] = miss
        except Exception as exc:
            rep[name] = {"ok": False, "why": repr(exc)[:300], "secs": round(time.time() - t, 1)}
            if name == "1xBet":
                try:
                    rep[name]["body"] = str(_get(f"{XBET}/Get1x2_VZip?sports=1&count=5&lng=en&mode=4&country=132"))[:400]
                except Exception as e2:
                    rep[name]["body"] = repr(e2)[:200]
    for url in CANDIDATES:                         # other Nigerian bookmakers that could stand in for 1xBet
        try:
            rep.setdefault("candidates", {})[url] = str(_get(url))[:300]
        except Exception as exc:
            rep.setdefault("candidates", {})[url] = repr(exc)[:200]
    return rep


CANDIDATES = ["https://1xbet.com/LineFeed/Get1x2_VZip?sports=1&count=5&lng=en&mode=4&country=132",
              "https://www.msport.com/api/ng/facts-center/query/frontend/upcoming-events?sportId=sr:sport:1&pageSize=5&pageNum=1",
              "https://sportsapicdn-mobile.betking.com/api/feeds/prematch/mostpopularsports/en/1/5/15",
              "https://sports.bet9ja.com/desktop/feapi/PalimpsestAjax/GetEventsInDailyBundleV3?DISP=0&v_cache_version=1",
              "https://www.betway.com.ng/sportsapi/br/v1/BetBook/Upcoming/?countryCode=NG&sportId=soccer&Skip=0&Take=5"]


def shape(o, dep: int = 0, key: str = "", out: list | None = None) -> list:
    """A JSON reply's outline: every key once, with a sample value (to read a new source's format)."""
    out = [] if out is None else out
    if dep > 8 or len(out) > 400:
        return out
    if isinstance(o, dict):
        out.append("  " * dep + f"{key} {{ " + ", ".join(f"{k}={str(v)[:30]!r}" for k, v in o.items() if not isinstance(v, (dict, list))))
        for k, v in o.items():
            if isinstance(v, (dict, list)):
                shape(v, dep + 1, k, out)
    elif isinstance(o, list) and o:
        out.append("  " * dep + f"{key} [{len(o)}]")
        shape(o[0], dep + 1, key + "[0]", out)
    return out


if __name__ == "__main__" and sys.argv[1:2] == ["shape"]:
    for u in sys.argv[2:]:
        try:
            print("\n####", u, "\n" + "\n".join(shape(_get(u))))
        except Exception as exc:
            print("\n####", u, repr(exc)[:200])
if __name__ == "__main__" and sys.argv[1:2] == ["probe"]:
    print(json.dumps(probe(), indent=1, default=str))
