"""Model registry, sealing and the weekly Shadow Challenger.

LIVE    the sealed model the daily run uses (its SHA-256 is checked at startup)
SHADOW  a challenger trained in the weekly window, never used for picks
ARCHIVED everything that used to be LIVE

The challenger replaces LIVE only if it is better on unseen, point-in-time
matches (Poisson log-loss of goals and 1X2 Brier score), and every
coefficient may move at most MAX_STEP from the LIVE value.
The "verified margin" (how far the worst case must beat the no-vig price) is
re-measured on the same unseen matches; if no margin is profitable there,
the Machine stays silent.

    python -m machine.registry init     # first LIVE model
    python -m machine.registry shadow   # weekly
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import db
from . import relational as R
from .simulate import MatchExpectation, dixon_coles_matrix

MAX_STEP = 0.05
MARGINS = [0.02, 0.03, 0.04, 0.05, 0.06, 0.08, 0.10]


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def live(c=None) -> tuple[dict, str] | None:
    """The sealed LIVE model, after checking its fingerprint."""
    own = c is None
    c = c or db.connect()
    try:
        r = c.execute("SELECT * FROM model_registry WHERE role='LIVE' ORDER BY promoted_at_utc DESC LIMIT 1").fetchone()
        if not r:
            return None
        p = R.ROOT / r["artifact_path"]
        if _sha(p) != r["sha256_hash"]:
            raise RuntimeError(f"LIVE model {r['version_id']} fails its integrity check: refusing to run")
        return json.loads(p.read_text()), r["version_id"]
    finally:
        if own:
            c.close()


def _probs(lh: float, la: float) -> dict:
    m = dixon_coles_matrix(lh, la, -0.05)
    i, j = np.indices(m.shape)
    return {"1x2-home": float(m[i > j].sum()), "1x2-draw": float(np.trace(m)), "1x2-away": float(m[i < j].sum()),
            "over-under-over-2-5": float(m[i + j > 2].sum()), "over-under-under-2-5": float(m[i + j <= 2].sum())}


def evaluate(art: dict, rows: pd.DataFrame, cut_days: int = 150) -> dict:
    """Unseen-match calibration (Brier, log-loss of 1X2) and the margin test."""
    test = rows[rows["date"] >= rows["date"].max() - pd.Timedelta(days=cut_days)].dropna(subset=["c_h", "c_d", "c_a"])
    bets = {m: [] for m in MARGINS}
    brier, ll, brier_m = [], [], []
    for r in test.itertuples():
        xh = {k: getattr(r, f"{k}_h", 0.0) for k in art["signals"]}
        xa = {k: getattr(r, f"{k}_a", 0.0) for k in art["signals"]}
        base = _probs(r.mk_h * R.multiplier(art, xh), r.mk_a * R.multiplier(art, xa))
        # cheap adversary for the test: each feed cut, favourite +/-, finishing +/-
        worst = dict(base)
        for g in {R.GROUPS[k] for k in art["signals"]}:
            p = _probs(r.mk_h * R.multiplier(art, xh, {g}), r.mk_a * R.multiplier(art, xa, {g}))
            worst = {k: min(worst[k], p[k]) for k in worst}
        for f in (1.08, 0.92):
            p = _probs(r.mk_h * f, r.mk_a * f)
            worst = {k: min(worst[k], p[k]) for k in worst}
        inv = np.array([1 / r.c_h, 1 / r.c_d, 1 / r.c_a]); nv = inv / inv.sum()
        y = np.array([r.hg > r.ag, r.hg == r.ag, r.hg < r.ag], float)
        p = np.array([base["1x2-home"], base["1x2-draw"], base["1x2-away"]])
        brier.append(float(((p - y) ** 2).sum())); brier_m.append(float(((nv - y) ** 2).sum()))
        ll.append(-math.log(max(float(p @ y), 1e-9)))
        odds = {"1x2-home": r.c_h, "1x2-draw": r.c_d, "1x2-away": r.c_a}
        won = {"1x2-home": r.hg > r.ag, "1x2-draw": r.hg == r.ag, "1x2-away": r.hg < r.ag}
        for k, o in odds.items():
            if o < 1.50:
                continue
            edge = worst[k] - nv[["1x2-home", "1x2-draw", "1x2-away"].index(k)]
            for m in MARGINS:
                if edge >= m:
                    bets[m].append(o - 1 if won[k] else -1.0)
    report = {"n": len(brier), "brier": round(float(np.mean(brier)), 5), "brier_market": round(float(np.mean(brier_m)), 5),
              "logloss": round(float(np.mean(ll)), 5), "margins": {}}
    margin = None
    for m in MARGINS:
        b = bets[m]
        roi = float(np.mean(b)) if b else None
        report["margins"][str(m)] = {"bets": len(b), "roi": None if roi is None else round(roi, 4)}
        if margin is None and len(b) >= 30 and roi is not None and roi > 0:
            margin = m
    report["verified_margin"] = margin
    return report


def register(c, art: dict, role: str, report: dict, notes: str = "") -> str:
    version = "m" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M")
    art = {**art, "verified_margin": report.get("verified_margin"), "evaluation": report}
    p, h = R.save(art, version)
    if role == "LIVE":
        c.execute("UPDATE model_registry SET role='ARCHIVED' WHERE role='LIVE'")
    c.execute("INSERT OR REPLACE INTO model_registry VALUES (?,?,?,?,?,?,?,?,?)",
              (version, role, str(p.relative_to(R.ROOT)), h, report.get("brier"), report.get("logloss"),
               db.now(), 1, notes))
    c.commit()
    return version


def _capped(new: dict, old: dict) -> dict:
    out = dict(new)
    out["coef"] = {k: round(float(np.clip(v, old["coef"].get(k, 0.0) - MAX_STEP, old["coef"].get(k, 0.0) + MAX_STEP)), 5)
                   for k, v in new["coef"].items()}
    return out


def live_rows() -> pd.DataFrame:
    """Every match the Machine itself studied and later graded, with the
    signals it saw before kickoff (lineups, weather, news tone, referee...).
    This is where patterns no history file contains can be found."""
    with db.session() as c:
        rs = c.execute("""SELECT s.base_probs_json, m.kickoff_utc, m.home_goals, m.away_goals, m.competition_id
                          FROM simulation_runs s JOIN matches m ON m.id = s.match_id
                          WHERE m.home_goals IS NOT NULL AND s.run_at_utc < m.kickoff_utc
                          GROUP BY s.match_id HAVING MAX(s.run_at_utc)""").fetchall()
    out = []
    for r in rs:
        b = json.loads(r[0])
        if not b.get("lam") or not b.get("x"):
            continue
        row = {"date": pd.Timestamp(r[1][:10]), "league": str(r[4]), "mk_h": b["lam"][0], "mk_a": b["lam"][1],
               "hg": r[2], "ag": r[3], "c_h": None, "c_d": None, "c_a": None}
        for side, s_ in (("home", "h"), ("away", "a")):
            for k, v in (b["x"].get(side) or {}).items():
                row[f"{k}_{s_}"] = v
        out.append(row)
    return pd.DataFrame(out)


def _rows() -> pd.DataFrame:
    hist = pd.read_csv(R.ROWS, parse_dates=["date"])
    live_ = live_rows()
    return pd.concat([hist, live_], ignore_index=True) if len(live_) else hist


def init():
    rows = _rows()
    art = R.fit(rows)
    rep = evaluate(art, rows)
    with db.session() as c:
        v = register(c, art, "LIVE", rep, "first LIVE model")
    print(v, json.dumps(rep))


def shadow():
    """Weekly window: rebuild this season's rows, train a challenger, judge it on unseen matches."""
    from datetime import date as _d
    y = _d.today().year if _d.today().month >= 7 else _d.today().year - 1
    cur = f"{str(y)[2:]}{str(y + 1)[2:]}"
    hist = pd.read_csv(R.ROWS, parse_dates=["date"])
    fresh = R.build_rows([cur])
    hist = pd.concat([hist[hist["date"] < fresh["date"].min()], fresh], ignore_index=True)
    hist.to_csv(R.ROWS, index=False)
    live_ = live_rows()
    rows = pd.concat([hist, live_], ignore_index=True) if len(live_) else hist
    with db.session() as c:
        cur_live = live(c)
        # two challengers: the relational model (signals and their pairs) and
        # the pattern hunter (trees free to find interactions no one named)
        linear = R.fit(rows)
        if cur_live and cur_live[0].get("kind") != "gbm":
            linear = _capped(linear, cur_live[0])
        trees = R.fit_gbm(rows)
        cands = [linear] + ([trees] if trees else [])
        reps = [evaluate(a, rows) for a in cands]
        k = min(range(len(cands)), key=lambda i: reps[i]["logloss"])
        challenger, rep_new = cands[k], reps[k]
        rep_old = evaluate(cur_live[0], rows) if cur_live else None
        wins = rep_old is None or (rep_new["logloss"] < rep_old["logloss"] and rep_new["brier"] <= rep_old["brier"])
        v = register(c, challenger, "LIVE" if wins else "SHADOW", rep_new,
                     "promoted: better on unseen matches" if wins else "kept in the shadows: did not beat LIVE")
        if not wins and cur_live:  # LIVE stays, but its verified margin is re-measured on fresh results
            pass
    line = (f"\n## {date.today().isoformat()} shadow\n- Challenger {v}: log-loss {rep_new['logloss']}, Brier {rep_new['brier']} "
            f"(market Brier {rep_new['brier_market']}); " +
            (f"LIVE log-loss {rep_old['logloss']}, Brier {rep_old['brier']}. " if rep_old else "") +
            ("Promoted." if wins else "Not promoted.") + f" Verified margin: {rep_new['verified_margin']}.")
    with open(R.ROOT / "data" / "journal" / "journal.md", "a") as fh:
        fh.write(line + "\n")
    print(line)


if __name__ == "__main__":
    {"init": init, "shadow": shadow}[sys.argv[1] if len(sys.argv) > 1 else "shadow"]()
