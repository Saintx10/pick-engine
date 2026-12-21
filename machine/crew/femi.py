"""Femi: upkeep, and the film. No free source gives match video, so Femi rebuilds each finished match on the board
from ESPN's play-by-play: every attempt (on target, off, blocked), corner, foul, card, offside, substitution and
goal, by minute and side. The reel is the match told in order. The pressure line is each side's danger in five-
minute strips (goal 5, on target 3, other attempts 1, corners 0.7), so the app can replay who had the game and when.
Films are kept fourteen days (app/films/{ESPN event}.json).

    python -m machine.crew.femi
"""
from __future__ import annotations

import json
import re
import urllib.request
from datetime import date, timedelta

from . import ROOT
from ..freefeed import slug_of

FILMS, KEEP = ROOT / "app" / "films", 14
KIND = {"shot-on-target": "on", "shot-off-target": "off", "shot-blocked": "blocked", "corner-awarded": "corner",
        "foul": "foul", "yellow-card": "yellow", "red-card": "red", "offside": "offside", "substitution": "sub"}
DANGER = {"goal": 5, "on": 3, "off": 1, "blocked": 1, "corner": 0.7}


def _norm(s: str) -> str:
    return re.sub(r"[^a-z]", "", s.lower().replace("&", "and"))


def _side(text: str, home: str, away: str) -> int:
    m = re.match(r"(?:Corner|Offside|Substitution), ([^.]+)\.", text)
    teams = [m.group(1)] if m else re.findall(r"\(([^()]+)\)", text)[::-1]
    for t in teams:
        n = _norm(t)
        for k, name in ((1, home), (2, away)):
            if n and (n in _norm(name) or _norm(name) in n):
                return k
    return 0


def film(summary: dict, home: str, away: str) -> dict:
    reel, half = [], 1
    for c in sorted(summary.get("commentary") or [], key=lambda x: x.get("sequence", 0)):
        text, kind = c.get("text") or "", ((c.get("play") or {}).get("type") or {}).get("type") or ""
        if text.startswith("Second Half begins"):
            half = 2
        kind = "goal" if kind.startswith("goal") else KIND.get(kind)
        mm = re.match(r"(\d+)'", (c.get("time") or {}).get("displayValue") or "")
        if not kind or not mm or int(mm.group(1)) > 90 + 15:
            continue
        reel.append([int(mm.group(1)), half, _side(text, home, away), kind, text.split(". Assisted")[0][:140]])
    strips = [[0.0, 0.0] for _ in range(19)]
    for m, _, s, kind, _ in reel:
        if s and kind in DANGER:
            strips[min(m // 5, 18)][s - 1] += DANGER[kind]
    count = lambda s, *k: sum(1 for r in reel if r[2] == s and r[3] in k)
    sums = {"attempts": [count(s, "goal", "on", "off", "blocked") for s in (1, 2)],
            "on_target": [count(s, "goal", "on") for s in (1, 2)], "corners": [count(s, "corner") for s in (1, 2)]}
    return {"home": home, "away": away, "reel": reel, "pressure": strips, "totals": sums}


def run(days: int = 2) -> int:
    FILMS.mkdir(parents=True, exist_ok=True)
    made = 0
    for k in range(days, -1, -1):
        p = ROOT / "data" / "picks" / f"{(date.today() - timedelta(days=k)).isoformat()}.json"
        for r in (json.loads(p.read_text()).get("fixtures") or []) if p.exists() else []:
            out, slug = FILMS / f"{r['fixture_id']}.json", slug_of(r)
            if not r.get("final_score") or not slug or out.exists():
                continue
            url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/summary?event={r['fixture_id']}"
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as h:
                    f = film(json.load(h), r["home"], r["away"])
            except Exception as exc:
                print("FEMI:", r["home"], "v", r["away"], repr(exc)[:100])
                continue
            if f["reel"]:
                out.write_text(json.dumps({**f, "score": r["final_score"]}, separators=(",", ":")))
                made += 1
    cut = (date.today() - timedelta(days=KEEP)).isoformat()
    for p in sorted((ROOT / "data" / "picks").glob("20*.json")):
        if p.stem < cut:
            for r in json.loads(p.read_text()).get("fixtures") or []:
                (FILMS / f"{r['fixture_id']}.json").unlink(missing_ok=True)
    print("FEMI:", made, "new films")
    return made


if __name__ == "__main__":
    run()
