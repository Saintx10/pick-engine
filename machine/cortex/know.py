"""What the memory knows about a club, a manager, a referee (app/memory, built nightly by machine/memory.py)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from .. import teams as T

MEM = Path(__file__).resolve().parents[2] / "app" / "memory"


@lru_cache(maxsize=None)
def _load(name: str) -> dict:
    p = MEM / name
    return json.loads(p.read_text()) if p.exists() else {}


def index() -> dict:
    return _load("index.json")


@lru_cache(maxsize=4096)
def name(espn: str) -> str | None:
    """The memory's (football-data's) name for a club as ESPN or a bookmaker writes it."""
    clubs = index().get("clubs") or {}
    if espn in clubs:
        return espn
    for team, (_, aka, _) in clubs.items():
        if espn in aka:
            return team
    return T.match(espn, list(clubs), strict=True)


def club(team: str | None) -> dict:
    lg = ((index().get("clubs") or {}).get(team) or [None])[0]
    return (_load(f"c-{lg}.json").get(team) or {}) if lg else {}


def nation(team: str) -> dict:
    return _load("nations.json").get(team) or {}


def manager(who: str | None) -> dict:
    return _load("managers.json").get(who or "") or {}


def referee(who: str | None) -> list | None:
    return _load("referees.json").get(who or "")


def league(code: str | None) -> dict:
    return (index().get("base") or {}).get(code or "") or {}
