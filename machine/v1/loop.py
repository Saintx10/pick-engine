"""The feedback loop: what the Machine knows about itself, every night.

Nightly (after grading):
    every market it took seriously is graded (the slate), confident misses
    are written down as blind spots, pick memory is refit with them, and
    the Machine writes its journal and the report you read in the app.
Weekly: the challenger (registry.shadow) relearns everything from scratch.

    python -m machine.v1.loop nightly
    python -m machine.v1.loop learn     # learn from the days before V1 existed
"""
from __future__ import annotations

import glob
import json
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORT_APP = ROOT / "app" / "report.json"
JOURNAL = ROOT / "data" / "journal" / "journal.md"
SPOTS = ROOT / "data" / "v1" / "blind_spots.jsonl"


def _j(p: Path):
    return json.loads(p.read_text()) if p.exists() else None


def record(days: int | None = 7) -> dict:
    db = ROOT / "data" / "vigil.db"
    if not db.exists():
        return {}
    c = sqlite3.connect(db)
    q = "SELECT market_won FROM audit_ledger"
    args = ()
    if days:
        q += " WHERE graded_at_utc >= ?"
        args = ((datetime.now(timezone.utc) - timedelta(days=days)).isoformat(),)
    rows = [r[0] for r in c.execute(q, args).fetchall()]
    c.close()
    g = [r for r in rows if r in ("win", "lose")]
    return {"graded": len(g), "wins": sum(r == "win" for r in g),
            "withdrawn": sum(1 for r in rows if str(r).startswith("withdrawn"))}


def spots(days: int = 7) -> list[dict]:
    if not SPOTS.exists():
        return []
    cut = (date.today() - timedelta(days=days)).isoformat()
    out = []
    for line in SPOTS.read_text().splitlines():
        try:
            s = json.loads(line)
        except Exception:
            continue
        if s["day"] < cut:
            continue
        m = s["missed"][0]
        out.append({"day": s["day"], "match": s["match"], "final": s.get("final"),
                    "what": f"{round(100 * (m.get('p') or 0))}% on {m['market']} {m.get('selection') or ''}".strip(),
                    "was_pick": s.get("was_pick")})
    return sorted(out, key=lambda s: (not s["was_pick"], s["day"]), reverse=False)[:12]


def voice(sc: dict, sco: dict, mem: dict, rec: dict, sp: list, version: str) -> str:
    out = [f"I am {version}. I learned the game from {sc.get('blind_matches', 0):,} matches I was not allowed to see in advance."]
    if sc.get("model_1x2_logloss") and sc.get("early_odds_1x2_logloss"):
        better = sc["model_1x2_logloss"] <= sc["early_odds_1x2_logloss"]
        out.append(("On who wins, I now read matches as well as the morning odds" if better else
                    "On who wins, I read matches almost as well as the morning odds") +
                   f" ({sc['model_1x2_logloss']} against {sc['early_odds_1x2_logloss']}, lower is sharper).")
    if sc.get("exact_score_hit_top1"):
        out.append(f"My single most likely score was the real score {sc['exact_score_hit_top1']:.0%} of the time.")
    if sco.get("top_name_scored"):
        out.append(f"The player I rate most likely to score for a team scored {sco['top_name_scored']:.0%} of the time; "
                   f"when I give him 40% or more, {sco.get('top_name_scored_when_p_over_40', 0):.0%}. "
                   "I only name a scorer when I am serious about him.")
    fam = sorted(((f, m) for f, m in mem.items() if m["n"] >= 2000), key=lambda kv: kv[1]["won"] - kv[1]["said"])
    hot = [(f, m) for f, m in fam if m["won"] - m["said"] <= -0.02][:2]
    for f, m in hot:
        out.append(f"My {f} calls run hot ({m['said']:.0%} said, {m['won']:.0%} landed); I mark myself down there.")
    if rec.get("graded"):
        out.append(f"This week {rec['wins']} of {rec['graded']} of my calls landed.")
    if sp:
        out.append(f"I was confidently wrong {len(sp)} times this week; each is written down and part of my memory.")
    out.append("When the signal is weak I say nothing.")
    return " ".join(out)


def report(journal: bool = False) -> dict:
    from ..registry import versions
    sc = _j(ROOT / "data" / "v1" / "score_report.json") or {}
    sco = _j(ROOT / "data" / "v1" / "scorer_report.json") or {}
    mem = (_j(ROOT / "data" / "v1" / "memory.json") or {}).get("model") or {}
    vs = versions()
    version = vs[-1]["version"] if vs else "V1"
    rec, sp = record(7), spots(7)
    text = voice(sc, sco, mem, rec, sp, version)
    fams = sorted(mem.items(), key=lambda kv: -kv[1]["n"])[:12]
    doc = {"date": date.today().isoformat(), "version": f"{version}, built {vs[-1]['built']}" if vs else version,
           "journal": text, "calibration": [{"family": f, "said": m["said"], "won": m["won"]} for f, m in fams],
           "blind_spots": sp, "record": {"week": rec, "all_time": record(None)}}
    REPORT_APP.write_text(json.dumps(doc, indent=1))
    if journal:
        with open(JOURNAL, "a") as fh:
            fh.write(f"\n## {doc['date']} {version}\n- {text}\n")
    return doc


def learn():
    """The days before V1: their graded calls go into memory (memory_v1.live_cells
    reads every day), and their confident misses become blind spots."""
    from ..finch import blind_spots
    n = 0
    for f in sorted(glob.glob(str(ROOT / "data" / "picks" / "20*.json"))):
        doc = json.loads(Path(f).read_text())
        for r in doc["fixtures"]:
            if not r.get("final_score"):
                continue
            if not r.get("slate"):  # the old Machine kept its survivors, not a slate
                r = {**r, "slate": [o for o in (r.get("options") or []) if o.get("result")]}
            if r.get("pick") and r["pick"].get("p_base") is None:
                continue
            blind_spots(doc["date"], r)
            n += 1
    print(f"read {n} graded matches from the days before V1")


def nightly():
    from . import memory_v1 as MEM
    from ..core import seal
    MEM.refresh()
    seal("nightly: pick memory refit with the night's grades")   # what it learned tonight becomes its sealed core
    report(journal=False)


if __name__ == "__main__":
    {"nightly": nightly, "learn": learn, "report": lambda: print(report(journal=True)["journal"])}[sys.argv[1]]()
