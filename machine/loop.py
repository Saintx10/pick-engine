"""THE LOOP: how the Machine teaches itself (18 Dec 2026, Admin: "rethink it from scratch").

Inspired by the time-loop films (Edge of Tomorrow, Groundhog Day): every night at 00:00 Lagos the Machine wakes
with no memory of what it believed yesterday, and lives its whole recorded past again, one day at a time. On each
day it knows only what it had learned before that day; it makes that day's calls, sees how they land, and carries
the lesson into the next day. When the loop reaches tonight, what it carries out is what it plays with tomorrow.
Nothing is kept from the night before: every night it relearns everything, from scratch.

What it learns is a single, honest thing about its own voice. Every call has two chances beside it:
    normal  how often that call lands in an ordinary match (the same for every team)
    said    how often the brain says it lands in this match
The distance between them is what the match "says". The loop learns how much of that distance is real:
    honest = normal + echo x (said - normal), on the log-odds scale, plus a small lean
Last measured (12 replayed days, 4,083 graded calls): echo 0.83. The brain hears every match about a sixth
louder than it is, and the loudest calls are where it overreaches most (the winner's curse). The loop takes the
echo out.

No favouritism, by construction: the loop never sees the market, the team, the competition or the price. It
cannot learn "trust corners" or "distrust Arsenal"; only "the brain is this much too loud, everywhere".

It is honest about itself: every replayed day is predicted before it is seen, so the replay's score is a blind
test. The lesson is used only when the replay beat the brain's own chances; otherwise the chances stand as said.

    python -m machine.loop        # nightly, 00:00 Lagos (.github/workflows/daily.yml)
"""
from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PICKS = ROOT / "data" / "picks"
STATE = ROOT / "data" / "v1" / "loop.json"
TZ = ZoneInfo("Africa/Lagos")

HALF_LIFE = 21.0     # days: inside the loop, a day three weeks back weighs half of yesterday
RIDGE = 2.0          # a gentle pull toward "the brain is right" (lean 0, echo 1)
WARMUP = 5           # the first days of the past are lived without a lesson (nothing learned yet)
MIN_ROWS = 300       # fewer graded calls than this: the loop says nothing
ECHO_RANGE = (0.35, 1.25)   # the echo never mutes the brain entirely nor amplifies it wildly
_CACHE: dict = {}


def _logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def _sig(x):
    return 1.0 / (1.0 + np.exp(-x))


def memory(picks: Path = PICKS) -> dict[str, list[tuple[float, float, int]]]:
    """Every graded call ever published, by day: (said, normal, landed). Nothing else is read."""
    days: dict[str, list] = {}
    for f in sorted(picks.glob("20??-??-??.json")):
        try:
            doc = json.loads(f.read_text())
        except Exception:
            continue
        rows = []
        for r in doc.get("fixtures") or []:
            for o in r.get("options") or []:
                p = o.get("p_base") if o.get("p_base") is not None else o.get("p_said")
                n = o.get("normal")
                if o.get("result") not in ("win", "lose") or p is None or n is None:
                    continue
                if 0.03 < p < 0.97 and 0.02 < n < 0.98:
                    rows.append((float(p), float(n), int(o["result"] == "win")))
        if rows:
            days[f.stem] = rows
    return days


def fit(rows: list[tuple], w: np.ndarray | None = None) -> tuple[float, float]:
    """(lean, echo) by Newton's method on the weighted log-loss, pulled gently toward (0, 1)."""
    if not rows:
        return 0.0, 1.0
    p, n, y = (np.array(c, float) for c in zip(*rows))
    w = np.ones(len(y)) if w is None else w
    x0, dv = _logit(n), _logit(p) - _logit(n)
    a, k = 0.0, 1.0
    for _ in range(50):
        q = _sig(a + x0 + k * dv)
        g = np.array([(w * (q - y)).sum() + RIDGE * a, (w * (q - y) * dv).sum() + RIDGE * (k - 1)])
        h = w * q * (1 - q)
        H = np.array([[h.sum() + RIDGE, (h * dv).sum()], [(h * dv).sum(), (h * dv * dv).sum() + RIDGE]])
        step = np.linalg.solve(H, g)
        a, k = a - step[0], k - step[1]
        if abs(step).max() < 1e-7:
            break
    return float(a), float(min(max(k, ECHO_RANGE[0]), ECHO_RANGE[1]))


def honest(said: float, normal: float | None, lean: float, echo: float) -> float:
    if normal is None or not 0.0 < normal < 1.0:
        return float(said)
    x = float(_logit(normal)) + echo * (float(_logit(said)) - float(_logit(normal))) + lean
    return float(min(0.97, max(0.03, _sig(x))))


def live_again(days: dict | None = None, write: bool = True) -> dict:
    """The loop: every recorded day lived again in order, each predicted blind, then the lesson for tomorrow."""
    days = memory() if days is None else days
    order = sorted(days)
    out = {"learned_at": datetime.now(TZ).isoformat(timespec="minutes"), "days": len(order),
           "rows": sum(len(v) for v in days.values()), "adopted": False, "lean": 0.0, "echo": 1.0}
    if out["rows"] < MIN_ROWS or len(order) <= WARMUP:
        out["why"] = "not enough graded calls yet"
    else:
        ll_said = ll_loop = 0.0
        n = 0
        lived = []
        for i, day in enumerate(order):
            if i < WARMUP:
                continue
            past = [(d, r) for d in order[:i] for r in days[d]]
            age = np.array([i - order.index(d) for d, _ in past], float)
            a, k = fit([r for _, r in past], 0.5 ** (age / HALF_LIFE))
            for p, nm, y in days[day]:
                q = honest(p, nm, a, k)
                ll_said -= y * math.log(p) + (1 - y) * math.log(1 - p)
                ll_loop -= y * math.log(q) + (1 - y) * math.log(1 - q)
                n += 1
            lived.append({"day": day, "lean": round(a, 4), "echo": round(k, 4)})
        age = np.array([len(order) - 1 - order.index(d) for d in order for _ in days[d]], float)
        a, k = fit([r for d in order for r in days[d]], 0.5 ** (age / HALF_LIFE))
        out.update({"lean": round(a, 4), "echo": round(k, 4), "replayed": n,
                    "blind": {"said": round(ll_said / max(n, 1), 5), "loop": round(ll_loop / max(n, 1), 5)},
                    "path": lived[-30:]})
        out["adopted"] = ll_loop < ll_said
        out["why"] = ("the replay read its past better than the brain's own chances" if out["adopted"]
                      else "the replay did not beat the brain's own chances: they stand as said")
    if write:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(out, indent=1))
        _CACHE.clear()
    return out


def state() -> dict:
    if "s" not in _CACHE:
        try:
            _CACHE["s"] = json.loads(STATE.read_text())
        except Exception:
            _CACHE["s"] = {"adopted": False}
    return _CACHE["s"]


def chance(said: float, normal: float | None) -> float:
    """The brain's chance with the echo taken out (unchanged when the loop has not earned it)."""
    s = state()
    if not s.get("adopted"):
        return float(said)
    return honest(said, normal, float(s.get("lean", 0.0)), float(s.get("echo", 1.0)))


if __name__ == "__main__":
    r = live_again()
    print(json.dumps({k: v for k, v in r.items() if k != "path"}, indent=1))
