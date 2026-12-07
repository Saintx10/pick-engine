"""Who's missing, and whether it matters: a warning beside a pick, never a part of it.

Admin, 7 Dec 2026: only when the absences are many or key. Some injuries don't touch a team at all
and some are overrated, so each absent player is judged against his club's own recent line-ups
(the player memory, machine/players.py):

    regular starter   started at least 60% of the club's recent matches (recency-weighted)
    goal threat       his share of the team's shots on target, shots and goals, per 90 minutes
                      (only once he has 3+ appearances on record; before that it is a positional guess)

    KEY ABSENCE       a regular starter carrying 15%+ of the goal threat, or the first-choice goalkeeper
    HEAVY ABSENCES    three or more regular starters out
    not a warning     anyone who hasn't been starting lately: his absence changes little, whatever the
                      headlines say

Absences come from the Premier League's own list (FPL), the club headlines (team news) and the
nightly research agent's notes, which cover every league. Nothing here changes a pick or a chance.
"""
from __future__ import annotations

REGULAR = 0.60          # share of recent starts that makes a regular starter
KEY_THREAT = 0.15       # share of the team's goal threat that makes a key attacker
MIN_APPS = 3            # appearances on record before his threat share means anything
HEAVY = 3               # regular starters out that make a heavy list


def _absent_names(d: dict, notes: dict | None, side: str) -> dict:
    """{name: reason} for one side, from every source the Machine has."""
    out = {}
    for p in (d.get("injuries") or {}).get(side) or []:
        if p.get("type") == "Missing Fixture":
            out[p.get("player") or p.get("name")] = p.get("reason") or "out"
    for n, v in ((d.get("team_news") or {}).get(side) or {}).items():
        if (v or {}).get("status") == "out":
            out.setdefault(n, (v or {}).get("why") or "reported out")
    for p in ((notes or {}).get(side) or {}).get("out") or []:
        if p.get("player"):
            out.setdefault(p["player"], p.get("reason") or "out")
    return {k: v for k, v in out.items() if k}


def _find(name: str, players: dict) -> dict | None:
    from .feeds.wiki import same_person
    for p in players.values():
        if same_person(p.get("name"), name):
            return p
    return None


def judge(d: dict, notes: dict | None = None) -> dict:
    """{"home": {...}, "away": {...}, "warning": "one plain line" or None}."""
    from . import players as PL
    res, lines = {}, []
    for side in ("home", "away"):
        names = _absent_names(d, notes, side)
        team = d[side]["name"]
        if not names:
            res[side] = {"out": [], "level": None}
            continue
        try:
            prof = PL.profile(d[side]["id"])
        except Exception:
            prof = {"matches": 0, "players": {}}
        known = prof.get("matches", 0) >= 3
        rows, regulars, key = [], [], []
        for n, why in names.items():
            p = _find(n, prof["players"]) if known else None
            if p is None:
                rows.append({"name": n, "reason": why, "role": "not in the recent line-ups" if known else "unknown (too few matches on record)"})
                continue
            regular = p.get("start_rate", 0) >= REGULAR
            threat = p.get("share90") if p.get("apps", 0) >= MIN_APPS else None
            is_key = regular and ((threat or 0) >= KEY_THREAT or p.get("pos") == "G")
            role = ("first-choice goalkeeper" if regular and p.get("pos") == "G" else
                    f"regular starter, {round(100 * threat)}% of the goal threat" if regular and threat is not None else
                    "regular starter" if regular else "squad player")
            rows.append({"name": p["name"], "reason": why, "role": role, "key": is_key, "regular": regular})
            if regular:
                regulars.append(p["name"])
            if is_key:
                key.append((p["name"], role))
        level = "key" if key else "heavy" if len(regulars) >= HEAVY else None
        res[side] = {"out": rows, "level": level, "regulars_out": len(regulars)}
        if key:
            lines.append(f"{team} without " + ", ".join(f"{n} ({r})" for n, r in key)
                         + (f"; {len(regulars)} regular starters out in all" if len(regulars) > len(key) else ""))
        elif level == "heavy":
            lines.append(f"{team} without {len(regulars)} regular starters: " + ", ".join(regulars))
    res["warning"] = ". ".join(lines) or None
    return res
