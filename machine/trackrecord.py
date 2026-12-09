"""The live track record: what the Machine said against what landed, kept honest every night.

Every graded Machine pick since brain v2 took over (5 Dec 2026), from data/picks/<day>.json:

    by rules version   how many, what it said on average, how many landed, and the range
                       that would be normal for that many picks (two standard errors)
    by kind of market  the same, for every kind with enough picks
    drift              the last 60 graded picks: if they landed clearly below what was said
                       (outside the normal range), the Machine flags itself. The flag is a
                       light on the BRAIN tab's feed panel, which the morning check reads.

Written to app/track.json by the night run and every grading.
"""
from __future__ import annotations

import glob
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "app" / "track.json"
SINCE = "2026-12-05"
RECENT = 60


def _picks() -> list[dict]:
    out = []
    for p in sorted(glob.glob(str(ROOT / "data" / "picks" / "*.json"))):
        day = Path(p).stem
        if day < SINCE:
            continue
        try:
            d = json.loads(Path(p).read_text())
        except Exception:
            continue
        for r in d.get("fixtures") or []:
            k = r.get("pick")
            if r.get("classification") != "RELEVANT" or not k or k.get("withdrawn"):
                continue
            out.append({"day": day, "rules": d.get("rules"), "market": k.get("market") or "", "said": k.get("p_base"),
                        "odds": k.get("min_odds"), "result": k.get("result"), "kickoff": r.get("kickoff"),
                        "held": (all(q.get("held") for q in k["questions"]) if k.get("questions") else None)})
    return out


def _sum(rows: list[dict]) -> dict:
    g = [r for r in rows if r["result"] in ("win", "lose") and r["said"] is not None]
    if not g:
        return {"picks": len(rows), "graded": 0}
    said = sum(r["said"] for r in g) / len(g)
    landed = sum(r["result"] == "win" for r in g) / len(g)
    se = math.sqrt(max(said * (1 - said), 1e-9) / len(g))
    odds = [r["odds"] for r in g if r["odds"]]
    ret = sum((r["odds"] - 1) if r["result"] == "win" else -1 for r in g if r["odds"]) / max(len(odds), 1)
    state = "ok" if landed >= said - 2 * se else "below"
    if landed > said + 2 * se:
        state = "above"
    return {"picks": len(rows), "graded": len(g), "won": int(round(landed * len(g))), "said": round(said, 3),
            "landed": round(landed, 3), "low": round(max(said - 2 * se, 0), 3), "high": round(min(said + 2 * se, 1), 3),
            "avg_odds": round(sum(odds) / len(odds), 2) if odds else None, "return": round(ret, 3), "state": state}


def build() -> dict:
    from .brain.memory import family
    rows = _picks()
    by_rules, by_kind = defaultdict(list), defaultdict(list)
    for r in rows:
        by_rules[r["rules"] or "?"].append(r)
        by_kind[family(r["market"]) if r["market"] else "?"].append(r)
    graded = sorted((r for r in rows if r["result"] in ("win", "lose")), key=lambda r: r["kickoff"] or r["day"])
    recent = _sum(graded[-RECENT:])
    out = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="minutes"), "since": SINCE,
           "all": _sum(rows), "recent": {**recent, "of": RECENT},
           "rules": {k: _sum(v) for k, v in sorted(by_rules.items())},
           # the Socratic step, kept honest (R16, 9 Dec): do picks that broke under a question miss more?
           "questioning": {"held": _sum([r for r in rows if r["held"] is True]),
                           "broke": _sum([r for r in rows if r["held"] is False])},
           "kinds": sorted(({"kind": k, **_sum(v)} for k, v in by_kind.items() if _sum(v)["graded"] >= 8),
                           key=lambda x: -x["graded"])}
    OUT.write_text(json.dumps(out, indent=1))
    return out


def light() -> tuple[bool, str]:
    """(delivering, the feed panel's line) for the 'track record' light."""
    t = build()
    r = t["recent"]
    if not r.get("graded"):
        return True, "no graded picks yet"
    word = {"ok": "as promised", "above": "better than promised", "below": "BELOW what it said: drifting"}[r["state"]]
    return r["state"] != "below", (f"last {r['graded']} graded picks: said {round(100 * r['said'])}%, "
                                   f"landed {round(100 * r['landed'])}% ({word}; normal range "
                                   f"{round(100 * r['low'])}-{round(100 * r['high'])}%)")


if __name__ == "__main__":
    print(json.dumps(build(), indent=1))
