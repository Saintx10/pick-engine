"""UNDERSTAND THE OTHER SPORTS, the way brain/mind.py understands football. Men's games only: nothing else was ever shown to these minds.

Every side (a team, a tennis player) has a living memory in two parts, its slow CHARACTER and its quick FORM. After each game both
memories are rewritten from what happened, what was counted, what the bookmakers expected, and the memory of the opponent it happened
against. Before a game the brain looks at the two memories and what surrounds the game (rest, travel weariness, the stage of the season,
what is normal in the league these days) and answers with one picture: how the score can fall, in the whole game and in its first parts.
It answers twice: with its own eyes only, and again after hearing the bookmakers. Every bet is read off the picture.

Four minds study apart. A claim counts only when every mind believes it both times, and when the past games that felt most like this one
to each mind mostly went that way too. That part is brain/choose.py's `decide`: the same judge as football's.

    python -m brain.sense exam <sport>     study up to EXAM_FROM, then face every game since, unseen -> store/games/<sport>_exam.json
    python -m brain.sense full <sport>     study everything up to today -> store/games/minds/<sport>.pt
"""
from __future__ import annotations

import json
import sys
import warnings

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F

from . import tour
from .choose import decide, recall
from .games import HOLD, SAW, load

SIZE, SLOW, WINDOW, MINDS = 48, 24, 10, 4
EXAM_FROM, LIBRARY = "2024-07-01", "2015-07-01"
torch.set_num_threads(2)

# A picture of a part of the game. "sum": big scores, drawn as a margin and a total. "grid": small scores, every one its own cell.
#   part: (kind, most a side can have, how much the lesson counts)
PARTS = {
    "basketball": {"full": ("sum", (70, 340), 1.), "h1": ("sum", (50, 190), .5), "h2": ("sum", (50, 190), .3), "q1": ("sum", (32, 100), .3)},
    "gridiron": {"full": ("sum", (75, 140), 1.), "h1": ("sum", (56, 84), .5), "q1": ("sum", (35, 49), .3)},
    "hockey": {"full": ("grid", 11, 1.), "reg": ("grid", 11, .7), "p1": ("grid", 7, .4)},
    "rugby": {"full": ("sum", (80, 140), 1.)},
    "tennis": {"sets": ("grid", 4, 1.), "games": ("grid", 40, 1.), "set1": ("grid", 8, .7)},
}
# How many times it goes through the past. Too few and it hasn't understood; too many and it has learned the luck by heart.
EPOCHS = {"basketball": 3, "hockey": 3, "gridiron": 4, "tennis": 5, "rugby": 5}


# ------------------------------------------------------------------ the claims: everything it may say, and where that is on the site
def _claims() -> dict[str, list[dict]]:
    out = {}
    span = lambda a, b: [x + .5 for x in range(a, b)]
    def add(sport, part, var, lines, ids, say, family):
        """var: m (margin), t (total), h, a. ids: (market, extra words of the specifier)"""
        mid, extra = ids
        ex = (lambda s: "|".join(sorted([s, extra], key=lambda z: (z.split("=")[0] in ("quarternr", "periodnr")) if sport != "tennis" else (z.split("=")[0] != "setnr"))) if extra else s)
        rows = out.setdefault(sport, [])
        for L in lines:
            if var == "m":                                                # home -4.5 and away +4.5 are the two sides of one line
                rows.append({"key": f"{part}.spread.home.{-L:g}", "part": part, "var": var, "line": L, "up": True, "site": (mid, ex(f"hcp={-L:g}"), f"Home ({-L:+g})"), "say": say("home", -L), "family": family})
                rows.append({"key": f"{part}.spread.away.{L:g}", "part": part, "var": var, "line": L, "up": False, "site": (mid, ex(f"hcp={-L:g}"), f"Away ({L:+g})"), "say": say("away", L), "family": family})
            else:
                what = {"t": "total", "h": "home", "a": "away"}[var]
                for w in ("over", "under"):
                    rows.append({"key": f"{part}.{what}.{w}.{L:g}", "part": part, "var": var, "line": L, "up": w == "over", "site": (mid, ex(f"total={L:g}"), f"{w.title()} {L:g}"), "say": say(w, L), "family": family})
    def one(sport, key, part, var, line, up, site, say, family):
        out.setdefault(sport, []).append({"key": key, "part": part, "var": var, "line": line, "up": up, "site": site, "say": say, "family": family})
    P = {"home": "{h}", "away": "{a}"}
    hcp = lambda unit, tail="": lambda s, L: f"{P[s]} {L:+g}{unit}{tail}"
    ou = lambda unit, tail="", who="": lambda w, L: (f"{who} {w} {L:g} {unit}{tail}" if who else f"{w.title()} {L:g} {unit}{tail}")
    for sport, top, h1, q1 in (("basketball", ((-25, 25), (130, 285), (60, 150)), ((-16, 16), (60, 150), (28, 80)), ((-10, 10), (28, 78), (12, 42))),
                               ("gridiron", ((-28, 28), (24, 78), (6, 48)), ((-17, 17), (10, 44), (0, 0)), ((-7, 7), (3, 18), (0, 0)))):
        one(sport, "full.win.home", "full", "m", 0, True, ("219", "", "Home"), "{h} to win", "win"); one(sport, "full.win.away", "full", "m", 0, False, ("219", "", "Away"), "{a} to win", "win")
        add(sport, "full", "m", span(*top[0]), ("223", ""), hcp(""), "handicap"); add(sport, "full", "t", span(*top[1]), ("225", ""), ou("points"), "total")
        add(sport, "full", "h", span(*top[2]), ("227", ""), ou("points", who="{h}"), "side total"); add(sport, "full", "a", span(*top[2]), ("228", ""), ou("points", who="{a}"), "side total")
        t = ", first half"
        add(sport, "h1", "m", span(*h1[0]), ("66", ""), hcp("", t), "half handicap"); add(sport, "h1", "t", span(*h1[1]), ("68", ""), ou("points", t), "half total")
        add(sport, "h1", "h", span(*h1[2]), ("69", ""), ou("points", t, "{h}"), "half side total"); add(sport, "h1", "a", span(*h1[2]), ("70", ""), ou("points", t, "{a}"), "half side total")
        one(sport, "h1.win.home", "h1", "m", 0, True, ("64", "", "Home"), "{h} to win the first half, draw no bet", "half handicap"); one(sport, "h1.win.away", "h1", "m", 0, False, ("64", "", "Away"), "{a} to win the first half, draw no bet", "half handicap")
        if sport == "basketball":                                         # without extra time, as on the site; American football has no such market there
            t = ", second half"; one(sport, "h2.win.home", "h2", "m", 0, True, ("86", "", "Home"), "{h} to win the second half, draw no bet", "second half"); one(sport, "h2.win.away", "h2", "m", 0, False, ("86", "", "Away"), "{a} to win the second half, draw no bet", "second half")
            add(sport, "h2", "m", span(*h1[0]), ("88", ""), hcp("", t), "second half"); add(sport, "h2", "t", span(*h1[1]), ("90", ""), ou("points", t), "second half total")
        t = ", first quarter"
        add(sport, "q1", "m", span(*q1[0]), ("303", "quarternr=1"), hcp("", t), "quarter"); add(sport, "q1", "t", span(*q1[1]), ("236", "quarternr=1"), ou("points", t), "quarter")
        add(sport, "q1", "h", span(*q1[2]), ("756", "quarternr=1"), ou("points", t, "{h}"), "quarter"); add(sport, "q1", "a", span(*q1[2]), ("757", "quarternr=1"), ou("points", t, "{a}"), "quarter")
    s = "rugby"                                                           # a draw happens: "to win" loses with it, "draw no bet" gives the stake back. Halves are left alone: the free pages often say 0-0 when it wasn't
    one(s, "full.spread.home.-0.5", "full", "m", .5, True, ("1", "", "Home"), "{h} to win", "win"); one(s, "full.spread.away.-0.5", "full", "m", -.5, False, ("1", "", "Away"), "{a} to win", "win")
    one(s, "full.spread.home.0.5", "full", "m", -.5, True, ("10", "", "Home or Draw"), "{h} not to lose", "win"); one(s, "full.spread.away.0.5", "full", "m", .5, False, ("10", "", "Draw or Away"), "{a} not to lose", "win")
    one(s, "full.win.home", "full", "m", 0, True, ("11", "", "Home"), "{h}, draw no bet", "win"); one(s, "full.win.away", "full", "m", 0, False, ("11", "", "Away"), "{a}, draw no bet", "win")
    add(s, "full", "m", [L for L in span(-40, 40) if abs(L) > .5], ("16", ""), hcp(""), "handicap"); add(s, "full", "t", span(20, 80), ("18", ""), ou("points"), "total")
    add(s, "full", "h", span(5, 50), ("19", ""), ou("points", who="{h}"), "side total"); add(s, "full", "a", span(5, 50), ("20", ""), ou("points", who="{a}"), "side total")
    s = "hockey"
    one(s, "full.win.home", "full", "m", 0, True, ("406", "", "Home"), "{h} to win", "win"); one(s, "full.win.away", "full", "m", 0, False, ("406", "", "Away"), "{a} to win", "win")
    add(s, "full", "m", span(-4, 4), ("410", ""), hcp(" goals"), "handicap"); add(s, "full", "t", span(3, 9), ("412", ""), ou("goals"), "total")
    n = " in normal time"
    one(s, "reg.spread.home.-0.5", "reg", "m", .5, True, ("1", "", "Home"), "{h} to win" + n, "normal time"); one(s, "reg.spread.away.-0.5", "reg", "m", -.5, False, ("1", "", "Away"), "{a} to win" + n, "normal time")
    one(s, "reg.spread.home.0.5", "reg", "m", -.5, True, ("10", "", "Home or Draw"), "{h} not to lose" + n, "normal time"); one(s, "reg.spread.away.0.5", "reg", "m", .5, False, ("10", "", "Draw or Away"), "{a} not to lose" + n, "normal time")
    add(s, "reg", "m", [L for L in span(-4, 4) if abs(L) > .5], ("16", ""), hcp(" goals", n), "normal time"); add(s, "reg", "t", span(3, 9), ("18", ""), ou("goals" + n), "normal time total")
    add(s, "reg", "h", span(0, 6), ("19", ""), ou("goals" + n, who="{h}"), "side total"); add(s, "reg", "a", span(0, 6), ("20", ""), ou("goals" + n, who="{a}"), "side total")
    add(s, "p1", "t", span(0, 4), ("446", "periodnr=1"), ou("goals", ", first period"), "period")
    s = "tennis"
    one(s, "sets.win.home", "sets", "m", 0, True, ("186", "", "Home"), "{h} to win", "win"); one(s, "sets.win.away", "sets", "m", 0, False, ("186", "", "Away"), "{a} to win", "win")
    add(s, "sets", "m", [-2.5, -1.5, 1.5, 2.5], ("188", ""), hcp(" sets"), "sets"); add(s, "sets", "t", [2.5, 3.5, 4.5], ("314", ""), ou("sets"), "sets")
    one(s, "sets.home.over.0.5", "sets", "h", .5, True, ("192", "", "Yes"), "{h} to win a set", "sets"); one(s, "sets.away.over.0.5", "sets", "a", .5, True, ("193", "", "Yes"), "{a} to win a set", "sets")
    add(s, "games", "m", span(-10, 10), ("187", ""), hcp(" games"), "handicap"); add(s, "games", "t", span(15, 48), ("189", ""), ou("games"), "total")
    add(s, "games", "h", span(5, 26), ("190", ""), ou("games", who="{h}"), "side total"); add(s, "games", "a", span(5, 26), ("191", ""), ou("games", who="{a}"), "side total")
    one(s, "set1.win.home", "set1", "m", 0, True, ("202", "setnr=1", "Home"), "{h} to win the first set", "first set"); one(s, "set1.win.away", "set1", "m", 0, False, ("202", "setnr=1", "Away"), "{a} to win the first set", "first set")
    add(s, "set1", "m", span(-4, 4), ("203", "setnr=1"), hcp(" games", ", first set"), "first set"); add(s, "set1", "t", span(6, 13), ("204", "setnr=1"), ou("games", ", first set"), "first set")
    return out


CLAIMS = _claims()


# ------------------------------------------------------------------ what happened, as numbers
def scores(d: pd.DataFrame, sport: str) -> dict[str, np.ndarray]:
    """The score of each part, home and away; nan where it was never recorded"""
    p = lambda i, s: d[f"p{i}{s}"].to_numpy(float)
    col = lambda k: d[k].to_numpy(float) if k in d else np.full(len(d), np.nan)
    two = lambda h, a: np.stack([h, a], 1)
    if sport == "tennis":
        g = [np.nansum([p(i, s) for i in range(1, 6)], 0) for s in "ha"]
        return {"sets": two(col("hs"), col("as")), "games": two(*[np.where(np.isnan(p(1, "h")), np.nan, x) for x in g]), "set1": two(p(1, "h"), p(1, "a"))}
    if sport == "hockey":
        return {"full": two(col("hs"), col("as")), "reg": two(*[p(1, s) + p(2, s) + p(3, s) for s in "ha"]), "p1": two(p(1, "h"), p(1, "a"))}
    if sport == "rugby":
        return {"full": two(col("hs"), col("as"))}
    return {"full": two(col("hs"), col("as")), "h1": two(*[p(1, s) + p(2, s) for s in "ha"]), "h2": two(*[p(3, s) + p(4, s) for s in "ha"]), "q1": two(p(1, "h"), p(1, "a"))}


def won(x: dict[str, np.ndarray], sport: str) -> np.ndarray:
    """Which claims came true: 1, 0, or nan where it isn't known (or the stake comes back)"""
    c, out = CLAIMS[sport], None
    out = np.full((len(next(iter(x.values()))), len(c)), np.nan, "float32")
    val = {(k, v): f(s) for k, s in x.items() for v, f in (("m", lambda s: s[:, 0] - s[:, 1]), ("t", lambda s: s.sum(1)), ("h", lambda s: s[:, 0]), ("a", lambda s: s[:, 1]))}
    for j, q in enumerate(c):
        v = val[q["part"], q["var"]]
        out[:, j] = np.where(np.isnan(v) | (v == q["line"]), np.nan, (v > q["line"]) == q["up"])
    return out


STATS = list(SAW.values())
# Besides rest and form: what is known of a player whoever he has played (brain/tour.py), his strength, and his strength on this ground; and the ground itself.
SIDE, AROUND = {"tennis": 10 + tour.SEEN + 2}, {"tennis": 6}
GROUNDS = ("clay", "grass", "indoor", "hard")
# No old prices can be had for these. Nod keeps the ones it sees from now on, and listens to them once there are enough to have learned what they are worth.
DEAF, ENOUGH = ("tennis", "rugby"), 1500


def kind(sport: str, comp: str, bo=3) -> str:
    """The company a game keeps: what is normal in it, and which past games may speak for it. A cup or a national side plays too few games to have a normal of its own."""
    if sport == "tennis":
        return comp[:3] + str(int(bo if bo == bo and bo else 3))
    return comp if sport != "rugby" or comp in ("URC", "Premiership", "Top 14", "Super Rugby") else "Cups and tests"


class Past:
    """A sport's table, numbered and lined up in days."""

    def __init__(self, d: pd.DataFrame, sport: str, sides: list | None = None, comps: list | None = None, sd=None):
        d = d.sort_values(["day", "ko", "id"]).reset_index(drop=True)
        if sport == "tennis" and "p1h" in d:                             # who is named first must say nothing
            flip = d.id.astype("int64").to_numpy() % 2 == 1
            pairs = [("home", "away"), ("hs", "as")] + [(f"p{i}h", f"p{i}a") for i in range(1, 6)]
            for a, b in pairs:
                d[a], d[b] = np.where(flip, d[b], d[a]), np.where(flip, d[a], d[b])
            if "win" in d:
                d["win"], d["hcp"] = np.where(flip, 1 - d.win, d.win), np.where(flip, -d.hcp, d.hcp)
        self.hears = sport not in DEAF or ("win" in d and int(d.win.notna().sum()) >= ENOUGH)
        if not self.hears:
            d = d.assign(win=np.nan, hcp=np.nan, tot=np.nan)
        self.d, self.sport, n = d, sport, len(d)
        self.sides = sides or sorted(set(d.home) | set(d.away))
        self.comps = comps or sorted(set(d.comp))
        si, ci = {c: i for i, c in enumerate(self.sides)}, {c: i for i, c in enumerate(self.comps)}
        self.h, self.a, self.c = d.home.map(si).to_numpy(), d.away.map(si).to_numpy(), d.comp.map(ci).fillna(0).astype(int).to_numpy()
        self.kin = np.array([kind(sport, c, b) for c, b in zip(d.comp, d.bo)])
        self.day = ((d.day - pd.Timestamp("2000-01-01")).dt.days).to_numpy()
        self.x = scores(d, sport)
        self.parts = list(PARTS[sport])
        self.sd = sd                                                     # a trained mind measures with the ruler it learned with
        self.norms()
        self.surround()
        self.lessons()
        cut = np.flatnonzero(np.diff(self.day)) + 1
        self.days = np.split(np.arange(n), cut)

    def norms(self):
        """What is normal in each league lately, as it stood before each day: the total of each part, how far scores swing around it
        (its last season or so; games are wilder now than they were), and how much of everything is counted (its last 300 games)"""
        P = len(self.parts)
        T = [self.x[p].sum(1) for p in self.parts] + [(self.d[f"{k}h"].to_numpy(float) + self.d[f"{k}a"].to_numpy(float)) / 2 for k in STATS]
        T, M = np.stack(T, 1), np.stack([self.x[p][:, 0] - self.x[p][:, 1] for p in self.parts], 1)
        names = sorted(set(self.kin)); kin = {k: i for i, k in enumerate(names)}
        warnings.simplefilter("ignore", RuntimeWarning)                   # a statistic a sport doesn't have
        early = [np.flatnonzero(self.kin == k)[:300] for k in names]
        now = np.stack([np.nan_to_num(np.nanmean(T[e], 0), nan=1.) for e in early])
        swing = np.stack([np.nan_to_num(np.r_[np.nanmean(M[e] ** 2, 0), np.nanvar(T[e, :P], 0)], nan=1.) for e in early])
        seen, seen2, out, wide = np.full(now.shape, 50.), np.full(swing.shape, 200.), np.zeros_like(T), np.zeros((len(T), 2 * P))
        ki = np.array([kin[k] for k in self.kin])
        for idx in np.split(np.arange(len(T)), np.flatnonzero(np.diff(self.day)) + 1):
            out[idx], wide[idx] = now[ki[idx]], swing[ki[idx]]
            for i in idx:
                v = np.r_[M[i] ** 2, (T[i, :P] - out[i, :P]) ** 2]; ok = ~np.isnan(v); seen2[ki[i], ok] += 1
                swing[ki[i], ok] += (v[ok] - swing[ki[i], ok]) / np.minimum(seen2[ki[i], ok], 1200)
                ok = ~np.isnan(T[i]); seen[ki[i], ok] += 1
                now[ki[i], ok] += (T[i, ok] - now[ki[i], ok]) / np.minimum(seen[ki[i], ok], 300)
        if self.sd is None:
            self.sd = np.array([[np.nanstd(M[:, i]), np.nanstd(T[:, i] - out[:, i])] for i in range(P)])
        root = lambda x: np.maximum(np.sqrt(x), self.sd.T.ravel() / 2)       # a league's first few games can say anything
        self.normal = np.concatenate([out[:, :P], root(wide)], 1)         # [totals, swings of the margins, swings of the totals]
        self.normal_now = {k: np.r_[now[i, :P], root(swing[i])] for k, i in kin.items()}
        self.usual_counts = np.maximum(out[:, P:], 1e-3)

    def surround(self):
        """Rest, how many games lately, and a settled portrait of each side: how its last games went against what is normal"""
        n, S = len(self.d), len(self.sides)
        last, week, port, cnt = np.full(S, -10_000), [[] for _ in range(S)], np.zeros((S, 6)), np.zeros(S)
        main = self.parts[0] if self.sport != "tennis" else "games"
        i0, s = self.parts.index(main), self.x[main]
        mar, tot = np.nan_to_num((s[:, 0] - s[:, 1]) / self.sd[i0, 0]), np.nan_to_num((s.sum(1) - self.normal[:, i0]) / self.sd[i0, 1])
        f, a = np.nan_to_num((s[:, 0] - self.normal[:, i0] / 2) / self.sd[i0, 0]), np.nan_to_num((s[:, 1] - self.normal[:, i0] / 2) / self.sd[i0, 0])
        out = np.zeros((n, 2, 10), "float32")
        def see(q, d):
            g = min(d - last[q], 400); w = [z for z in week[q] if d - z <= 7]
            return np.r_[np.log1p(g) / 3, g <= 1, len(w) / 4, min(cnt[q], 30) / 30, port[q] * min(cnt[q] / 5, 1)]
        for idx in np.split(np.arange(n), np.flatnonzero(np.diff(self.day)) + 1):
            for i in idx:
                out[i, 0], out[i, 1] = see(self.h[i], self.day[i]), see(self.a[i], self.day[i])
            for i in idx:
                for q, sg, own, opp in ((self.h[i], 1, f[i], a[i]), (self.a[i], -1, a[i], f[i])):
                    v = np.array([mar[i] * sg, mar[i] * sg, tot[i], tot[i], own, opp]); r = np.maximum(np.array([.1, .03, .1, .03, .05, .05]), 1 / (cnt[q] + 1))
                    port[q] += (v - port[q]) * r; cnt[q] += 1; last[q] = self.day[i]; week[q] = [z for z in week[q] if self.day[i] - z <= 7] + [self.day[i]]
        self.near, self.see_now = out, lambda q, d, where="": see(q, d)
        if self.sport == "tennis":
            self.strangers(see)

    def strangers(self, see):
        """Tennis: nobody is a stranger. Ranking, age, height and hand as they were known that day, and a strength of his own, everywhere and on each ground"""
        n, S, K, G = len(self.d), len(self.sides), tour.Known(), {g: i for i, g in enumerate(GROUNDS)}
        on = np.array([G[g] for g in self.grounds(self.d)]); s = self.x["sets"]; y = np.where(np.isnan(s[:, 0]), .5, (s[:, 0] > s[:, 1]) + .5 * (s[:, 0] == s[:, 1]))
        E, where, cnt = np.zeros(S), np.zeros((S, len(G))), np.zeros(S); more = np.zeros((n, 2, tour.SEEN + 2), "float32")
        for idx in np.split(np.arange(n), np.flatnonzero(np.diff(self.day)) + 1):
            for i in idx:
                for z, q in enumerate((self.h[i], self.a[i])):
                    more[i, z] = np.r_[K.of(self.sides[q], self.day[i]), E[q] * 2, where[q, on[i]] * 2]
            for i in idx:
                h, a, g = self.h[i], self.a[i], on[i]
                p, v = 1 / (1 + 10 ** (E[a] - E[h])), 1 / (1 + 10 ** (where[a, g] - where[h, g])); k = .08 * (1 + 15 / (5 + min(cnt[h], cnt[a])))
                E[h] += k * (y[i] - p); E[a] -= k * (y[i] - p); where[h, g] += .096 * (y[i] - v); where[a, g] -= .096 * (y[i] - v); cnt[h] += 1; cnt[a] += 1
        self.near = np.concatenate([self.near, more], 2); self.known, self.strength, self.there = K, E, where
        self.see_now = lambda q, d, g="hard": np.r_[see(q, d), K.of(self.sides[q], d), E[q] * 2, where[q, G[g]] * 2]

    def grounds(self, d: pd.DataFrame) -> list[str]:
        t = d["ko"] if "ko" in d else d["day"]
        return [tour.ground(c, x.year, x.month) for c, x in zip(d.comp, pd.to_datetime(t))]

    def facts(self, d: pd.DataFrame) -> np.ndarray:
        """What everybody can know beforehand besides the two sides"""
        out = [d.neutral.fillna(0).to_numpy(float), d.post.fillna(0).to_numpy(float), (d.bo.fillna(3) == 5).to_numpy(float)]
        if self.sport == "tennis":
            g = np.array(self.grounds(d)); out += [(g == k).astype(float) for k in GROUNDS[:3]]
        return np.stack(out, 1).astype("float32")

    def price(self, d: pd.DataFrame, normal: np.ndarray) -> np.ndarray:
        w, h, t = (d[k].to_numpy(float) if k in d else np.full(len(d), np.nan) for k in ("win", "hcp", "tot"))
        lw = np.log(np.clip(w, .02, .98) / (1 - np.clip(w, .02, .98)))
        i0 = 0
        return np.stack([np.nan_to_num(lw), np.nan_to_num(-h / self.sd[i0, 0]), np.nan_to_num((t - normal[:, i0]) / self.sd[i0, 1]), ~np.isnan(w), ~np.isnan(h), ~np.isnan(t)], 1).astype("float32")

    def lessons(self):
        d = self.d
        self.t_facts, self.t_price = torch.from_numpy(self.facts(d)), torch.from_numpy(self.price(d, self.normal))
        self.t_norm, self.t_near = torch.from_numpy(self.normal.astype("float32")), torch.from_numpy(self.near)
        self.t_x = {k: torch.from_numpy(v.astype("float32")) for k, v in self.x.items()}
        P = self.t_price.numpy()
        views = []
        for me, him in ((0, 1), (1, 0)):
            sg = 1 if me == 0 else -1
            v = [np.full((len(d), 1), me == 0), P[:, [0, 1]] * sg, P[:, 2:], self.facts(d)]
            for i, p in enumerate(self.parts):
                s = self.x[p]; m, t = (s[:, me] - s[:, him]) / self.sd[i, 0], (s.sum(1) - self.normal[:, i]) / self.sd[i, 1]
                v += [np.nan_to_num(np.stack([m, np.sign(m), t], 1)), np.isnan(m)[:, None]]
            for j, k in enumerate(STATS):
                z = np.stack([d[k + "ha"[me]].to_numpy(float), d[k + "ha"[him]].to_numpy(float)], 1) / self.usual_counts[:, j:j + 1] - 1
                if not np.isnan(z).all():
                    v += [np.nan_to_num(np.clip(z, -1.5, 1.5) * 3)]
            views.append(np.concatenate(v, 1).astype("float32"))
        self.after = [torch.from_numpy(v) for v in views]


# ------------------------------------------------------------------ four minds, side by side
class Each(nn.Module):
    """A layer for several minds at once: each has its own weights and never sees another's. [minds, games, numbers]"""

    def __init__(self, k: int, a: int, b: int, bias: bool = True):
        super().__init__()
        self.w, self.b = nn.Parameter(torch.empty(k, a, b)), nn.Parameter(torch.zeros(k, 1, b)) if bias else None
        nn.init.uniform_(self.w, -1 / a ** .5, 1 / a ** .5)

    def forward(self, x):
        return torch.bmm(x, self.w) if self.b is None else torch.baddbmm(self.b, x, self.w)


class Cell(nn.Module):
    """What to keep of a memory and what to rewrite (a GRU)"""

    def __init__(self, k: int, a: int, b: int, keep: float = 0.):
        super().__init__()
        self.x, self.h, self.n = Each(k, a, 3 * b), Each(k, b, 3 * b), b
        with torch.no_grad():
            self.x.b[:, :, b:2 * b] += keep

    def forward(self, x, h):
        r, z, n = self.x(x).split(self.n, 2)
        w, v = self.h.w, self.h.b
        rr, zz, nn_ = torch.baddbmm(v, h, w).split(self.n, 2)
        r, z = torch.sigmoid(r + rr), torch.sigmoid(z + zz)
        return z * h + (1 - z) * torch.tanh(n + r * nn_)


class Sense(nn.Module):
    def __init__(self, sport: str, seen: int, comps: int, sd: np.ndarray, k: int = MINDS, size: int = SIZE, slow: int = SLOW):
        super().__init__()
        self.sport, self.k, self.size, self.slow = sport, k, size, slow
        self.born, self.place = nn.Parameter(torch.randn(k, comps, size) * .05), nn.Parameter(torch.randn(k, comps, 8) * .05)
        self.notice = Each(k, seen + size + 8, size)
        self.form, self.character = Cell(k, size, size - slow), Cell(k, size, slow, 3.)      # reluctant to change its mind about who a side is
        self.v1, self.v2, self.deep = Each(k, size * 2 + 8 + AROUND.get(sport, 3) + 2 * SIDE.get(sport, 10) + len(PARTS[sport]), 96), Each(k, 96, 48), Each(k, 48, 48)
        self.out, self.trust, self.own, self.table, self.kinds = nn.ModuleDict(), nn.ModuleDict(), nn.ParameterDict(), nn.ParameterDict(), PARTS[sport]
        self.register_buffer("sd", torch.tensor(sd, dtype=torch.float32))
        for p, (kind, top, _) in self.kinds.items():
            self.out[p] = Each(k, 48 + 48, 4); nn.init.zeros_(self.out[p].w)
            self.trust[p], self.own[p] = Each(k, 6, 4, bias=False), nn.Parameter(torch.zeros(k, 1, 4)); nn.init.zeros_(self.trust[p].w)
            if kind == "sum":
                self.table[p + "_m"], self.table[p + "_t"] = nn.Parameter(torch.zeros(k, 1, top[0] + 1)), nn.Parameter(torch.zeros(k, 1, top[1] + 1))
            else:
                self.table[p] = nn.Parameter(torch.zeros(k, 2, top * top))        # which scores there are at all (best of three, best of five)

    def start_from(self, H: Past, until: int):
        """Begin from what scores are common, so study is spent on the games and not on the rules"""
        ok = H.day < until
        with torch.no_grad():
            for p, (kind, top, _) in self.kinds.items():
                if kind == "grid":
                    for b in (0, 1):
                        q = ok & ((H.t_facts[:, 2].numpy() > .5) == bool(b)); s = H.x[p][q]; s = s[~np.isnan(s).any(1)]
                        n = np.zeros((top, top)); np.add.at(n, tuple(np.minimum(s, top - 1).astype(int).T), 1)
                        n = n + n.T if self.sport == "tennis" else n
                        self.table[p][:, b] = torch.tensor(np.log((n + .02) / (n + .02).sum()), dtype=torch.float32).flatten()

    def judge(self, h, a, comp, near, facts, normal, price):
        """[minds, games, memory] twice, and what everybody can know -> each mind's picture, and its impression of the game"""
        all_ = lambda x: x[None].expand(self.k, *x.shape)
        x = torch.cat([h, a, self.place[:, comp], all_(torch.cat([facts, near.flatten(1), normal[:, :len(self.kinds)] / (self.sd[:, 1] * 5)], 1))], 2)
        v = F.dropout(F.gelu(self.v2(F.dropout(F.gelu(self.v1(x)), .25, self.training))), .25, self.training)
        pr, z, pic = all_(price), torch.cat([v, F.gelu(self.deep(v))], 2), {}
        heard = pr[..., 3:].amax(2, keepdim=True)
        for i, (p, (kind, top, _)) in enumerate(self.kinds.items()):
            o, (sm, st) = self.out[p](z), self.sd[i]
            o = o * (1 - heard * torch.sigmoid(self.own[p])) + self.trust[p](pr)      # with the bookmakers' view on the table, how much of its own does it keep?
            if kind == "sum":
                m, t = torch.arange(-top[0], top[0] + 1).float(), torch.arange(0, top[1] + 1).float()
                def bell(x, mu, r, s):                                            # a bell with honest tails
                    w = (s * .85 * torch.exp(r.clamp(-1, 1)))[..., None]
                    return -3.5 * torch.log1p(((x - mu[..., None]) / w) ** 2 / 6)
                P = len(self.kinds); wm, wt = normal[:, P + i], normal[:, 2 * P + i]           # as wide as scores swing these days
                pic[p] = (F.log_softmax(bell(m, o[..., 0] * sm, o[..., 2], wm) + self.table[p + "_m"][:, :, m.abs().long()], 2),
                          F.log_softmax(bell(t, normal[:, i] + o[..., 1] * st, o[..., 3], wt) + self.table[p + "_t"], 2))
            else:
                r = torch.arange(top).float(); hh, aa = r.repeat_interleave(top), r.repeat(top)
                d, s = (hh - aa) / sm, (hh + aa - normal[:, i:i + 1]) / st
                now = self.table[p][:, facts[:, 2].long()]
                if self.sport != "tennis":                                         # scoring drifts over the years: begin from what is normal now (a set of tennis is always a set)
                    q, k = now.softmax(2), hh + aa
                    mean = (q * k).sum(2, keepdim=True); now = now + (normal[:, i:i + 1] - mean) / (q * (k - mean) ** 2).sum(2, keepdim=True) * k
                pic[p] = F.log_softmax(now + o[..., :1] * d + o[..., 1:2] * s + o[..., 2:3] * d.abs() + o[..., 3:4] * s * s * .3, 2)
        return pic, v

    def remember(self, mine, his, comp, seen):
        seen = F.dropout(seen[None].expand(self.k, *seen.shape), .15, self.training)
        x = F.gelu(self.notice(torch.cat([seen, his, self.place[:, comp]], 2)))
        return torch.cat([self.character(x, mine[..., :self.slow]), self.form(x, mine[..., self.slow:])], 2)

    def surprise(self, pic, H: Past, idx) -> torch.Tensor:
        """How surprised each mind was by what happened"""
        out = 0.
        for p, (kind, top, w) in self.kinds.items():
            s = H.t_x[p][idx]; ok = ~torch.isnan(s).any(1)
            if not ok.any():
                continue
            s = s[ok]; g = lambda q, i: q[:, ok].gather(2, i[None, :, None].expand(self.k, -1, 1)).sum((1, 2))
            if kind == "sum":
                m, t = (s[:, 0] - s[:, 1]).clamp(-top[0], top[0]).long() + top[0], s.sum(1).clamp(0, top[1]).long()
                out = out - w * (g(pic[p][0], m) + g(pic[p][1], t))
            else:
                c = s.clamp(0, top - 1).long(); out = out - w * g(pic[p], c[:, 0] * top + c[:, 1])
        return out


def one(pic: dict, i: int) -> dict:
    """The picture of a single mind"""
    return {p: (q[0][i], q[1][i]) if isinstance(q, tuple) else q[i] for p, q in pic.items()}


def falls(pic, sport: str) -> dict:
    """The picture -> how the margin, the total and each side's score can fall, each as chances over its possible values"""
    out = {}
    for p, (kind, top, _) in PARTS[sport].items():
        if kind == "sum":
            M, T = top; pm, pt = pic[p][0].exp(), pic[p][1].exp(); n = len(pm)
            m, x = torch.arange(-M, M + 1), torch.arange(0, (M + T) // 2 + 1)
            # a margin and a total must agree: both odd or both even, and nobody has less than nothing
            tail = torch.zeros(n, 2, T + 2)
            for q in (0, 1):
                z = pt.clone(); z[:, (torch.arange(T + 1) % 2) != q] = 0; tail[:, q, :T + 1] = z.flip(1).cumsum(1).flip(1)
            jm = pm * tail[:, m.abs() % 2, m.abs().clamp(max=T + 1)]
            head = torch.zeros(n, 2, M + 1)
            for q in (0, 1):
                z = pm.clone(); z[:, (m.abs() % 2) != q] = 0; f = torch.zeros(n, M + 1); f.index_add_(1, m.abs(), z); head[:, q] = f.cumsum(1)
            t = torch.arange(T + 1); jt = pt * head[:, t % 2, t.clamp(max=M)]
            tt = 2 * x[:, None] - m[None]; good = (tt >= m.abs()[None]) & (tt <= T)
            ph = (pt[:, tt.clamp(0, T)] * good * pm[:, None]).sum(2)
            pa = (pt[:, tt.clamp(0, T)] * good * pm.flip(1)[:, None]).sum(2)
            z = jm.sum(1, keepdim=True).clamp(min=1e-9)
            out |= {(p, "m"): (jm / z, -M), (p, "t"): (jt / z, 0), (p, "h"): (ph / z, 0), (p, "a"): (pa / z, 0)}
        else:
            g = pic[p].exp().view(-1, top, top); r = torch.arange(top); d, s = (r[:, None] - r[None]).flatten() + top - 1, (r[:, None] + r[None]).flatten()
            f = lambda i, n: torch.zeros(len(g), n).index_add_(1, i, g.flatten(1))
            out |= {(p, "m"): (f(d, 2 * top - 1), 1 - top), (p, "t"): (f(s, 2 * top - 1), 0), (p, "h"): (g.sum(2), 0), (p, "a"): (g.sum(1), 0)}
    return out


_plan = {}


def chances(pic, sport: str) -> np.ndarray:
    """The picture -> the chance of every claim, the stake coming back left out"""
    f, c = falls(pic, sport), CLAIMS[sport]
    if sport not in _plan:
        plan = {}
        for j, q in enumerate(c):
            plan.setdefault((q["part"], q["var"]), []).append(j)
        _plan[sport] = plan
    out = np.zeros((len(next(iter(f.values()))[0]), len(c)), "float32")
    for k, js in _plan[sport].items():
        p, lo = f[k]; v = torch.arange(p.shape[1]) + lo
        L = torch.tensor([c[j]["line"] for j in js])[None]; up = torch.tensor([c[j]["up"] for j in js])
        hi, eq = (v[:, None] > L).float(), (v[:, None] == L).float()
        a, e = p @ hi, p @ eq
        a = a / (1 - e).clamp(min=1e-6)
        out[:, js] = torch.where(up[None], a, 1 - a).numpy()
    return np.clip(out, 1e-5, 1 - 1e-5)


def said(net: Sense, pic, v) -> np.ndarray:
    """[minds, games, every claim and then the impression]"""
    return np.stack([np.concatenate([chances(one(pic, i), net.sport), v[i].numpy()], 1) for i in range(net.k)])


def live(net: Sense, H: Past, opt=None, sch=None, stop=None, learn_until=None, out=None, looks=(0, 1), late=0):
    """Walk through the days in order: judge each game before seeing it, then remember it. As in brain/mind.py. `late`: what it says after hearing the bookmakers is only kept from there on."""
    n = len(H.sides)
    S, met = torch.zeros(net.k, n, net.size), np.zeros(n, bool)
    P = [[], []] if out is not None else None
    loss, seen, since, total, count = 0., 0, 0, 0., 0
    for idx in H.days[:stop]:
        h, a, c = H.h[idx], H.a[idx], torch.from_numpy(H.c[idx])
        for who in (h, a):
            new = ~met[who]
            if new.any():
                S = S.index_copy(1, torch.from_numpy(who[new]), net.born[:, c[torch.from_numpy(new)]]); met[who[new]] = True
        ht, at = torch.from_numpy(h), torch.from_numpy(a); mh, ma = S[:, ht], S[:, at]
        near, facts, normal, price = H.t_near[idx], H.t_facts[idx], H.t_norm[idx], H.t_price[idx]
        if out is not None and idx[0] >= out:
            for i in (z for z in looks if not z or idx[0] >= late):
                P[i].append(said(net, *net.judge(mh, ma, c, near, facts, normal, price * i)).astype("float32"))
        elif opt and (learn_until is None or H.day[idx[0]] < learn_until):
            for i in (0, 1):
                loss = loss + .5 * net.surprise(net.judge(mh, ma, c, near, facts, normal, price * i)[0], H, idx)
            seen += len(idx)
        both, his, cc = torch.cat([mh, ma], 1), torch.cat([ma, mh], 1), torch.cat([c, c])
        S = S.index_copy(1, torch.cat([ht, at]), net.remember(both, his, cc, torch.cat([H.after[0][idx], H.after[1][idx]])))
        since += 1
        if opt and since >= WINDOW:
            if seen:
                opt.zero_grad(); (loss / seen).sum().backward()
                g = [p for p in net.parameters() if p.grad is not None]               # each mind's step is held in check by itself
                size = torch.stack([(p.grad ** 2).flatten(1).sum(1) for p in g]).sum(0).sqrt(); f = (1 / size.clamp(min=1))
                for p in g:
                    p.grad *= f.view(-1, *[1] * (p.dim() - 1))
                opt.step(); sch.step(); total += float(loss.detach().mean()); count += seen
            loss, seen, since, S = 0., 0, 0, S.detach()
    return (S.detach(), met), P and [np.concatenate(p, 1) for p in P if p], total / max(count, 1)


def num(d) -> int:
    return (pd.Timestamp(d) - pd.Timestamp("2000-01-01")).days


def teach(sport: str, until: str | None, folder: str) -> None:
    torch.manual_seed(7); np.random.seed(7)
    H = Past(load(sport)[0], sport); u = num(until) if until else 10 ** 6
    net = Sense(sport, H.after[0].shape[1], len(H.comps), H.sd); net.start_from(H, u)
    stop = next((i for i, d in enumerate(H.days) if H.day[d[0]] >= u), None)
    days, ep = H.days[:stop], EPOCHS[sport]
    opt = torch.optim.AdamW(net.parameters(), lr=2e-3, weight_decay=1e-2)
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, 3e-3, total_steps=ep * (len(days) // WINDOW + 1) + 5, pct_start=.15)
    for e in range(ep):
        net.train(); print(sport, "time", e + 1, "of", ep, "| surprise", round(live(net, H, opt, sch, stop, u)[2], 4), flush=True)
    p = HOLD / folder; p.mkdir(parents=True, exist_ok=True)
    torch.save({"net": {k: v.half() if v.is_floating_point() and not k.startswith(("table", "sd")) else v for k, v in net.state_dict().items()}, "comps": H.comps, "seen": H.after[0].shape[1], "until": until or str(H.d.day.max().date())}, p / f"{sport}.pt")


def minds(sport: str, folder: str = "minds") -> tuple:
    d = torch.load(HOLD / folder / f"{sport}.pt", weights_only=True)
    net = Sense(sport, d["seen"], len(d["comps"]), d["net"]["sd"].numpy())
    net.load_state_dict({k: v.float() if v.is_floating_point() else v for k, v in d["net"].items()})
    return net.eval(), d["comps"]


def usual(W: np.ndarray, kin: np.ndarray, day: np.ndarray, k: str, before: int) -> np.ndarray:
    """How often each claim comes true in this league: its own last twelve months. Too few games: nothing to say."""
    here = (kin == k) & (day < before) & (day >= before - 365)
    x = W[here]; n = (~np.isnan(x)).sum(0)
    return np.where(n >= 80, np.nansum(x, 0) / np.maximum(n, 1), np.nan)


def heal(sport: str, now: np.ndarray, then: np.ndarray, W: np.ndarray) -> np.ndarray:
    """A mind can lean without knowing it: tennis matches a little too long, home sides a little too strong. What it said of a league's last twelve months is laid
    beside what happened, and for each part of the game it is shifted by exactly as much as it leaned: over and under together, home and away together.
    now [voices, games, claims], then [voices, past games, claims], W [past games, claims]"""
    if then.shape[1] < 80:
        return now
    out, C = np.clip(now, 1e-5, 1 - 1e-5).astype(float), CLAIMS[sport]; lo = np.log(out / (1 - out))
    for g in dict.fromkeys((c["part"], c["var"]) for c in C):
        up, down = (np.array([j for j, c in enumerate(C) if (c["part"], c["var"]) == g and c["up"] is u], int) for u in (True, False))
        w = W[:, up]; ok = ~np.isnan(w)
        if not ok.sum():
            continue
        for v in range(len(now)):
            p = np.clip(then[v][:, up], 1e-4, 1 - 1e-4); x, y, d = np.log(p / (1 - p))[ok], w[ok], 0.
            for _ in range(8):                                                # until it says as many as came true
                s = 1 / (1 + np.exp(-x - d)); d -= (s - y).sum() / (s * (1 - s)).sum()
            lo[v][:, up] += d; lo[v][:, down] -= d
    return (1 / (1 + np.exp(-lo))).astype("float32")


def jury(sport: str, now: np.ndarray, then: np.ndarray, W: np.ndarray, kin_now: np.ndarray, kin_then: np.ndarray) -> np.ndarray:
    """The past games of the same league that felt most like this one, and how each claim went in them"""
    out = np.full((len(now), W.shape[1]), .5, "float32")
    for k in set(kin_now):
        a, b = kin_now == k, kin_then == k
        if b.sum() >= 64:
            out[a] = recall(now[a], then[b], W[b])[0]
    return out


CUT = .07                                                                   # what a bookmaker keeps, when a price has to be worked out


def subject(c: dict) -> str:
    """What a claim is about. Over and under are two subjects: each has to keep its word by itself, or a liking for one of them could hide behind the other."""
    return c["family"] if c["var"] == "m" else f"{c['family']} {'over' if c['up'] else 'under'}"


def exam(sport: str) -> dict:
    """Face every game since EXAM_FROM as if it were that morning, and count what landed."""
    net, comps = minds(sport, "exam")
    H = Past(load(sport)[0], sport, comps=comps, sd=net.sd.numpy()); W = won(H.x, sport)
    n, fam = len(CLAIMS[sport]), np.array([subject(c) for c in CLAIMS[sport]])
    lib, start = int((H.day < num(LIBRARY)).sum()), int((H.day < num(EXAM_FROM)).sum())
    with torch.no_grad():
        r = live(net, H, out=lib)[1]                                          # [minds, games, claims + impression], twice
    said = np.concatenate([z[:, start - lib:, :n] for z in r])
    juries = np.stack([jury(sport, r[0][i, start - lib:, n:], r[0][i, :start - lib, n:], W[lib:start], H.kin[start:], H.kin[lib:start]) for i in range(net.k)])
    w, day, kin = W[start:], H.day[start:], H.kin[start:]
    U, month = np.zeros((len(w), n)), (day - day.min()) // 30
    for q in np.unique(month):
        for k in np.unique(kin[month == q]):
            at = (month == q) & (kin == k); d0 = int(day[at].min()); U[at] = usual(W, H.kin, H.day, k, d0)
            was = np.flatnonzero((H.kin[lib:] == k) & (H.day[lib:] < d0) & (H.day[lib:] >= d0 - 365)); said[:, at] = heal(sport, said[:, at], np.concatenate([z[:, was, :n] for z in r]), W[lib:][was])
    told = said[net.k:].mean(0)                                              # after hearing the bookmakers, where there are any
    price = 1 / (told * (1 + CUT)); at = np.arange(len(w)); sale = (price >= 1.30) & (price < 15)
    def sit(may):
        j, firm, _ = decide(said, juries, U, may & sale, np.ones(len(w), bool)); r, q = w[at, j], said.mean(0)[at, j]
        return j, firm, r, q, ~np.isnan(r) & ~np.isnan(U[at, j])
    def short(q, r):                                                         # how far it fell short of its word, in units of plain luck
        return (q.mean() - r.mean()) / np.sqrt(q.mean() * (1 - q.mean()) / len(q)) if len(q) >= 50 else 0.
    subjects, alone, good = {}, {}, []
    for f in dict.fromkeys(fam):
        j, firm, r, q, k = sit(np.tile(fam == f, (len(w), 1)))
        subjects[f] = {"landed": int(r[k].sum()), "missed": int((1 - r[k]).sum()), "claimed": round(float(q[k].sum()))}
        if k.sum() >= 50 and r[k].mean() >= q[k].mean() - .02:
            alone[f] = short(q[k], r[k])
    for f in sorted(alone, key=alone.get):                                   # the most honest first; the next joins only if all still keep their word together
        j, firm, r, q, k = sit(np.tile(np.isin(fam, [*good, f]), (len(w), 1))); k &= firm
        if max([short(q[k], r[k])] + [short(q[z], r[z]) for x in [*good, f] if (z := k & (fam[j] == x)).any()]) <= 2:
            good.append(f)
    j, firm, r, q, k = sit(np.tile(np.isin(fam, good), (len(w), 1)))
    for f in subjects:
        subjects[f]["earned"] = f in good
    tell = lambda z: {"landed": int(r[z].sum()), "missed": int((1 - r[z]).sum())}
    pay = np.where(r == 1, price[at, j], 0)
    return {"studied_until": EXAM_FROM, "exam_to": str(H.d.day.max().date()), "firm": tell(k & firm), "open": tell(k & ~firm), "believed": round(float(q[k & firm].sum())), "back_for_1000": round(float(1000 * pay[k & firm].mean())), "by_league": {x: tell(k & firm & (kin == x)) for x in np.unique(kin)},
            "chosen_from": {f: tell(k & firm & (fam[j] == f)) for f in good}, "subjects": subjects}


def earned(sport: str) -> np.ndarray:
    s = json.loads((HOLD / f"{sport}_exam.json").read_text())["subjects"]
    return np.array([s.get(subject(c), {}).get("earned", False) for c in CLAIMS[sport]])


if __name__ == "__main__":
    for s in [a for a in sys.argv[2:] if a in PARTS] or PARTS:
        if sys.argv[1] == "exam":
            if "--mark-only" not in sys.argv:
                teach(s, EXAM_FROM, "exam")
            x = exam(s); (HOLD / f"{s}_exam.json").write_text(json.dumps(x, indent=1)); print(s, json.dumps(x, indent=1))
        else:
            teach(s, None, "minds")
