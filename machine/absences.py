"""Who's missing, and whether it matters: a warning beside a call, never a part of it.

Admin, 8 Dec 2026: judge a player by what actually happened without him, not by whether he starts
(an impact sub, a rotated man or one just back can matter as much as a regular starter). For each
absent player, over his club's whole season so far (the season's line-ups and scores, backfilled
from ESPN into the player memory):

    with / without    the club's points a game, goals for and against, in the matches he played
                      against the matches he didn't (both need 3+ games before it says anything)
    involvement       his share of the season's minutes (from the bench too) and of the club's goals

    MATTERS           the club takes at least half a point a game fewer without him (3+ games each way),
                      or he has scored a fifth or more of its goals
    KEY               (9 Dec 2026) a regular, 60%+ of the season's minutes, whom the club has hardly
                      played without (under 3 games): untested, so the most worrying absence of all
    LITTLE DIFFERENCE 3+ games each way, under 0.2 points a game between them, and under a tenth of the goals
    ROTATION          a part of the squad (25-60% of the minutes) with no clear difference either way
    FRINGE            under a quarter of the minutes and a tenth of the goals
    NO RECORD         not in this season's line-ups on record (long injured, new, or a league ESPN barely covers)

Once the line-ups are out (an hour before kickoff), every regular (50%+ of the minutes) not in the starting
XI is added too, as "not in the XI", whether or not anyone reported him missing.

The warning names every player who MATTERS or is KEY, and also speaks when three or more of the absentees
each had 40%+ of the season's minutes, whatever the record says. Nothing here changes a pick or a chance.
Absences come from the Premier League's own list (FPL), the club headlines and the nightly research
agent's notes, which cover every league.
"""
from __future__ import annotations

MIN_GAMES = 3          # games with and without before the record says anything
MATTERS_PPG = 0.5      # points a game fewer without him
SMALL_PPG = 0.2
GOAL_SHARE = 0.20      # a fifth of the club's goals
SMALL_GOALS = 0.10
BIG_MINUTES = 0.40     # of the season's minutes
KEY_MINUTES = 0.60     # a regular
REGULAR = 0.50         # missing from a confirmed XI: worth naming
FRINGE = 0.25
MANY = 3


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


def _pts(gf: int, ga: int) -> int:
    return 3 if gf > ga else 1 if gf == ga else 0


def record(name: str, games: list[dict]) -> dict | None:
    """His season: with/without, minutes and goal shares. None if he never appears in the club's games."""
    from .feeds.wiki import same_person
    played, missed, minutes, goals, found = [], [], 0, 0, None
    for g in games:
        me = next((r for r in g["rows"] if same_person(r["name"], name)), None)
        if me and me.get("minutes"):
            played.append(g)
            minutes += me["minutes"]
            goals += me.get("goals") or 0
            found = found or me["name"]
        else:
            missed.append(g)
    if not found:
        return None
    ppg = lambda gs: round(sum(_pts(g["gf"], g["ga"]) for g in gs) / len(gs), 2) if gs else None
    per = lambda gs, k: round(sum(g[k] for g in gs) / len(gs), 2) if gs else None
    team_goals = sum(g["gf"] for g in games) or 0
    return {"name": found, "games": len(games), "played": len(played), "missed": len(missed),
            "ppg_with": ppg(played), "ppg_without": ppg(missed),
            "gf_with": per(played, "gf"), "gf_without": per(missed, "gf"),
            "ga_with": per(played, "ga"), "ga_without": per(missed, "ga"),
            "minutes_share": round(minutes / (90 * len(games)), 2) if games else 0.0,
            "goals": goals, "goal_share": round(goals / team_goals, 2) if team_goals else 0.0}


def verdict(r: dict) -> tuple[str, str]:
    """('matters' | 'key' | 'little difference' | 'rotation' | 'fringe', one plain reason)."""
    both = r["played"] >= MIN_GAMES and r["missed"] >= MIN_GAMES
    drop = (r["ppg_with"] - r["ppg_without"]) if both else None
    goals = f"{round(100 * r['goal_share'])}% of their goals" if r["goal_share"] else None
    rec = (f"{r['ppg_with']:.1f} points a game with him, {r['ppg_without']:.1f} without "
           f"({r['played']} and {r['missed']} games)") if both else None
    if (drop is not None and drop >= MATTERS_PPG) or r["goal_share"] >= GOAL_SHARE:
        return "matters", "; ".join(x for x in (rec, goals) if x)
    if drop is not None and drop < SMALL_PPG and r["goal_share"] < SMALL_GOALS:
        return "little difference", rec
    share = f"{round(100 * r['minutes_share'])}% of the minutes"
    if r["minutes_share"] >= KEY_MINUTES and r["missed"] < MIN_GAMES:
        return "key", "; ".join(x for x in (f"a regular: {share}", f"they've played only {r['missed']} without him"
                                            if r["missed"] else "they haven't played without him", goals) if x)
    if r["minutes_share"] < FRINGE and r["goal_share"] < SMALL_GOALS:
        return "fringe", share
    return "rotation", "; ".join(x for x in (share, rec or "no clear difference either way", goals) if x)


def regulars(games: list[dict]) -> list[tuple[str, float]]:
    """Everyone with REGULAR or more of the season's minutes: (name, share), most minutes first."""
    mins = {}
    for g in games:
        for r in g["rows"]:
            if r.get("minutes"):
                mins[r["name"]] = mins.get(r["name"], 0) + r["minutes"]
    n = 90 * len(games) or 1
    return sorted(((k, v / n) for k, v in mins.items() if v / n >= REGULAR), key=lambda x: -x[1])


ORDER = {"matters": 0, "key": 1, "rotation": 2, "little difference": 3, "fringe": 4, "no record": 5}


def judge(d: dict, notes: dict | None = None, backfill: bool = True, xi: dict | None = None) -> dict:
    """{"home": {...}, "away": {...}, "warning": "plain lines" or None}. With `xi` ({side: [names]}, the
    confirmed starting line-ups), every regular left out of the XI is judged too."""
    from .feeds.wiki import same_person
    from . import espn as ES
    from . import players as PL
    res, lines = {}, []
    code = d.get("league_code")
    for side in ("home", "away"):
        names = _absent_names(d, notes, side)
        team = d[side]["name"]
        if not names and not (xi and xi.get(side)):
            res[side] = {"out": [], "level": None}
            continue
        lc = code or d[side].get("fd_league")
        if backfill:
            try:
                ES.remember_season(d[side]["id"], lc, (d.get("competition") or {}).get("id"))
            except Exception as exc:
                print("absences: season backfill", team, repr(exc)[:100])
        games = PL.season(d[side]["id"], ES.season_start(lc).isoformat())
        if xi and xi.get(side):
            for n, _ in regulars(games):
                if not any(same_person(n, x) for x in xi[side]) and not any(same_person(n, k) for k in names):
                    names[n] = "not in the starting XI"
        rows, matters, big = [], [], []
        for n, why in names.items():
            r = record(n, games) if len(games) >= 2 * MIN_GAMES else None
            if r is None:
                rows.append({"name": n, "reason": why, "verdict": "no record",
                             "why": "not in this season's line-ups on record" if len(games) >= 2 * MIN_GAMES
                             else f"only {len(games)} of the club's games on record"})
                continue
            if any(x.get("record", {}).get("name") == r["name"] for x in rows):
                continue                    # the same man under two spellings (two sources)
            v, because = verdict(r)
            rows.append({"name": r["name"], "reason": why, "verdict": v, "why": because, "record": r})
            if v in ("matters", "key"):
                matters.append((r["name"], because))
            if r["minutes_share"] >= BIG_MINUTES:
                big.append(r["name"])
        level = "matters" if matters else "many" if len(big) >= MANY else None
        rows.sort(key=lambda x: (ORDER.get(x["verdict"], 9), -(x.get("record") or {}).get("minutes_share", 0)))
        res[side] = {"out": rows, "level": level, "games_on_record": len(games), "xi": bool(xi and xi.get(side))}
        if matters:
            lines.append(f"{team} without " + "; ".join(f"{n} ({b})" for n, b in matters))
        if len(big) >= MANY:
            lines.append(f"{team} without {len(big)} players who had 40%+ of the season's minutes: " + ", ".join(big))
    res["warning"] = ". ".join(lines) or None
    return res
