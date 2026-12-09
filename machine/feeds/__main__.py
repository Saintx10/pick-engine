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
LIMITS = {"results": (2, 5), "cups": (4, 10), "managers": (3, 8), "injuries": (2, 5), "referees": (2, 5),
          "line-ups": (2, 5), "reader": (2, 7), "wiki": (1, 3), "track": (2, 5),
          "manager watch": (1, 2)}
NAMES = {"results": "League results", "cups": "Cup and European results", "managers": "Managers",
         "injuries": "Injuries and suspensions (Premier League)", "referees": "Referees", "line-ups": "Line-ups",
         "reader": "The Reader (news)", "wiki": "Wikipedia (managers, squads, grounds)",
         "track": "Its own track record (what it said against what landed)",
         "manager watch": "Today's managers, read again every 2 hours (a sacking reaches the calls the same day)"}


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
        if feed == "reader" and "off" in (e.get("detail") or ""):
            light = "off"
        if feed == "track" and "drifting" in (e.get("detail") or ""):
            light = "red"                         # its picks land clearly below what it says: the morning check reports it
        if feed == "referees" and light == "green" and (when or "")[:10] != today.isoformat():
            light = "yellow"     # none named for today yet: they come with the check an hour before each kickoff
        out.append({"feed": feed, "name": NAMES[feed], "light": light, "latest": when or None,
                    "detail": e.get("detail"), "checked": e.get("checked")})
    return out


def update() -> None:
    from . import cups, people
    try:
        r = cups.update()
        record("cups", r.get("total", 0) > 0, f"{r['total']:,} matches this season, {r['added']} new", r.get("latest"))
        print("cups", r)
    except Exception as exc:
        record("cups", False, f"failed: {repr(exc)[:100]}")
        print("cups failed", repr(exc))
    try:
        r = people.coaches()
        ch = r.get("changes") or []
        record("managers", r.get("ok", False),
               f"{r.get('clubs', 0)} clubs' managers checked" + (f"; changes: " + ", ".join(f"{c['club']} {c['from']} to {c['to']}" for c in ch) if ch else ""),
               date.today().isoformat() if r.get("ok") else None)
        print("managers", r)
    except Exception as exc:
        record("managers", False, f"failed: {repr(exc)[:100]}")
    try:
        r = people.injuries()
        record("injuries", r.get("ok", False), f"{r.get('players', 0)} players out or doubtful at {r.get('clubs', 0)} clubs",
               date.today().isoformat() if r.get("ok") else None)
        print("injuries", r)
    except Exception as exc:
        record("injuries", False, f"failed: {repr(exc)[:100]}")
    try:
        from ..brain import data as D
        from . import leagues as LG
        h = D.load()
        latest = str(h["date"].max().date())
        try:                                   # this week's results from ESPN until football-data posts them
            r = LG.update(h)
            print("leagues", r)
            extra = f"; {r['waiting']} newer from ESPN" + (f" ({r['unplaced']} not placed)" if r["unplaced"] else "")
            latest = max(latest, r["latest"] or latest)
        except Exception as exc:
            print("leagues failed", repr(exc))
            extra = f"; ESPN top-up failed: {repr(exc)[:60]}"
        record("results", True, f"{len(h):,} league matches on record (football-data to {str(h['date'].max().date())})"
               + extra, latest)
    except Exception as exc:
        record("results", False, f"failed: {repr(exc)[:100]}")
    try:
        from .. import reader as RD
        b = RD.budget()
        record("reader", b["on"], (f"on, ${b['spent']:.2f} of ${b['total_cap']:.0f} used" if b["on"] else
                                "off: paused by Admin" if not RD.ON else "off: no ANTHROPIC_API_KEY"),
               None)
    except Exception:
        pass


if __name__ == "__main__":
    if sys.argv[1:2] == ["update"]:
        update()
    elif sys.argv[1:2] == ["board"]:
        print(json.dumps(board(), indent=1))
