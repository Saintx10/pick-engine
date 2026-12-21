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
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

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


# ---------------------------------------------------------------- 1 SportyBet
def sportybet(days: int = 2, pages: int = 12) -> list[dict]:
    """Every football match SportyBet lists for the next `days`, with every market it prices."""
    out, seen = [], set()
    for page in range(1, pages + 1):
        q = urllib.parse.urlencode({"sportId": "sr:sport:1", "marketId": "1", "pageSize": 100, "pageNum": page,
                                    "option": 1, "timeline": 24 * days})
        d = _get(f"{SPORTY}/pcUpcomingEvents?{q}")
        STATUS["SportyBet total"] = ((d or {}).get("data") or {}).get("totalNum")
        tours = ((d or {}).get("data") or {}).get("tournaments") or []
        evs = [e for t in tours for e in t.get("events") or []]
        if not evs:
            break
        for e in evs:
            if e["eventId"] in seen:
                continue
            seen.add(e["eventId"])
            out.append({"id": e["eventId"], "home": e.get("homeTeamName"), "away": e.get("awayTeamName"),
                        "kickoff": _ms(e.get("estimateStartTime", 0)), "league": ((e.get("sport") or {}).get("category") or {}).get("tournament", {}).get("name")})
    return out


def sportybet_markets(event_id: str) -> list[dict]:
    """One match's every market, as catalog-named bets."""
    d = _get(f"{SPORTY}/event?" + urllib.parse.urlencode({"eventId": event_id, "productId": 3}))
    bets = []
    for m in ((d or {}).get("data") or {}).get("markets") or []:
        vals = [{"value": o.get("desc"), "odd": o.get("odds")} for o in m.get("outcomes") or []
                if o.get("isActive", 1) and o.get("odds")]
        if vals:
            bets.append({"name": "@" + str(m.get("desc") or "").strip(), "values": vals})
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


def prices(fixtures: list[dict], deep: bool = True) -> dict:
    """{fixture_id: [API-Football-shaped item with every bookmaker that priced it]} for fixtures with home, away,
    kickoff (datetime). SportyBet gives every market; the others fill in where it is silent."""
    lists = {}
    for name, fn in (("SportyBet", sportybet), ("1xBet", onexbet), ("football-data", football_data)):
        try:
            lists[name] = fn()
            STATUS[name] = f"ok {len(lists[name])}"
        except Exception as exc:
            lists[name], STATUS[name] = [], f"failed: {repr(exc)[:120]}"
    out = {}
    for f in fixtures:
        books = []
        e = find(f["home"], f["away"], f["kickoff"], lists["SportyBet"])
        if e and deep:
            try:
                books.append({"name": "SportyBet", "bets": sportybet_markets(e["id"])})
                time.sleep(0.3)
            except Exception as exc:
                STATUS["SportyBet markets"] = f"failed: {repr(exc)[:120]}"
        e = find(f["home"], f["away"], f["kickoff"], lists["1xBet"])
        if e:
            books.append({"name": "1xBet", "bets": e["bets"]})
        e = find(f["home"], f["away"], f["kickoff"], lists["football-data"], minutes=24 * 60)
        if e:
            books += e["books"]
        if books:
            out[f["fixture_id"]] = [{"bookmakers": books}]
    return out


def probe() -> dict:
    """Which sources answer from here, and a sample of what they give."""
    rep = {}
    for name, fn in (("SportyBet", sportybet), ("1xBet", onexbet), ("football-data", football_data)):
        t = time.time()
        try:
            ev = fn()
            rep[name] = {"ok": True, "events": len(ev), "secs": round(time.time() - t, 1), "status": dict(STATUS),
                         "sample": {k: str(v) for k, v in (ev[0] if ev else {}).items() if k != "books" and k != "bets"}}
            if name == "SportyBet" and ev:
                from .market import parse_odds
                bets = sportybet_markets(ev[0]["id"])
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
    return rep


if __name__ == "__main__" and sys.argv[1:2] == ["probe"]:
    print(json.dumps(probe(), indent=1, default=str))
