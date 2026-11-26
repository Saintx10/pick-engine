"""Finch containment for the market catalog: four strict tiers, a
complexity class for the multiple-testing penalty, and the rules for markets
the first catalog left without one.

Tier 1  goals, timelines, handicaps, halves, path-dependent goal markets,
        goalscorers, correct scores, goal / HT-FT / double-chance combos  -> active
Tier 2  bookings, booking points, sending offs, corners                   -> active
Tier 3  shots, shots on target, fouls, offsides, tackles, assists, player
        cards                                    -> is_supported = false until Phase 2
Tier 4  noise and high-margin traps: posts and crossbars, throw-ins, goal
        kicks, every odd/even, substitutions, foot/header/free-kick props,
        player passes, player tackles, player fouls won, H2H player duels -> blocked
"""
from __future__ import annotations

import re

TIER4 = re.compile(r"(Posts and Crossbars|Throw-Ins|Goal Kicks|Odd/Even|Substitution|Header|foot|Free-Kick|"
                   r"Outside the Box|outside box|Shots Outside Box|^Player passes|^Player Passes|^Player tackles|"
                   r"^Player Fouls Won|^H2H)", re.I)
TIER3 = re.compile(r"(Shots|shots|SOT|Fouls|Offsides|Tackles|Assist|[Cc]arded|Sent Off|Player Saves)")
TIER2 = re.compile(r"(Booking|Sending Off|Cards|Corner)")

COMPLEXITY = [  # (pattern, class, extra probability the worst case must clear)
    (re.compile(r"Correct Score|Correct score|correct score|Multiscores"), "correct score", 0.05),
    (re.compile(r"(Goalscorer|Player|To Score|First to Score|to score)"), "player", 0.04),
    (re.compile(r"(&| Or |HT/FT|Halftime/Fulltime|Res Or Match)"), "combo", 0.04),
    (re.compile(r"(1UP|2UP|Never Down|lead by|in a Row|From Behind|Xth|Next Goal|Last Goal|Last Corner|"
                r"Both Halves|Either Half|Highest Scoring|Early Goals|10 Min|15 Min|first 10|Win To Nil|to Win to Nil)"),
     "path / timing", 0.03),
    (re.compile(r"(Corner Handicap|Bookings Handicap|Exact|Multigoals|Goal Bounds|Goal Range|Excluded|Winning Margin|Range|Which Team)"), "exact", 0.03),
]


def tier(market: str) -> int:
    if TIER4.search(market):
        return 4
    if TIER3.search(market):
        return 3
    if TIER2.search(market):
        return 2
    return 1


def complexity(market: str) -> tuple[str, float]:
    for pat, name, pen in COMPLEXITY:
        if pat.search(market):
            return name, pen
    return "main", 0.0


# ---------------------------------------------------------------- rules
X_LINES = [0.5, 1.5, 2.5, 3.5, 4.5]
PLAYER = {  # market -> rule over the player's own simulated goals
    "Anytime Goalscorer": "(pg >= 1)", "Player to Score 2+": "(pg >= 2)", "To Score a Hattrick": "(pg >= 3)",
    "Xth Goalscorer": "pfirst", "Last Goalscorer": "plast", "Player Not to Score": "(pg == 0)",
    "First to Score for their Team": "pteamfirst", "Player to score in 1st half": "(pg1 >= 1)",
    "Player to score in 2nd half": "(pg2 >= 1)", "Player to score in both halves": "((pg1 >= 1) & (pg2 >= 1))",
    "To score in first 10 mins": "(pg10 >= 1)",
}


def expand(market: str, sel: str) -> list[tuple[str, dict, bool]]:
    """Extra rules: [(selection label, rule, assumed)]. Empty if none."""
    s = sel.strip()
    if market in PLAYER:
        if s in ("No Goal", "No GoalScorer"):
            return [(s, {"win": "(tg == 0)"}, False)]
        side = "home" if s.startswith("Home") else "away" if s.startswith("Away") else None
        return [(s, {"win": PLAYER[market], "player_slot": side}, False)] if side else []
    if market == "Player Goals" and "{n}" in s:
        return []  # handled as a template below
    if market == "Match Penalty Scored":
        return [(s, {"win": "(pens > 0)"} if s == "Yes" else {"win": "(pens == 0)"}, True)]
    if market == "1X2 - Never Down":
        r = {"Home": "(~trh)", "Away": "(~tra)", "Draw": "(hg == ag)"}.get(s)
        return [(s, {"win": r}, True)] if r else []
    if market == "Halftime/fulltime correct score":
        m = re.fullmatch(r"(\d):(\d) (\d):(\d)", s)
        if m:
            a, b, c, d = map(int, m.groups())
            return [(s, {"win": f"((hg1 == {a}) & (ag1 == {b}) & (hg == {c}) & (ag == {d}))"}, False)]
        m = re.fullmatch(r"(\d):(\d) 4\+", s)
        if m:  # "4+": the full-time score has 4 or more goals (and isn't listed)
            a, b = map(int, m.groups())
            return [(s, {"win": f"((hg1 == {a}) & (ag1 == {b}) & (tg >= 4))"}, False)]
        if s == "4+ 4+":
            return [(s, {"win": "(tg1 >= 4)"}, False)]
        return []
    m = re.fullmatch(r"(Home Team|Draw|Away Team) Or (Over|Under) X\.5", market)
    if m:
        res = {"Home Team": "(hg > ag)", "Draw": "(hg == ag)", "Away Team": "(hg < ag)"}[m.group(1)]
        out = []
        for x in X_LINES:
            tot = f"(tg > {x})" if m.group(2) == "Over" else f"(tg < {x})"
            yes = f"({res} | {tot})"
            out.append((f"{s} ({x})", {"win": yes if s == "Yes" else f"(~{yes})", "line": x}, False))
        return out
    m = re.fullmatch(r"(Home Team|Draw|Away Team) Or GG/NG", market)
    if m:  # two markets in one: "result OR both score" (GG) and "result OR not both score" (NG)
        res = {"Home Team": "(hg > ag)", "Draw": "(hg == ag)", "Away Team": "(hg < ag)"}[m.group(1)]
        out = []
        for tag, cond in (("GG", "((hg > 0) & (ag > 0))"), ("NG", "((hg == 0) | (ag == 0))")):
            yes = f"({res} | {cond})"
            out.append((f"{s} ({tag})", {"win": yes if s == "Yes" else f"(~{yes})"}, False))
        return out
    if market == "Over/Under - Early Goals":  # Over 1.5: a goal by minute 10; Over 2.5: two by minute 30
        m = re.fullmatch(r"(Over|Under) (\d)\.5", s)
        win = {1: 10, 2: 30}.get(int(m.group(2))) if m else None
        if not win:
            return []
        k = int(m.group(2))
        return [(s, {"win": f"(g{win} >= {k})" if m.group(1) == "Over" else f"(g{win} < {k})"}, False)]
    m = re.fullmatch(r"Both Halves (Over|Under) X\.5", market)
    if m:
        out = []
        for x in X_LINES[:3]:
            yes = f"((tg1 > {x}) & (tg2 > {x}))" if m.group(1) == "Over" else f"((tg1 < {x}) & (tg2 < {x}))"
            out.append((f"{s} ({x})", {"win": yes if s == "Yes" else f"(~{yes})", "line": x}, False))
        return out
    return []


def player_goals_template(sides: list[str], ns: list[int]) -> list[tuple[str, dict]]:
    return [(f"{side} Player {n}+", {"win": f"(pg >= {n})", "player_slot": side.lower()})
            for side in sides for n in ns if n <= 3]


NEEDS_CONFIRMATION = {
    "Over/Under - Early Goals": "Over/Under 3.5: three goals by which minute?",
    "1X2 - Never Down": "does Home pay when Home never trails, whatever the result?",

    "Match Penalty Scored": "does a penalty in a shoot-out count? (league games have none)",
}
