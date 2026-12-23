"""THE STORY: why this match should go one way, written as threads, each with its evidence.

A thread is one reason ("Arsenal have scored 14 in their last six", "the referee shows 5 cards a game") and what it
does to the match (more goals for one side, more cards, a stronger finish). The threads change the numbers the
simulator plays with; how much each kind of thread is trusted in each kind of match is learned after every match
(machine/cortex/learn.py), not assumed. Nothing here is a guess about who wins: that comes out of the simulation.
"""
from __future__ import annotations

import re
from datetime import date

import numpy as np
import pandas as pd

from . import know as K
from .sim import LEAD, TRAIL

SIDES = ("h", "a")


def kind(lam: tuple, comp: str, ko: bool) -> str:
    """The kind of match a thread is weighed in: competition type and how one-sided it looks."""
    gap = abs(lam[0] - lam[1])
    shape = "even" if gap < 0.45 else "clear" if gap < 1.1 else "lopsided"
    return f"{'int' if comp == 'INT' else 'cup' if ko else 'league'}:{shape}"


def nth(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _ppg(r) -> float | None:
    return (3 * r[1] + r[2]) / r[0] if r and r[0] else None


def threads(m: dict, L, day: date) -> list[dict]:
    """m: home, away (memory names), comp, ko, referee, out ({side: [[name, goal share], ...]})."""
    T, names = [], (m["home"], m["away"])
    prof = [K.club(n) or K.nation(n) for n in names]
    add = lambda kind_, side, says, **push: T.append({"kind": kind_, "side": side, "says": says, "push": push})
    for i, (s, n, p) in enumerate(zip(SIDES, names, prof)):
        o = SIDES[1 - i]
        form = (p.get("form") or [])[-6:]
        now = (p.get("now") or {}).get("r") or p.get("r")
        if len(form) >= 5 and now and now[0] >= 6:
            gf, ga = sum(f[4] for f in form) / len(form), sum(f[5] for f in form) / len(form)
            sgf, sga = now[4] / now[0], now[5] / now[0]
            if gf > sgf * 1.3 and gf >= 1.5:
                add("form", s, f"{n} have scored {sum(f[4] for f in form)} in their last {len(form)}", **{f"g_{s}": 1.06})
            elif gf < sgf * 0.7:
                add("form", s, f"{n} have scored only {sum(f[4] for f in form)} in their last {len(form)}", **{f"g_{s}": 0.94})
            if ga > sga * 1.3 and ga >= 1.3:
                add("form", s, f"{n} have let in {sum(f[5] for f in form)} in their last {len(form)}", **{f"g_{o}": 1.06})
            elif ga < sga * 0.7:
                add("form", s, f"{n} have let in just {sum(f[5] for f in form)} in their last {len(form)}", **{f"g_{o}": 0.94})
        rest = L.rest(n, np.datetime64(day)) if L else None
        if rest is not None and rest <= 3:
            short, all_ = ((p.get("bh") or {}).get("rest") or [[0]])[0], p.get("r")
            worse = _ppg(short) is not None and _ppg(all_) is not None and _ppg(short) < _ppg(all_) - 0.15
            add("rest", s, f"{n} played {rest} days ago" + (", and they drop off on short rest" if worse else ""),
                **{f"g_{s}": 0.93 if worse else 0.96, f"g_{o}": 1.04})
        since = (p.get("club") or {}).get("manager_since")
        if since:
            when = pd.to_datetime(str(since)[:10].replace("-00", "-01"), errors="coerce")
            days = (pd.Timestamp(day) - when).days if not pd.isna(when) else -1
            if 0 <= days <= 70:
                add("manager", s, f"{n} changed manager {days} days ago ({(p.get('club') or {}).get('manager')})", **{f"g_{s}": 1.04})
        seas = (p.get("seasons") or [[0]])[0]
        if len(seas) >= 10 and seas[3] >= 12:
            pos, played = seas[2], seas[3]
            size = next((c for c in [20, 18, 24] if played <= 2 * c), 20)
            if pos <= 2:
                add("stakes", s, f"{n} are {['top', 'second'][pos - 1]} and chasing the title", **{f"g_{s}": 1.03})
            elif pos >= size - 2:
                add("stakes", s, f"{n} are {nth(pos)} and fighting to stay up", **{f"g_{s}": 1.03, f"y_{s}": 1.08})
        st = p.get("st")
        if st and st[6] >= 30:
            comeback = st[7] / st[6]
            if comeback > 0.2 or comeback < 0.08:
                add("character", s, f"{n} {'often come back' if comeback > 0.2 else 'rarely come back'} when behind "
                                    f"(won {st[7]} of {st[6]} after trailing)", **{f"trail_{s}": 1.1 if comeback > 0.2 else 0.92})
            r = p.get("r") or [0] * 6
            late, usual = st[8] / max(st[8] + st[9], 1), r[4] / max(r[4] + r[5], 1)   # their share of late goals vs of all
            if st[8] + st[9] >= 40 and abs(late - usual) > 0.08:
                add("late", s, f"{n} {'finish strongly' if late > usual else 'fade late'}: {round(late * 10)} in 10 of the "
                               f"late goals in their games are theirs, against {round(usual * 10)} in 10 overall",
                    **{f"late_{s}": 1.12 if late > usual else 0.9})
        for who, share in (m.get("out") or {}).get(s, [])[:3]:
            if share >= 0.12:
                add("absence", s, f"{n} are without {who}, who scores {round(share * 10)} in 10 of their goals",
                    **{f"g_{s}": max(1 - share * 0.8, 0.7)})
    h, a = prof
    r = (h.get("h2h") or {}).get(names[1])
    if r and len(r) >= 7 and len(r[6]) >= 4:
        last = [x.split()[-1] for x in r[6]]
        won = sum(1 for x in last if int(x.split("-")[0]) > int(x.split("-")[1]))
        lost = sum(1 for x in last if int(x.split("-")[0]) < int(x.split("-")[1]))
        if won >= 4 or lost >= 4:
            s = "h" if won >= 4 else "a"
            add("h2h", s, f"{names[0 if s == 'h' else 1]} won {max(won, lost)} of the last {len(last)} meetings", **{f"g_{s}": 1.04})
    if not m.get("neutral") and h.get("h") and h.get("a") and h["h"][0] >= 30:
        gap = (_ppg(h["h"]) or 0) - (_ppg(h["a"]) or 0)
        if gap > 0.75:
            add("home", "h", f"{names[0]} are a different side at home", g_h=1.05)
        elif gap < 0.2:
            add("home", "h", f"{names[0]} get little from playing at home", g_h=0.96)
    ref = K.referee(m.get("referee"))
    base = (K.league(m.get("comp")).get("dc") or [None])[0]
    if ref and ref[0] >= 15 and base:
        ratio = ref[1] / (2 * base)
        if ratio > 1.15 or ratio < 0.85:
            add("referee", "", f"{m['referee']} shows {ref[1]:.1f} cards a game", y_h=float(np.clip(ratio, 0.75, 1.35)),
                y_a=float(np.clip(ratio, 0.75, 1.35)))
    show = m.get("show") or names                  # the names people know, not the history's short ones
    for t in T:
        for old, new in zip(names, show):
            t["says"] = t["says"].replace(old, new)
    return T


def params(m: dict, L, T: list[dict], weights: dict | None = None) -> dict:
    """The simulator's numbers for this match: the Ledger's, then each thread's push at its learned weight."""
    e = L.expect(m["home"], m["away"], m.get("neutral", False)) if L else {}
    d = lambda k, v: e.get(k, v)
    P = {"g": list(d("g", (1.45, 1.15))), "s": list(d("s", (12.5, 10.5))), "t": list(d("t", (4.5, 3.8))),
         "c": list(d("c", (5.4, 4.4))), "f": list(d("f", (11.0, 11.5))), "y": list(d("y", (1.7, 1.9))),
         "r": list(d("r", (0.06, 0.07))), "lead": [LEAD, LEAD], "trail": [TRAIL, TRAIL], "pen": 0.1}
    share = [min(max(e["g1"][k] / max(e["g"][k], 1e-6), 0.35), 0.55) if "g1" in e else 0.45 for k in (0, 1)]
    late = [1.0, 1.0]
    for t in T:
        w = (weights or {}).get(t["kind"], 1.0)
        for key, mult in t["push"].items():
            what, s = key.split("_")
            k = SIDES.index(s)
            v = mult ** w
            if what == "late":
                late[k] *= v
            elif what in P:
                P[what][k] *= v
    P["prof"] = [[share[k] / 3] * 3 + [(1 - share[k]) / 3 * x for x in (1.0, 1.0, late[k])] for k in (0, 1)]
    return P


STAT = {"g": "g", "late": "g", "trail": "g", "s": "s", "t": "s", "c": "c", "f": "f", "y": "y", "r": "y"}


def about(names: set) -> set:
    """What a market is about (g goals, c corners, s shots, f fouls, y cards), from the facts its rule reads."""
    def one(n):
        for stat, pat in (("c", r"[hatfl]c1?"), ("s", r"[hat]st?[12]?|as_1?"), ("f", r"[hat]f1?"),
                          ("y", r"[ha]r1?|rd1?|[ha]?b[kp]1?|cd[12]?|fb1?")):
            if re.fullmatch(pat, n):
                return stat
        return "g"
    return {one(n) for n in names}


NOUN = {"g": "goals", "s": "shots", "c": "corners", "f": "fouls", "y": "cards"}


def reasons(T: list[dict], on: set | None = None, P: dict | None = None, sides: tuple = ("Home", "Away")) -> list[str]:
    """Why: what the numbers expect of the thing the pick is about, the threads that bear on it, then the strongest
    others (Kemi tells them: machine/crew/kemi.py)."""
    weight = lambda t: max(abs(np.log(v)) for v in t["push"].values())
    near = lambda t: bool(on and {STAT.get(k.split("_")[0]) for k in t["push"]} & on)
    lines = [t["says"] for t in sorted(T, key=lambda t: (not near(t), -weight(t)))[:3]]
    if P and on and len(on) == 1:
        (k,) = on
        h, a = P[k]
        f = (lambda x: f"{x:.1f}") if k == "g" else (lambda x: str(round(x)))
        lines.insert(0, f"Expect about {f(h + a)} {NOUN[k]}: {sides[0]} {f(h)}, {sides[1]} {f(a)}")
    return lines
