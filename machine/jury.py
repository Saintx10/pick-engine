"""Bridge to the Jury (machine/jury.js), which decides. This file only fetches
what the jurors look at (each club's past games, the table, this fixture at this
ground, rest, team news, prices) and hands it over; every decision is made in
JavaScript."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pandas as pd

JS = Path(__file__).with_name("jury.js")
KEEP = 40                     # each club's last 40 games, anywhere
_HIST = {"df": None, "half": {}}
SETTLE_IDS = ("double-chance-home-or-draw", "double-chance-draw-or-away", "1x2-home", "1x2-away",
              "over-under-over-1-5", "over-under-over-2-5", "over-under-under-2-5", "over-under-under-3-5",
              "gg-ng-yes", "gg-ng-no")


def history() -> pd.DataFrame:
    if _HIST["df"] is None:
        from .history import load
        _HIST["df"] = load()
    return _HIST["df"]


def use(df: pd.DataFrame) -> None:
    _HIST["df"], _HIST["half"] = df, {}


def _num(x):
    return None if pd.isna(x) else int(x)


def _club(h, team, day):
    g = h[((h["home"] == team) | (h["away"] == team)) & (h["date"] < day)].dropna(subset=["hg", "ag"])
    g = g.sort_values("date").tail(KEEP)
    out = []
    for r in g.itertuples():
        home = r.home == team
        hg1, ag1 = _num(getattr(r, "hg1", None)), _num(getattr(r, "ag1", None))
        out.append({"d": str(pd.Timestamp(r.date).date()), "v": "h" if home else "a",
                    "s": int(r.hg if home else r.ag), "c": int(r.ag if home else r.hg),
                    "s1": (hg1 if home else ag1) if hg1 is not None and ag1 is not None else None,
                    "c1": (ag1 if home else hg1) if hg1 is not None and ag1 is not None else None,
                    "o": r.away if home else r.home})
    return out


def _halves(h, league, day):
    """Each club's half of its league table this season (points per game, counted from results)."""
    key = (league, str(day.date()))
    if key not in _HIST["half"]:
        g = h[(h["league"] == league) & (h["date"] < day) & (h["date"] >= day - pd.Timedelta(days=300))].dropna(subset=["hg", "ag"])
        if "season" in g and len(g):
            g = g[g["season"] == g["season"].max()]
        pts, n = {}, {}
        for r in g.itertuples():
            for t, s, c in ((r.home, r.hg, r.ag), (r.away, r.ag, r.hg)):
                pts[t] = pts.get(t, 0) + (3 if s > c else 1 if s == c else 0)
                n[t] = n.get(t, 0) + 1
        order = sorted([t for t in pts if n[t] >= 3], key=lambda t: -pts[t] / n[t])
        _HIST["half"][key] = {t: ("top" if i < len(order) / 2 else "bottom") for i, t in enumerate(order)}
    return _HIST["half"][key]


def _league_of(h, team):
    g = h[(h["home"] == team) | (h["away"] == team)]
    return g.sort_values("date")["league"].iloc[-1] if len(g) else None


def facts(d: dict, rows: dict, floor: float) -> dict | None:
    H, A = d["home"].get("fd_name"), d["away"].get("fd_name")
    if not (H and A):
        return None
    h, day = history(), pd.Timestamp(d["kickoff"][:10])
    half = {}
    for t in (H, A):
        lg = _league_of(h, t)
        if lg:
            half.update(_halves(h, lg, day))
    echo = h[(h["home"] == H) & (h["away"] == A) & (h["date"] < day)
             & (h["date"] >= day - pd.Timedelta(days=5 * 365))].dropna(subset=["hg", "ag"]).sort_values("date").tail(3)
    inj = d.get("injuries") or {}
    reported = bool((inj.get("home") or []) or (inj.get("away") or []))
    return {"home": d["home"]["name"], "away": d["away"]["name"], "fd": {"home": H, "away": A},
            "clubs": {"home": _club(h, H, day), "away": _club(h, A, day)}, "half": half,
            "echo": [[int(r.hg), int(r.ag), str(pd.Timestamp(r.date).date())] for r in echo.itertuples()],
            "quotes": d.get("quotes") or {}, "rest": d.get("rest_days") or {},
            "out": {"home": len(inj.get("home") or []), "away": len(inj.get("away") or [])} if reported else {},
            "floor": floor, "prices": {c: rows[c].get("min_odds") for c in SETTLE_IDS if c in rows}}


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


def notes(d: dict, rows: dict) -> dict:
    """R8: the Jury as a second opinion. Every plain call's twelve votes, deciding nothing."""
    f = facts(d, rows, 1.0)
    if f is None:
        return {}
    f["notes"] = True
    return _node(f)
