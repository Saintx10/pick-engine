"""LEARNING: after each match, the story is held up against what happened.

Every thread made a claim ("more goals for Arsenal", "more cards", "they come back when behind"). Once the match
is over, each claim is checked against the Ledger's plain expectation: did it go the way the thread said? Threads
of that kind gain trust in that kind of match when they were right and lose it when they were wrong (a
multiplicative update, so no single night swings it far). This is what the next night's stories are weighed
with. Nothing here grades the Machine or corrects a chance: it only learns which signals matter, and where.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "data" / "cortex" / "weights.json"
RATE, LOW, HIGH = 0.08, 0.25, 2.5


def load() -> dict:
    return json.loads(PATH.read_text()) if PATH.exists() else {"w": {}, "seen": {}}


def save(doc: dict) -> None:
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(doc, indent=1, sort_keys=True))


def weights(doc: dict, kind: str) -> dict:
    return doc["w"].get(kind, {})


def held(push: dict, base: dict, F: dict, late: list) -> bool | None:
    """Did the thread's claim come true? None when the match never tested it."""
    votes = []
    for key, mult in push.items():
        what, s = key.split("_")
        k = 0 if s == "h" else 1
        up = mult > 1
        if what == "g":
            got, exp = F["hg" if k == 0 else "ag"], base["g"][k]
        elif what == "y":
            got, exp = F.get("hbk" if k == 0 else "abk"), base["y"][k]
        elif what == "late":
            got, exp = late[k], base["g"][k] * 0.2
        elif what == "trail":
            if not F.get("trh" if k == 0 else "tra"):
                continue
            got, exp = F["hg" if k == 0 else "ag"] >= F["ag" if k == 0 else "hg"], 0.5
        else:
            continue
        if got is None or got == exp:
            continue
        votes.append((got > exp) == up)
    return None if not votes else bool(sum(votes) * 2 > len(votes))      # never numpy's: the count goes to JSON


def update(doc: dict, rec: dict, F: dict, late: list) -> int:
    """Learn from one finished match; returns how many threads it judged."""
    kind, n = rec.get("kind"), 0
    for t in rec.get("threads") or []:
        h = held(t["push"], rec["base"], F, late)
        if h is None:
            continue
        w = doc["w"].setdefault(kind, {}).get(t["kind"], 1.0)
        doc["w"][kind][t["kind"]] = round(min(max(w * math.exp(RATE if h else -RATE), LOW), HIGH), 4)
        s = doc["seen"].setdefault(kind, {}).setdefault(t["kind"], [0, 0])
        s[0] += int(h)
        s[1] += 1
        n += 1
    return n
