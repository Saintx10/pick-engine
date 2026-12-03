"""Every call Vigil published, in one log: what it said, when, at what price, how it ended.

    product      Machine | The One | The Number (a leg) ; slips are kept whole in slips()
    stated       p_base (the Machine's central chance) and p_worst (the chance it claimed
                 even against the adversary's line-ups)
    price        odds_seen when a bookmaker priced it (match result only), else min_odds
                 (the least the call is worth by its own chance)
    result       win | lose | void (push, or the pick was withdrawn before kickoff)

Built from the day files the Machine wrote at the time (data/picks, data/v1/slips),
never rewritten afterwards. Days before the V1 rebuild are left out.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PICKS = ROOT / "data" / "picks"
SLIPS = ROOT / "data" / "v1" / "slips"
DOSSIERS = ROOT / "data" / "dossiers"
LOG = ROOT / "data" / "v1" / "calls_log.jsonl"
FIRST_DAY = "2026-11-28"          # V1: everything learned from raw data
RESULT = {"win": 1.0, "lose": 0.0, "loss": 0.0, "half-win": 0.75, "half-lose": 0.25}


def _doc(day: str) -> dict | None:
    p = PICKS / f"{day}.json"
    return json.loads(p.read_text()) if p.exists() else None


def _morning(d: dict) -> dict | None:
    """The match-result prices the Machine saw in the morning, margin removed."""
    q = d.get("quotes") or {}
    nv = [(q.get(k) or {}).get("novig") for k in ("1x2-home", "1x2-draw", "1x2-away")]
    if not all(nv):
        return None
    s = sum(nv)
    return {"h": nv[0] / s, "d": nv[1] / s, "a": nv[2] / s}


def _fd_names(day: str) -> dict:
    """fixture_id -> ((fd league code, fd home, fd away), morning prices) from the morning dossiers."""
    out = {}
    p = DOSSIERS / f"{day}.json"
    if p.exists():
        try:
            for d in json.loads(p.read_text()):
                out[d["fixture_id"]] = ((d.get("league_code"), d["home"].get("fd_name"), d["away"].get("fd_name")),
                                        _morning(d))
        except Exception:
            pass
    return out


def _call(product: str, day: str, doc: dict, r: dict, c: dict, extra: dict | None = None) -> dict:
    from .rules import version_on
    res = c.get("result")
    if c.get("withdrawn"):
        res = "void"
    return {"product": product, "day": day, "rules": version_on(day),   # the day decides: a re-run never relabels a day
            "model": doc.get("model_version"), "published_at": r.get("published_at") or doc.get("generated_at"),
            "fixture_id": r["fixture_id"], "competition": r.get("competition"), "league_id": r.get("league_id"),
            "home": r["home"], "away": r["away"], "kickoff": r["kickoff"], "final_score": r.get("final_score"),
            "id": c.get("id"), "market": c.get("market"), "selection": c.get("selection"),
            "p_base": c.get("p_base"), "p_worst": c.get("p_worst"), "normal": c.get("normal"),
            "odds": c.get("odds_seen") if c.get("priced") and c.get("odds_seen") else c.get("min_odds"),
            "priced": bool(c.get("priced")), "result": res, "y": RESULT.get(res),
            "p_t60": (c.get("teamsheet_check") or {}).get("p_base_t60"),
            "confirmed_xi": (c.get("teamsheet_check") or {}).get("confirmed_xi"), **(extra or {})}


def _find(doc: dict, fixture_id, cid) -> tuple[dict | None, dict | None]:
    r = next((r for r in doc.get("fixtures", []) if r["fixture_id"] == fixture_id), None)
    if not r:
        return None, None
    c = next((c for c in [r.get("pick")] + list(r.get("options") or []) if c and c.get("id") == cid), None)
    return r, c


def build() -> list[dict]:
    rows = []
    days = sorted(p.stem for p in PICKS.glob("*.json") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", p.stem) and p.stem >= FIRST_DAY)
    ledger = {}
    try:
        ledger = {x["date"]: x for x in json.loads((ROOT / "data" / "v1" / "finch_ledger.json").read_text())}
    except Exception:
        pass
    for day in days:
        doc = _doc(day)
        if not doc or doc.get("architecture") != "v1":
            continue
        fd = _fd_names(day)
        add = lambda row: rows.append({**row, "fd": (fd.get(row["fixture_id"]) or (None, None))[0],
                                       "morning": (fd.get(row["fixture_id"]) or (None, None))[1]})
        for r in doc.get("fixtures", []):
            if r.get("classification") == "RELEVANT" and r.get("pick"):
                add(_call("Machine", day, doc, r, r["pick"]))
        for r in doc.get("fixtures", []):      # the control group: its leans where it stayed silent
            if r.get("classification") != "RELEVANT" and r.get("lean"):
                g = next((o for o in r.get("options") or [] if o.get("id") == r["lean"]["id"]), {})
                add(_call("Lean", day, doc, r, {**r["lean"], "result": g.get("result")}))
        one = doc.get("the_one")
        if one:
            r, c = _find(doc, one["fixture_id"], one["id"])
            if r and c:
                add(_call("The One", day, doc, r, {**c, "result": c.get("result") or (ledger.get(day) or {}).get("result")}))
        sp = SLIPS / f"number-{day}.json"
        if sp.exists():
            s = json.loads(sp.read_text())
            for k, leg in enumerate(s.get("legs") or []):
                r, c = _find(doc, leg["fixture_id"], leg["id"])
                if r and c:
                    add(_call("The Number", day, doc, r, c, {"slip": day, "leg": k}))
    LOG.write_text("\n".join(json.dumps(x, default=str) for x in rows) + ("\n" if rows else ""))
    return rows


def slips() -> list[dict]:
    """Each day's Number as one bet: its legs' stated chances and whether it landed."""
    out = []
    for sp in sorted(SLIPS.glob("number-*.json")):
        s = json.loads(sp.read_text())
        day = s.get("date")
        doc = _doc(day) if day else None
        if not doc or not s.get("legs"):
            continue
        legs = []
        for leg in s["legs"]:
            r, c = _find(doc, leg["fixture_id"], leg["id"])
            legs.append({"p_base": (c or {}).get("p_base") or leg.get("p_base"), "p_worst": leg.get("p_worst"),
                         "result": (c or {}).get("result"), "fixture_id": leg["fixture_id"], "id": leg["id"]})
        out.append({"day": day, "number": s.get("number"), "legs": legs})
    return out


def load() -> list[dict]:
    if not LOG.exists():
        return build()
    return [json.loads(x) for x in LOG.read_text().splitlines() if x.strip()]
