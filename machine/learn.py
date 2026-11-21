"""The Machine learns from its graded ledger.

  1. Record:      wins vs expected wins, profit at the minimum odds
  2. Humility:    a losing run worse than bad luck raises the bar;
                  recovery lowers it back toward the starting values
  3. Research bar: once enough picks exist, move the S bar toward the level
                  where picks actually pay
  4. Ghost picks:  if rejected near-misses keep winning, the bar is too strict
  5. Licences:     probation markets graduate after proving calibration
  6. Champion vs challenger: the challenger brain (weights nudged toward
                  the parameters that called results right) runs in the
                  shadows; it takes over only after beating the champion
  Every change is written to data/journal/journal.md with its reason.

    python -m machine.learn
"""
from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from .config import GATES, TIMEZONE, WEIGHTS

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "data" / "state"
JOURNAL = ROOT / "data" / "journal"
GRAVITY = 0.10          # pull back toward your starting weights
LEARNING_RATE = 0.6
PROMOTE_AFTER = 40      # graded fixtures before a challenger can take over


def _brain() -> dict:
    p = STATE / "brain.json"
    return json.loads(p.read_text()) if p.exists() else {
        "weights": dict(WEIGHTS), "gates": dict(GATES), "performance_shrink": None,
        "version": 0, "licences": {}}


def _save(name: str, brain: dict):
    STATE.mkdir(parents=True, exist_ok=True)
    (STATE / name).write_text(json.dumps(brain, indent=1))


def _log(lines: list[str]):
    if not lines:
        return
    JOURNAL.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(ZoneInfo(TIMEZONE)).strftime("%Y-%m-%d %H:%M")
    with open(JOURNAL / "journal.md", "a") as fh:
        fh.write(f"\n## {stamp}\n" + "\n".join(f"- {l}" for l in lines) + "\n")


def record(df: pd.DataFrame) -> dict:
    d = df[df["result"] != "push"]
    if d.empty:
        return {"graded": 0}
    clv = pd.to_numeric(d["clv"], errors="coerce").dropna() if "clv" in d else pd.Series(dtype=float)
    won = (d["result"] == "win").astype(float)
    odds = d["min_odds"].astype(float).fillna(1 / d["p"].astype(float))
    pnl = np.where(won == 1, odds - 1, -1.0)
    exp = d["p"].astype(float)
    z = (won.sum() - exp.sum()) / math.sqrt(max((exp * (1 - exp)).sum(), 1e-9))
    return {"graded": int(len(d)), "wins": int(won.sum()), "expected_wins": round(float(exp.sum()), 1),
            "luck_z": round(float(z), 2), "units": round(float(pnl.sum()), 2),
            "roi": round(float(pnl.mean()), 4),
            "clv_n": int(len(clv)), "clv": round(float(clv.mean()), 4) if len(clv) else None,
            "clv_positive": round(float((clv > 0).mean()), 3) if len(clv) else None}


def quality(r: dict) -> float | None:
    """One number for 'is this working': closing line value when there is
    enough of it (fast and low-noise), otherwise ROI scaled down."""
    if r.get("clv_n", 0) >= 15:
        return r["clv"]
    if r.get("graded", 0) >= 25:
        return r["roi"] * 0.3
    return None


def learn():
    ledger = JOURNAL / "ledger.csv"
    if not ledger.exists():
        print("Nothing graded yet")
        return
    df = pd.read_csv(ledger)
    for col in ("league_code", "market", "clv", "corner"):  # older ledgers
        if col not in df:
            df[col] = np.nan
    brain = _brain()
    g, start = brain["gates"], GATES
    notes = []
    champ = df[df["brain"] == "champion"]
    picks = champ[champ["kind"] == "pick"]
    rec = record(picks)

    # 2. humility mode on the last 25 picks
    recent = record(picks.tail(25))
    if recent.get("clv_n", 0) >= 20 and recent["clv"] < -0.02:
        new = min(round(g["min_edge"] + 0.01, 3), 0.08)
        if new != g["min_edge"]:
            notes.append(f"Humility mode: the market moved against the last {recent['clv_n']} picks "
                         f"(average {recent['clv']:+.1%}). Edge bar {g['min_edge']:.0%} -> {new:.0%}")
            g["min_edge"] = new
    elif recent.get("graded", 0) >= 15:
        if recent["luck_z"] < -2:
            new = min(round(g["min_edge"] + 0.01, 3), 0.08)
            if new != g["min_edge"]:
                notes.append(f"Humility mode: last {recent['graded']} picks won {recent['wins']} vs "
                             f"{recent['expected_wins']} expected (z={recent['luck_z']}). Edge bar {g['min_edge']:.0%} -> {new:.0%}")
                g["min_edge"] = new
        elif recent["luck_z"] > 0 and g["min_edge"] > start["min_edge"]:
            new = round(max(start["min_edge"], g["min_edge"] - 0.005), 3)
            notes.append(f"Recovered (z={recent['luck_z']}): edge bar eased to {new:.1%}")
            g["min_edge"] = new

    # 3 + 4. research bar from realised results and ghost picks
    if len(picks) >= 60:
        b = picks.assign(bucket=(picks["research_score"] // 5) * 5)
        by = b.groupby("bucket").apply(lambda x: record(x)["roi"] if len(x) >= 10 else np.nan).dropna()
        paying = by[by > 0]
        if len(paying):
            target = float(paying.index.min())
            step = np.sign(target - g["min_research_score"]) * 2
            if step:
                notes.append(f"Picks start paying from research score {target:.0f}: bar "
                             f"{g['min_research_score']:.0f} -> {g['min_research_score'] + step:.0f}")
                g["min_research_score"] = float(np.clip(g["min_research_score"] + step, 55, 90))
    near = champ[champ["kind"].isin(["nobet_nearest", "lean"])].tail(60)
    nr = record(near)
    if nr.get("graded", 0) >= 40 and nr["roi"] > 0.05 and nr["roi"] > rec.get("roi", -1):
        new = max(55.0, g["min_research_score"] - 1)
        notes.append(f"Leans below the bar returned {nr['roi']:.0%} over {nr['graded']}: "
                     f"too cautious, research bar -> {new:.0f}")
        g["min_research_score"] = new

    # 5. market licences
    ghosts = champ[champ["kind"].isin(["ghost", "nobet_nearest", "lean"]) & (champ["licence"] == "probation")]
    for market, x in ghosts.groupby("market"):
        r = record(x)
        if r.get("graded", 0) >= 40 and abs(r["wins"] / max(r["expected_wins"], 1) - 1) < 0.15 and r["roi"] >= 0:
            if brain["licences"].get(market) != "licensed":
                brain["licences"][market] = "licensed"
                notes.append(f"Licence granted: '{market}' after {r['graded']} practice predictions "
                             f"({r['wins']} won vs {r['expected_wins']} expected)")

    # 6. champion vs challenger
    challenger_path = STATE / "challenger.json"
    if challenger_path.exists():
        ch = json.loads(challenger_path.read_text())
        since = ch.get("born", "1900-01-01")
        a = picks[picks["date"] >= since]
        cp = df[(df["brain"] == "challenger") & (df["kind"] == "pick") & (df["date"] >= since)]
        ra, rb = record(a), record(cp)
        n_days = df[df["date"] >= since]["date"].nunique()
        qa, qb = quality(ra), quality(rb)
        if qa is not None and qb is not None and n_days >= 14:
            if qb > qa + 0.01:
                ch["version"] = brain["version"] + 1
                ch["gates"], ch["licences"] = g, brain["licences"]
                brain = ch
                notes.append(f"Challenger promoted to champion (v{ch['version']}): score {qb:+.1%} vs "
                             f"{qa:+.1%}. New weights: " + ", ".join(f"{k} {v:.0%}" for k, v in ch['weights'].items()))
            else:
                notes.append(f"Challenger retired: score {qb:+.1%} did not beat the champion's {qa:+.1%}")
            challenger_path.unlink()
    if not challenger_path.exists() and len(picks) + len(near) >= 20:
        brain_w = brain["weights"]
        credit = {k: 0.0 for k in brain_w}
        for r in pd.concat([picks, near]).tail(150).itertuples():
            outcome = (1.0 if r.result == "win" else 0.0) - float(r.p)
            for name, share in json.loads(r.drivers):
                if name in credit:
                    credit[name] += share * outcome
        raw = {k: brain_w[k] * math.exp(LEARNING_RATE * credit[k] / 10) for k in brain_w}
        s = sum(raw.values())
        new_w = {k: (1 - GRAVITY) * raw[k] / s + GRAVITY * WEIGHTS[k] for k in raw}
        challenger = {**brain, "weights": {k: round(v, 4) for k, v in new_w.items()},
                      "born": datetime.now(ZoneInfo(TIMEZONE)).date().isoformat()}
        _save("challenger.json", challenger)
        notes.append("New challenger running in the shadows: " +
                     ", ".join(f"{k} {brain_w[k]:.0%}->{new_w[k]:.0%}" for k in brain_w if abs(new_w[k] - brain_w[k]) >= 0.005))

    # focus: lean into the leagues and markets the Machine actually beats
    played = champ[champ["kind"].isin(["pick", "lean"])]
    focus = {"league": {}, "market": {}}
    old_focus = brain.get("focus", {"league": {}, "market": {}})
    for dim, col in (("league", "league_code"), ("market", "market")):
        for key, x in played.assign(**{col: played[col].fillna("EUR")}).groupby(col):
            r = record(x)
            q = quality(r)
            if q is None:
                continue
            n = r["clv_n"] if r.get("clv_n", 0) >= 15 else r["graded"]
            mult = float(np.clip(1 + 3 * q * n / (n + 30), 0.7, 1.3))
            focus[dim][str(key)] = round(mult, 3)
            before = old_focus.get(dim, {}).get(str(key), 1.0)
            if abs(mult - before) >= 0.1:
                notes.append(f"Focus on {dim} '{key}': {before:.2f} -> {mult:.2f} "
                             f"({r['graded']} picks, quality {q:+.1%})")
    brain["focus"] = focus
    brain["gates"] = g
    _save("brain.json", brain)
    # public summary for the app: results only, the brain stays private
    summary = {"record": rec, "recent": recent, "leans": nr, "all_picks": record(champ[champ["kind"].isin(["pick", "lean"])]), "brain_version": brain.get("version", 0),
               "updated": datetime.now(ZoneInfo(TIMEZONE)).isoformat(timespec="minutes")}
    (JOURNAL / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    if JOURNAL == ROOT / "data" / "journal":  # never from tests
        (ROOT / "app" / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    _log(notes)
    print(json.dumps(rec), *notes, sep="\n")


if __name__ == "__main__":
    learn()
