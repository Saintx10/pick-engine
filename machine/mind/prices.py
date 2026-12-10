"""The price ledger (11 Dec 2026): the road to 85% at 1.30+.

At its own price the Machine cannot publish anything it rates above 73% at 1.30 or more, so an honest Machine
averages at most about 77% there (blind test, 4,600 matches). The only way above that at 1.30 is a bookmaker
paying 1.30+ for something that truly lands 85%+: being right where the bookmakers are wrong, in the markets
where they are softest (corners, cards, halves, team goals).

That can only be proven, never assumed. So every night, before kickoff, the Machine writes down every
bookmaker price it was offered beside its own chance for the same selection: data/v1/mind/prices/<day>.jsonl.
Once a few weeks have settled, machine/evidence/value_blind.py tests "the bookmakers pay 1.30+ and the Machine
is far surer than their price" on matches that were never used to teach the brain.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "data" / "v1" / "mind" / "prices"


def keep(d: dict, bb: dict, by_id: dict) -> int:
    from .. import labels as LB
    from ..blackbox import live2 as L2
    q = d.get("quotes") or {}
    rows = []
    for mid, v in q.items():
        p, e = (bb.get("chances") or {}).get(mid), by_id.get(mid)
        if p is None or e is None or not v.get("median") or not LB.allowed(e["market"], e["selection"]):
            continue
        rows.append({"id": mid, "book": v["median"], "best": v.get("best"), "books": v.get("books"),
                     "p": round(float(p), 4), "p_win": round(float(L2.win_chance(bb, mid, p)), 4)})
    if not rows:
        return 0
    day = str(d.get("kickoff") or datetime.now().date())[:10]
    DIR.mkdir(parents=True, exist_ok=True)
    rec = {"fixture_id": d.get("fixture_id"), "kickoff": d.get("kickoff"), "home": d["home"]["name"], "away": d["away"]["name"],
           "competition": d.get("competition"), "brain": bb.get("version"), "kept_at": datetime.now().isoformat(timespec="minutes"),
           "prices": rows}
    path = DIR / f"{day}.jsonl"
    seen = set()
    if path.exists():
        seen = {json.loads(x)["fixture_id"] for x in path.read_text().splitlines() if x.strip()}
    if rec["fixture_id"] in seen:
        return 0
    with path.open("a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return len(rows)
