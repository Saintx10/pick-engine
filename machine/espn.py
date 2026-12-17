"""ESPN's free public match data as the Machine's player memory source.

For each team the morning run researches, read its last few finished
matches (league and European games): who started, who came on, goals,
assists, shots, shots on target and penalties. Stored in the same player
memory the predicted XI and goalscorer chances use. No API-Football
requests, and finished matches are cached forever.
"""
from __future__ import annotations

import json
import urllib.request
from datetime import date
from pathlib import Path

from .teams import match

ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer"
ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "players" / "espn"

# football-data league code -> ESPN league slugs a club plays in
CLUB_SLUGS = {
    "E0": ["eng.1", "uefa.champions", "uefa.europa", "uefa.europa.conf", "eng.fa", "eng.league_cup"],
    "SP1": ["esp.1", "uefa.champions", "uefa.europa", "uefa.europa.conf", "esp.copa_del_rey"],
    "I1": ["ita.1", "uefa.champions", "uefa.europa", "uefa.europa.conf", "ita.coppa_italia"],
    "D1": ["ger.1", "uefa.champions", "uefa.europa", "uefa.europa.conf", "ger.dfb_pokal"],
    "F1": ["fra.1", "uefa.champions", "uefa.europa", "uefa.europa.conf", "fra.coupe_de_france"],
    "N1": ["ned.1", "uefa.champions", "uefa.europa", "uefa.europa.conf"],
    "P1": ["por.1", "uefa.champions", "uefa.europa", "uefa.europa.conf"],
    "USA": ["usa.1", "concacaf.champions", "concacaf.leagues.cup"],
    # the wider leagues (domestic league first; European competitions where they play them)
    "E1": ["eng.2", "eng.fa", "eng.league_cup"], "E2": ["eng.3", "eng.fa", "eng.league_cup"],
    "E3": ["eng.4", "eng.fa", "eng.league_cup"], "EC": ["eng.5", "eng.fa"],
    "SC0": ["sco.1", "uefa.europa", "uefa.europa.conf"], "SC1": ["sco.2"],
    "D2": ["ger.2", "ger.dfb_pokal"], "I2": ["ita.2"], "SP2": ["esp.2"], "F2": ["fra.2"],
    "B1": ["bel.1", "uefa.europa", "uefa.europa.conf"], "G1": ["gre.1", "uefa.europa", "uefa.europa.conf"],
    "T1": ["tur.1", "uefa.europa", "uefa.europa.conf"], "AUT": ["aut.1", "uefa.europa.conf"],
    "DNK": ["den.1", "uefa.europa.conf"], "NOR": ["nor.1", "uefa.europa.conf"], "ROU": ["rou.1"],
    "SWE": ["swe.1"], "SWZ": ["sui.1", "uefa.europa.conf"], "ARG": ["arg.1", "conmebol.libertadores"],
    "BRA": ["bra.1", "conmebol.libertadores"], "JPN": ["jpn.1"], "MEX": ["mex.1", "concacaf.champions"],
    "IRL": ["irl.1"], "FIN": ["fin.1"], "CHN": ["chn.1"],
}
# API-Football competition id -> ESPN slug (for teams without a domestic model)
COMP_SLUG = {2: "uefa.champions", 3: "uefa.europa", 848: "uefa.europa.conf", 45: "eng.fa", 48: "eng.league_cup",
             143: "esp.copa_del_rey", 137: "ita.coppa_italia", 81: "ger.dfb_pokal", 181: "sco.tennents", 90: "ned.cup", 1: "fifa.world",
             4: "uefa.euro", 6: "caf.nations", 9: "conmebol.america", 5: "uefa.nations",
             32: "fifa.worldq.uefa", 29: "fifa.worldq.caf", 34: "fifa.worldq.conmebol", 10: "fifa.friendly",
             30: "fifa.worldq.afc", 31: "fifa.worldq.concacaf", 7: "afc.asian.cup", 22: "concacaf.gold",
             536: "concacaf.nations.league", 960: "uefa.euroq", 36: "caf.nations_qual", 35: "afc.cupq"}
POS = {"G": "G", "D": "D", "M": "M", "F": "F"}


def _get(url: str, cache_name: str | None = None):
    if cache_name:
        p = CACHE / cache_name
        if p.exists():
            return json.loads(p.read_text())
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Vigil)"})
    with urllib.request.urlopen(req, timeout=25) as r:
        data = json.loads(r.read())
    if cache_name:
        CACHE.mkdir(parents=True, exist_ok=True)
        (CACHE / cache_name).write_text(json.dumps(compact(data), separators=(",", ":")))
    return data


# a cached match summary keeps only what the Machine reads (header, rosters, key events) and the light
# match facts: commentary, news, standings, odds and the rest were most of each file and never read
KEEP = ("header", "rosters", "keyEvents", "gameInfo", "format", "boxscore", "videos")


def compact(summary: dict) -> dict:
    return {k: v for k, v in summary.items() if k in KEEP} if isinstance(summary, dict) and "header" in summary else summary


_TEAMS: dict = {}


def team_id(slug: str, name: str) -> str | None:
    if slug not in _TEAMS:
        try:
            d = _get(f"{ESPN}/{slug}/teams")
            _TEAMS[slug] = {t["team"]["displayName"]: t["team"]["id"]
                            for t in d["sports"][0]["leagues"][0]["teams"]}
        except Exception:
            _TEAMS[slug] = {}
    hit = match(name, list(_TEAMS[slug]))
    return _TEAMS[slug].get(hit) if hit else None


def positions(slug: str, tid: str) -> dict:
    """Usual position (G/D/M/F) per player name, from the club roster."""
    try:
        d = _get(f"{ESPN}/{slug}/teams/{tid}/roster")
    except Exception:
        return {}
    out = {}
    for a in d.get("athletes", []):
        ab = (a.get("position") or {}).get("abbreviation", "M")[:1].upper()
        out[a.get("displayName")] = POS.get(ab, "M")
    return out


def recent_events(slugs: list[str], tid: str, n: int = 5) -> list[tuple[str, dict]]:
    events = {}
    for slug in slugs:
        try:
            d = _get(f"{ESPN}/{slug}/teams/{tid}/schedule")
        except Exception:
            continue
        for e in d.get("events", []):
            st = e.get("competitions", [{}])[0].get("status", {}).get("type", {})
            if st.get("completed"):
                events[e["id"]] = (slug, e)
    return sorted(events.values(), key=lambda x: x[1]["date"], reverse=True)[:n]


def match_rows(slug: str, event_id: str, espn_tid: str, team_key: int, pos: dict) -> tuple[str, list]:
    """Player rows for one team in one finished match (memory format)."""
    s = _get(f"{ESPN}/{slug}/summary?event={event_id}", cache_name=f"{event_id}.json")
    return parse_rows(s, espn_tid, team_key, pos)


def parse_rows(s: dict, espn_tid: str, team_key: int, pos: dict) -> tuple[str, list]:
    """Player rows for one team from a match summary already in hand."""
    when = s.get("header", {}).get("competitions", [{}])[0].get("date", "")
    pens = {}
    for k in s.get("keyEvents", []):
        t = (k.get("type") or {}).get("text", "")
        if "Penalty" in t:
            who = ((k.get("participants") or [{}])[0].get("athlete") or {}).get("displayName")
            if who:
                pens.setdefault(who, [0, 0])[0 if "Scored" in t else 1] += 1
    rows = []
    for team in s.get("rosters", []):
        if str(team.get("team", {}).get("id")) != str(espn_tid):
            continue
        for p in team.get("roster", []):
            st = {x["name"]: x.get("displayValue") for x in p.get("stats", [])}
            num = lambda k: int(float(st.get(k) or 0))
            if not num("appearances"):
                continue
            name = (p.get("athlete") or {}).get("displayName", "")
            ab = ((p.get("position") or {}).get("abbreviation") or "")[:1].upper()
            starter = bool(p.get("starter"))
            minutes = (68 if p.get("subbedOut") else 90) if starter else 24
            pen = pens.get(name, [0, 0])
            rows.append({"team": team_key, "id": (p.get("athlete") or {}).get("id") or name, "name": name,
                         "pos": pos.get(name) or POS.get(ab, "M"), "minutes": minutes, "starter": starter,
                         "goals": num("totalGoals"), "shots": num("totalShots"), "sot": num("shotsOnTarget"),
                         "pen_scored": pen[0], "pen_missed": pen[1]})
    return when, rows


def remember_team(team_key: int, name: str, league_code: str | None, comp_id: int | None, n: int = 5) -> dict:
    """Load a team's last n matches into the player memory. Returns info."""
    from . import players as PL
    slugs = list(CLUB_SLUGS.get(league_code or "", []))
    if not slugs and comp_id in COMP_SLUG:
        slugs = [COMP_SLUG[comp_id]]
    if comp_id in COMP_SLUG and COMP_SLUG[comp_id] not in slugs:
        slugs.append(COMP_SLUG[comp_id])
    if not slugs:
        return {"found": False}
    tid = next((t for t in (team_id(s, name) for s in slugs[:1] + slugs[1:]) if t), None)
    if not tid:
        return {"found": False}
    pos = positions(slugs[0], tid)
    stored = 0
    for slug, e in recent_events(slugs, tid, n):
        try:
            when, rows = match_rows(slug, e["id"], tid, team_key, pos)
        except Exception:
            continue
        if rows:
            PL.remember_rows(f"espn-{e['id']}", when, rows)
            stored += 1
    return {"found": True, "espn_id": tid, "matches": stored}


# ---------------------------------------------------------------------- the whole season (Admin, 8 Dec)
def match_all(slug: str, event_id: str, keep_raw: bool = False) -> tuple[str, dict, dict]:
    """(date, {team_key: rows}, {team_key: goals}) for both clubs of one finished match. The raw summary
    is kept only if it was cached already: the season backfill stores just the compact rows and the score."""
    from .freefeed import OFFSET
    cached = (CACHE / f"{event_id}.json").exists()
    s = _get(f"{ESPN}/{slug}/summary?event={event_id}", cache_name=f"{event_id}.json" if (keep_raw or cached) else None)
    comp = s.get("header", {}).get("competitions", [{}])[0]
    when = comp.get("date", "")
    score = {}
    for c in comp.get("competitors", []):
        try:
            score[OFFSET + int(c["team"]["id"])] = int(c.get("score"))
        except Exception:
            pass
    rows = {}
    for team in s.get("rosters", []):
        tid = str(team.get("team", {}).get("id") or "")
        if tid.isdigit():
            key = OFFSET + int(tid)
            rows[key] = parse_rows(s, tid, key, {})[1]
    return when, rows, score


def season_start(league_code: str | None, today: date | None = None) -> date:
    """1 January for leagues played in the calendar year, 1 July for August-to-May ones."""
    t = today or date.today()
    if (league_code or "") in CALENDAR_CODES:
        return date(t.year, 1, 1)
    return date(t.year if t.month >= 7 else t.year - 1, 7, 1)


CALENDAR_CODES = {"BRA", "ARG", "USA", "JPN", "NOR", "SWE", "FIN", "IRL", "CHN"}


def remember_season(team_key: int, league_code: str | None, comp_id: int | None, limit: int = 45) -> dict:
    """Every finished match of the club's season into the player memory (both clubs' rows and the score).
    Matches already stored with this club's rows and a score are not fetched again."""
    from . import players as PL
    from .freefeed import OFFSET
    slugs = list(CLUB_SLUGS.get(league_code or "", []))
    if comp_id in COMP_SLUG and COMP_SLUG[comp_id] not in slugs:
        slugs.append(COMP_SLUG[comp_id])
    if not slugs:
        return {"found": False}
    tid = str(int(team_key) - OFFSET)
    since = season_start(league_code).isoformat()
    added = 0
    for slug, e in recent_events(slugs, tid, limit):
        if e["date"][:10] < since:
            continue
        key = f"espn-{e['id']}"
        if PL.has_match(key, team_key):
            continue
        try:
            when, rows, score = match_all(slug, e["id"])
        except Exception:
            continue
        all_rows = [r for rs in rows.values() for r in rs]
        if all_rows:
            PL.remember_rows(key, when, all_rows)
            PL.remember_score(key, score)
            added += 1
    return {"found": True, "added": added, "since": since}
