"""Archivist: data organisation, defragmentation, match tapes.

1  INVENTORY  size and file count of every data area, and its growth since the last night
2  COMPACT    match summaries cached tonight (not yet in the repository's history) are cut to what the Machine
              reads (machine/espn.py: compact) and minified; old ones are left alone, since rewriting a file
              already committed would only double it in the history
3  PRUNE      the outside research agent's stale hand-off files (retired) older than 14 days
4  TAPES      every finished match in the summary cache read as a tape of its key events (goals by minute,
              cards, late drama, comebacks); the aggregate is what the strategist and the admin read. These
              are event feeds, not video frames: free hosting has no budget for video analysis.
"""
from __future__ import annotations

import json
import subprocess
import time
from collections import Counter
from pathlib import Path

from . import ROOT, finding, status

AREAS = ("data/players", "data/picks", "data/v1", "data/dossiers", "data/raw", "data/state", "data/brain", "app")
STATE = ROOT / "data" / "agents" / "archivist_sizes.json"
ESPN = ROOT / "data" / "players" / "espn"


def _size(p: Path) -> tuple[int, int]:
    n = b = 0
    for f in p.rglob("*"):
        if f.is_file():
            n += 1
            b += f.stat().st_size
    return n, b


def inventory() -> dict:
    prev = {}
    try:
        prev = json.loads(STATE.read_text())
    except Exception:
        pass
    now = {a: dict(zip(("files", "bytes"), _size(ROOT / a))) for a in AREAS if (ROOT / a).exists()}
    for a, v in now.items():
        v["growth"] = v["bytes"] - prev.get(a, {}).get("bytes", v["bytes"])
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(now))
    return now


def _untracked(folder: Path) -> list[Path]:
    try:
        out = subprocess.run(["git", "ls-files", "--others", "--exclude-standard", str(folder.relative_to(ROOT))],
                             cwd=ROOT, capture_output=True, text=True, timeout=120).stdout
        return [ROOT / x for x in out.splitlines() if x.endswith(".json")]
    except Exception:
        return []


def compact() -> dict:
    from ..espn import compact as cut
    saved = done = 0
    for f in _untracked(ESPN):
        try:
            raw = f.read_bytes()
            new = json.dumps(cut(json.loads(raw)), separators=(",", ":")).encode()
        except Exception:
            continue
        if len(new) < len(raw):
            f.write_bytes(new)
            saved += len(raw) - len(new)
            done += 1
    return {"files": done, "bytes_saved": saved}


def prune(days: int = 14) -> int:
    cut, n = time.time() - days * 86400, 0
    for f in (ROOT / "data" / "v1" / "reader").glob("*-20??-??-??.json*"):
        if f.stat().st_mtime < cut:
            f.unlink()
            n += 1
    return n


def _minute(k: dict) -> int:
    v = ((k.get("clock") or {}).get("displayValue") or "").replace("'", "")
    try:
        return sum(int(x) for x in v.split("+"))
    except ValueError:
        return 0


def tape(summary: dict) -> dict | None:
    comp = (summary.get("header") or {}).get("competitions", [{}])[0]
    if not (comp.get("status") or {}).get("type", {}).get("completed"):
        return None
    sides = {str(c.get("team", {}).get("id")): c.get("homeAway") for c in comp.get("competitors", [])}
    goals, cards, lead = [], 0, {"home": 0, "away": 0}
    trailed = {"home": False, "away": False}
    for k in summary.get("keyEvents") or []:
        t = (k.get("type") or {}).get("type", "")
        if t.startswith("red-card"):
            cards += 1
        if k.get("scoringPlay"):
            side = sides.get(str((k.get("team") or {}).get("id")))
            if side:
                lead[side] += 1
                goals.append(_minute(k))
                for a, b in (("home", "away"), ("away", "home")):
                    trailed[a] |= lead[a] < lead[b]
    winner = max(lead, key=lead.get) if lead["home"] != lead["away"] else None
    return {"goals": goals, "reds": cards, "comeback": bool(winner and trailed[winner]), "late": sum(m >= 76 for m in goals),
            "scoreless": not goals}


def tapes(limit: int = 400) -> dict:
    files = sorted(ESPN.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)[:limit]
    T = []
    for f in files:
        try:
            t = tape(json.loads(f.read_text()))
        except Exception:
            t = None
        if t:
            T.append(t)
    if not T:
        return {"matches": 0}
    mins = [m for t in T for m in t["goals"]]
    bands = Counter(min(m // 15, 6) for m in mins)
    return {"matches": len(T), "goals_per_match": round(len(mins) / len(T), 2),
            "goal_minutes": {f"{b * 15}-{b * 15 + 14}" if b < 6 else "90+": bands.get(b, 0) for b in range(7)},
            "late_goal_share": round(sum(m >= 76 for m in mins) / max(len(mins), 1), 3),
            "comebacks": round(sum(t["comeback"] for t in T) / len(T), 3),
            "scoreless": round(sum(t["scoreless"] for t in T) / len(T), 3),
            "red_cards_per_match": round(sum(t["reds"] for t in T) / len(T), 3)}


def run(ctx: dict | None = None) -> dict:
    inv = inventory()
    comp = compact()
    pruned = prune()
    tp = tapes()
    found = []
    big = inv.get("data/players", {}).get("bytes", 0)
    if big > 1.5e9:
        found.append(finding("watch", "player cache over 1.5 GB", bytes=big))
    for a, v in inv.items():
        if v.get("growth", 0) > 200e6:
            found.append(finding("watch", f"{a} grew {v['growth'] / 1e6:.0f} MB in a night"))
    return {"status": status(found), "findings": found, "inventory": inv, "compacted": comp, "pruned": pruned,
            "tapes": tp, "summary": f"{sum(v['bytes'] for v in inv.values()) / 1e6:.0f} MB in {len(inv)} areas; "
                                    f"{comp['bytes_saved'] / 1e6:.1f} MB saved tonight"}
