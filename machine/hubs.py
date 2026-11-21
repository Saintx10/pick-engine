"""Weekly refresh of the current coaches for the Clubs tab (Liverpool,
Barcelona, and Messi's Inter Miami and Argentina). Squads come live from
ESPN inside the hub program; only coaches need API-Football (4 requests a
week)."""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "app" / "hubs" / "coaches.json"
TEAMS = {"liverpool": [(40, "Liverpool")], "barcelona": [(529, "Barcelona")],
         "messi": [(9568, "Inter Miami"), (26, "Argentina")]}
REFRESH_DAYS = 7


def current_coach(rows: list, team_id: int) -> dict | None:
    best = None
    for c in rows:
        for job in c.get("career") or []:
            if job.get("team", {}).get("id") == team_id and job.get("end") is None:
                start = job.get("start") or "1900-01-01"
                if best is None or start > best[0]:
                    name = " ".join(x for x in (c.get("firstname"), c.get("lastname")) if x) or c.get("name")
                    best = (start, name)
    return {"name": best[1], "since": best[0]} if best else None


def refresh(api, force: bool = False) -> bool:
    if OUT.exists() and not force:
        age = (date.today() - date.fromisoformat(json.loads(OUT.read_text()).get("updated", "1900-01-01"))).days
        if age < REFRESH_DAYS:
            return False
    out = {"updated": date.today().isoformat()}
    for hub, teams in TEAMS.items():
        out[hub] = []
        for tid, label in teams:
            if api.remaining <= 2:
                return False
            try:
                c = current_coach(api.get("coachs", team=tid), tid)
            except Exception as exc:
                print("coach", label, exc)
                c = None
            if c:
                out[hub].append({**c, "team": label})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1))
    return True
