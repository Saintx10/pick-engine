"""Bisi: maintenance. Every night she asks every free source the Machine depends on whether it is answering, and
writes down which are up and which backup stood in (data/v1/feeds/health.json, shown on the admin screen).

    python -m machine.crew.bisi
"""
from __future__ import annotations

import json
import urllib.request
from datetime import date, datetime, timezone

from . import ROOT

UA = {"User-Agent": "Mozilla/5.0 (Blackbox)"}
D = date.today().strftime("%Y%m%d")
SOURCES = {   # name: (address, what it is for, its backup)
    "ESPN": (f"https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard?dates={D}", "fixtures, results, live", "ESPN second address"),
    "ESPN second address": (f"https://site.web.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard?dates={D}", "backup", "LiveScore"),
    "LiveScore": (f"https://prod-public-api.livescore.com/v1/api/app/date/soccer/{D}/0", "live backup", None),
    "SportyBet": ("https://www.sportybet.com/api/ng/factsCenter/pcUpcomingEvents?sportId=sr%3Asport%3A1&marketId=1&pageSize=1&pageNum=1&option=1", "prices (every market)", "BetKing"),
    "BetKing": ("https://sportsapicdn-mobile.betking.com/api/feeds/prematch/mostpopularsports/en/1/500/48", "prices (main markets)", "ESPN odds, football-data"),
    "football-data": ("https://www.football-data.co.uk/fixtures.csv", "prices, history", None),
    "Fantasy Premier League": ("https://fantasy.premierleague.com/api/bootstrap-static/", "team news", None),
    "Wikipedia": ("https://en.wikipedia.org/api/rest_v1/page/summary/Premier_League", "managers, grounds", None),
}


def ask(url: str) -> tuple[bool, str]:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
            return r.status == 200, f"{len(r.read()) // 1024} KB"
    except Exception as exc:
        return False, repr(exc)[:80]


def health() -> dict:
    rep = {"at": datetime.now(timezone.utc).isoformat(timespec="minutes"), "sources": {}}
    for name, (url, use, backup) in SOURCES.items():
        ok, note = ask(url)
        rep["sources"][name] = {"ok": ok, "for": use, "note": note, "backup": backup}
    (ROOT / "data/v1/feeds/health.json").write_text(json.dumps(rep, indent=1))
    down = [k for k, v in rep["sources"].items() if not v["ok"]]
    print("BISI:", "every source answered" if not down else "down: " + ", ".join(down))
    return rep


if __name__ == "__main__":
    health()
