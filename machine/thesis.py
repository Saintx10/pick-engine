"""Thesis check: about an hour before kickoff, read the confirmed lineups,
treat regular starters who were left out as absences, re-run the research
for that fixture and decide whether the morning pick still stands.

    python -m machine.thesis
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from . import parameters as P
from .apifootball import ApiFootball, BudgetExceeded
from .config import COMPETITIONS, TIMEZONE
from .daily import catalog_for, load_dossiers, load_state
from .decide import evaluate as evaluate_fixture
from .history import load
from .models import fit_league

ROOT = Path(__file__).resolve().parents[1]
TZ = ZoneInfo(TIMEZONE)
WINDOW = timedelta(minutes=100)


def starters(lineups: list, team_id: int) -> list[dict] | None:
    for block in lineups:
        if block["team"]["id"] == team_id:
            return [p["player"] for p in block.get("startXI", [])]
    return None


def check(day: str | None = None, now: datetime | None = None) -> int:
    now = now or datetime.now(TZ)
    day = day or now.date().isoformat()
    path = ROOT / "data" / "picks" / f"{day}.json"
    if not path.exists():
        return 0
    doc = json.loads(path.read_text())
    due = [f for f in doc["fixtures"] if f["verdict"] == "PICK" and "thesis_check" not in f
           and now < datetime.fromisoformat(f["kickoff"]) <= now + WINDOW]
    if not due:
        return 0
    api = ApiFootball(day=day)
    history = load()
    models = {}
    dossiers = {d["fixture_id"]: d for d in load_dossiers(day)}
    state = load_state()
    done = 0
    for f in due:
        d = dossiers.get(f["fixture_id"])
        if not d:
            continue
        try:
            lu = api.get("fixtures/lineups", fixture=f["fixture_id"])
        except BudgetExceeded:
            break
        if not lu:
            continue  # not announced yet; the next hourly run tries again
        changes = []
        for side in ("home", "away"):
            today_xi = starters(lu, d[side]["id"]) or []
            last_id = (d.get("form", {}).get(side) or {}).get("last_fixture_id")
            if not last_id or not today_xi:
                continue
            try:
                prev_xi = starters(api.get("fixtures/lineups", fixture=last_id), d[side]["id"]) or []
            except BudgetExceeded:
                prev_xi = []
            today_ids = {p["id"] for p in today_xi}
            dropped = [p for p in prev_xi if p["id"] not in today_ids]
            for p in dropped:
                d["injuries"].setdefault(side, []).append(
                    {"name": p["name"], "type": "Missing Fixture", "reason": "not in starting XI",
                     "importance": 0.35})
            if dropped:
                changes.append(f"{d[side]['name']}: {len(dropped)} change(s) from last match "
                               f"({', '.join(p['name'] for p in dropped[:4])})")
        d["lineups_confirmed"] = True
        code = COMPETITIONS.get(d["competition"]["id"], (None, None, None))[2]
        if code:
            models.setdefault(code, fit_league(history, code, pd.Timestamp(day)))
            d["league_model"] = models[code]
        results = {n: (fn(d, state.get("performance_shrink")) if n == "performance" else fn(d))
                   for n, fn in P.ALL.items()}
        new = evaluate_fixture(d, results, catalog_for(state), state["weights"], state["gates"])
        old_id = f["pick"]["id"]
        same = new.get("pick", {}).get("id") == old_id if new["verdict"] == "PICK" else False
        # how does the original selection look now?
        cand = next((c for c in [new.get("pick"), new.get("nearest")] if c and c["id"] == old_id), None)
        if same:
            status, note = "CONFIRMED", "Lineups confirm the pick"
        elif cand and cand["edge"] > 0:
            status, note = "WEAKENED", f"Edge fell to {cand['edge']:.1%}: still playable at the minimum odds"
        elif new.get("verdict") == "PICK":
            # always-pick mode: switch to the best selection given the lineups
            f["original_pick"] = f["pick"]
            f["pick"], f["tier"] = new["pick"], new.get("tier")
            f["research_score"] = new["research_score"]
            status = "SWITCHED"
            note = (f"Lineups broke the original pick ({f['original_pick']['market']}: "
                    f"{f['original_pick']['selection']}). New pick: {new['pick']['market']}: {new['pick']['selection']}")
        else:
            status, note = "BROKEN", "Lineups broke the pick: skip it"
        f["thesis_check"] = {"status": status, "note": note, "lineup_changes": changes,
                             "checked_at": now.isoformat(timespec="minutes"),
                             "research_score_now": new["research_score"]}
        done += 1
    path.write_text(json.dumps(doc, indent=1))
    (ROOT / "data" / "picks" / "latest.json").write_text(json.dumps(doc, indent=1))
    (ROOT / "app" / "latest.json").write_text(json.dumps(doc, indent=1))
    return done


if __name__ == "__main__":
    print("thesis checks:", check())
