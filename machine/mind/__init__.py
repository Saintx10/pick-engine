"""The Machine's mind (Admin, 10 Dec 2026): it checks what it was told.

Every day the Machine is told things before kickoff: this player is out, that side will rotate. Some of it
comes from feeds, some from a research agent that searches the web. None of it was ever checked afterwards.
The mind checks it.

    1  CLAIMS   after the matches, it collects every claim made about them, with who made it:
                the research agent's team news, the Reader's, the Premier League injury feed
    2  TRUTH    it reads who actually played (ESPN's match sheets: starters and substitutes who came on)
    3  VERDICT  "X is out" was right if X did not play, wrong if he did; "Y will rotate heavily" was right if
                four or more of Y's usual starters did not start (judged against the previous match's XI)
    4  TRUST    each source keeps a ledger: how many of its claims were checked, how many were right, its
                latest misses. A source that keeps getting it wrong loses its voice (trusts() says no) and its
                claims stop reaching the Machine until it earns it back on later checks

It never decides a pick. It decides who the Machine listens to.
"""
from __future__ import annotations

import gzip
import json
import unicodedata
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "data" / "v1" / "mind"
LEDGER, TRUST, PLAYED = DIR / "ledger.jsonl", DIR / "trust.json", DIR / "played"
PICKS = ROOT / "data" / "picks"
INJ_ARCHIVE = ROOT / "data" / "v1" / "feeds" / "archive"

MIN_CHECKED, MIN_RIGHT = 30, 0.80      # judged after 30 checked claims; below 8 in 10 right, it loses its voice
RECENT = 60                             # trust is judged on the latest 60 checked claims, so a source can recover
ROTATION_CHANGES = 4

SOURCES = {"agent": "the research agent (web search)", "reader": "the Reader (AI news reading)",
           "injuries": "the Premier League injury feed"}


def _norm(s: str) -> list[str]:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower().replace(".", " ").replace("-", " ")
    return [w for w in s.split() if w]


def same_person(a: str, b: str) -> bool:
    """Same surname; if both names have a first name too, the same first initial."""
    x, y = _norm(a), _norm(b)
    if not x or not y or x[-1] != y[-1]:
        return False
    return len(x) == 1 or len(y) == 1 or x[0][0] == y[0][0]


# ------------------------------------------------------------------ 1  claims
def claims(day: str) -> list[dict]:
    """Every checkable claim made before the day's matches, from the day's board and the feed archive."""
    p = PICKS / f"{day}.json"
    if not p.exists():
        return []
    doc = json.loads(p.read_text())
    out = []
    inj = _injury_archive(day)
    for r in doc.get("fixtures", []):
        base = {"day": day, "fixture_id": r["fixture_id"], "match": f"{r['home']} v {r['away']}",
                "competition_id": r.get("competition_id"), "kickoff": r.get("kickoff")}
        news = r.get("reader") or {}
        src = "agent" if news.get("by") == "agent" else "reader"
        for side in ("home", "away"):
            team = r[side]
            s = news.get(side) or {}
            for o in s.get("out") or []:
                if o.get("player"):
                    out.append({**base, "source": src, "kind": "out", "side": side, "team": team, "player": o["player"],
                                "said": f"{o['player']} ({team}) is out: {o.get('reason') or 'no reason given'}"})
            if s.get("rotation") == "heavy":
                out.append({**base, "source": src, "kind": "rotation", "side": side, "team": team,
                            "said": f"{team} will rotate heavily"})
            for o in _injuries_for(inj, team):
                out.append({**base, "source": "injuries", "kind": "out", "side": side, "team": team, "player": o["player"],
                            "said": f"{o['player']} ({team}) is out: {o.get('news') or o.get('reason')}"})
    return out


def _injury_archive(day: str) -> dict:
    p = INJ_ARCHIVE / f"injuries-{day}.json.gz"
    try:
        return json.loads(gzip.open(p, "rt").read()).get("clubs", {})
    except Exception:
        return {}


def _injuries_for(inj: dict, team: str) -> list[dict]:
    from ..teams import match
    for club, rows in inj.items():
        if match(team, [club]):
            return [o for o in rows if o.get("chance") in (0, None) and o.get("reason") != "unavailable"]
    return []


# ------------------------------------------------------------------ 2  truth
def played(c: dict) -> dict | None:
    """{side: {"played": [names], "started": [names]}} from ESPN's match sheet, cached; None if not to be had."""
    f = PLAYED / c["day"] / f"{c['fixture_id']}.json"
    if f.exists():
        return json.loads(f.read_text()) or None
    sheet = _espn_sheet(c)
    if sheet is not None:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(sheet))
    return sheet


def _espn_sheet(c: dict) -> dict | None:
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo

    from ..finch import _slug
    from ..ingestors.http import get as hget
    from ..teams import match
    slug = _slug(c.get("competition_id"))
    if not slug or not c.get("kickoff"):
        return None
    home, away = c["match"].split(" v ", 1)
    ko = datetime.fromisoformat(c["kickoff"])
    for d in dict.fromkeys([ko.astimezone(timezone.utc).strftime("%Y%m%d"), ko.astimezone(ZoneInfo("America/New_York")).strftime("%Y%m%d")]):
        sb, _ = hget(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={d}")
        for ev in sb.get("events", []):
            comp = ev["competitions"][0]
            if not comp.get("status", {}).get("type", {}).get("completed"):
                continue
            side = {x["homeAway"]: x["team"]["displayName"] for x in comp["competitors"]}
            if not (match(home, [side.get("home", "")]) and match(away, [side.get("away", "")])):
                continue
            sm, _ = hget(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/summary?event={ev['id']}")
            out = {}
            for r in sm.get("rosters", []):
                ros = r.get("roster", [])
                out[r["homeAway"]] = {"started": [x["athlete"]["displayName"] for x in ros if x.get("starter")],
                                      "played": [x["athlete"]["displayName"] for x in ros if x.get("starter") or x.get("subbedIn")]}
            return out if len(out) == 2 and all(len(v["started"]) >= 11 for v in out.values()) else None
    return None


def _previous_xi(c: dict) -> list[str] | None:
    """The side's starting XI in its last match before this one that the mind has a sheet for."""
    for k in range(1, 15):
        d = (date.fromisoformat(c["day"]) - timedelta(days=k)).isoformat()
        for f in (PLAYED / d).glob("*.json") if (PLAYED / d).exists() else []:
            m = json.loads(f.read_text()) or {}
            for row in _ledger_rows(d):
                if str(row["fixture_id"]) == f.stem and row["team"] == c["team"]:
                    return (m.get(row["side"]) or {}).get("started")
    return None


# ------------------------------------------------------------------ 3  verdicts
def verdict(c: dict, sheet: dict) -> bool | None:
    side = sheet.get(c["side"]) or {}
    if c["kind"] == "out":
        if not side.get("played"):
            return None
        return not any(same_person(c["player"], n) for n in side["played"])
    if c["kind"] == "rotation":
        before = _previous_xi(c)
        if not before or not side.get("started"):
            return None
        changes = sum(1 for n in before if not any(same_person(n, m) for m in side["started"]))
        return changes >= ROTATION_CHANGES
    return None


def check(day: str) -> dict:
    """Check every claim made about the day's matches; append the verdicts to the ledger; rebuild trust."""
    done = {(r["fixture_id"], r["source"], r["said"]) for r in _ledger_rows(day)}
    new = []
    for c in claims(day):
        if (c["fixture_id"], c["source"], c["said"]) in done:
            continue
        try:
            sheet = played(c)
        except Exception as exc:
            print("mind: no match sheet", c["match"], repr(exc)[:100])
            continue
        if not sheet:
            continue
        v = verdict(c, sheet)
        if v is None:
            continue
        new.append({**c, "right": v})
    if new:
        DIR.mkdir(parents=True, exist_ok=True)
        with LEDGER.open("a") as f:
            for r in new:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    t = rebuild()
    print(f"mind: {len(new)} claims checked for {day}")
    return t


def _ledger_rows(day: str | None = None) -> list[dict]:
    if not LEDGER.exists():
        return []
    rows = [json.loads(x) for x in LEDGER.read_text().splitlines() if x.strip()]
    return [r for r in rows if day is None or r["day"] == day]


# ------------------------------------------------------------------ 4  trust
def rebuild() -> dict:
    rows = _ledger_rows()
    out = {}
    for s, name in SOURCES.items():
        mine = [r for r in rows if r["source"] == s]
        if not mine:
            continue
        recent = mine[-RECENT:]
        right = sum(r["right"] for r in recent)
        voice = len(recent) < MIN_CHECKED or right >= MIN_RIGHT * len(recent)
        out[s] = {"name": name, "checked": len(mine), "right": sum(r["right"] for r in mine),
                  "recent": {"checked": len(recent), "right": right}, "voice": voice,
                  "kinds": {k: {"checked": sum(r["kind"] == k for r in mine), "right": sum(r["right"] for r in mine if r["kind"] == k)}
                            for k in sorted({r["kind"] for r in mine})},
                  "misses": [{"day": r["day"], "said": r["said"], "match": r["match"], "kind": r["kind"]} for r in mine if not r["right"]][-5:]}
    DIR.mkdir(parents=True, exist_ok=True)
    TRUST.write_text(json.dumps({"updated": date.today().isoformat(), "sources": out,
                                 "rule": f"judged on its latest {RECENT} checked claims once it has {MIN_CHECKED}; "
                                         f"below {int(MIN_RIGHT * 10)} in 10 right, it loses its voice until it earns it back"},
                                indent=1, ensure_ascii=False))
    return out


def trusts(source: str) -> bool:
    try:
        return json.loads(TRUST.read_text())["sources"].get(source, {}).get("voice", True)
    except Exception:
        return True


def view() -> dict:
    """What the app shows: each source in counts and words, its latest misses, the last day checked."""
    try:
        t = json.loads(TRUST.read_text())
    except Exception:
        return {"sources": {}}
    rows = _ledger_rows()
    last = max((r["day"] for r in rows), default=None)
    day = [r for r in rows if r["day"] == last]
    return {**t, "last_day": last, "last": {"checked": len(day), "right": sum(r["right"] for r in day),
                                            "wrong": [r["said"] for r in day if not r["right"]][:6]}}


if __name__ == "__main__":
    import sys
    days = sys.argv[1:] or [(date.today() - timedelta(days=1)).isoformat()]
    for d in days:
        check(d)
