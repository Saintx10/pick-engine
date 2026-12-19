"""Referees from ESPN's public match summaries (free, no key; 19 Dec 2026 in place of football-data.org's keyed API).
Same answer shape as before: [{"home", "away", "kickoff", "referee"}]."""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from . import isolated

ROOT = Path(__file__).resolve().parents[2]


@isolated
def matches(date_from: str, date_to: str) -> list[dict]:
    from .. import espnodds
    from ..freefeed import FreeFeed
    out, d, end = [], date.fromisoformat(date_from), date.fromisoformat(date_to)
    while d <= end:
        api = FreeFeed(d.isoformat())
        for f in api.fixtures(d.isoformat()):
            e = f.get("_espn") or {}
            if not e.get("id") or f["fixture"]["status"]["short"] != "NS":
                continue
            p = api.cache / f"summary_{e['id']}.json"
            try:
                doc = json.loads(p.read_text()) if p.exists() else espnodds.summary(e["slug"], e["id"])
                p.write_text(json.dumps({"gameInfo": doc.get("gameInfo") or {}}))
            except Exception:
                continue
            refs = [o.get("displayName") for o in (doc.get("gameInfo") or {}).get("officials") or []
                    if "referee" in str((o.get("position") or {}).get("name", "referee")).lower()]
            out.append({"home": f["teams"]["home"]["name"], "away": f["teams"]["away"]["name"],
                        "kickoff": f["fixture"]["date"], "referee": refs[0] if refs else None})
        d += timedelta(days=1)
    return out
