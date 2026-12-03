"""The Jury (R5): how the Machine decides, from 4 December 2026.

Inspired by 12 Angry Men. No models and no percentages decide anything here.
Every possible call on a match is put to a jury of plain football facts, read
straight from each club's last six games: did they lose at home, did they
score, how many goals were there. A juror says yes or no, nothing in between.

- A call is made only when every juror says yes (a unanimous verdict).
- Juror 8, the holdout: if the last time these two clubs met, the call would
  have lost, the jury hangs. One doubter is enough.
- A club without six games at home and six away on record can't be judged.
- Among the verdicts on one match, the Machine takes the shortest price that
  is still at least the Doctrine's floor (1.30): the safest call the jury
  agrees on. Prices come from the bookmakers where they quote the call.
- No unanimous verdict means no call. If a call fell short by exactly one
  juror, it's shown in the Irrelevant slot as a hung jury, never as a call.
"""
from __future__ import annotations

import pandas as pd

LAST = 6
_HIST = {"df": None}


def history() -> pd.DataFrame:
    if _HIST["df"] is None:
        from .history import load
        _HIST["df"] = load()
    return _HIST["df"]


def use(df: pd.DataFrame) -> None:
    _HIST["df"] = df


def _games(h: pd.DataFrame, team: str, day: pd.Timestamp, where: str | None) -> list[tuple[int, int]]:
    """(scored, conceded) in the team's last six games: at home, away, or anywhere."""
    if where == "home":
        g = h[h["home"] == team]
    elif where == "away":
        g = h[h["away"] == team]
    else:
        g = h[(h["home"] == team) | (h["away"] == team)]
    g = g[g["date"] < day].dropna(subset=["hg", "ag"]).sort_values("date").tail(LAST)
    return [(int(r.hg), int(r.ag)) if r.home == team else (int(r.ag), int(r.hg)) for r in g.itertuples()]


def _count(games, test) -> int:
    return sum(1 for f, a in games if test(f, a))


WON, DREW, LOST = (lambda f, a: f > a), (lambda f, a: f == a), (lambda f, a: f < a)
SCORED, CONCEDED = (lambda f, a: f > 0), (lambda f, a: a > 0)


def _goals(n_min=None, n_max=None):
    return lambda f, a: (n_min is None or f + a >= n_min) and (n_max is None or f + a <= n_max)


def jurors(H: str, A: str, hh, aa, ha, aa_all) -> dict[str, list[tuple[str, bool]]]:
    """Every call's jurors: (what they checked, in plain words; yes or no).
    hh: home club's last 6 at home; aa: away club's last 6 away; ha/aa_all: last 6 anywhere."""
    c = _count
    j = {
        "double-chance-home-or-draw": [
            (f"{H} lost {c(hh, LOST)} of their last 6 at home", c(hh, LOST) <= 1),
            (f"{A} won {c(aa, WON)} of their last 6 away", c(aa, WON) <= 1),
            (f"{H} lost {c(ha, LOST)} of their last 6 games", c(ha, LOST) <= 2),
            (f"{A} lost {c(aa_all, LOST)} of their last 6 games", c(aa_all, LOST) >= 2),
        ],
        "double-chance-draw-or-away": [
            (f"{A} lost {c(aa, LOST)} of their last 6 away", c(aa, LOST) <= 1),
            (f"{H} won {c(hh, WON)} of their last 6 at home", c(hh, WON) <= 2),
            (f"{A} lost {c(aa_all, LOST)} of their last 6 games", c(aa_all, LOST) <= 1),
            (f"{H} lost {c(ha, LOST)} of their last 6 games", c(ha, LOST) >= 2),
        ],
        "1x2-home": [
            (f"{H} won {c(hh, WON)} of their last 6 at home", c(hh, WON) >= 4),
            (f"{A} won {c(aa, WON)} of their last 6 away", c(aa, WON) <= 1),
            (f"{A} lost {c(aa, LOST)} of their last 6 away", c(aa, LOST) >= 3),
            (f"{H} won {c(ha, WON)} of their last 6 games", c(ha, WON) >= 3),
        ],
        "1x2-away": [
            (f"{A} won {c(aa, WON)} of their last 6 away", c(aa, WON) >= 4),
            (f"{H} won {c(hh, WON)} of their last 6 at home", c(hh, WON) <= 1),
            (f"{H} lost {c(hh, LOST)} of their last 6 at home", c(hh, LOST) >= 3),
            (f"{A} won {c(aa_all, WON)} of their last 6 games", c(aa_all, WON) >= 4),
        ],
        "over-under-over-1-5": [
            (f"{c(hh, _goals(2))} of {H}'s last 6 home games had 2+ goals", c(hh, _goals(2)) >= 5),
            (f"{c(aa, _goals(2))} of {A}'s last 6 away games had 2+ goals", c(aa, _goals(2)) >= 5),
            (f"{H} scored in {c(hh, SCORED)} of their last 6 at home", c(hh, SCORED) >= 5),
            (f"{A} conceded in {c(aa, CONCEDED)} of their last 6 away", c(aa, CONCEDED) >= 4),
        ],
        "over-under-over-2-5": [
            (f"{c(hh, _goals(3))} of {H}'s last 6 home games had 3+ goals", c(hh, _goals(3)) >= 4),
            (f"{c(aa, _goals(3))} of {A}'s last 6 away games had 3+ goals", c(aa, _goals(3)) >= 4),
            (f"{H} scored in {c(hh, SCORED)} of their last 6 at home", c(hh, SCORED) >= 5),
            (f"{A} scored in {c(aa, SCORED)} of their last 6 away", c(aa, SCORED) >= 4),
        ],
        "over-under-under-2-5": [
            (f"{c(hh, _goals(None, 2))} of {H}'s last 6 home games had 2 goals or fewer", c(hh, _goals(None, 2)) >= 4),
            (f"{c(aa, _goals(None, 2))} of {A}'s last 6 away games had 2 goals or fewer", c(aa, _goals(None, 2)) >= 4),
            (f"{H} conceded in {c(hh, CONCEDED)} of their last 6 at home", c(hh, CONCEDED) <= 3),
            (f"{A} failed to score in {c(aa, lambda f, a: f == 0)} of their last 6 away", c(aa, lambda f, a: f == 0) >= 2),
        ],
        "over-under-under-3-5": [
            (f"{c(hh, _goals(None, 3))} of {H}'s last 6 home games had 3 goals or fewer", c(hh, _goals(None, 3)) >= 5),
            (f"{c(aa, _goals(None, 3))} of {A}'s last 6 away games had 3 goals or fewer", c(aa, _goals(None, 3)) >= 5),
            (f"{H} scored 3+ in {c(hh, lambda f, a: f >= 3)} of their last 6 at home", c(hh, lambda f, a: f >= 3) <= 1),
            (f"{A} scored 3+ in {c(aa, lambda f, a: f >= 3)} of their last 6 away", c(aa, lambda f, a: f >= 3) <= 1),
        ],
        "gg-ng-yes": [
            (f"{H} scored in {c(hh, SCORED)} of their last 6 at home", c(hh, SCORED) >= 5),
            (f"{H} conceded in {c(hh, CONCEDED)} of their last 6 at home", c(hh, CONCEDED) >= 4),
            (f"{A} scored in {c(aa, SCORED)} of their last 6 away", c(aa, SCORED) >= 4),
            (f"{A} conceded in {c(aa, CONCEDED)} of their last 6 away", c(aa, CONCEDED) >= 5),
        ],
        "gg-ng-no": [
            (f"{H} kept {c(hh, lambda f, a: a == 0)} clean sheets in their last 6 at home", c(hh, lambda f, a: a == 0) >= 3),
            (f"{A} failed to score in {c(aa, lambda f, a: f == 0)} of their last 6 away", c(aa, lambda f, a: f == 0) >= 3),
            (f"Both teams scored in {c(hh, lambda f, a: f > 0 and a > 0)} of {H}'s last 6 home games",
             c(hh, lambda f, a: f > 0 and a > 0) <= 2),
            (f"Both teams scored in {c(aa, lambda f, a: f > 0 and a > 0)} of {A}'s last 6 away games",
             c(aa, lambda f, a: f > 0 and a > 0) <= 2),
        ],
    }
    return j


SETTLE = {   # would the call have won with this score (home goals, away goals)?
    "double-chance-home-or-draw": lambda h, a: h >= a,
    "double-chance-draw-or-away": lambda h, a: a >= h,
    "1x2-home": lambda h, a: h > a,
    "1x2-away": lambda h, a: a > h,
    "over-under-over-1-5": lambda h, a: h + a >= 2,
    "over-under-over-2-5": lambda h, a: h + a >= 3,
    "over-under-under-2-5": lambda h, a: h + a <= 2,
    "over-under-under-3-5": lambda h, a: h + a <= 3,
    "gg-ng-yes": lambda h, a: h > 0 and a > 0,
    "gg-ng-no": lambda h, a: not (h > 0 and a > 0),
}


def last_meeting(h: pd.DataFrame, home: str, away: str, day: pd.Timestamp) -> tuple[int, int, str] | None:
    """The last time the two clubs met: (home club's goals, away club's goals, date)."""
    g = h[(((h["home"] == home) & (h["away"] == away)) | ((h["home"] == away) & (h["away"] == home)))
          & (h["date"] < day)].dropna(subset=["hg", "ag"]).sort_values("date").tail(1)
    if g.empty:
        return None
    r = g.iloc[0]
    hg, ag = (int(r.hg), int(r.ag)) if r.home == home else (int(r.ag), int(r.hg))
    return hg, ag, str(pd.Timestamp(r.date).date())


def _price(cid: str, quotes: dict, row: dict | None) -> tuple[float | None, bool]:
    """(price, from the bookmakers?). Double chance is read from the bookmakers' own 1X2 prices;
    a call they don't quote takes the Machine's fair price for it."""
    med = lambda k: (quotes.get(k) or {}).get("median")
    if med(cid):
        return float(med(cid)), True
    pair = {"double-chance-home-or-draw": ("1x2-home", "1x2-draw"),
            "double-chance-draw-or-away": ("1x2-draw", "1x2-away")}.get(cid)
    if pair and med(pair[0]) and med(pair[1]):
        return round(1 / (1 / med(pair[0]) + 1 / med(pair[1])), 2), True
    return ((row or {}).get("min_odds"), False)


def hear(d: dict, rows: dict, floor: float) -> tuple[list[dict], dict | None]:
    """(unanimous verdicts, shortest price first; a hung jury short by one juror, or None)."""
    H, A = d["home"].get("fd_name"), d["away"].get("fd_name")
    if not (H and A):
        return [], None
    h, day = history(), pd.Timestamp(d["kickoff"][:10])
    hh, aa = _games(h, H, day, "home"), _games(h, A, day, "away")
    ha, aa_all = _games(h, H, day, None), _games(h, A, day, None)
    if min(len(hh), len(aa), len(ha), len(aa_all)) < LAST:
        return [], None                     # the jury can't judge a club it hasn't seen play enough
    meet = last_meeting(h, H, A, day)
    Hn, An = d["home"]["name"], d["away"]["name"]
    verdicts, hung = [], []
    for cid, js in jurors(Hn, An, hh, aa, ha, aa_all).items():
        row = rows.get(cid)
        if row is None:
            continue
        js = list(js)
        if meet:
            ok = SETTLE[cid](meet[0], meet[1])
            js.append((f"Juror 8: when they last met ({meet[2]}) it finished {Hn} {meet[0]}-{meet[1]} {An}", ok))
        no = sum(1 for _, y in js if not y)
        price, booked = _price(cid, d.get("quotes") or {}, row)
        if not price or price < floor:
            continue
        call = {**row, "min_odds": round(float(price), 2), "odds_seen": price if booked else None, "priced": booked,
                "knows": True, "rank": 0.0, "branch": "jury",
                "jury": [{"said": s, "yes": bool(y)} for s, y in js],
                "verdict": "unanimous" if no == 0 else f"hung: {no} against"}
        if no == 0:
            verdicts.append(call)
        elif no == 1:
            hung.append(call)
    verdicts.sort(key=lambda c: c["min_odds"])
    hung.sort(key=lambda c: c["min_odds"])
    return verdicts, (hung[0] if hung else None)
