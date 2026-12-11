"""The new Machine (Admin, 10 Dec 2026): read, simulate, find the pattern, cross-check every market, pick.

    1  READ       the brain reads the match (form, meetings, managers, table, rest, news) as each side's
                  goals, corners and cards, four ways: as it is, without the meetings, without the file, on
                  the last five matches only
    2  SIMULATE   each reading, at three tempos (cagey, as read, open): twelve scenarios, each played out
                  thousands of times minute by minute (engine.c)
    3  PATTERN    every simulated match is a story: who won, how many goals, did both sides score. The
                  pattern is the story the simulations keep telling
    4  CROSS-CHECK every market selection is settled on every simulated match, in every scenario
    5  PICK       a selection the pattern backs (it lands in nearly every match of that story) that also
                  holds in every scenario, at a real bookmakers' price of 1.30+ with an expected edge (R22; never the
                  Machine's own price); of those, the one that most belongs to the story. None: the match is silent

No percentages reach the app: a pick explains itself by its story and the scenarios it survived.
"""
from __future__ import annotations

import ctypes
import subprocess
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LIB = HERE / "libsim.so"
STATS = ("hg", "ag", "hg1", "ag1", "hc", "ac", "hy", "ay", "hr", "ar")
TEMPOS = {"cagey": 0.88, "as read": 1.00, "open": 1.12}
READS = {"full": "as it is", "no_meetings": "without the past meetings", "no_file": "without the file",
         "last5": "on the last five matches only"}
RED_PER_TEAM = 0.097          # red cards per team per match, real matches since 2015
YELLOWS = 1.96                # per team per match
MARGIN_FAIR = 0.95
FLOOR = 1.30
BACKED = 0.80                 # the pattern backs a selection that lands in this share of its own story's matches
HOLDS = 0.50                  # and it must land in more than half of every scenario's matches
_L = None


def lib():
    global _L
    if _L is None:
        src = [HERE / "engine.c", HERE / "markets_gen.c"]
        if not LIB.exists() or any(p.stat().st_mtime > LIB.stat().st_mtime for p in src):
            subprocess.run(["gcc", "-O3", "-march=native", "-shared", "-fPIC", "-o", str(LIB), str(src[0]), "-lm"],
                           check=True, cwd=HERE)
        _L = ctypes.CDLL(str(LIB))
    return _L


def market_ids() -> list[str]:
    return (HERE / "market_ids.txt").read_text().split("\n")


def _ptr(a):
    return a.ctypes.data_as(ctypes.c_void_p)


def play(params: list[float], n: int, seed: int) -> np.ndarray:
    out = np.zeros((n, 10), np.int16)
    lib().run(n, (ctypes.c_double * 9)(*params), ctypes.c_uint64(seed), _ptr(out))
    return out


def params(grid, rates) -> list[float]:
    """The brain's reading as the simulator's rates: goals from its score grid, corners and cards from its rates."""
    g = np.asarray(grid, float)
    g = g / g.sum()
    k = np.arange(g.shape[0])
    xh, xa = float((g.sum(1) * k).sum()), float((g.sum(0) * k).sum())
    ch, ca, yh, ya = (float(x) for x in rates[:4])
    return [xh, xa, ch, ca, yh, ya, RED_PER_TEAM * yh / YELLOWS, RED_PER_TEAM * ya / YELLOWS, 1.0]


def calibrate(p: list[float], seed: int = 1, n: int = 8000) -> list[float]:
    """Game state and red cards move the totals a little: scale the goal rates so the simulated matches score
    what the brain read."""
    want = p[:2]
    q = list(p)
    for _ in range(2):
        s = play(q, n, seed)
        got = s[:, 0].mean(), s[:, 1].mean()
        q[0] *= want[0] / max(got[0], 1e-6)
        q[1] *= want[1] / max(got[1], 1e-6)
    return q


def story(st: np.ndarray) -> np.ndarray:
    """Each simulated match's story: result (home, draw, away) x goals (0-1, 2-3, 4+) x both scored."""
    hg, ag = st[:, 0].astype(int), st[:, 1].astype(int)
    res = np.where(hg > ag, 0, np.where(hg == ag, 1, 2))
    band = np.minimum((hg + ag) // 2, 2)
    return (res * 6 + band * 2 + ((hg > 0) & (ag > 0))).astype(np.int32)


N_STORIES = 18


def story_words(i: int, home: str, away: str) -> str:
    res, band, btts = i // 6, (i % 6) // 2, i % 2
    who = {0: f"{home} win", 1: "a draw", 2: f"{away} win"}[res]
    goals = {0: "a tight game, one goal at most", 1: "two or three goals", 2: "goals, four or more"}[band]
    both = "both sides score" if btts else "one side kept out"
    return f"{who}: {goals}, {both}"


def simulate(reads: dict, n: int = 20000, seed: int = 7) -> dict:
    """reads: {how: (grid, rates)}. Every scenario played n times and every market settled, per story."""
    L = lib()
    M = L.n_markets()
    out = {}
    for r_i, (how, (grid, rates)) in enumerate(reads.items()):
        base = calibrate(params(grid, rates), seed + r_i)
        for t_i, (tname, tempo) in enumerate(TEMPOS.items()):
            p = list(base)
            p[8] = tempo
            st = play(p, n, seed * 1000 + r_i * 10 + t_i)
            sto = story(st)
            win = np.zeros((N_STORIES, M), np.int32)
            push = np.zeros((N_STORIES, M), np.int32)
            L.tally(n, _ptr(st), _ptr(sto), N_STORIES, _ptr(win), _ptr(push))
            out[(how, tname)] = {"n": n, "story_n": np.bincount(sto, minlength=N_STORIES), "win": win, "push": push,
                                 "goals": (float(st[:, 0].mean()), float(st[:, 1].mean()))}
    return out


def decide(sims: dict, allowed: np.ndarray, bookie: dict | None = None, home: str = "Home", away: str = "Away",
           ids: list[str] | None = None, floor: float = FLOOR) -> dict | None:
    """The pick, or None. bookie: {market id: price} where the bookmakers price it (only a gate, never a reason)."""
    ids = ids or market_ids()
    sn = sum(v["story_n"] for v in sims.values())
    W = sum(v["win"].sum(0) for v in sims.values())
    Pu = sum(v["push"].sum(0) for v in sims.values())
    N = float(sn.sum())
    top = int(np.argmax(sn))
    in_s = sum(v["win"][top] for v in sims.values()) / max(sn[top], 1)
    out_s = (W - sum(v["win"][top] for v in sims.values())) / max(N - sn[top], 1)
    win, push = W / N, Pu / N
    own = np.where(win > 0, MARGIN_FAIR * (1 - push) / np.maximum(win, 1e-9), np.inf)
    price = own.copy()
    for j, mid in enumerate(ids):
        if bookie and mid in bookie:
            price[j] = bookie[mid]
    worst = np.min(np.stack([v["win"].sum(0) / v["n"] for v in sims.values()]), 0)
    ok = allowed & (price >= floor) & (in_s >= BACKED) & (worst > HOLDS)
    if not ok.any():
        return None
    lift = np.where(ok, in_s - out_s, -np.inf)
    j = int(np.argmax(lift))
    held = [f"{READS[h]}, {t}" for (h, t), v in sims.items() if v["win"].sum(0)[j] / v["n"] > HOLDS]
    return {"id": ids[j], "price": round(float(price[j]), 2), "priced_by": "bookmakers" if bookie and ids[j] in bookie else "the Machine",
            "story": story_words(top, home, away), "story_id": top, "scenarios": len(sims), "held_in": len(held),
            "_win": float(win[j]), "_push": float(push[j]), "_worst": float(worst[j]), "_lift": float(lift[j])}
