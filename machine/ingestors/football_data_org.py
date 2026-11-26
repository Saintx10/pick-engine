"""football-data.org v4 (free tier, 10 calls a minute): schedules, tables and,
importantly, the referee for each match."""
from __future__ import annotations

import os

from .. import db
from . import isolated
from .http import get

BASE = "https://api.football-data.org/v4"


@isolated
def matches(date_from: str, date_to: str) -> list[dict]:
    key = os.environ.get("FOOTBALL_DATA_ORG_KEY")
    if not key:
        print("[football-data.org] no FOOTBALL_DATA_ORG_KEY yet: skipped")
        return []
    body, _ = get(f"{BASE}/matches?dateFrom={date_from}&dateTo={date_to}", headers={"X-Auth-Token": key})
    with db.session() as c:
        db.spend(c, "football_data_org")
        db.archive(c, "football_data_org", f"matches {date_from}..{date_to}", body)
    out = []
    for m in body.get("matches", []):
        refs = [r["name"] for r in m.get("referees", []) if r.get("type") in (None, "REFEREE")]
        out.append({"home": m["homeTeam"]["name"], "away": m["awayTeam"]["name"], "kickoff": m["utcDate"],
                    "competition": m["competition"]["name"], "referee": refs[0] if refs else None,
                    "status": m["status"]})
    return out
