"""The Reader: the one part of the Machine that reads words (news, team news, press
conferences) instead of numbers. It runs only while an ANTHROPIC_API_KEY is set as a
GitHub secret, and only inside its budget. Everything else works without it.

Plan B is built in: what it learns is written down and kept.

    the notebook     data/v1/reader/notebook.json: for every club it has read about,
                     the manager in charge and the players out (with the reason and the
                     expected return when the news gives one). The detective file uses the
                     notebook's manager over older records, and the notebook stays after
                     the key is gone; entries simply age.
    the case notes   data/v1/reader/<date>.jsonl: what it found for each match, kept forever,
                     shown with the picks in the app. Once enough matches carry them, the
                     weekly challenger can test a brain that reads them; it takes over only if
                     it does better, like every other change.

Spending: Claude Haiku 5.5 with web search. Prices are written below; the Reader stops
for the night at NIGHT_CAP and for good at TOTAL_CAP (both in dollars), whichever
comes first. Change them here if the budget changes.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "data" / "v1" / "reader"
NOTEBOOK = DIR / "notebook.json"
BUDGET = DIR / "budget.json"
MODEL = "claude-haiku-5-5"
PRICE_IN, PRICE_OUT, PRICE_SEARCH = 0.10 / 1e6, 0.50 / 1e6, 10 / 1000      # dollars (platform pricing, Dec 2026)
NIGHT_CAP = 0.60
TOTAL_CAP = 22.00                     # of the $25 Admin put on the key: a margin is kept
SEARCHES = 2
API = "https://api.anthropic.com/v1/messages"
ON = True                             # paused 7 Dec 2026; back on 18 Dec (Admin: "turn it back on so it won't make mistakes")

ASK = """You are the Reader for a football analysis system. Find the latest team news for this match and answer ONLY with JSON.

Match: {home} v {away} ({competition}), kick-off {kickoff} (UTC).

Search for team news, injuries, suspensions, the managers, and anything unusual (a new manager, a manager under pressure, a cup or European game in the same week, a derby, nothing to play for, unrest). Use only what you find; never guess.

JSON shape:
{{"home": {{"manager": "name or null", "out": [{{"player": "name", "reason": "injury|suspension|other", "until": "date or null"}}], "pressure": "none|some|high", "motivation": "low|normal|high", "rotation": "none|some|heavy"}},
  "away": {{same fields}},
  "context": "one plain sentence on what matters most about this match, or null",
  "sources": ["url", "..."]}}"""


def available() -> bool:
    return ON and bool(os.environ.get("ANTHROPIC_API_KEY"))


def _load(p: Path, default):
    try:
        return json.loads(p.read_text())
    except Exception:
        return default


def budget() -> dict:
    b = _load(BUDGET, {"spent": 0.0, "matches": 0, "nights": {}})
    b.update(total_cap=TOTAL_CAP, night_cap=NIGHT_CAP, on=available(), left=round(max(TOTAL_CAP - b["spent"], 0), 2))
    return b


def notebook() -> dict:
    return _load(NOTEBOOK, {})


def managers() -> dict:
    """club (as the history names it) -> the manager the notebook last read about."""
    return {k: v["manager"] for k, v in notebook().items() if v.get("manager")}


def _call(prompt: str) -> tuple[dict | None, float]:
    # web_search_20250305: with Haiku 5.5 the 20260209 tool rejected every query (invalid_tool_input,
    # 7 Dec), so the Reader searched nothing. Haiku thinks first: 900 tokens ran out before the JSON.
    body = {"model": MODEL, "max_tokens": 3000,
            "tools": [{"type": "web_search_20250305", "name": "web_search", "max_uses": SEARCHES}],
            "messages": [{"role": "user", "content": prompt}]}
    req = urllib.request.Request(API, data=json.dumps(body).encode(), method="POST", headers={
        "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        out = json.loads(r.read())
    u = out.get("usage") or {}
    searches = (u.get("server_tool_use") or {}).get("web_search_requests", 0)
    cost = u.get("input_tokens", 0) * PRICE_IN + u.get("output_tokens", 0) * PRICE_OUT + searches * PRICE_SEARCH
    text = "".join(b.get("text", "") for b in out.get("content", []) if b.get("type") == "text")
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return (json.loads(m.group(0)) if m else None), cost
    except Exception:
        return None, cost


# ------------------------------------------------------------------ the agent (Admin's nightly scheduled task)
def fixtures(day: str | None = None) -> list[dict]:
    """Tonight's fixtures for the agent to research, written early in the night run:
    data/v1/reader/fixtures-<day>.json."""
    from . import finch as FI
    from datetime import datetime as _dt
    day = day or _dt.now(FI.TZ).date().isoformat()
    api = FI.feed(day=day)
    until = FI.window_end(day)
    now = _dt.now(FI.TZ)
    pool = api.get("fixtures", date=day, timezone=FI.TIMEZONE)
    try:
        pool += api.get("fixtures", date=until.date().isoformat(), timezone=FI.TIMEZONE)
    except Exception as exc:
        print("tomorrow:", exc)
    out, seen = [], set()
    for f in pool:
        if f["league"]["id"] in FI.ALL_COMPS and FI.in_scope(f) and f["fixture"]["status"]["short"] == "NS" \
                and f["fixture"]["id"] not in seen and now < _dt.fromisoformat(f["fixture"]["date"]) <= until:
            seen.add(f["fixture"]["id"])
            out.append({"home": f["teams"]["home"]["name"], "away": f["teams"]["away"]["name"],
                        "competition": f["league"].get("name"), "kickoff": f["fixture"]["date"]})
    out.sort(key=lambda x: x["kickoff"])
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / f"fixtures-{day}.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"{len(out)} fixtures for the agent")
    return out


def agent_notes(day: str, dossiers: list[dict]) -> dict:
    """{fixture_id: facts} from the agent's file data/v1/reader/agent-<day>.jsonl, matched by club names."""
    from .teams import match
    p = DIR / f"agent-{day}.jsonl"
    if not p.exists():
        return {}
    notes = []
    for line in p.read_text().splitlines():
        try:
            notes.append(json.loads(line))
        except Exception:
            continue
    out = {}
    for d in dossiers:
        for n in notes:
            if match(d["home"]["name"], [n.get("home", "")]) and match(d["away"]["name"], [n.get("away", "")]) \
                    and isinstance(n.get("facts"), dict):
                out[d["fixture_id"]] = {**n["facts"], "by": "agent"}
                break
    return out


def read_day(day: str, dossiers: list[dict], order: list[int] | None = None) -> dict:
    """The agent's notes first (free), then the API for what's left, as far as the budget allows.
    Returns {fixture_id: facts}. Never raises: without notes or a key it reads nothing."""
    got = {}
    from . import mind
    try:
        got = agent_notes(day, dossiers) if mind.trusts("agent") else {}     # a source that keeps being wrong loses its voice
        if got:
            _remember(dossiers, got)
            print(f"reader: the agent's notes cover {len(got)} matches")
    except Exception as exc:
        print("agent notes", repr(exc))
    if not available() or not mind.trusts("reader"):
        return got
    rest = [d for d in dossiers if d["fixture_id"] not in got]
    return {**got, **_read_api(day, rest, order)}


def _remember(dossiers: list[dict], facts: dict) -> None:
    """What was read about each club goes into the notebook, whoever read it."""
    book = notebook()
    now = datetime.now(timezone.utc).isoformat(timespec="minutes")
    for d in dossiers:
        f = facts.get(d["fixture_id"])
        if not f:
            continue
        for side in ("home", "away"):
            club = d[side].get("fd_name") or d[side]["name"]
            s = f.get(side) or {}
            book[club] = {"manager": s.get("manager") or (book.get(club) or {}).get("manager"),
                          "out": s.get("out") or [], "read": now}
    DIR.mkdir(parents=True, exist_ok=True)
    NOTEBOOK.write_text(json.dumps(book, indent=1, ensure_ascii=False))


def _read_api(day: str, dossiers: list[dict], order: list[int] | None = None) -> dict:
    if not available():
        return {}
    b = budget()
    night = b["nights"].get(day, 0.0)
    byid = {d["fixture_id"]: d for d in dossiers}
    seq = [byid[i] for i in (order or []) if i in byid] + [d for d in dossiers if d["fixture_id"] not in set(order or [])]
    DIR.mkdir(parents=True, exist_ok=True)
    notes = DIR / f"{day}.jsonl"
    done = {json.loads(l)["fixture_id"]: json.loads(l)["facts"] for l in notes.read_text().splitlines()} if notes.exists() else {}
    book = notebook()
    out = dict(done)
    bought = 0
    for d in seq:
        fid = d["fixture_id"]
        if fid in out:
            continue
        est = max(0.03, (night / bought) if bought else 0.03)     # what a match has really cost tonight
        if night + est > NIGHT_CAP or b["spent"] + est > TOTAL_CAP:
            break
        try:
            facts, cost = _call(ASK.format(home=d["home"]["name"], away=d["away"]["name"],
                                           competition=(d.get("competition") or {}).get("name"), kickoff=d["kickoff"]))
        except Exception as exc:                       # the key stopped working, the API is down: plan B
            print("reader:", repr(exc))
            break
        night += cost
        bought += 1
        b["spent"] = round(b["spent"] + cost, 4)
        b["matches"] += 1
        if not facts:
            continue
        out[fid] = facts
        with notes.open("a") as f:
            f.write(json.dumps({"fixture_id": fid, "home": d["home"]["name"], "away": d["away"]["name"], "facts": facts}) + "\n")
        now = datetime.now(timezone.utc).isoformat(timespec="minutes")
        for side in ("home", "away"):
            club = d[side].get("fd_name") or d[side]["name"]
            s = facts.get(side) or {}
            book[club] = {"manager": s.get("manager") or (book.get(club) or {}).get("manager"),
                          "out": s.get("out") or [], "read": now}
    b["nights"][day] = round(night, 4)
    BUDGET.write_text(json.dumps({k: b[k] for k in ("spent", "matches", "nights")}, indent=1))
    NOTEBOOK.write_text(json.dumps(book, indent=1, ensure_ascii=False))
    return out


def missing(facts: dict | None, side: str) -> int:
    return len(((facts or {}).get(side) or {}).get("out") or [])


if __name__ == "__main__":
    import sys
    if sys.argv[1:2] == ["fixtures"]:
        fixtures(sys.argv[2] if len(sys.argv) > 2 else None)
