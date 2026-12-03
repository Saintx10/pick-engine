"""Bridge to the Jury (machine/jury.js), which decides. This file only fetches
what the jurors look at (results, meetings, rest, team news, prices) and hands
it over; every decision is made in JavaScript."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pandas as pd

JS = Path(__file__).with_name("jury.js")
LAST = 6
_HIST = {"df": None}
SETTLE_IDS = ("double-chance-home-or-draw", "double-chance-draw-or-away", "1x2-home", "1x2-away",
              "over-under-over-1-5", "over-under-over-2-5", "over-under-under-2-5", "over-under-under-3-5",
              "gg-ng-yes", "gg-ng-no")


def history() -> pd.DataFrame:
    if _HIST["df"] is None:
        from .history import load
        _HIST["df"] = load()
    return _HIST["df"]


def use(df: pd.DataFrame) -> None:
    _HIST["df"] = df


def _games(h, team, day, where):
    g = h[h["home"] == team] if where == "home" else h[h["away"] == team] if where == "away" \
        else h[(h["home"] == team) | (h["away"] == team)]
    g = g[g["date"] < day].dropna(subset=["hg", "ag"]).sort_values("date").tail(LAST)
    return [[int(r.hg), int(r.ag)] if r.home == team else [int(r.ag), int(r.hg)] for r in g.itertuples()]


def _meetings(h, home, away, day):
    g = h[(((h["home"] == home) & (h["away"] == away)) | ((h["home"] == away) & (h["away"] == home)))
          & (h["date"] < day) & (h["date"] >= day - pd.Timedelta(days=3 * 365))].dropna(subset=["hg", "ag"])
    g = g.sort_values("date").tail(2)
    return [[int(r.hg), int(r.ag), str(pd.Timestamp(r.date).date())] if r.home == home
            else [int(r.ag), int(r.hg), str(pd.Timestamp(r.date).date())] for r in g.itertuples()]


def facts(d: dict, rows: dict, floor: float) -> dict | None:
    H, A = d["home"].get("fd_name"), d["away"].get("fd_name")
    if not (H and A):
        return None
    h, day = history(), pd.Timestamp(d["kickoff"][:10])
    inj = d.get("injuries") or {}
    reported = bool((inj.get("home") or []) or (inj.get("away") or []))
    return {"home": d["home"]["name"], "away": d["away"]["name"],
            "games": {"hh": _games(h, H, day, "home"), "aa": _games(h, A, day, "away"),
                      "ha": _games(h, H, day, None), "at": _games(h, A, day, None)},
            "meetings": _meetings(h, H, A, day), "quotes": d.get("quotes") or {},
            "rest": d.get("rest_days") or {},
            "out": {"home": len(inj.get("home") or []), "away": len(inj.get("away") or [])} if reported else {},
            "floor": floor,
            "prices": {c: (rows[c].get("min_odds") if c in rows else None) for c in SETTLE_IDS if c in rows}}


def _node(payload):
    node = shutil.which("node")
    if not node:
        raise RuntimeError("the Jury needs node (JavaScript) to sit")
    r = subprocess.run([node, str(JS)], input=json.dumps(payload), capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return json.loads(r.stdout)


def hear(d: dict, rows: dict, floor: float) -> tuple[list[dict], dict | None]:
    """(unanimous verdicts, shortest price first; a hung jury short by one juror, or None)."""
    f = facts(d, rows, floor)
    if f is None:
        return [], None
    out = _node(f)

    def call(v):
        return {**rows[v["id"]], "min_odds": round(float(v["price"]), 2), "odds_seen": v["price"] if v["booked"] else None,
                "priced": v["booked"], "knows": True, "rank": 0.0, "branch": "jury", "jury": v["jury"],
                "verdict": v["verdict"]}
    return [call(v) for v in out["verdicts"]], (call(out["hung"]) if out["hung"] else None)
