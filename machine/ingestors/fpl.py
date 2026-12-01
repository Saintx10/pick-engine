"""Premier League availability from the league's own Fantasy Premier League
data (free, official, updated by the clubs' reports through the week):
every player's status (available, doubtful, injured, suspended,
unavailable), his chance of playing, and the one-line reason.

Used only for the predicted XI of matches being studied: a starter the
Premier League lists as injured, suspended or unavailable (or 0% to play)
leaves the XI; a doubtful one is noted. Covers Premier League clubs in every
competition they play; no other league publishes this for free.
"""
from __future__ import annotations

import json
import re
import unicodedata
from datetime import date
from pathlib import Path

from .http import get

ROOT = Path(__file__).resolve().parents[2]
URL = "https://fantasy.premierleague.com/api/bootstrap-static/"
OUT = {"i": "injured", "s": "suspended", "u": "unavailable", "n": "not available"}
# Fantasy short names -> the full club names the feeds use
CLUB = {"Man City": "Manchester City", "Man Utd": "Manchester United", "Spurs": "Tottenham Hotspur",
        "Nott'm Forest": "Nottingham Forest", "Wolves": "Wolverhampton Wanderers", "Newcastle": "Newcastle United",
        "Sheffield Utd": "Sheffield United", "Leeds": "Leeds United", "West Ham": "West Ham United",
        "Brighton": "Brighton & Hove Albion", "Leicester": "Leicester City", "Ipswich": "Ipswich Town",
        "Luton": "Luton Town", "Burnley": "Burnley", "Sunderland": "Sunderland"}
_DATA = None


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z ]", " ", s).split())


def _load() -> dict | None:
    global _DATA
    if _DATA is not None:
        return _DATA or None
    cache = ROOT / "data" / "cache" / date.today().isoformat() / "fpl.json"
    try:
        if cache.exists():
            _DATA = json.loads(cache.read_text())
        else:
            body, _ = get(URL, timeout=40, retries=1)
            _DATA = {"teams": body["teams"], "elements": [
                {k: e.get(k) for k in ("first_name", "second_name", "web_name", "team", "status",
                                       "chance_of_playing_next_round", "news", "news_added")} for e in body["elements"]]}
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(_DATA))
    except Exception as exc:
        print("fpl", exc)
        _DATA = {}
    return _DATA or None


def _team(name: str, teams: list[dict]) -> int | None:
    from ..teams import match
    full = {CLUB.get(t["name"], t["name"]): t["id"] for t in teams}
    hit = match(name, list(full))
    return full.get(hit) if hit else None


def _same(xi_name: str, e: dict) -> bool:
    a = _norm(xi_name).split()
    full = _norm(f"{e['first_name']} {e['second_name']}").split()
    web = _norm(e["web_name"]).split()
    if not a:
        return False
    if a == full or a == web:
        return True
    # surname and first initial (feeds shorten and lengthen names differently)
    return bool(full) and a[-1] == full[-1] and a[0][0] == full[0][0]


def read(team: str, xi: list[str]) -> dict:
    """-> {player in the XI: {"status": "out"|"doubt", "reason": ..., "source": ...}} (empty if not a PL club)."""
    D = _load()
    if not D:
        return {}
    tid = _team(team, D["teams"])
    if tid is None:
        return {}
    squad = [e for e in D["elements"] if e["team"] == tid]
    out = {}
    for name in xi:
        e = next((e for e in squad if _same(name, e)), None)
        if not e:
            continue
        chance = e.get("chance_of_playing_next_round")
        if e["status"] in OUT or chance == 0:
            st = "out"
        elif e["status"] == "d":
            st = "doubt"
        else:
            continue
        out[name] = {"status": st, "reason": e.get("news") or OUT.get(e["status"], "doubtful"),
                     "chance": chance, "source": "Premier League (official Fantasy data)"}
    return out
