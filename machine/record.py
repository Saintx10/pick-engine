"""The record (10 Dec 2026): every day the Machine spoke, every call and how it ended, for anyone to check.

app/record.json, newest day first: the Machine's calls, Admin's One and The Number, each with its result. A
withdrawn call shows as withdrawn and never counts. The Number of each day is kept in data/v1/numbers (the
app's number.json is replaced every night, so past Numbers were never settled: here each leg is settled from
that day's own graded calls).

    python -m machine.record
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PICKS, NUMBERS, OUT = ROOT / "data" / "picks", ROOT / "data" / "v1" / "numbers", ROOT / "app" / "record.json"
DAYS = 45


def keep_number(n: dict) -> None:
    """Archive the day's Number (called whenever number.json is written)."""
    if n.get("date") and n.get("legs"):
        NUMBERS.mkdir(parents=True, exist_ok=True)
        (NUMBERS / f"{n['date']}.json").write_text(json.dumps(n, indent=1, default=float))


def _call(r: dict, c: dict) -> dict:
    return {"home": r.get("home"), "away": r.get("away"), "competition": r.get("competition"), "kickoff": r.get("kickoff"),
            "market": c.get("market"), "selection": c.get("selection"), "label": c.get("label"),
            "odds": c.get("min_odds"), "chance": c.get("p_base"), "refund": c.get("refund"),
            "result": None if c.get("withdrawn") else c.get("result"), "withdrawn": bool(c.get("withdrawn")),
            "score": r.get("final_score")}


def _settle(legs: list[dict]) -> str | None:
    res = [l.get("result") for l in legs if not l.get("withdrawn")]
    if not res:
        return None
    if "lose" in res:
        return "lose"
    if all(x in ("win", "push") for x in res):
        return "win"
    return None


def day(doc: dict) -> dict:
    by = {r["fixture_id"]: r for r in doc.get("fixtures") or []}
    calls = [_call(r, r["pick"]) for r in doc.get("fixtures") or []
             if r.get("classification") == "RELEVANT" and r.get("pick")]
    calls.sort(key=lambda c: c["kickoff"] or "")
    one = doc.get("the_one")
    if one:
        r = by.get(one.get("fixture_id"), one)
        one = _call({**one, "final_score": r.get("final_score")}, {**one, "result": one.get("result")})
    num = None
    p = NUMBERS / f"{doc['date']}.json"
    if p.exists():
        n = json.loads(p.read_text())
        legs = []
        for l in n.get("legs") or []:
            r = by.get(l.get("fixture_id"))
            o = next((c for c in (r or {}).get("options") or [] if c.get("id") == l.get("id")), None) if r else None
            res = l.get("result") or (o or {}).get("result")
            legs.append({**_call(r or l, {**l, "result": res}), "result": None if l.get("withdrawn") else res})
        num = {"number": n.get("number"), "legs": legs, "result": n.get("result") or _settle(legs)}
    longer = []                        # the longer ones (machine/judge.py), graded with the options
    for r in doc.get("fixtures") or []:
        st = r.get("stretch")
        if not st:
            continue
        o = next((c for c in r.get("options") or [] if c.get("id") == st.get("id")), {})
        longer.append({**_call(r, {**st, "result": o.get("result"), "withdrawn": o.get("withdrawn")}),
                       "chance": st.get("chance"), "odds": st.get("worth_at")})
    longer.sort(key=lambda c: c["kickoff"] or "")
    done = [c for c in calls if c["result"] in ("win", "lose", "push")]
    return {"date": doc["date"], "rules": doc.get("rules"), "calls": calls, "longer": longer, "one": one, "number": num,
            "won": sum(c["result"] == "win" for c in done), "lost": sum(c["result"] == "lose" for c in done),
            "refunded": sum(c["result"] == "push" for c in done), "open": sum(c["result"] is None and not c["withdrawn"] for c in calls)}


def build() -> dict:
    days = []
    for p in sorted(PICKS.glob("20*.json"), reverse=True)[:DAYS]:
        try:
            doc = json.loads(p.read_text())
        except Exception:
            continue
        if doc.get("fixtures") is not None:
            days.append(day(doc))
    out = {"days": days}
    OUT.write_text(json.dumps(out, default=float))
    return {"days": len(days)}


if __name__ == "__main__":
    print(build())
