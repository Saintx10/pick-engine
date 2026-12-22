"""The club directory the app draws with: app/clubs.json, from ESPN's free team lists (no key).

    {"leagues": {slug: [name, badge id]}, "comps": {the board's own league name: slug},
     "clubs": {name: [ESPN id, colour, second colour, short name]}}

A crest is https://a.espncdn.com/i/teamlogos/soccer/500/<id>.png, so only the id is kept. The app uses this for any
club today's list doesn't carry (an old slip, a past day) and for the colours on the match cards. Clubs move up and
down once a year: run it again each August.

    python -m machine.clubs
"""
from __future__ import annotations

import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .badges import CLUBS, NATIONS

APP = Path(__file__).resolve().parents[1] / "app"
OUT = APP / "clubs.json"
API = "https://site.api.espn.com/apis/site/v2/sports/soccer/{s}/{what}"
LEAGUES = CLUBS + ["ned.cup", "sco.tennents"] + NATIONS

# spellings from the board's first weeks, when its crests came from another source
SAME = {"Eintracht Braunschweig": "Braunschweig", "Hammarby FF": "Hammarby", "Club Brugge KV": "Club Brugge", "OFI": "OFI Crete",
        "Union St. Gilloise": "St. Gilloise", "FC Iberia 1999": "Iberia 1999", "Beşiktaş": "Besiktas", "Plzen": "Viktoria Plzen",
        "Red Bull Salzburg": "RB Salzburg", "Inter Club d'Escaldes": "Inter D'Escaldes", "FC Nordsjaelland": "Nordsjaelland",
        "Jagiellonia": "Jagiellonia Bialystok", "Dundee Utd": "Dundee United", "ST Johnstone": "St Johnstone",
        "Paris Saint Germain": "Paris Saint-Germain"}


def _get(slug: str, what: str) -> dict:
    for _ in range(2):
        try:
            req = urllib.request.Request(API.format(s=slug, what=what), headers={"User-Agent": "the-machine/1.0 (free data)"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except Exception:
            continue
    return {}


def _id(url: str) -> str:
    m = re.search(r"/(?:500|countries/500)/([\w-]+)\.png", url or "")
    return m.group(1) if m else ""


def _hex(c: str | None) -> str:
    c = (c or "").strip().lstrip("#").lower()
    return c if re.fullmatch(r"[0-9a-f]{6}", c) else ""


def read(slug: str) -> tuple[str, list | None, dict]:
    lg = (_get(slug, "scoreboard").get("leagues") or [{}])[0]
    league = [lg.get("name") or slug, _id(((lg.get("logos") or [{}])[0]).get("href", ""))] if lg else None
    clubs = {}
    try:
        teams = _get(slug, "teams?limit=400")["sports"][0]["leagues"][0]["teams"]
    except (KeyError, IndexError):
        teams = []
    for t in (x["team"] for x in teams):
        url = ((t.get("logos") or [{}])[0]).get("href", "")
        # a club's picture is its id; a nation's flag lives in another folder, so its path is kept
        pic = _id(url) if "/teamlogos/soccer/" in url else re.sub(r"^https://a\.espncdn\.com", "", url)
        if t.get("displayName"):
            clubs[t["displayName"]] = [pic, _hex(t.get("color")), _hex(t.get("alternateColor")), t.get("shortDisplayName") or ""]
    return slug, league, clubs


def spellings(clubs: dict) -> dict:
    """The board's and the memory's own spellings ("Leicester", "Plzen"), joined to a club by its crest."""
    byid = {row[0]: row for row in clubs.values() if row[0]}
    comps = {}

    def add(name: str, url: str | None) -> None:
        pic = _id(url or "")
        if name and pic and "/teamlogos/soccer/" in url and not (clubs.get(name) or [""])[0]:
            clubs[name] = byid.get(pic) or [pic, "", "", ""]

    for f in sorted((APP / "boards").glob("20*.json")):
        b = json.loads(f.read_text())
        for p in (b.get("fixtures") or []) + (b.get("irrelevant") or []):
            add(p.get("home"), p.get("home_logo"))
            add(p.get("away"), p.get("away_logo"))
            if p.get("competition") and (p.get("live") or {}).get("slug"):
                comps[p["competition"]] = p["live"]["slug"]
    index = APP / "memory" / "index.json"
    if index.exists():
        for name, row in json.loads(index.read_text()).get("clubs", {}).items():
            add(name, row[2] if len(row) > 2 else None)
    for name, club in SAME.items():
        if clubs.get(club):
            clubs[name] = clubs[club]
    return comps


def main() -> None:
    old = json.loads(OUT.read_text()) if OUT.exists() else {"leagues": {}, "clubs": {}}
    leagues, clubs = dict(old["leagues"]), dict(old["clubs"])   # a list that can't be read keeps what it had
    with ThreadPoolExecutor(6) as ex:
        for slug, league, found in ex.map(read, LEAGUES):
            if league:
                leagues[slug] = league
            for name, row in found.items():
                if row[0] or name not in clubs:
                    clubs[name] = row
            print(f"{slug}: {len(found)}")
    comps = {**old.get("comps", {}), **spellings(clubs)}
    OUT.write_text(json.dumps({"leagues": dict(sorted(leagues.items())), "comps": dict(sorted(comps.items())), "clubs": dict(sorted(clubs.items()))},
                              ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(clubs), "clubs,", sum(1 for c in clubs.values() if c[0]), "with a crest,", sum(1 for c in clubs.values() if c[1]), "with a colour")


if __name__ == "__main__":
    main()
