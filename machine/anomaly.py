"""Heuristic pattern recognition: each team's routine, and what breaks it.

The Machine keeps a picture of every team's normal life (how it usually
scores, concedes, rests and lines up) and notices deviations that a plain
model misses. Every anomaly is logged with the pick so the weekly dream can
measure which ones actually predicted anything. Until an anomaly has proved
itself it has NO influence on the pick: noticing is not believing.

Anomalies that are striking but outside the day's mission become "calls"
(Finch's payphone): app/calls.json.
"""
from __future__ import annotations

import math


def _side(d: dict, side: str) -> dict:
    out = {}
    f = (d.get("form") or {}).get(side) or {}
    if f.get("n", 0) >= 4:
        n = f["n"]
        out["gf_rate"], out["ga_rate"] = f["gf"] / n, f["ga"] / n
        rec = f.get("record", "")
        out["streak"] = len(rec) - len(rec.lstrip(rec[0])) if rec else 0
        out["streak_kind"] = rec[0] if rec else None
    rest = (d.get("rest_days") or {}).get(side)
    if rest is not None:
        out["rest"] = rest
    lu = (d.get("lineup") or {}).get(side) or {}
    if lu.get("known"):
        out["xi_loss"] = round(lu.get("importance_out", 0.0), 3)
    inj = (d.get("injuries") or {}).get(side) or []
    out["absent"] = sum(1 for x in inj if x.get("type") == "Missing Fixture" and x.get("reason") != "Off the roster")
    return out


def scan(d: dict) -> dict:
    """Return {"home": {...}, "away": {...}, "gap": ..., "flags": [(weight, text)]}."""
    a = {"home": _side(d, "home"), "away": _side(d, "away")}
    flags = []
    for side in ("home", "away"):
        x, name = a[side], d[side]["name"]
        if x.get("streak", 0) >= 4:
            kind = {"W": "won", "L": "lost", "D": "drawn"}.get(x["streak_kind"], "")
            flags.append((x["streak"], f"{name} have {kind} {x['streak']} in a row"))
        if x.get("ga_rate", 0) >= 2.4:
            flags.append((x["ga_rate"], f"{name} conceding {x['ga_rate']:.1f} a game lately"))
        if x.get("gf_rate", 9) <= 0.4:
            flags.append((2.5, f"{name} have stopped scoring"))
        if x.get("rest") is not None and x["rest"] <= 3:
            flags.append((2.0, f"{name} on {x['rest']} days' rest"))
        if x.get("xi_loss", 0) >= 0.2:
            flags.append((3.0, f"{name} without key starters"))
        if x.get("absent", 0) >= 8:
            flags.append((x["absent"] / 2, f"{name} missing {x['absent']} players"))
    rh, ra = a["home"].get("rest"), a["away"].get("rest")
    if rh is not None and ra is not None and abs(rh - ra) >= 3:
        fresher = d["home"]["name"] if rh > ra else d["away"]["name"]
        flags.append((2.0, f"{fresher} {abs(rh - ra)} days fresher"))
    base, mkt = d.get("base"), d.get("anchored")
    if base and mkt:
        gap = math.log((base.lam_h + 0.3) / (mkt.lam_h + 0.3)) - math.log((base.lam_a + 0.3) / (mkt.lam_a + 0.3))
        a["gap"] = round(gap, 3)
        if abs(gap) >= 0.35:
            who = d["home"]["name"] if gap > 0 else d["away"]["name"]
            flags.append((abs(gap) * 8, f"Bookmakers far colder on {who} than the Machine"))
    a["flags"] = sorted(flags, key=lambda f: -f[0])
    return a


def calls(dossiers: list[dict], decisions: list[dict], day: str) -> list[dict]:
    """Irrelevant: what the Machine noticed that it wasn't asked about."""
    out = []
    for d, r in zip(dossiers, decisions):
        an = d.get("anomalies") or {}
        for w, text in (an.get("flags") or [])[:1]:
            if w >= 3:
                out.append({"kickoff": d["kickoff"], "match": f"{d['home']['name']} v {d['away']['name']}",
                            "signal": text, "fixture_id": d["fixture_id"]})
    out.sort(key=lambda c: c["kickoff"])
    return out[:8]
