"""The Odds API (free: 500 credits a month). One call per league returns every
match in it; cost = markets x regions. Used for a free pre-screen of the whole
slate and for market movement (a second snapshot near kickoff)."""
from __future__ import annotations

import os
from datetime import date, datetime, timezone
import calendar

from .. import db
from . import isolated
from .http import get

BASE = "https://api.the-odds-api.com/v4"
SPORTS = {39: "soccer_epl", 140: "soccer_spain_la_liga", 135: "soccer_italy_serie_a", 78: "soccer_germany_bundesliga",
          61: "soccer_france_ligue_one", 88: "soccer_netherlands_eredivisie", 94: "soccer_portugal_primeira_liga",
          2: "soccer_uefa_champs_league", 3: "soccer_uefa_europa_league", 848: "soccer_uefa_europa_conference_league",
          253: "soccer_usa_mls", 1: "soccer_fifa_world_cup", 4: "soccer_uefa_european_championship",
          5: "soccer_uefa_nations_league", 32: "soccer_fifa_world_cup_qualifiers_europe",
          34: "soccer_fifa_world_cup_qualifiers_south_america", 9: "soccer_conmebol_copa_america",
          40: "soccer_efl_champ", 41: "soccer_england_league1", 42: "soccer_england_league2",
          179: "soccer_spl", 79: "soccer_germany_bundesliga2", 136: "soccer_italy_serie_b",
          141: "soccer_spain_segunda_division", 62: "soccer_france_ligue_two", 144: "soccer_belgium_first_div",
          197: "soccer_greece_super_league", 203: "soccer_turkey_super_league", 218: "soccer_austria_bundesliga",
          119: "soccer_denmark_superliga", 103: "soccer_norway_eliteserien", 113: "soccer_sweden_allsvenskan",
          207: "soccer_switzerland_superleague", 128: "soccer_argentina_primera_division",
          71: "soccer_brazil_campeonato", 98: "soccer_japan_j_league", 262: "soccer_mexico_ligamx",
          357: "soccer_league_of_ireland", 244: "soccer_finland_veikkausliiga", 169: "soccer_china_superleague"}
MARKETS, REGIONS = "h2h", "eu"   # match result only (one credit per league)
COST = len(MARKETS.split(",")) * len(REGIONS.split(","))


def daily_allowance(c) -> int:
    """Spread the month's credits evenly over the days left, keeping a reserve."""
    left = db.quota_left(c, "odds_api") - db.RESERVE["odds_api"]
    today = date.today()
    days_left = calendar.monthrange(today.year, today.month)[1] - today.day + 1
    return max(0, min(left, left // days_left + 4))


@isolated
def snapshot(league_ids: list[int], label: str = "prescreen") -> list[dict]:
    key = os.environ.get("ODDS_API_KEY")
    if not key:
        print("[odds_api] no ODDS_API_KEY yet: skipped")
        return []
    out = []
    with db.session() as c:
        allowance = daily_allowance(c)
        for lid in league_ids:
            sport = SPORTS.get(lid)
            # (callers pass leagues in priority order; the allowance stops the tail)
            if not sport or allowance < COST:
                continue
            body, hdr = get(f"{BASE}/sports/{sport}/odds?apiKey={key}&regions={REGIONS}&markets={MARKETS}&oddsFormat=decimal")
            allowance -= COST
            used = hdr.get("x-requests-used") or hdr.get("X-Requests-Used")
            if used is not None:
                db.spend(c, "odds_api", set_used=int(float(used)))
            else:
                db.spend(c, "odds_api", COST)
            db.archive(c, "odds_api", f"{sport} {label}", body)
            for ev in body:
                out.append({"league_id": lid, "home": ev["home_team"], "away": ev["away_team"],
                            "kickoff": ev["commence_time"], "bookmakers": ev.get("bookmakers", []), "label": label})
    return out


def consensus(ev: dict) -> dict:
    """No-vig consensus per outcome: {"1x2-home": p, ..., "over-under-over-2-5": p}; Pinnacle preferred."""
    import numpy as np
    from collections import defaultdict
    acc = defaultdict(list)
    sharp = {}
    for b in ev["bookmakers"]:
        for m in b.get("markets", []):
            outs = m.get("outcomes", [])
            if m["key"] == "h2h" and len(outs) == 3:
                inv = {o["name"]: 1 / o["price"] for o in outs}
                s = sum(inv.values())
                for name, v in inv.items():
                    k = "1x2-home" if name == ev["home"] else "1x2-away" if name == ev["away"] else "1x2-draw"
                    acc[k].append(v / s)
                    if b["key"] == "pinnacle":
                        sharp[k] = v / s
            if m["key"] == "totals":
                by_line = defaultdict(dict)
                for o in outs:
                    by_line[o.get("point")][o["name"]] = 1 / o["price"]
                for line, d in by_line.items():
                    if line == 2.5 and len(d) == 2:
                        acc["over-under-over-2-5"].append(d["Over"] / (d["Over"] + d["Under"]))
    out = {k: float(np.median(v)) for k, v in acc.items()}
    out.update({f"{k}@pinnacle": v for k, v in sharp.items()})
    return out
