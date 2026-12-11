"""The mirror: how sure the Machine says it is, against how often it lands (Michael, 11 Dec 2026).

It replaces the judge and the school. Every night, after grading, it looks at every graded option the Machine
has published (data/picks/*.json, recent nights counting more) and asks one question: when the Machine says
it is this sure, how often does that actually land? Then it moves every chance the same way, whatever the
kind of bet. It knows nothing about corners, cards, goals or results, so it can never favour or distrust one
kind over another. The only thing it can learn is "you are a little too sure" or "a little too shy".

It is tested blind every night: it learns without the last 7 nights and is then scored on them against the
Machine's own chances. It is used only when it would have read those nights better; otherwise the Machine's
chances stand as they are. It never moves a chance more than 12 points either way, and it always keeps the
order: a surer call stays surer.

    python -m machine.mirror          # nightly, after grading (.github/workflows/daily.yml)

Used by the two tickets (machine/tickets.py). Nothing here uses bookmakers' prices.
"""
from __future__ import annotations

import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PICKS = ROOT / "data" / "picks"
STATE = ROOT / "data" / "v1" / "mirror.json"

HALF_LIFE = 21.0        # days: a result three weeks old counts half as much as last night's
L2 = 8.0                # pull toward "the Machine was right"; larger = slower to change its mind
MIN_ROWS = 300          # fewer graded options than this: the mirror says nothing and changes nothing
MAX_SHIFT = 0.12        # it never moves a chance more than this either way
TEST_DAYS = 7           # the blind test: the last 7 nights, which it learns without
MIN_SLOPE = 0.2         # a surer call always stays surer


def _logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def history(picks: Path = PICKS) -> list[dict]:
    """Every graded option ever published: {day, p, won}. The kind of bet is not kept: the mirror never sees it."""
    rows = []
    for f in sorted(picks.glob("20??-??-??.json")):
        try:
            doc = json.loads(f.read_text())
        except Exception:
            continue
        for r in doc.get("fixtures") or []:
            for o in r.get("options") or []:
                p = o.get("p_base") if o.get("p_base") is not None else o.get("p_said")
                if o.get("result") not in ("win", "lose") or p is None or not 0.03 < p < 0.97:
                    continue
                rows.append({"day": f.stem, "p": float(p), "won": int(o["result"] == "win")})
    return rows


def _weights(days: list[str], today: date) -> np.ndarray:
    age = np.array([(today - date.fromisoformat(d)).days for d in days], float)
    return 0.5 ** (np.maximum(age, 0) / HALF_LIFE)


def fit(rows: list[dict], today: date) -> tuple[float, float]:
    """(a, b): chance = 1 / (1 + exp(-(a + b * logit(p)))). Weighted logistic regression by Newton steps,
    pulled toward (0, 1), which is "the Machine was right"."""
    x = _logit([r["p"] for r in rows])
    y = np.array([r["won"] for r in rows], float)
    w = _weights([r["day"] for r in rows], today)
    X = np.column_stack([np.ones_like(x), x])
    b0 = np.array([0.0, 1.0])
    b = b0.copy()
    for _ in range(50):
        mu = 1 / (1 + np.exp(-(X @ b)))
        g = X.T @ (w * (y - mu)) - L2 * (b - b0)
        H = (X * (w * mu * (1 - mu))[:, None]).T @ X + L2 * np.eye(2)
        step = np.linalg.solve(H, g)
        b += step
        if np.abs(step).max() < 1e-8:
            break
    return float(b[0]), float(max(b[1], MIN_SLOPE))


def apply(a: float, b: float, p: float) -> float:
    lp = float(_logit([p])[0])
    q = 1 / (1 + math.exp(-(a + b * lp)))
    return min(max(q, p - MAX_SHIFT), p + MAX_SHIFT)


def _ll(y, q):
    q = np.clip(np.asarray(q, float), 1e-4, 1 - 1e-4)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(q) + (1 - y) * np.log(1 - q)))


def check(rows: list[dict]) -> dict | None:
    """The blind test: learn without the last TEST_DAYS nights, score both on them (lower is better)."""
    if not rows:
        return None
    last = max(date.fromisoformat(r["day"]) for r in rows)
    cut = (last - timedelta(days=TEST_DAYS - 1)).isoformat()
    train = [r for r in rows if r["day"] < cut]
    test = [r for r in rows if r["day"] >= cut]
    if len(train) < MIN_ROWS or len(test) < 50:
        return None
    a, b = fit(train, date.fromisoformat(cut))
    y = [r["won"] for r in test]
    p = [r["p"] for r in test]
    q = [apply(a, b, x) for x in p]
    return {"from": cut, "n": len(test), "won": round(float(np.mean(y)), 3), "said": round(float(np.mean(p)), 3),
            "mirrored": round(float(np.mean(q)), 3), "loss_said": round(_ll(y, p), 4),
            "loss_mirrored": round(_ll(y, q), 4), "better": _ll(y, q) < _ll(y, p)}


def learn(rows: list[dict] | None = None, today: date | None = None, write: bool = True) -> dict:
    rows = history() if rows is None else rows
    today = today or datetime.now(timezone.utc).date()
    out = {"learned_at": datetime.now(timezone.utc).isoformat(timespec="minutes"), "rows": len(rows),
           "nights": len({r["day"] for r in rows}), "active": False, "a": 0.0, "b": 1.0, "check": None, "words": []}
    if len(rows) >= MIN_ROWS:
        a, b = fit(rows, today)
        out["a"], out["b"] = round(a, 4), round(b, 4)
        out["check"] = check(rows)
        out["active"] = bool(out["check"] and out["check"]["better"])
        said = float(np.mean([r["p"] for r in rows]))
        landed = float(np.mean([r["won"] for r in rows]))
        out["words"] = [f"Over {len(rows):,} graded options it said {said:.0%} on average and {landed:.0%} won.",
                        "The mirror is in use: every chance is moved the same way, whatever the bet." if out["active"]
                        else "The mirror is not in use: it would not have read the last week better than the Machine."]
    if write:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(out, indent=1))
    _CACHE.clear()
    return out


_CACHE: dict = {}


def state() -> dict:
    if "s" not in _CACHE:
        try:
            _CACHE["s"] = json.loads(STATE.read_text())
        except Exception:
            _CACHE["s"] = {"active": False}
    return _CACHE["s"]


def chance(p: float | None) -> float | None:
    """The Machine's chance, through the mirror when the mirror has earned it."""
    if p is None:
        return None
    s = state()
    if not s.get("active"):
        return round(float(p), 4)
    return round(apply(float(s.get("a", 0.0)), float(s.get("b", 1.0)), float(p)), 4)


def main():
    out = learn()
    print(f"mirror: {out['rows']} graded options over {out['nights']} nights, in use={out['active']}")
    for line in out["words"]:
        print(" ", line)
    if out.get("check"):
        print("  check:", out["check"])


if __name__ == "__main__":
    main()
