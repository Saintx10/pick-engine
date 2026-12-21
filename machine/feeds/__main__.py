"""python -m machine.feeds update: refresh every feed and record how each one is doing.

The Machine watches its own feeds: data/v1/feeds/status.json holds, for each feed, when it
last delivered, what it delivered and whether that's fresh (green), late (yellow) or dark
(red). The app shows it on the BRAIN tab.
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATUS = ROOT / "data" / "v1" / "feeds" / "status.json"
# how old a feed may get before it is yellow, then red (days)
LIMITS = {"results": (2, 5), "cups": (4, 10), "managers": (3, 8), "wiki": (1, 3)}
NAMES = {"results": "League results", "cups": "Cup and European results", "managers": "Managers",
         "injuries": "Injuries and suspensions (Premier League)", "referees": "Referees", "line-ups": "Line-ups",
         "wiki": "Wikipedia (managers, squads, grounds)"}


def load() -> dict:
    try:
        return json.loads(STATUS.read_text())
    except Exception:
        return {}


def record(feed: str, ok: bool, detail: str, latest: str | None = None) -> None:
    s = load()
    e = s.get(feed, {})
    now = datetime.now(timezone.utc).isoformat(timespec="minutes")
    e.update(checked=now, detail=detail)
    if ok:
        e["delivered"] = now
    if latest:
        e["latest"] = latest
    s[feed] = e
    STATUS.parent.mkdir(parents=True, exist_ok=True)
    STATUS.write_text(json.dumps(s, indent=1))


def board() -> list[dict]:
    """Every feed with its light: green (fresh), yellow (late), red (dark or never delivered)."""
    s, out, today = load(), [], date.today()
    for feed, (warn, dark) in LIMITS.items():
        e = s.get(feed, {})
        when = e.get("latest") or (e.get("delivered") or "")[:10]
        age = (today - date.fromisoformat(when[:10])).days if when else None
        light = "red" if age is None or age > dark else "yellow" if age > warn else "green"
        out.append({"feed": feed, "name": NAMES[feed], "light": light, "latest": when or None,
                    "detail": e.get("detail"), "checked": e.get("checked")})
    return out


def update() -> None:
    """Last night's league and cup results from ESPN (machine/cortex/results.py)."""
    import pandas as pd
    from ..cortex import results
    got = results.update()
    for feed, f in (("results", "league_rows_live.csv.gz"), ("cups", "cup_rows_live.csv.gz")):
        try:
            d = pd.read_csv(ROOT / "data" / "v1" / f)
            record(feed, True, f"{len(d):,} matches from ESPN this season, {got.get(f, 0)} new last night", str(d.date.max())[:10])
        except Exception as exc:
            record(feed, False, f"failed: {repr(exc)[:100]}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["update"]:
        update()
    elif sys.argv[1:2] == ["board"]:
        print(json.dumps(board(), indent=1))
