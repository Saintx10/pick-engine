"""WHAT IS WEAK GOES, by itself. Every kind of answer Nod gives (a market, a kind of line on a player) is counted once it is known, against what its price expected. What has
landed clearly less often than that, in enough matches, is not said any more. It is counted afresh every time, so the list lives for as long as its record is that bad."""
from __future__ import annotations

import json
from collections import defaultdict
from functools import lru_cache

from . import every
from .collect import STORE

LIST, ENOUGH, FAR = STORE / "weak.json", 20, -2.0                                     # matches it takes, and how far below (in standard deviations) is clearly


def kind(i: str, q: dict) -> str | None:
    return f"m{q['key'][0]}" if i[0] == "x" else f"p{q['k']}{'+' if q['up'] else '-'}" if i[0] == "p" else None


def count(sports: dict) -> dict:
    """sports: match -> sport. -> {sport: [what it no longer says]}"""
    n = defaultdict(lambda: [0, 0., 0., set()])
    for p in every.MORE.glob("20*.json"):
        for i, x in json.loads(p.read_text()).items():
            for b, q in every.everything(x):
                if (k := kind(b, q)) and q.get("r") in ("won", "lost") and i in sports:
                    e = 1 / q["fair"] if q.get("fair") else .93 / q["odds"]; z = n[sports[i], k]; z[0] += q["r"] == "won"; z[1] += e; z[2] += e * (1 - e); z[3].add(i)
    out = defaultdict(list)
    for (s, k), (won, e, v, m) in sorted(n.items()):
        if len(m) >= ENOUGH and v and (won - e) / v ** .5 < FAR:
            out[s].append(k)
    LIST.write_text(json.dumps(out, indent=1)); said.cache_clear(); return dict(out)


@lru_cache
def said(sport: str) -> frozenset:
    return frozenset(json.loads(LIST.read_text()).get(sport, [])) if LIST.exists() else frozenset()


def good(sport: str, sale: dict) -> dict:
    """What is on sale, without the markets Nod no longer answers"""
    return {k: v for k, v in sale.items() if f"m{k[0]}" not in said(sport)}
