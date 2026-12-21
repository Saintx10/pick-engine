"""app/brain.json: what the brain did, for every user's CORE screen.

Public by design (the repository and the app are public): only counts, chances and dates. No ids beyond the
night's own fixtures, no secrets, no internals the Sentinel keeps private.

    run      tonight's work: fixtures studied, matches read, futures played, picks published
    nights   the last 14 graded nights: picks and how many landed

    python -m machine.showcase
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
PICKS, APP = ROOT / "data" / "picks", ROOT / "app"
TZ = ZoneInfo("Africa/Lagos")


def _j(p: Path, default=None):
    try:
        return json.loads(p.read_text())
    except Exception:
        return default


def nights(k: int = 14) -> list[dict]:
    out = []
    for f in sorted(PICKS.glob("20??-??-??.json"))[::-1]:
        doc = _j(f, {}) or {}
        res = [r["pick"].get("result") for r in doc.get("fixtures") or [] if r.get("pick")]
        done = [x for x in res if x in ("win", "lose")]
        if done:
            out.append({"day": f.stem, "picks": len(done), "landed": done.count("win")})
        if len(out) >= k:
            break
    return out[::-1]


def run_stats() -> dict:
    b = _j(APP / "latest.json", {}) or {}
    fx = b.get("fixtures") or []
    return {"date": b.get("date"), "at": b.get("generated_at"), "studied": b.get("studied") or len(fx) + len(b.get("irrelevant") or []),
            "read": len(fx) + len(b.get("irrelevant") or []), "picks": sum(1 for r in fx if r.get("market") or r.get("pick")),
            "futures_each": 60000, "scenarios": 12}


def build() -> dict:
    doc = {"made": datetime.now(TZ).isoformat(timespec="minutes"), "run": run_stats(), "nights": nights()}
    (APP / "brain.json").write_text(json.dumps(doc, indent=1))
    return doc


if __name__ == "__main__":
    d = build()
    print(f"brain.json: {len(d['nights'])} nights")
