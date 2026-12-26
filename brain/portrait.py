"""PORTRAITS: what the brain knows of each club, in words a person can check. No percentages: places, counts and names.

    python -m brain.portrait            write store/clubs/portraits.json for every club now playing in the leagues we pick for

It draws only on what is recorded: the table, the results since 2005, how the club played its last matches compared with the
others in its league, who manages it and since when, its ground and its neighbours, and who plays and who is missing.
"""
from __future__ import annotations

import json
from datetime import date

import numpy as np
import pandas as pd

from . import clubs as K
from . import people
from .leagues import AMERICAS, TOP

LEAGUE = {v[1]: v[0] for v in {**TOP, **AMERICAS}.values()}
LAST, FRESH = 38, 400                        # "how they play": their last matches, about a season's worth, and none older than this many days
# trait: (what it is measured from, how it reads near the top of the league, how it reads near the bottom)
TRAITS = {"ball": ("ball", "keep the ball", "let the other side have the ball"),
          "direct": (None, "go long early", "build with short passes"), "crosses": ("crosses", "put a lot of balls into the box from wide", "rarely cross"),
          "tackles": ("tackles", "tackle a lot", None), "shots": ("s", "shoot a lot", "create few shots"), "faced": (None, "allow a lot of shots", "allow very few shots"),
          "corners": ("c", "win a lot of corners", "win few corners"), "fouls": ("f", "foul a lot", "play clean"), "cards": (None, "collect many bookings", "are rarely booked"),
          "late": ("late", "score late goals", None)}


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def seen(x: pd.DataFrame, club: str) -> pd.DataFrame:
    """A club's matches from its own side"""
    h = (x.home == club).to_numpy()
    me = lambda k: np.where(h, x[k + "h"], x[k + "a"]).astype(float)
    him = lambda k: np.where(h, x[k + "a"], x[k + "h"]).astype(float)
    o = pd.DataFrame({"date": x.date.to_numpy(), "at_home": h, "other": np.where(h, x.away, x.home), "gf": np.where(h, x.hg, x.ag), "ga": np.where(h, x.ag, x.hg),
                      "s": me("s"), "faced": him("s"), "c": me("c"), "f": me("f"), "cards": me("y") + me("r"), "ball": me("ball"), "crosses": me("crosses"), "tackles": me("tackles"),
                      "direct": me("long") / np.where(me("passes") > 0, me("passes"), np.nan), "late": me("late"),
                      "first": np.where(x["first"].isna(), np.nan, np.where(x["first"] == 0, 0, np.where((x["first"] == 1) == h, 1, -1)))})
    o["r"] = np.sign(o.gf - o.ga)
    return o


def wdl(o: pd.DataFrame) -> str:
    return f"won {int((o.r > 0).sum())}, drew {int((o.r == 0).sum())}, lost {int((o.r < 0).sum())}"


def places(m: pd.DataFrame, comp: str) -> dict:
    """{season: [clubs in the order they finished (or stand)]}, from the results"""
    out = {}
    for s, x in m[(m.comp == comp) & m.season.notna()].groupby("season"):
        t = K.Table(x)
        for r in x.itertuples():
            t.note(comp, s, r.home, r.away, r.hg, r.ag)
        z = t.t[comp, s]
        out[s] = sorted(z, key=lambda c: (-z[c][0], -z[c][1], -z[c][2]))
    return out


def paint(m: pd.DataFrame, house: people.Clubhouse, town: tuple, today: date | None = None) -> dict:
    today = today or date.today()
    tab, men, art = town
    day, out = today.toordinal(), {}
    for comp, league in LEAGUE.items():
        x = m[m.comp == comp]
        if not len(x):
            continue
        season = tab.last[comp]
        now = sorted(tab.t[comp, season])
        done, order = places(m, comp), None
        order = done[season]
        y = x[x.date >= pd.Timestamp(today) - pd.Timedelta(days=FRESH)]          # a club just promoted is judged on this season, not on its last visit years ago
        mine = {c: seen(y[(y.home == c) | (y.away == c)].tail(LAST), c) for c in now}
        level = pd.DataFrame({c: {k: o[v[0] or k].mean() if o[v[0] or k].notna().sum() >= 10 else np.nan for k, v in TRAITS.items()} for c, o in mine.items()}).T
        rank = level.rank(ascending=False)
        half = set(order[: len(order) // 2])
        for c in now:
            o, a, k = mine[c], art.get(c) or {}, len(level)
            who = men.who(c, day)
            boss = who and (who[0] or (men.now.get(c) or (0, None))[1])
            style = []
            for t, (_, high, low) in TRAITS.items():
                q, n = rank.at[c, t], int(level[t].notna().sum())
                if q == q and n >= 10:
                    if high and q <= 3:
                        style.append((q, f"{high} ({ordinal(int(q))} in the league for it)"))
                    elif low and q > n - 3:
                        style.append((n + 1 - q, f"{low} ({ordinal(int(n + 1 - q))} in the league for it)"))
            home, away = o[o.at_home], o[~o.at_home]
            strong, weak = o[o.other.isin(half)], o[~o.other.isin(half)]
            ahead, behind = o[o["first"] == 1], o[o["first"] == -1]
            past = {s: v.index(c) + 1 for s, v in done.items() if c in v and s != season}
            near = sorted(((K.far(a["at"], art[z]["at"]), z) for z in now if z != c and a.get("at") and (art.get(z) or {}).get("at")), key=lambda q: q[0])
            local = [z for km, z in near if km < 30][:4]
            reg = house.regulars(c, day)
            gone = house.expected(reg)
            names = people.who_is(reg)
            key = sorted(reg, key=lambda i: -(reg[i][2] + reg[i][3]))[:3]
            t = tab.t[comp, season][c]
            out[c] = {"league": league, "founded": a.get("founded"), "city": a.get("city"), "ground": a.get("ground"), "holds": a.get("holds") or None,
                      "manager": boss or None, "in_charge_since": date.fromordinal(day - who[1]).isoformat() if who and who[0] else None,
                      "managers_since_2010": len(men.came.get(c, [])) or None,
                      "now": f"{ordinal(order.index(c) + 1)} of {len(order)} after {t[3]} matches, {t[0]} points",
                      "how_they_play": [s for _, s in sorted(style, key=lambda q: q[0])],
                      "how_they_fare": {"at_home": wdl(home), "away": wdl(away), "against_the_top_half": wdl(strong), "against_the_bottom_half": wdl(weak),
                                        "after_scoring_first": wdl(ahead) if len(ahead) else None, "after_going_behind": wdl(behind) if len(behind) else None, "from_matches": len(o)},
                      "history": {"seasons_in_this_league_since_2005": len(past), "champions": sorted(y for y, _, z in men.won[c] if z != "E1"), "titles_in_all": max((n for _, n, z in men.won[c] if z != "E1"), default=0) or None,
                                  "won_the_second_division": sorted(y for y, _, z in men.won[c] if z == "E1") or None,
                                  "last_five": [f"{s}: {ordinal(past[s])}" for s in sorted(past)[-5:]]},
                      "neighbours": local, "key_men": [names.get(i, "?") for i in key], "probably_missing": [names.get(i, "?") for i in gone if reg[i][0] >= .3 and gone[i] > .5]}
    return out


def write(m, house, town) -> dict:
    p = paint(m, house, town)
    (K.CLUBS / "portraits.json").write_text(json.dumps(p, ensure_ascii=False, indent=1))
    return p


if __name__ == "__main__":
    from .mind import History, load
    H = History(load())
    print(len(write(H.m, H.house, H.town)), "clubs")
