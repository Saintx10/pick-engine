"""BOOKING CODES: what SportyBet needs to put a slip of Nod's on its own page. The app's server asks SportyBet for the code (POST code in functions/api);
this only writes down, for every match still to start, the match's number there and, for each thing Nod may say about it, the market, the line and the answer's number.

An answer's number never changes ("Over" in a total is 12 whatever the line), so those of Nod's claims are kept in store/outcomes.json. The other markets and the
players bring theirs along when a match's page is read (markets.event, every.keep)."""
from __future__ import annotations

import json
import re

from .collect import STORE

TABLE = STORE / "outcomes.json"
ANSWERS: dict = json.loads(TABLE.read_text()) if TABLE.exists() else {}


def bare(pick: str) -> str:
    """'Over 2.5' -> 'Over', 'Home (-1.5)' -> 'Home': the line is said apart"""
    return re.sub(r"\s+\(?[+-]?\d+(\.\d+)?\)?$", "", pick) if re.match(r"(Over|Under|Home|Away)\b", pick) else pick


def number(key: list, o: str | None = None) -> list | None:
    """[market, line, pick] -> [market, line, the answer's number]"""
    o = o or ANSWERS.get(f"{key[0]}|{bare(key[2])}")
    return [key[0], key[1], o] if o else None


def sheet(picks: list[dict], sides: dict) -> dict:
    """{match: {e: its number on the site, k: kickoff, b: {bet: [market, line, answer]}}}"""
    from .every import everything
    out = {}
    for r in picks:
        if not r.get("site_id") or r.get("final") or r.get("result"):
            continue
        said = [(r["bet"], list(r["market"].values()), None)] + [(c["bet"], c["market"], None) for c in [*(r.get("before") or []), *(r.get("claims") or [])] if len(c.get("market") or []) == 3]
        said += [(i, q["key"], q.get("o")) for i, q in everything(sides.get(r["id"], {}))]
        out[r["id"]] = {"e": r["site_id"], "k": r["kickoff"], "b": {bet: z for bet, k, o in said if len(k) == 3 and (z := number(k, o))}}
    return out
