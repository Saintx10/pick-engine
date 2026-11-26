"""Build the Machine's market catalog from the raw SportyBet market list.

Every selection gets:
  - a settlement rule: numpy expressions over simulated match features
    ("win" and optionally "push", for refunds on whole-number lines)
  - a licence: "licensed" (can be recommended from day one), "probation"
    (practice predictions only until it proves itself) or "locked"
    (rules unclear, in-play only, or no data to predict/settle it)
  - assumed=True when the settlement rule is our best reading of SportyBet's
    rules and still needs confirming. Assumed rules can never be licensed.

Run:  python -m machine.catalog.build_catalog
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

HERE = Path(__file__).parent
RAW = HERE / "sportybet_markets_raw.csv"
OUT = HERE / "markets.json"

# Tokens that appear inside another row's selection list because rows were merged.
SPLIT_TOKENS = {
    "1st Half - Handicap": "1st Half - Handicap",
    "1st Half - Correct Score": "1st Half - Correct Score",
    "1st Half Away Team Total Bookings": "1st Half - Away Total Bookings",
    "Home Team Goal Kicks Over/Under": "Home Team Goal Kicks Over/Under",
    "Away Team Goal Kicks Over/Under": "Away Team Goal Kicks Over/Under",
    "Player assists (incl. overtime)": "Player Assists (incl. overtime)",
    "Player goals (incl. overtime)": "Player Goals (incl. overtime)",
}

# ---------------------------------------------------------------- features ---
# Result pairs (home, away) for 1X2-style markets, and their stat group.
PAIRS = {
    "1X2": ("hg", "ag", "goals"),
    "1st Half - 1X2": ("hg1", "ag1", "goals"),
    "2nd Half - 1X2": ("hg2", "ag2", "goals"),
    "Corners 1X2": ("hc", "ac", "corners"),
    "1st Half - Corner 1X2": ("hc1", "ac1", "corners_half"),
    "Bookings 1X2": ("hbk", "abk", "cards"),
    "Booking Points 1X2": ("hbp", "abp", "cards"),
    "1st Half - Booking 1X2": ("hbk1", "abk1", "cards_half"),
    "Shots 1X2": ("hs", "as_", "shots"),
    "1st Half Shots 1X2": ("hs1", "as1", "shots_half"),
    "Shots on Target 1X2": ("hst", "ast", "sot"),
    "1st Half Shots On Target 1X2": ("hst1", "ast1", "sot_half"),
    "Fouls 1X2": ("hf", "af", "fouls"),
    "1st Half Fouls 1X2": ("hf1", "af1", "fouls_half"),
    "1X2 Offsides": ("ho", "ao", "offsides"),
    "First Half Offsides 1X2": ("ho1", "ao1", "offsides"),
}

# Totals for over/under markets: market -> (feature, stat group)
TOTALS = {
    "Over/Under": ("tg", "goals"),
    "Home O/U": ("hg", "goals"),
    "Away O/U": ("ag", "goals"),
    "1st Half - Over/Under": ("tg1", "goals"),
    "1st Half - Home O/U": ("hg1", "goals"),
    "1st Half - Away O/U": ("ag1", "goals"),
    "2nd Half - Total": ("tg2", "goals"),
    "2nd Half - Home Team Total": ("hg2", "goals"),
    "2nd Half - Away Team Total": ("ag2", "goals"),
    "Corners - Over/Under": ("tc", "corners"),
    "Home Team Total Corners": ("hc", "corners"),
    "Away Team Total Corners": ("ac", "corners"),
    "1st Half - Total Corners": ("tc1", "corners_half"),
    "1st Half - Home Total Corners": ("hc1", "corners_half"),
    "1st Half - Away Total Corners": ("ac1", "corners_half"),
    "Bookings - Over/Under": ("bk", "cards"),
    "Home Team Total Bookings": ("hbk", "cards"),
    "Away Team Total Bookings": ("abk", "cards"),
    "1st Half - Total Bookings": ("bk1", "cards_half"),
    "1st Half - Home Total Bookings": ("hbk1", "cards_half"),
    "1st Half - Away Total Bookings": ("abk1", "cards_half"),
    "Total Booking Points": ("bp", "cards"),
    "1st Half - Total Booking Points": ("bp1", "cards_half"),
    "Shots Over/Under": ("ts", "shots"),
    "1st Half Shots Over/Under": ("ts1", "shots_half"),
    "Home Team Shots Over/Under": ("hs", "shots"),
    "Away Team Shots Over/Under": ("as_", "shots"),
    "1st Half Home Team Shots O/U": ("hs1", "shots_half"),
    "1st Half Away Team Shots O/U": ("as1", "shots_half"),
    "Shots on Target Over/Under": ("tst", "sot"),
    "1st Half Shots On Target Total": ("tst1", "sot_half"),
    "Home Team Shots on Target O/U": ("hst", "sot"),
    "Away Team Shots on Target O/U": ("ast", "sot"),
    "1st H Home Shots on Target O/U": ("hst1", "sot_half"),
    "1st H Away Shots on Target O/U": ("ast1", "sot_half"),
    "Fouls Over/Under": ("tf", "fouls"),
    "1st Half Fouls Over/Under": ("tf1", "fouls_half"),
    "Home Team Fouls Over/Under": ("hf", "fouls"),
    "Away Team Fouls Over/Under": ("af", "fouls"),
    "1st Half Home Team Fouls Total": ("hf1", "fouls_half"),
    "1st Half Away Team Fouls Total": ("af1", "fouls_half"),
    "Offsides Over/Under": ("to", "offsides"),
    "1st Half Offsides Over/Under": ("to1", "offsides"),
    "Home Offsides Over/Under": ("ho", "offsides"),
    "Away Offsides Over/Under": ("ao", "offsides"),
    "1st Half Home Offsides O/U": ("ho1", "offsides"),
    "1st Half Away Offsides O/U": ("ao1", "offsides"),
}

# Count-range markets ("0-2", "3", "5+"): market -> (feature, group)
RANGES = {
    "Exact Goals": ("tg", "goals"),
    "Home Team Exact Goals": ("hg", "goals"),
    "Away Team Exact Goals": ("ag", "goals"),
    "1st Half - Exact Goals": ("tg1", "goals"),
    "2nd Half - Exact Goals": ("tg2", "goals"),
    "Goal Range": ("tg", "goals"),
    "Goal Bounds": ("tg", "goals"),
    "Goal Bounds - Home": ("hg", "goals"),
    "Goal Bounds - Away": ("ag", "goals"),
    "Goal Bounds - 1st Half": ("tg1", "goals"),
    "Multigoals": ("tg", "goals"),
    "Home Team Multigoals": ("hg", "goals"),
    "Away Team Multigoals": ("ag", "goals"),
    "1st Half - Multigoals": ("tg1", "goals"),
    "2nd Half - Multigoals": ("tg2", "goals"),
    "Corner Range": ("tc", "corners"),
    "Home Team Corner Range": ("hc", "corners"),
    "Away Team Corner Range": ("ac", "corners"),
    "1st Half - Corner Range": ("tc1", "corners_half"),
    "1st Half - Home Exact Corners": ("hc1", "corners_half"),
    "1st Half - Away Exact Corners": ("ac1", "corners_half"),
    "1st Half Home Team Exact Corners": ("hc1", "corners_half"),
    "1st Half Away Team Exact Corners": ("ac1", "corners_half"),
    "Exact Bookings": ("bk", "cards"),
    "Home Team Exact Bookings": ("hbk", "cards"),
    "Away Team Exact Bookings": ("abk", "cards"),
    "1st Half - Exact Bookings": ("bk1", "cards_half"),
    "1st Half - Home Exact Bookings": ("hbk1", "cards_half"),
    "1st Half - Away Exact Bookings": ("abk1", "cards_half"),
}

ODD_EVEN = {
    "Odd/Even": "tg", "Home Team Odd/Even": "hg", "Away Team Odd/Even": "ag",
    "1st Half - Odd/Even": "tg1", "HT Home Total Odd/Even": "hg1",
    "HT Away Total Odd/Even": "ag1", "2nd Half - Odd/Even": "tg2",
    "2nd Half Home Total Odd/Even": "hg2", "2nd Half Away Total Odd/Even": "ag2",
    "Odd/Even Corners": "tc", "1st Half - Odd/Even Corners": "tc1",
}

# Goal-period suffixes: (home goals, away goals, total)
PERIOD = {"FT": ("hg", "ag", "tg"), "1H": ("hg1", "ag1", "tg1"), "2H": ("hg2", "ag2", "tg2")}

# Which stat groups start licensed vs on probation.
GROUP_LICENCE = {
    "goals": "licensed",
    # Full-match corners/cards/shots/SOT/fouls have years of history to
    # backtest, so they can be promoted once the backtest proves them.
    "corners": "probation", "cards": "probation", "shots": "probation",
    "sot": "probation", "fouls": "probation",
    # Half splits and offsides have no free history: practice mode only.
    "corners_half": "probation", "cards_half": "probation",
    "shots_half": "probation", "sot_half": "probation",
    "fouls_half": "probation", "offsides": "probation",
}

LOCK_REASONS = [
    (r"^(Player|H2H|To [Ss]core|First to Score|Xth Goalscorer|Last Goalscorer|"
     r"Anytime Goalscorer|First Player Carded|Player To Be|Player to be)",
     "player market: no player-level model in v1"),
    (r"(Throw-Ins|Goal Kicks|Tackles|Posts and Crossbars|Shots Outside Box)",
     "free data cannot settle this stat"),
    (r"^(Rest |Rest of|1st H - Which Team Wins The Rest)", "in-play only"),
    (r"(Substitution|Penalty|Team Assists)", "no data to model or settle"),
    (r"(Early Goals|Never Down)", "settlement rule unknown: needs confirming"),
    (r"(X\.5|Halftime/fulltime correct score|Or GG/NG)",
     "line or rule not stated in the market list"),
]


# ----------------------------------------------------------------- helpers ---
def num(s: str) -> float:
    return float(s)


def ou_rule(feat: str, sel: str):
    m = re.fullmatch(r"(Over|Under)\s+([\d.]+)", sel.strip())
    if not m:
        return None
    side, line = m.group(1), num(m.group(2))
    op = ">" if side == "Over" else "<"
    rule = {"win": f"({feat} {op} {line})"}
    if line == int(line):  # whole line: refund when exactly on the line
        rule["push"] = f"({feat} == {int(line)})"
    return rule


def range_rule(feat: str, sel: str):
    s = sel.strip()
    if s.lower() in ("no goal", "none"):
        return {"win": f"({feat} == 0)"}
    m = re.fullmatch(r"(\d+)\+", s)
    if m:
        return {"win": f"({feat} >= {m.group(1)})"}
    m = re.fullmatch(r"(\d+)-(\d+)(\+?)", s)
    if m:
        lo, hi, plus = int(m.group(1)), int(m.group(2)), m.group(3)
        if plus:
            return {"win": f"({feat} >= {lo})"}
        return {"win": f"(({feat} >= {lo}) & ({feat} <= {hi}))"}
    m = re.fullmatch(r"\d+", s)
    if m:
        return {"win": f"({feat} == {s})"}
    return None


def res_expr(h: str, a: str, side: str) -> str | None:
    side = side.strip().lower()
    return {"home": f"({h} > {a})", "draw": f"({h} == {a})",
            "away": f"({h} < {a})"}.get(side)


def dc_expr(h: str, a: str, sel: str) -> str | None:
    s = sel.strip().lower().replace(" or ", "/")
    parts = s.split("/")
    if len(parts) != 2:
        return None
    exprs = [res_expr(h, a, p) for p in parts]
    if None in exprs:
        return None
    return f"({exprs[0]} | {exprs[1]})"


def gg_expr(period: str, yes: bool) -> str:
    h, a, _ = PERIOD[period]
    e = f"(({h} > 0) & ({a} > 0))"
    return e if yes else f"(~{e})"


def score_expr(h: str, a: str, sel: str) -> str | None:
    m = re.fullmatch(r"(\d+):(\d+)", sel.strip())
    if not m:
        return None
    return f"(({h} == {m.group(1)}) & ({a} == {m.group(2)}))"


def handicap_rule(h: str, a: str, sel: str):
    s = sel.strip()
    m = re.fullmatch(r"(Home|Draw|Away)\s*\((\d+):(\d+)\)", s)
    if m:  # European handicap: (x:y) = head start for home:away
        side, x, y = m.group(1), int(m.group(2)), int(m.group(3))
        return {"win": res_expr(f"({h} + {x})", f"({a} + {y})", side)}
    m = re.fullmatch(r"(Home|Away)\s*\(?([+-]?[\d.]+)\)?", s)
    if m:  # Asian handicap
        side, line = m.group(1), num(m.group(2))
        mine, theirs = (h, a) if side == "Home" else (a, h)
        rule = {"win": f"(({mine} + {line}) > {theirs})"}
        if line == int(line):
            rule["push"] = f"(({mine} + {line}) == {theirs})"
        return rule
    return None


def team_of(sel: str) -> str | None:
    s = sel.strip().lower()
    return {"home": "1", "away": "2", "none": "0", "no goal": "0"}.get(s)


# ------------------------------------------------------------- rule maker ---
def make_rule(market: str, sel: str, siblings: list[str]):
    """Return (rule, group, assumed) or (None, reason, None) if locked."""
    for pat, reason in LOCK_REASONS:
        if re.search(pat, market):
            return None, reason, None
    s = sel.strip()
    sl = s.lower()

    if market in PAIRS:
        h, a, g = PAIRS[market]
        e = res_expr(h, a, s)
        if market == "1st Half Shots 1X2" and e:
            # Only Home | Away offered: we assume a tie refunds.
            return {"win": e, "push": f"({h} == {a})"}, g, True
        return ({"win": e}, g, False) if e else (None, "unparsed selection", None)

    if market in TOTALS:
        f, g = TOTALS[market]
        r = ou_rule(f, s)
        return (r, g, False) if r else (None, "unparsed selection", None)

    if market in RANGES:
        f, g = RANGES[market]
        r = range_rule(f, s)
        return (r, g, False) if r else (None, "unparsed selection", None)

    if market in ODD_EVEN:
        f = ODD_EVEN[market]
        g = "corners" if "Corner" in market else "goals"
        if market == "1st Half - Odd/Even Corners":
            g = "corners_half"
        r = {"odd": f"(({f} % 2) == 1)", "even": f"(({f} % 2) == 0)"}.get(sl)
        return ({"win": r}, g, False) if r else (None, "unparsed selection", None)

    # Double chance (full, halves)
    dc_map = {"Double Chance": "FT", "1st Half - Double Chance": "1H",
              "2nd Half - Double Chance": "2H"}
    if market in dc_map:
        h, a, _ = PERIOD[dc_map[market]]
        e = dc_expr(h, a, s)
        return ({"win": e}, "goals", False) if e else (None, "unparsed", None)

    # Handicaps
    hc_map = {"Handicap": "FT", "1st Half - Handicap": "1H",
              "2nd Half - Handicap X:Y": "2H", "2nd Half - Handicap": "2H"}
    if market in hc_map:
        h, a, _ = PERIOD[hc_map[market]]
        r = handicap_rule(h, a, s)
        return (r, "goals", False) if r else (None, "unparsed", None)
    if market in ("Corner Handicap", "1st Half - Corner Handicap"):
        h, a = ("hc", "ac") if market == "Corner Handicap" else ("hc1", "ac1")
        r = handicap_rule(h, a, s)
        g = "corners" if market == "Corner Handicap" else "corners_half"
        return (r, g, False) if r else (None, "unparsed", None)
    if market == "Bookings Handicap":
        r = handicap_rule("hbk", "abk", s)
        return (r, "cards", False) if r else (None, "unparsed", None)

    # Draw no bet
    dnb = {"Draw No Bet": "FT", "1st Half - Draw No Bet": "1H",
           "2nd Half - Draw No Bet": "2H"}
    if market in dnb:
        h, a, _ = PERIOD[dnb[market]]
        e = res_expr(h, a, s)
        return ({"win": e, "push": f"({h} == {a})"}, "goals", False) if e else (None, "unparsed", None)
    if market == "Home No Bet":
        e = res_expr("hg", "ag", s)
        return {"win": e, "push": "(hg > ag)"}, "goals", False
    if market == "Away No Bet":
        e = res_expr("hg", "ag", s)
        return {"win": e, "push": "(hg < ag)"}, "goals", False

    # 1UP / 2UP early-payout specials (assumed rules)
    up = {"1X2 - 1UP": 1, "1X2 - 2UP": 2, "1x2 (2up)": 2}
    if market in up:
        n = up[market]
        if sl == "home":
            return {"win": f"((mlh >= {n}) | (hg > ag))"}, "goals", True
        if sl == "away":
            return {"win": f"((mla >= {n}) | (hg < ag))"}, "goals", True
        return {"win": "(hg == ag)"}, "goals", True
    if market == "Double Chance - 1UP":
        parts = sl.split(" or ")
        terms = []
        for p in parts:
            terms.append({"home": "((mlh >= 1) | (hg > ag))",
                          "away": "((mla >= 1) | (hg < ag))",
                          "draw": "(hg == ag)"}[p])
        return {"win": "(" + " | ".join(terms) + ")"}, "goals", True

    # GG / NG family
    if market in ("GG/NG", "1st Half - GG/NG", "2nd Half - GG/NG"):
        p = {"GG/NG": "FT", "1st Half - GG/NG": "1H", "2nd Half - GG/NG": "2H"}[market]
        return {"win": gg_expr(p, sl == "yes")}, "goals", False
    if market == "GG/NG 2+":
        e = "((hg >= 2) & (ag >= 2))"
        return {"win": e if sl == "yes" else f"(~{e})"}, "goals", False
    if market == "GG in Both Halves Yes/No":
        e = f"({gg_expr('1H', True)} & {gg_expr('2H', True)})"
        return {"win": e if sl == "yes" else f"(~{e})"}, "goals", False
    if market == "1st/2nd Half GG/NG":
        a_, b_ = sl.split("/")
        return {"win": f"({gg_expr('1H', a_ == 'yes')} & {gg_expr('2H', b_ == 'yes')})"}, "goals", False
    if market == "No Draw Both Teams To Score Y/N":
        e = "((hg > 0) & (ag > 0) & (hg != ag))"
        return {"win": e if sl == "yes" else f"(~{e})"}, "goals", False
    if market == "Which Team To Score":
        return {"win": {"none": "((hg == 0) & (ag == 0))",
                        "only home": "((hg > 0) & (ag == 0))",
                        "only away": "((hg == 0) & (ag > 0))",
                        "both teams": "((hg > 0) & (ag > 0))"}[sl]}, "goals", False

    # Correct scores
    cs = {"Correct Score": "FT", "Correct Score BG": "FT", "Correct score [x:y]": "FT",
          "1st Half - Correct Score": "1H", "BG - 1st Half - Correct Score": "1H",
          "2nd Half - Correct Score": "2H", "BG - 2nd Half - Correct Score": "2H"}
    if market in cs:
        h, a, _ = PERIOD[cs[market]]
        if sl == "other":
            listed = [score_expr(h, a, x) for x in siblings if score_expr(h, a, x)]
            return {"win": "(~(" + " | ".join(listed) + "))"}, "goals", False
        e = score_expr(h, a, s)
        return ({"win": e}, "goals", False) if e else (None, "unparsed", None)

    if market == "Multiscores":
        groups = {}
        for x in siblings:
            scores = re.findall(r"\d+:\d+", x)
            if scores:
                groups[x] = "(" + " | ".join(score_expr("hg", "ag", sc) for sc in scores) + ")"
        if s in groups:
            return {"win": groups[s]}, "goals", False
        listed_home = [groups[k] for k in groups if all(int(sc.split(':')[0]) > int(sc.split(':')[1]) for sc in re.findall(r"\d+:\d+", k))]
        listed_away = [groups[k] for k in groups if all(int(sc.split(':')[0]) < int(sc.split(':')[1]) for sc in re.findall(r"\d+:\d+", k))]
        if sl == "other homewin":
            return {"win": "((hg > ag) & ~(" + " | ".join(listed_home) + "))"}, "goals", False
        if sl == "other awaywin":
            return {"win": "((hg < ag) & ~(" + " | ".join(listed_away) + "))"}, "goals", False
        if sl == "draw":
            return {"win": "(hg == ag)"}, "goals", False

    # HT/FT family
    def htft(x: str):
        a_, b_ = [t.strip() for t in x.split("/")]
        e1, e2 = res_expr("hg1", "ag1", a_), res_expr("hg", "ag", b_)
        return f"({e1} & {e2})" if e1 and e2 else None
    if market == "Halftime/Fulltime":
        return {"win": htft(s)}, "goals", False
    if market in ("Halftime/Fulltime & Total", "HT/FT & 1st Half Total", "HT/FT & Exact Goals"):
        left, right = [t.strip() for t in s.split("&")]
        e1 = htft(left)
        if market == "HT/FT & Exact Goals":
            e2 = range_rule("tg", right)["win"]
        else:
            e2 = ou_rule("tg" if market == "Halftime/Fulltime & Total" else "tg1", right)["win"]
        return {"win": f"({e1} & {e2})"}, "goals", False
    if market == "1st H Res Or Match Res":
        e1, e2 = res_expr("hg1", "ag1", s), res_expr("hg", "ag", s)
        return {"win": f"({e1} | {e2})"}, "goals", False

    # Combos: result/DC & total/GG
    combo = {
        "1X2 & Over/Under": ("res", "FT", "ou", "tg"),
        "1st Half - 1X2 & Total": ("res", "1H", "ou", "tg1"),
        "2nd Half - 1X2 & Total": ("res", "2H", "ou", "tg2"),
        "1X2 & GG/NG": ("res", "FT", "gg", "FT"),
        "1st Half - 1X2 & GG/NG": ("res", "1H", "gg", "1H"),
        "2nd Half - 1X2 & GG/NG": ("res", "2H", "gg", "2H"),
        "Double Chance & Total": ("dc", "FT", "ou", "tg"),
        "2nd Half DC and Over/Under": ("dc", "2H", "ou", "tg2"),
        "HT DC and Over/Under": ("dc", "1H", "ou", "tg1"),
        "Double Chance & GG/NG": ("dc", "FT", "gg", "FT"),
        "DC & 1st Half Both Teams Score": ("dc", "FT", "gg", "1H"),
        "DC & 2nd Half Both Teams Score": ("dc", "FT", "gg", "2H"),
        "1st Half - DC & GG/NG": ("dc", "1H", "gg", "1H"),
        "2nd Half - DC & GG/NG": ("dc", "2H", "gg", "2H"),
    }
    if market in combo:
        kind, per, kind2, arg2 = combo[market]
        left, right = [t.strip() for t in s.split("&")]
        h, a, _ = PERIOD[per]
        e1 = res_expr(h, a, left) if kind == "res" else dc_expr(h, a, left)
        if kind2 == "ou":
            e2 = ou_rule(arg2, right)["win"]
        else:
            e2 = gg_expr(arg2, right.lower() == "yes")
        assumed = market == "HT DC and Over/Under"
        return {"win": f"({e1} & {e2})"}, "goals", assumed
    if market == "Over/Under & GG/NG":
        left, right = [t.strip() for t in s.split("&")]
        return {"win": f"({ou_rule('tg', left)['win']} & {gg_expr('FT', right.lower() == 'yes')})"}, "goals", False
    if market == "Xth Goal & 1X2":
        if sl == "no goal":
            return {"win": "(fg == 0)"}, "goals", False
        left, right = [t.strip() for t in s.split("&")]
        t = "1" if left.lower().startswith("home") else "2"
        return {"win": f"((fg == {t}) & {res_expr('hg', 'ag', right)})"}, "goals", False
    or_cs = {"Home Or Any Clean Sheet": "home", "Draw Or Any Clean Sheet": "draw",
             "Away Or Any Clean Sheet": "away"}
    if market in or_cs:
        e = f"({res_expr('hg', 'ag', or_cs[market])} | (hg == 0) | (ag == 0))"
        return {"win": e if sl == "yes" else f"(~{e})"}, "goals", False

    # First / last goal and goal timing
    fl = {"Next Goal": "fg", "1st Half - Next Goal": "fg1", "2nd Half - Xth Goal": "fg2",
          "Last Goal": "lg"}
    if market in fl:
        t = team_of(s)
        return ({"win": f"({fl[market]} == {t})"}, "goals", market != "Last Goal") if t else (None, "unparsed", None)
    if market in ("Xth Goal Scored (10 Min)", "Xth Goal Scored (15 Min)"):
        if sl == "none":
            return {"win": "(fg == 0)"}, "goals", True
        lo, hi = [int(x) for x in s.split("-")]
        return {"win": f"((fg > 0) & (fgm >= {lo}) & (fgm <= {hi}))"}, "goals", True

    # Lead / run / comeback
    m = re.fullmatch(r"(Any|Home|Away) Team to lead by (\d) Goals?", market)
    if m:
        who, n = m.group(1), m.group(2)
        e = {"Any": f"((mlh >= {n}) | (mla >= {n}))", "Home": f"(mlh >= {n})",
             "Away": f"(mla >= {n})"}[who]
        return {"win": e if sl == "yes" else f"(~{e})"}, "goals", False
    m = re.fullmatch(r"(Any|Home|Away) Team To Score (\d) or More Goals in a Row", market)
    if m:
        who, n = m.group(1), m.group(2)
        e = {"Any": f"((runh >= {n}) | (runa >= {n}))", "Home": f"(runh >= {n})",
             "Away": f"(runa >= {n})"}[who]
        return {"win": e if sl == "yes" else f"(~{e})"}, "goals", False
    if market in ("Home Team To Win From Behind", "Away Team To Win From Behind"):
        e = "(trh & (hg > ag))" if market.startswith("Home") else "(tra & (hg < ag))"
        return {"win": e if sl == "yes" else f"(~{e})"}, "goals", False
    if market == "Winning Margin":
        if sl == "draw":
            return {"win": "(hg == ag)"}, "goals", False
        m = re.fullmatch(r"(home|away) by (\d)(\+?)", sl)
        d = "(hg - ag)" if m.group(1) == "home" else "(ag - hg)"
        op = ">=" if m.group(3) else "=="
        return {"win": f"({d} {op} {m.group(2)})"}, "goals", False

    # Halves
    yes_no = {
        "Both Halves Over 0.5": "((tg1 > 0) & (tg2 > 0))",
        "Home To Score In Both Halves": "((hg1 > 0) & (hg2 > 0))",
        "Away To Score In Both Halves": "((ag1 > 0) & (ag2 > 0))",
        "Home To Win Both Halves": "((hg1 > ag1) & (hg2 > ag2))",
        "Away To Win Both Halves": "((hg1 < ag1) & (hg2 < ag2))",
        "Home To Win Either Half": "((hg1 > ag1) | (hg2 > ag2))",
        "Away To Win Either Half": "((hg1 < ag1) | (hg2 < ag2))",
        "Home Team Clean Sheet": "(ag == 0)", "Away Team Clean Sheet": "(hg == 0)",
        "1st Half - Home Clean Sheet": "(ag1 == 0)", "1st Half - Away Clean Sheet": "(hg1 == 0)",
        "2nd Half - Home Clean Sheet": "(ag2 == 0)", "2nd Half - Away Clean Sheet": "(hg2 == 0)",
        "Home Team Win To Nil": "((hg > ag) & (ag == 0))",
        "Away Team Win To Nil": "((ag > hg) & (hg == 0))",
        "HT Home to Win to Nil Yes/No": "((hg1 > ag1) & (ag1 == 0))",
        "HT Away to Win to Nil Yes/No": "((ag1 > hg1) & (hg1 == 0))",
        "2nd Half Home to Win to Nil Y/N": "((hg2 > ag2) & (ag2 == 0))",
        "2nd Half Away to Win to Nil Y/N": "((ag2 > hg2) & (hg2 == 0))",
    }
    if market in yes_no:
        e = yes_no[market]
        return {"win": e if sl == "yes" else f"(~{e})"}, "goals", False
    hsh = {"Highest Scoring Half": ("tg1", "tg2"), "Home Highest Scoring Half": ("hg1", "hg2"),
           "Away Highest Scoring Half": ("ag1", "ag2")}
    if market in hsh:
        a_, b_ = hsh[market]
        return {"win": {"1st half": f"({a_} > {b_})", "2nd half": f"({a_} < {b_})",
                        "equal": f"({a_} == {b_})"}[sl]}, "goals", False

    # Corners / bookings order, sending offs, cards counts
    order = {"Xth Corner": ("fc", "corners"), "Last Corner": ("lc", "corners"),
             "1st Half - Xth Corner": ("fc1", "corners_half"),
             "1st Half - Last Corner": ("lc1", "corners_half"),
             "Xth Booking": ("fb", "cards"), "1st Half - Xth Booking": ("fb1", "cards_half")}
    if market in order:
        f, g = order[market]
        t = team_of(s)
        return ({"win": f"({f} == {t})"}, g, True) if t else (None, "unparsed", None)
    so = {"Sending Off": ("(rd > 0)", "cards"), "Home Team Sending Off": ("(hr > 0)", "cards"),
          "Away Team Sending Off": ("(ar > 0)", "cards"),
          "1st Half - Sending Off": ("(rd1 > 0)", "cards_half"),
          "1st Half - Home Team Sending Off": ("(hr1 > 0)", "cards_half"),
          "1st Half - Away Sending Off": ("(ar1 > 0)", "cards_half")}
    if market in so:
        e, g = so[market]
        return {"win": e if sl == "yes" else f"(~{e})"}, g, False
    mc = {"Match Cards": ("cd", "cards"), "Match Cards 1st Half": ("cd1", "cards_half"),
          "Match Cards 2nd Half": ("cd2", "cards_half")}
    if market in mc:
        f, g = mc[market]
        r = range_rule(f, s)
        return (r, g, True) if r else (None, "unparsed", None)
    if market == "Team 2nd half shots on target":
        m = re.fullmatch(r"(home|away) (\d+)\+", sl)
        f = "hst2" if m.group(1) == "home" else "ast2"
        return {"win": f"({f} >= {m.group(2)})"}, "sot_half", False

    if market == "Excluded Goals" or market.startswith("Excluded Goals"):
        f = {"Excluded Goals": "tg", "Excluded Goals - Home": "hg",
             "Excluded Goals - Away": "ag", "Excluded Goals - 1st Half": "tg1"}[market]
        r = range_rule(f, s)
        return ({"win": f"(~{r['win']})"}, "goals", True) if r else (None, "unparsed", None)

    return None, "no rule written for this market yet", None


# Rules the owner confirmed from SportyBet's own rules (21 Nov 2026):
# bookings count yellow=1/red=2; "Excluded Goals N" = total is not N;
# 1UP/2UP pay if the team ever leads by 1/2; pre-match "Next/Xth Goal" =
# first goal; "1st Half Shots 1X2" refunds when level.
CONFIRMED = {
    "Excluded Goals", "Excluded Goals - Home", "Excluded Goals - Away",
    "Excluded Goals - 1st Half", "1X2 - 1UP", "1X2 - 2UP", "1x2 (2up)",
    "Double Chance - 1UP", "Next Goal", "1st Half - Next Goal",
    "2nd Half - Xth Goal", "Xth Goal Scored (10 Min)", "Xth Goal Scored (15 Min)",
    "1st Half Shots 1X2", "Xth Booking", "1st Half - Xth Booking",
}


# ------------------------------------------------------------------- build ---
def read_raw():
    """Yield (market, [selections]) with merged rows split apart."""
    with open(RAW, newline="", encoding="utf-8") as fh:
        reader = csv.reader(fh)
        next(reader)
        for row in reader:
            if not row:
                continue
            market, sels = row[0].strip(), [s.strip() for s in row[1].split("|")]
            current, bucket = market, []
            for s in sels:
                if s in SPLIT_TOKENS:
                    if bucket:
                        yield current, bucket
                    current, bucket = SPLIT_TOKENS[s], []
                else:
                    bucket.append(s)
            if bucket:
                yield current, bucket


def slug(*parts: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", " ".join(parts).lower()).strip("-")


def signed_slug(*parts: str) -> str:
    t = " ".join(parts).lower()
    # keep signs and ratios, or "Home -1.5" and "Home +1.5" collide
    t = re.sub(r"(?<![a-z0-9])-(?=\d)", " minus ", t)
    t = t.replace("+", " plus ").replace(":", " to ")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def build():
    merged: dict[str, list[str]] = {}
    order: list[str] = []
    # Group by (market, line family) so "Other"/"Multiscores" see all siblings.
    for market, sels in read_raw():
        if market not in merged:
            merged[market] = []
            order.append(market)
        for s in sels:
            if s and s not in merged[market]:
                merged[market].append(s)

    entries, seen = [], set()
    for market in order:
        sels = merged[market]
        for sel in sels:
            key = (market, sel)
            if key in seen:
                continue
            seen.add(key)
            rule, group_or_reason, assumed = make_rule(market, sel, sels)
            if assumed and market in CONFIRMED:
                assumed = False
            if rule is None or rule.get("win") is None:
                entries.append({"id": slug(market, sel), "market": market, "selection": sel,
                                "licence": "locked", "reason": group_or_reason})
                continue
            licence = GROUP_LICENCE[group_or_reason]
            if assumed and licence == "licensed":
                licence = "probation"
            e = {"id": slug(market, sel), "market": market, "selection": sel,
                 "group": group_or_reason, "licence": licence, "rule": rule}
            if assumed:
                e["assumed"] = True
                e["reason"] = "settlement rule assumed: confirm before licensing"
            entries.append(e)
    # ids that collide with a different rule ("Home -1.5" vs "Home +1.5")
    # get a sign-aware id; same-rule duplicates (renamed markets) are harmless
    groups: dict[str, list[dict]] = {}
    for e in entries:
        groups.setdefault(e["id"], []).append(e)
    for es in groups.values():
        if len({json.dumps(e.get("rule"), sort_keys=True) for e in es}) > 1:
            for e in es:
                e["id"] = signed_slug(e["market"], e["selection"])
    OUT.write_text(json.dumps(entries, indent=1, ensure_ascii=False))
    return entries


# ------------------------------------------------- v2: cleaned list + tiers
def build_v2():
    """Cleaned SportyBet list -> parameterised rules with Finch tiers.
    Writes markets.json and seeds the market_catalog table."""
    from .clean import clean
    from .tiers import NEEDS_CONFIRMATION, complexity, expand, player_goals_template, tier
    rows, report = clean()
    by_market: dict[str, list[str]] = {}
    for r in rows:
        if not r["template"]:
            by_market.setdefault(r["market"], []).append(r["selection"])
    entries = []
    for r in rows:
        m, s = r["market"], r["selection"]
        t = tier(m)
        cname, pen = complexity(m)
        base = {"market": m, "tier": t, "live_only": r["live_only"], "complexity": cname, "penalty": pen}
        if r["template"]:
            if m == "Player Goals":
                for label, rule in player_goals_template(r["params"]["side"], r["params"]["n"]):
                    entries.append({**base, "id": slug(m, label), "selection": label, "rule": rule, "template": True})
            else:
                entries.append({**base, "id": slug(m, "template"), "selection": s, "template": True,
                                "params": r["params"]})
            continue
        extra = expand(m, s)
        if extra:
            for label, rule, assumed in extra:
                entries.append({**base, "id": slug(m, label), "selection": label, "rule": rule,
                                **({"assumed": True} if assumed else {})})
            continue
        rule, grp, assumed = make_rule(m, s, by_market.get(m, []))
        e = {**base, "id": slug(m, s), "selection": s}
        if rule and rule.get("win"):
            e["rule"] = rule
            e["group"] = grp
            if assumed and m not in CONFIRMED:
                e["assumed"] = True
        else:
            e["reason"] = grp
        entries.append(e)
    for e in entries:
        q = NEEDS_CONFIRMATION.get(e["market"])
        e["needs_confirmation"] = q if q and (e["market"] != "Over/Under - Early Goals" or not e.get("rule")) else None
        e["is_supported"] = bool(e["tier"] in (1, 2) and e.get("rule") and not e["live_only"])
        # legacy licence field, read by older code paths
        e["licence"] = ("licensed" if e["tier"] == 1 else "probation") if e["is_supported"] else "locked"
        if e["live_only"]:
            e["reason"] = "in-play only"
        elif e["tier"] == 3:
            e["reason"] = "Tier 3: locked until Phase 2 calibration passes"
        elif e["tier"] == 4:
            e["reason"] = "Tier 4: blocked (noise or high-margin trap)"
    groups: dict[str, list[dict]] = {}
    for e in entries:
        groups.setdefault(e["id"], []).append(e)
    for es in groups.values():
        if len({json.dumps(e.get("rule"), sort_keys=True) for e in es}) > 1:
            for e in es:
                e["id"] = signed_slug(e["market"], e["selection"])
    seen, uniq = set(), []
    for e in entries:
        if e["id"] not in seen:
            seen.add(e["id"]); uniq.append(e)
    OUT.write_text(json.dumps(uniq, indent=1, ensure_ascii=False))
    _seed(uniq)
    return uniq, report


def _seed(entries):
    from .. import db
    with db.session() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS market_catalog (id TEXT PRIMARY KEY, market TEXT, selection TEXT,
            template INTEGER, params_json TEXT, rule_json TEXT, tier INTEGER, is_supported INTEGER,
            live_only INTEGER, complexity TEXT, penalty REAL, assumed INTEGER, needs_confirmation TEXT)""")
        c.execute("DELETE FROM market_catalog")
        c.executemany("INSERT INTO market_catalog VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      [(e["id"], e["market"], e["selection"], int(bool(e.get("template"))),
                        json.dumps(e.get("params")), json.dumps(e.get("rule")), e["tier"], int(e["is_supported"]),
                        int(e["live_only"]), e["complexity"], e["penalty"], int(bool(e.get("assumed"))),
                        e.get("needs_confirmation")) for e in entries])


if __name__ == "__main__":
    es, rep = build_v2()
    print(rep)
    from collections import Counter
    print(len(es), "selections")
    print(Counter(e["licence"] for e in es))
    print(Counter(e.get("reason") for e in es if e["licence"] == "locked"))
