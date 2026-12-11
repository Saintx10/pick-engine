"""The judge: the Machine learning from its own results, every night, with nobody training it.

Every night the Machine says how likely each of its options is to win (a few hundred a night, across every
kind of market). After the matches, each one is graded. The judge reads every graded option the Machine has
ever published (data/picks/*.json), recent nights counting more, and learns where the Machine's own chances
run high or low: by kind of market, by how sure it said it was, and by how far a match was from an ordinary
one. It is a small model (a logistic regression) pulled toward "the Machine was right" until the results say
otherwise, so a few bad nights move it only a little.

What it gives:
- judged(p, normal, market): the chance the Machine's chance becomes once its own record is taken into account.
- worth_at(chance): the lowest price worth taking, 1 / chance (the price at which the call breaks even).
- stretch(rec): for one match, the strongest option that is worth it at roughly 1.72 to 2.22, the
  "longer one" beside the main call; chosen once when the day is published and never changed after.
- learn(): refits from the graded record, writes data/v1/judge.json and app/judge.json (what it has learned,
  in words, for the app). Run nightly after grading: python -m machine.judge

Honest limits: this is training, done by the Machine on its own results rather than by anyone by hand. It
learns calibration (how far to trust itself), not new football. With a few weeks of results it can move a
chance by a few points; it cannot see what the simulations never saw. Nothing here uses bookmakers' prices.
"""
from __future__ import annotations

import json
import math
import re
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PICKS = ROOT / "data" / "picks"
STATE = ROOT / "data" / "v1" / "judge.json"
APP = ROOT / "app" / "judge.json"
SCHOOL = ROOT / "data" / "v1" / "school.json"

HALF_LIFE = 21.0        # days: a result three weeks old counts half as much as last night's
L2 = 8.0                # pull toward "the Machine was right"; larger = slower to change its mind
MIN_ROWS = 300          # fewer graded options than this: the judge says nothing and changes nothing
MAX_SHIFT = 0.12        # it never moves a chance more than this many points either way
STRETCH = (0.45, 0.58)  # the longer one: judged chance in this band (worth it at about 1.72 to 2.22)
HOLDOUT_DAYS = 3        # the check: learn without the last nights, then see if it would have done better on them

KINDS = ("Corners", "Bookings", "First half", "Second half", "Handicap", "Double chance", "Draw no bet",
         "Result combos", "Goal ranges", "Goals")
NAMES = {"Corners": "corners", "Bookings": "bookings and cards", "First half": "first-half markets",
         "Second half": "second-half markets", "Handicap": "handicaps", "Double chance": "double chance",
         "Draw no bet": "draw no bet", "Result combos": "result-and-goals combinations",
         "Goal ranges": "goal ranges", "Goals": "goal totals"}


def kind(market: str) -> str:
    m = (market or "").lower()
    if "corner" in m:
        return "Corners"
    if re.search(r"booking|card|sending off", m):
        return "Bookings"
    if m.startswith("1st half") or "1st half" in m:
        return "First half"
    if m.startswith("2nd half") or "2nd half" in m or "both halves" in m:
        return "Second half"
    if "handicap" in m:
        return "Handicap"
    if "double chance" in m:
        return "Double chance"
    if "draw no bet" in m:
        return "Draw no bet"
    if re.search(r"\bor\b|&|res\b|1x2", m):
        return "Result combos"
    if re.search(r"multigoal|bounds|excluded|exact", m):
        return "Goal ranges"
    return "Goals"


def _logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def _features(p, normal, kinds_):
    """-> (offset, X). offset = logit(p): with every weight at zero the judge repeats the Machine."""
    lp = _logit(p)
    nm = np.array([np.nan if n is None else n for n in normal], float)
    lift = np.where(np.isnan(nm), 0.0, lp - _logit(np.where(np.isnan(nm), 0.5, nm)))
    X = np.column_stack([np.ones_like(lp), lp, lift] + [np.array([k == K for k in kinds_], float) for K in KINDS])
    return lp, X


COLS = ["bias", "sureness", "lift"] + list(KINDS)


def _fit(off, X, y, w, l2=L2, iters=50, prior=None):
    """Weighted logistic regression with a fixed offset, ridge-penalised toward `prior` (zero: "the Machine
    was right"; or what the school taught on old matches), by Newton steps."""
    b0 = np.zeros(X.shape[1]) if prior is None else np.asarray(prior, float)
    b = b0.copy()
    pen = np.full(X.shape[1], l2)
    for _ in range(iters):
        z = off + X @ b
        mu = 1 / (1 + np.exp(-z))
        g = X.T @ (w * (y - mu)) - pen * (b - b0)
        H = (X * (w * mu * (1 - mu))[:, None]).T @ X + np.diag(pen)
        step = np.linalg.solve(H, g)
        b += step
        if np.abs(step).max() < 1e-7:
            break
    return b


def _apply(b, p, normal, market) -> float:
    off, X = _features([p], [normal], [kind(market)])
    q = float(1 / (1 + math.exp(-(off[0] + X[0] @ b))))
    return min(max(q, p - MAX_SHIFT), p + MAX_SHIFT)


# ------------------------------------------------------------------ the record it learns from
def history(picks: Path = PICKS) -> list[dict]:
    """Every graded option ever published: {day, fixture, market, selection, p, normal, won}."""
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
                rows.append({"day": f.stem, "fixture": r.get("fixture_id"), "market": o.get("market") or "",
                             "selection": o.get("selection"), "p": float(p),
                             "normal": o.get("normal") if isinstance(o.get("normal"), (int, float)) else None,
                             "won": int(o["result"] == "win")})
    return rows


def _weights(days: list[str], today: date) -> np.ndarray:
    age = np.array([(today - date.fromisoformat(d)).days for d in days], float)
    return 0.5 ** (np.maximum(age, 0) / HALF_LIFE)


def _ll(y, q):
    q = np.clip(q, 1e-4, 1 - 1e-4)
    return float(-np.mean(y * np.log(q) + (1 - y) * np.log(1 - q)))


def learn(rows: list[dict] | None = None, today: date | None = None, write: bool = True) -> dict:
    rows = history() if rows is None else rows
    today = today or datetime.now(timezone.utc).date()
    out = {"learned_at": datetime.now(timezone.utc).isoformat(timespec="minutes"), "rows": len(rows),
           "nights": len({r["day"] for r in rows}), "half_life_days": HALF_LIFE, "active": False,
           "weights": None, "kinds": {}, "lessons": [], "check": None}
    if rows:
        out["since"] = min(r["day"] for r in rows)
    school = _school()
    out["school"] = school is not None
    if school is not None and len(rows) < MIN_ROWS:      # taught on old matches, too few real results yet
        out["active"] = True
        out["weights"] = dict(zip(COLS, [round(float(v), 4) for v in school]))
    if len(rows) >= MIN_ROWS:
        y = np.array([r["won"] for r in rows], float)
        p = np.array([r["p"] for r in rows])
        ks = [kind(r["market"]) for r in rows]
        off, X = _features(p, [r["normal"] for r in rows], ks)
        w = _weights([r["day"] for r in rows], today)
        b = _fit(off, X, y, w, prior=school)
        out["active"] = True
        out["weights"] = dict(zip(COLS, [round(float(v), 4) for v in b]))
        q = np.array([_apply(b, r["p"], r["normal"], r["market"]) for r in rows])
        for K in KINDS:
            m = np.array([k == K for k in ks])
            if m.sum() >= 20:
                out["kinds"][K] = {"n": int(m.sum()), "said": round(float(p[m].mean()), 3),
                                   "landed": round(float(y[m].mean()), 3), "judged": round(float(q[m].mean()), 3)}
        out["lessons"] = lessons(out["kinds"], y, p)
        out["check"] = check(rows)
    if write:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(out, indent=1))
        APP.write_text(json.dumps({k: out[k] for k in ("learned_at", "rows", "nights", "active", "school", "kinds",
                                                         "lessons", "check")} | {"since": out.get("since")}, indent=1))
    _CACHE.clear()
    return out


def _school():
    """What the school taught on old matches (machine/school.py), as the starting point; None before it ran."""
    try:
        w = json.loads(SCHOOL.read_text()).get("weights")
        return np.array([w[c] for c in COLS], float) if w else None
    except Exception:
        return None


def lessons(kinds_: dict, y, p) -> list[str]:
    """What it has learned, in plain words: where it runs high or low (at least 4 points, 40+ results)."""
    said, landed = float(np.mean(p)), float(np.mean(y))
    out = [f"Over {len(y):,} graded options it said {said:.0%} on average and {landed:.0%} won."]
    gaps = sorted(((v["landed"] - v["said"], K, v) for K, v in kinds_.items() if v["n"] >= 40), key=lambda t: t[0])
    for gap, K, v in gaps:
        if abs(gap) < 0.04:
            continue
        way = "won more often than it said" if gap > 0 else "won less often than it said"
        out.append(f"Its {NAMES[K]} {way}: {v['landed']:.0%} against {v['said']:.0%} ({v['n']} results).")
    return out


def check(rows: list[dict]) -> dict | None:
    """Honest test: learn without the last nights, then score both on them (lower log loss is better)."""
    days = sorted({r["day"] for r in rows})
    if len(days) <= HOLDOUT_DAYS + 3:
        return None
    cut = days[-HOLDOUT_DAYS]
    train = [r for r in rows if r["day"] < cut]
    test = [r for r in rows if r["day"] >= cut]
    if len(train) < MIN_ROWS or not test:
        return None
    off, X = _features([r["p"] for r in train], [r["normal"] for r in train], [kind(r["market"]) for r in train])
    b = _fit(off, X, np.array([r["won"] for r in train], float), _weights([r["day"] for r in train], date.fromisoformat(cut)),
             prior=_school())
    y = np.array([r["won"] for r in test], float)
    p = np.array([r["p"] for r in test])
    q = np.array([_apply(b, r["p"], r["normal"], r["market"]) for r in test])
    return {"nights": HOLDOUT_DAYS, "from": cut, "n": len(test), "won": round(float(y.mean()), 3),
            "said": round(float(p.mean()), 3), "judged": round(float(q.mean()), 3),
            "loss_said": round(_ll(y, p), 4), "loss_judged": round(_ll(y, q), 4),
            "better": _ll(y, q) < _ll(y, p)}


# ------------------------------------------------------------------ using it
_CACHE: dict = {}


def state() -> dict:
    if "s" not in _CACHE:
        try:
            _CACHE["s"] = json.loads(STATE.read_text())
        except Exception:
            _CACHE["s"] = {"active": False}
    return _CACHE["s"]


def judged(p: float | None, normal: float | None, market: str) -> float | None:
    if p is None:
        return None
    s = state()
    if not s.get("active") or not s.get("weights"):
        return round(float(p), 4)
    b = np.array([s["weights"][c] for c in COLS])
    return round(_apply(b, float(p), normal if isinstance(normal, (int, float)) else None, market), 4)


def worth_at(chance: float | None) -> float | None:
    return round(1 / chance, 2) if chance and chance > 0 else None


def stretch(rec: dict) -> dict | None:
    """The longer one for a match: among its options (every one held in all its scenarios), the strongest
    whose judged chance sits in the STRETCH band; never the match's own call."""
    pick_id = (rec.get("pick") or {}).get("id")
    best = None
    for o in rec.get("options") or []:
        if o.get("id") == pick_id or o.get("withdrawn") or (o.get("held") is not None and o.get("held") < 12):
            continue
        p = o.get("p_base") if o.get("p_base") is not None else o.get("p_said")
        q = judged(p, o.get("normal"), o.get("market") or "")
        if q is None or not STRETCH[0] <= q <= STRETCH[1]:
            continue
        if best is None or q > best["chance"]:
            best = {"id": o["id"], "market": o["market"], "selection": o["selection"], "chance": q,
                    "said": round(float(p), 4), "worth_at": worth_at(q)}
    return best


def main():
    out = learn()
    print(f"judge: {out['rows']} graded options over {out['nights']} nights, active={out['active']}")
    for line in out["lessons"]:
        print(" ", line)
    if out.get("check"):
        print("  check:", out["check"])


if __name__ == "__main__":
    main()
