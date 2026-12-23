"""TUNDE'S SIMULATOR: a match played minute by minute, thousands of times, so every market can be read.

Each minute both sides may shoot, hit the target, win a corner, foul, be booked or sent off, and score
(offsides are left out: no free source records them, so the Machine has nothing to learn them from). How often
depends on what the Ledger and the story expect, on the clock (each side's own goal timing) and on the score: a
side that leads sits a little deeper, a side that trails pushes, ten men fall back. The facts it records are the
ones the market list settles on (machine/catalog/markets.json), named as machine/timeline names them.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CATALOG = [e for e in json.loads((ROOT / "machine/catalog/markets.json").read_text()) if e.get("rule")]
H1, H2 = 47, 49                 # steps in each half, stoppage time included (labelled 45 and 90)
SWING = {"c": 0.085, "s": 0.05}  # how much more a side's corners and shots vary, match to match, than pure chance (measured)
LEAD, TRAIL = 0.92, 1.12        # a leading side's attack, a trailing side's (before each club's own habit)


def minute(step: int) -> int:
    return min(step + 1, 45) if step < H1 else 45 + min(step - H1 + 1, 45)


def simulate(P: dict, n: int = 6000, seed: int = 7) -> dict:
    """P: per-match rates (machine/cortex/story.params). Returns {fact: array of n}."""
    rng = np.random.default_rng(seed)
    z = lambda: np.zeros(n, int)
    side = lambda: [z(), z()]
    goals, goals1, corn, corn1, shots, shots1, sot, sot1, sot2, fouls, fouls1 = (side() for _ in range(11))
    yel, yel1, red, red1 = side(), side(), side(), side()
    diff, hi, lo, run, prev = z(), z(), z(), z(), z()
    runs = side()
    fg, fgm, lg, fg1, fg2, fc, lc, fc1, lc1, fb, fb1, pens = (z() for _ in range(12))
    early = {10: z(), 30: z(), 50: z()}
    prof = [np.repeat(np.asarray(P["prof"][k], float), [16, 16, 15, 16, 16, 17]) for k in (0, 1)]
    for k in (0, 1):
        prof[k] *= len(prof[k]) / prof[k].sum()
    # one side's good day is the other's bad one: the two swings pull apart
    tilt = rng.standard_normal(n)
    swing = {k: [np.exp(np.sqrt(v) * t - v / 2) for t in (tilt, -0.6 * tilt + 0.8 * rng.standard_normal(n))] for k, v in SWING.items()}
    for step in range(H1 + H2):
        first, mi = step < H1, minute(step)
        late = mi >= 70
        for k in (0, 1):
            me, sign = (diff if k == 0 else -diff), 1 if k == 0 else -1
            state = np.where(me > 0, P["lead"][k], np.where(me < 0, P["trail"][k], 1.0))
            men = np.where(red[k] > 0, 0.72, 1.0) * np.where(red[1 - k] > 0, 1.22, 1.0)
            push = state * men
            r = lambda key: P[key][k] / (H1 + H2)
            g = rng.random(n) < r("g") * prof[k][step] * push
            goals[k] += g
            if first:
                goals1[k] += g
            pens += g & (rng.random(n) < P["pen"])
            new = g & (fg == 0)
            fg[new], fgm[new] = k + 1, mi
            if first:
                fg1[g & (fg1 == 0)] = k + 1
            else:
                fg2[g & (fg2 == 0)] = k + 1
            lg[g] = k + 1
            for w, c in early.items():
                if mi <= w:
                    c += g
            diff += sign * g
            run = np.where(g, np.where(prev == k + 1, run + 1, 1), run)
            prev = np.where(g, k + 1, prev)
            runs[k] = np.where(g, np.maximum(runs[k], run), runs[k])
            c = rng.random(n) < r("c") * push * swing["c"][k]
            corn[k] += c
            fc[c & (fc == 0)] = k + 1
            lc[c] = k + 1
            if first:
                corn1[k] += c
                fc1[c & (fc1 == 0)] = k + 1
                lc1[c] = k + 1
            s = rng.poisson(r("s") * push * swing["s"][k])
            t = rng.binomial(s, min(P["t"][k] / max(P["s"][k], 1e-9), 1.0))
            f = rng.poisson(r("f") * (1.1 if late else 1.0), n)
            heat = (1.25 if not first else 0.8) * np.where(late & (abs(diff) <= 1), 1.15, 1.0)
            y = rng.random(n) < r("y") * heat
            rr = (rng.random(n) < r("r") * heat) & (red[k] == 0)
            shots[k] += s; sot[k] += t; fouls[k] += f; yel[k] += y; red[k] += rr
            booked = y | rr
            fb[booked & (fb == 0)] = k + 1
            if first:
                shots1[k] += s; sot1[k] += t; fouls1[k] += f; yel1[k] += y; red1[k] += rr
                fb1[booked & (fb1 == 0)] = k + 1
            else:
                sot2[k] += t
        hi, lo = np.maximum(hi, diff), np.minimum(lo, diff)
    F = {"hg": goals[0], "ag": goals[1], "hg1": goals1[0], "ag1": goals1[1]}
    F.update(tg=F["hg"] + F["ag"], tg1=F["hg1"] + F["ag1"], hg2=F["hg"] - F["hg1"], ag2=F["ag"] - F["ag1"])
    F["tg2"] = F["tg"] - F["tg1"]
    F.update(mlh=np.maximum(hi, 0), mla=np.maximum(-lo, 0), trh=lo < 0, tra=hi > 0, runh=runs[0], runa=runs[1],
             fg=fg, fgm=fgm, lg=lg, fg1=fg1, fg2=fg2, g10=early[10], g30=early[30], g50=early[50], pens=pens)
    for name, (full, half) in {"c": (corn, corn1), "s": (shots, shots1), "st": (sot, sot1), "f": (fouls, fouls1)}.items():
        a = "as_" if name == "s" else f"a{name}"
        F[f"h{name}"], F[a], F[f"h{name}1"], F[f"a{name}1"] = full[0], full[1], half[0], half[1]
        F[f"t{name}"], F[f"t{name}1"] = full[0] + full[1], half[0] + half[1]
    F["hst2"], F["ast2"] = sot2
    F.update(fc=fc, lc=lc, fc1=fc1, lc1=lc1, fb=fb, fb1=fb1)
    F["hr"], F["ar"], F["hr1"], F["ar1"] = red[0], red[1], red1[0], red1[1]
    F["rd"], F["rd1"] = red[0] + red[1], red1[0] + red1[1]
    for k, p in ((0, "h"), (1, "a")):
        F[f"{p}bk"], F[f"{p}bk1"] = yel[k] + 2 * red[k], yel1[k] + 2 * red1[k]
        F[f"{p}bp"] = 10 * yel[k] + 25 * red[k]
    F["bk"], F["bk1"], F["bp"] = F["hbk"] + F["abk"], F["hbk1"] + F["abk1"], F["hbp"] + F["abp"]
    F["bp1"] = 10 * (yel1[0] + yel1[1]) + 25 * F["rd1"]
    F["cd"], F["cd1"] = yel[0] + yel[1] + F["rd"], yel1[0] + yel1[1] + F["rd1"]
    F["cd2"] = F["cd"] - F["cd1"]
    return F


def names(rule: dict) -> set:
    return set(re.findall(r"[a-z_][a-z0-9_]*", rule["win"] + rule.get("push", "")))


def settle(F: dict, rule: dict) -> str | None:
    """A finished match's facts (length-1 arrays) -> "win", "lose", "push", or None when free data can't settle it."""
    if not names(rule) <= F.keys():
        return None
    env = {"__builtins__": {}}
    if rule.get("push") and bool(np.ravel(eval(rule["push"], env, F))[0]):
        return "push"
    return "win" if bool(np.ravel(eval(rule["win"], env, F))[0]) else "lose"


def read(F: dict, entries: list | None = None) -> dict:
    """{catalog id: (chance it wins, chance it is void)} for every market these facts can settle."""
    env, out = {"__builtins__": {}}, {}
    for e in entries or CATALOG:
        r = e["rule"]
        if not names(r) <= F.keys():
            continue
        win = np.asarray(eval(r["win"], env, F), bool)
        push = np.asarray(eval(r["push"], env, F), bool) if r.get("push") else np.zeros_like(win)
        out[e["id"]] = (float((win & ~push).mean()), float(push.mean()))
    return out
