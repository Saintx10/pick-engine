"""Statistical & Market Intelligence: read bookmaker odds, strip the
margin, anchor the goal model to the market, and map odds onto catalog
selections."""
from __future__ import annotations

import re
from collections import defaultdict

import numpy as np


# API-Football bet name -> function(value) -> catalog selection id (or None)
def _ou(prefix):
    def f(v):
        m = re.fullmatch(r"(Over|Under)\s+([\d.]+)", v.strip())
        return f"{prefix}-{m.group(1).lower()}-{m.group(2).replace('.', '-')}" if m else None
    return f


def _simple(prefix, values):
    return lambda v: f"{prefix}-{values[v]}" if v in values else None


HDA = {"Home": "home", "Draw": "draw", "Away": "away"}
YN = {"Yes": "yes", "No": "no"}
BET_MAP = {
    "Match Winner": _simple("1x2", HDA),
    "Goals Over/Under": _ou("over-under"),
    "Both Teams Score": _simple("gg-ng", YN),
    "Double Chance": _simple("double-chance", {"Home/Draw": "home-or-draw",
                                               "Home/Away": "home-or-away",
                                               "Draw/Away": "draw-or-away"}),
    "First Half Winner": _simple("1st-half-1x2", HDA),
    "Second Half Winner": _simple("2nd-half-1x2", HDA),
    "Goals Over/Under First Half": _ou("1st-half-over-under"),
    "Goals Over/Under - Second Half": _ou("2nd-half-total"),
    "Total - Home": _ou("home-o-u"),
    "Total - Away": _ou("away-o-u"),
    "Draw No Bet": _simple("draw-no-bet", {"Home": "home", "Away": "away"}),
    "Odd/Even": _simple("odd-even", {"Odd": "odd", "Even": "even"}),
    "Clean Sheet - Home": _simple("home-team-clean-sheet", YN),
    "Clean Sheet - Away": _simple("away-team-clean-sheet", YN),
    "Both Teams Score - First Half": _simple("1st-half-gg-ng", YN),
    "Both Teams To Score - Second Half": _simple("2nd-half-gg-ng", YN),
    "Highest Scoring Half": _simple("highest-scoring-half", {"1st Half": "1st-half",
                                                              "2nd Half": "2nd-half",
                                                              "Draw": "equal"}),
    "Corners Over Under": _ou("corners-over-under"),
    "Cards Over/Under": _ou("bookings-over-under"),
    "Exact Score": lambda v: "correct-score-" + v.replace(":", "-") if re.fullmatch(r"\d:\d", v) else None,
    "HT/FT Double": lambda v: "halftime-fulltime-" + v.lower().replace("/", "-") if "/" in v else None,
}


# ---- more of the bookmakers' markets, mapped onto SportyBet's names ----
def _catalog_index():
    import json
    from pathlib import Path
    cat = json.loads((Path(__file__).resolve().parent / "catalog" / "markets.json").read_text())
    return {(e["market"], e["selection"]): e["id"] for e in cat if "rule" in e}


BY = _catalog_index()
LOCAL = {"SportyBet", "BetKing"}     # where our users bet: their price is the one shown (machine/bookies.py)
DCN = {"Home/Draw": "Home or Draw", "Home/Away": "Home or Away", "Draw/Away": "Draw or Away"}
HA = {"Home": "Home", "Away": "Away"}
YN2 = {"Yes": "Yes", "No": "No"}
OE = {"Odd": "Odd", "Even": "Even"}


def _named(market, table=None):
    return lambda v: BY.get((market, table.get(v) if table else v))


def _ou_named(market):
    def f(v):
        m = re.fullmatch(r"(Over|Under) (\d+\.5)", v)
        return BY.get((market, f"{m.group(1)} {m.group(2)}")) if m else None
    return f


def _three_way_total(market):
    """'Over 4' / 'Under 4' / 'Exactly 4' -> Over 4.5 / Under 3.5 (Exactly kept only to de-margin)."""
    def f(v):
        m = re.fullmatch(r"(Over|Under|Exactly) (\d+)", v)
        if not m or m.group(1) == "Exactly":
            return None
        n = int(m.group(2))
        return BY.get((market, f"Over {n}.5" if m.group(1) == "Over" else f"Under {n - 1}.5"))
    return f


def _euro_handicap(market):
    def f(v):
        m = re.fullmatch(r"(Home|Draw|Away) ([+-])(\d+)", v)
        if not m:
            return None
        n = int(m.group(3))
        line = f"(0:{n})" if m.group(2) == "-" else f"({n}:0)"
        return BY.get((market, f"{m.group(1)} {line}"))
    return f


def _combo(market, fmt):
    def f(v):
        m = re.fullmatch(r"(Home|Draw|Away)/(Over|Under) (\d+\.5)", v)
        if m:
            return BY.get((market, f"{m.group(1)} & {m.group(2)} {m.group(3)}"))
        m = re.fullmatch(r"(Home|Draw|Away)/(Yes|No)", v)
        return BY.get((market, f"{m.group(1)} & {m.group(2).lower()}")) if m else None
    return f


def _ou_gg(v):
    m = re.fullmatch(r"([ou])/(yes|no) (\d+\.5)", v)
    return BY.get(("Over/Under & GG/NG", f"{'Over' if m.group(1) == 'o' else 'Under'} {m.group(3)} & {m.group(2).title()}")) if m else None


def _margin(v):
    return BY.get(("Winning Margin", {"1 by 1": "Home by 1", "1 by 2": "Home by 2", "2 by 1": "Away by 1",
                                      "Draw": "Draw"}.get(v)))


def _cs(market):
    return lambda v: BY.get((market, v)) if re.fullmatch(r"\d:\d", v) else None


BET_MAP.update({
    "Home/Away": _named("Draw No Bet", HA),
    "Double Chance - First Half": _named("1st Half - Double Chance", DCN),
    "Double Chance - Second Half": _named("2nd Half - Double Chance", DCN),
    "Draw No Bet (1st Half)": _named("1st Half - Draw No Bet", HA),
    "Draw No Bet (2nd Half)": _named("2nd Half - Draw No Bet", HA),
    "Odd/Even - First Half": _named("1st Half - Odd/Even", OE),
    "Odd/Even - Second Half": _named("2nd Half - Odd/Even", OE),
    "Home Odd/Even": _named("Home Team Odd/Even", OE),
    "Away Odd/Even": _named("Away Team Odd/Even", OE),
    "Exact Goals Number": lambda v: BY.get(("Exact Goals", v)) if v in {"0", "1", "2", "3", "4", "5"} else None,
    "Home Team Exact Goals Number": lambda v: BY.get(("Home Team Exact Goals", v)) if v in {"0", "1", "2"} else None,
    "Away Team Exact Goals Number": lambda v: BY.get(("Away Team Exact Goals", v)) if v in {"0", "1"} else None,
    "Exact Goals Number - First Half": lambda v: BY.get(("1st Half - Exact Goals", v)) if v in {"0", "1", "2"} else None,
    "Second Half Exact Goals Number": lambda v: BY.get(("2nd Half - Exact Goals", v)) if v in {"0", "1"} else None,
    "Home win both halves": _named("Home To Win Both Halves", YN2),
    "Away win both halves": _named("Away To Win Both Halves", YN2),
    "Win to Nil - Home": _named("Home Team Win To Nil", YN2),
    "Win to Nil - Away": _named("Away Team Win To Nil", YN2),
    "Home team will score in both halves": _named("Home To Score In Both Halves", YN2),
    "Away team will score in both halves": _named("Away To Score In Both Halves", YN2),
    "To Score in Both Halves": _named("Both Halves Over 0.5", YN2),
    "Both Teams To Score in Both Halves": _named("GG in Both Halves Yes/No", YN2),
    "Team To Score First": _named("Next Goal", {"Home": "Home", "Away": "Away", "No goal": "None"}),
    "First Team to Score (3 way) 1st Half": _named("1st Half - Next Goal", {"Home": "Home", "Away": "Away", "No goal": "None"}),
    "Team To Score Last": _named("Last Goal", {"Home": "Home", "Away": "Away", "No goal": "None"}),
    "Results/Both Teams Score": _combo("1X2 & GG/NG", None),
    "Result/Total Goals": _combo("1X2 & Over/Under", None),
    "RTG_H1": _combo("1st Half - 1X2 & Total", None),
    "Total Goals/Both Teams To Score": _ou_gg,
    "Winning Margin": _margin,
    "Number Of Goals In Match": _named("Goal Range", {"Under 2 goals": "0-1", "2 or 3 goals": "2-3"}),
    "Handicap Result": _euro_handicap("Handicap"),
    "Handicap Result - First Half": _euro_handicap("1st Half - Handicap"),
    "European Handicap (2nd Half)": _euro_handicap("2nd Half - Handicap X:Y"),
    "Corners 1x2": _named("Corners 1X2", {"Home": "Home", "Draw": "Draw", "Away": "Away"}),
    "Home Corners Over/Under": _ou_named("Home Team Total Corners"),
    "Away Corners Over/Under": _ou_named("Away Team Total Corners"),
    "Total Corners (1st Half)": _three_way_total("1st Half - Total Corners"),
    "Total Corners (3 way)": _three_way_total("Corners - Over/Under"),
    "Corners. Odd/Even": _named("Odd/Even Corners", OE),
    "Corners. Total (Range)": _named("Corner Range", {"9 - 11": "9-11"}),
    "Home Team Total Cards": _ou_named("Home Team Total Bookings"),
    "Away Team Total Cards": _ou_named("Away Team Total Bookings"),
    "Home Team Score a Goal": lambda v: {"Yes": "home-o-u-over-0-5", "No": "home-o-u-under-0-5"}.get(v),
    "Away Team Score a Goal": lambda v: {"Yes": "away-o-u-over-0-5", "No": "away-o-u-under-0-5"}.get(v),
    "Correct Score - First Half": _cs("1st Half - Correct Score"),
    "Correct Score - Second Half": _cs("2nd Half - Correct Score"),
    "Home Team Total Goals(1st Half)": _ou_named("1st Half - Home O/U"),
    "Away Team Total Goals(1st Half)": _ou_named("1st Half - Away O/U"),
    "Home Team Total Goals(2nd Half)": _ou_named("2nd Half - Home Team Total"),
    "Away Team Total Goals(2nd Half)": _ou_named("2nd Half - Away Team Total"),
})


PLAYER_BETS = {"Anytime Goal Scorer": "anytime-goalscorer", "First Goal Scorer": "xth-goalscorer",
               "Last Goal Scorer": "last-goalscorer"}


# DraftKings' handicap line (machine/espnodds.py): "Home -1.5" -> the catalog market that wins on exactly the same
# scores. Half lines only: whole and quarter lines refund, and no catalog market settles that way.
_SIGS: dict | None = None


def _sig(win) -> tuple:
    return tuple(bool(win(h, a)) for h in range(10) for a in range(10))


def _asian(v: str):
    global _SIGS
    m = re.fullmatch(r"(Home|Away) ([+-]?\d+(?:\.\d+)?)", v.strip())
    if not m or float(m.group(2)) % 1 != 0.5:
        return None
    if _SIGS is None:
        import json
        from pathlib import Path
        _SIGS = {}
        for e in json.loads((Path(__file__).parent / "catalog" / "markets.json").read_text()):
            r = e.get("rule") or {}
            if "win" not in r or "push" in r or not e.get("is_supported") or e.get("live_only"):
                continue
            try:
                _SIGS.setdefault(_sig(lambda h, a, w=r["win"]: eval(w, {"__builtins__": {}}, {"hg": h, "ag": a, "tg": h + a})), e["id"])
            except Exception:
                continue
    x, home = float(m.group(2)), m.group(1) == "Home"
    return _SIGS.get(_sig(lambda h, a: (h + x > a) if home else (a + x > h)))


BET_MAP["Asian Handicap"] = _asian


def _group(value: str) -> str:
    """Values that form one complete set inside a bookmaker's bet."""
    m = re.search(r"([+-]?\d+(?:\.\d+)?)\s*$", value)
    if re.match(r"(Over|Under|Exactly) ", value) and m:
        return m.group(1)
    m2 = re.fullmatch(r"(?:Home|Draw|Away) ([+-]\d+)", value)
    if m2:
        return m2.group(1)
    m3 = re.fullmatch(r"(?:Home|Draw|Away)/(?:Over|Under) (\d+\.5)", value) or re.fullmatch(r"[ou]/(?:yes|no) (\d+\.5)", value)
    if m3:
        return m3.group(1)
    return "all"


def _power(odds: list[float]) -> list[float]:
    """Power de-margining: p_i = (1/o_i)^k with k chosen so they sum to 1.
    Unlike proportional scaling, it takes more of the margin out of longshots,
    which is where bookmakers put it, so short prices aren't flattered."""
    inv = np.array([1 / o for o in odds])
    lo, hi = 1.0, 3.0
    for _ in range(40):
        k = (lo + hi) / 2
        if (inv ** k).sum() > 1:
            lo = k
        else:
            hi = k
    p = inv ** ((lo + hi) / 2)
    return list(p / p.sum())


def parse_odds(odds_response: list) -> dict:
    """-> {catalog_id: {"best", "top", "median", "books", "book", "novig"}}. "best" is the price shown: a Nigerian
    bookmaker's when one prices it, else the highest ("top"). The no-vig chance is
    worked out inside each bookmaker's own complete set of outcomes, then the
    median is taken across bookmakers."""
    quotes, novig, who = defaultdict(list), defaultdict(list), {}
    for item in odds_response:
        for bk in item.get("bookmakers", []):
            for bet in bk.get("bets", []):
                if bet.get("name") in PLAYER_BETS:  # player prices, keyed by name
                    for v in bet.get("values", []):
                        try:
                            odd = float(v.get("odd"))
                        except (TypeError, ValueError):
                            continue
                        if odd > 1.0:
                            quotes[f"player:{PLAYER_BETS[bet['name']]}:{v.get('value')}"].append(odd)
                    continue
                name = str(bet.get("name") or "")
                fn = BET_MAP.get(name) or (_named(name[1:]) if name.startswith("@") else None)   # "@": named as the catalog
                if not fn:
                    continue
                groups = defaultdict(list)
                for v in bet.get("values", []):
                    try:
                        odd = float(v.get("odd"))
                    except (TypeError, ValueError):
                        continue
                    if odd <= 1.0:
                        continue
                    val = str(v.get("value"))
                    groups[_group(val)].append((fn(val), odd))
                for g in groups.values():
                    inv = sum(1 / o for _, o in g)
                    complete = len(g) >= 2 and 1.0 <= inv <= 1.35
                    fair = _power([o for _, o in g]) if complete else None
                    for i, (cid, odd) in enumerate(g):
                        if not cid:
                            continue
                        quotes[cid].append(odd)
                        rank = (bk.get("name") in LOCAL, odd)          # a Nigerian bookmaker's price first, then the best
                        if rank > who.get(cid, ((False, 0), ""))[0]:
                            who[cid] = (rank, bk.get("name") or "")
                        if fair is not None:
                            novig[cid].append(fair[i])
    return {k: {"best": who[k][0][1], "top": max(v), "median": round(float(np.median(v)), 3), "books": len(v), "book": who[k][1],
                "novig": float(np.median(novig[k])) if novig.get(k) else None}
            for k, v in quotes.items()}


def fair_probs(quotes: dict, ids: list[str]) -> dict | None:
    """De-margined probabilities for a complete set of outcomes."""
    if not all(i in quotes for i in ids):
        return None
    inv = np.array([1 / quotes[i]["median"] for i in ids])
    return dict(zip(ids, inv / inv.sum()))


def market_probs(quotes: dict) -> dict:
    """Fair probabilities for every complete market we can de-margin."""
    out = {}
    groups = defaultdict(list)
    for cid in quotes:
        m = re.match(r"(.*)-(over|under)-([\d-]+)$", cid)
        if m:
            groups[(m.group(1), m.group(3))].append(cid)
    for (pre, line), ids in groups.items():
        fp = fair_probs(quotes, sorted(ids))
        if fp and len(ids) == 2:
            out.update(fp)
    sets = [["1x2-home", "1x2-draw", "1x2-away"], ["gg-ng-yes", "gg-ng-no"],
            ["1st-half-1x2-home", "1st-half-1x2-draw", "1st-half-1x2-away"],
            ["2nd-half-1x2-home", "2nd-half-1x2-draw", "2nd-half-1x2-away"],
            ["odd-even-odd", "odd-even-even"], ["draw-no-bet-home", "draw-no-bet-away"],
            ["home-team-clean-sheet-yes", "home-team-clean-sheet-no"],
            ["away-team-clean-sheet-yes", "away-team-clean-sheet-no"],
            ["1st-half-gg-ng-yes", "1st-half-gg-ng-no"]]
    for s in sets:
        fp = fair_probs(quotes, s)
        if fp:
            out.update(fp)
    return out


