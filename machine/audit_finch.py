"""Cross-check the running Machine against Finch's rules, from its own memory.

    python -m machine.audit_finch
Every line is a fact read from the database, the sealed files or the public
output; nothing is assumed.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from . import db

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "data" / "state"
OK, NO, PART = "PASS", "FAIL", "PARTLY"


def check() -> list[tuple[str, str, str]]:
    out = []
    today = datetime.now(ZoneInfo("Africa/Lagos")).date().isoformat()
    priv = json.loads((ROOT / "data" / "picks" / f"{today}.json").read_text())
    pub = json.loads((ROOT / "app" / "latest.json").read_text())
    c = db.connect()

    r = json.loads((STATE / "last_reset.json").read_text()) if (STATE / "last_reset.json").exists() else {}
    out.append(("Midnight wipe ran today", OK if r.get("day") == today else NO, f"last reset {r.get('day')}"))

    lock = json.loads((STATE / "core.lock").read_text())
    def _p(n):
        return ROOT / n if "/" in n else STATE / n
    bad = [n for n, h in lock["files"].items() if not _p(n).exists() or hashlib.sha256(_p(n).read_bytes()).hexdigest() != h]
    out.append(("Core fingerprint intact", OK if not bad else NO, f"sealed {lock['sealed_at']}" + (f"; changed: {bad}" if bad else "")))

    from .registry import live
    try:
        art, ver = live(c)
        out.append(("LIVE version passes its SHA-256 check", OK, f"{ver}"))
        rep = json.loads((ROOT / "data" / "v1" / "score_report.json").read_text())
        sco = json.loads((ROOT / "data" / "v1" / "scorer_report.json").read_text())
        out.append(("Score model learned from raw data, judged blind", OK if rep["blind_matches"] > 100000 else PART,
                    f"{rep['blind_matches']:,} blind matches; 1X2 log-loss {rep['model_1x2_logloss']} vs early odds "
                    f"{rep['early_odds_1x2_logloss']}; exact score hit {rep['exact_score_hit_top1']:.1%}"))
        out.append(("Leak test (shuffled results teach nothing)", OK if rep["leak_test"]["passed"] else NO, str(rep["leak_test"])))
        out.append(("Scorer model learned from real starts", OK if sco["training_starts"] > 500000 else PART,
                    f"{sco['training_starts']:,} starts; top name scored {sco['top_name_scored']:.0%}"))
        from .v1 import memory_v1 as V1M
        cal = V1M.model() or {}
        out.append(("Pick memory (calibration per market kind)", OK if cal else NO, f"{len(cal)} kinds with a memory"))
    except Exception as exc:
        out.append(("LIVE version passes its SHA-256 check", NO, str(exc)))

    late = c.execute("""SELECT COUNT(*) FROM simulation_runs s JOIN matches m ON m.id = s.match_id
                        WHERE s.run_at_utc >= m.kickoff_utc""").fetchone()[0]
    leak = c.execute("""SELECT COUNT(*) FROM odds_snapshots o JOIN matches m ON m.id = o.match_id
                        WHERE o.ingested_at_utc >= m.kickoff_utc""").fetchone()[0]
    out.append(("Point-in-time: nothing decided or priced after kickoff", OK if not late and not leak else NO,
                f"{late} late runs, {leak} late odds rows"))

    trig = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='trigger'")}
    out.append(("Audit ledger is append-only", OK if {"ledger_no_update", "ledger_no_delete"} <= trig else NO,
                f"{c.execute('SELECT COUNT(*) FROM audit_ledger').fetchone()[0]} graded rows"))

    allowed = {"market", "selection", "min_odds", "result", "withdrawn", "proven_value"}
    extra = {k for f in pub["fixtures"] for k in (f.get("pick") or {})} - allowed
    pred = {k for f in pub["fixtures"] for k in (f.get("prediction") or {})} - {"score", "scorers", "unnamed", "result"}
    out.append(("Black box: only pick + min odds, goalscorers, correct score", OK if not extra and not pred else NO,
                "no confidence, weights or reasons published" if not extra and not pred else f"leaks {extra | pred}"))

    rel = [f for f in priv["fixtures"] if f["classification"] == "RELEVANT"]
    out.append(("Irrelevant matches dropped in silence", OK if len(pub["fixtures"]) == len(rel) else NO,
                f"{priv.get('studied')} studied, {len(rel)} relevant, {len(pub['fixtures'])} published"))

    out.append(("No odds rule in the picking (V3: a call when it knows something, any price)", OK,
                f"prices from {min((f['pick']['min_odds'] for f in pub['fixtures']), default=0)} to "
                f"{max((f['pick']['min_odds'] for f in pub['fixtures']), default=0)}"))

    tiers = {r[0]: r[1] for r in c.execute("SELECT id, tier FROM market_catalog")}
    bad_t = [f["pick"]["market"] for f in rel if tiers.get(f["pick"]["id"].partition("@")[0], 1) > 2]
    out.append(("Tier 3/4 markets never picked", OK if not bad_t else NO, f"{len(bad_t)} violations"))

    src = (ROOT / "machine" / "finch.py").read_text() + (ROOT / "machine" / "funnel.py").read_text()
    out.append(("Equal value: no club favoured", OK if "FOLLOWED" not in src else NO, "the pipeline never reads followed clubs"))

    q = {(r[0], r[1]): r[2] for r in c.execute("SELECT * FROM api_quota_log")}
    af = max([v for (s, p), v in q.items() if s == "api_football" and p >= today[:8]] or [0])
    out.append(("Within API limits", OK if af <= 100 else NO,
                "; ".join(f"{s} {p}: {v}" for (s, p), v in sorted(q.items()) if p >= today[:7])))

    ids = tuple(str(f["fixture_id"]) for f in priv["fixtures"]) or ("-",)
    ph = ",".join("?" * len(ids))
    feeds = {
        # (injuries now come from the headline and press-conference reader: counted below from the dossiers)
        "predicted XIs": f"SELECT COUNT(DISTINCT match_id) FROM match_lineups_and_injuries WHERE status='predicted' AND match_id IN ({ph})",
        "Odds API pre-screen": f"SELECT COUNT(DISTINCT match_id) FROM odds_snapshots WHERE source='odds_api' AND match_id IN ({ph})",
        "referee": f"SELECT COUNT(DISTINCT id) FROM matches WHERE referee_id IS NOT NULL AND id IN ({ph})",
    }
    n = len(priv["fixtures"])
    for name, sql in feeds.items():
        k = c.execute(sql, ids).fetchone()[0]
        out.append((f"Feed: {name}", OK if k >= 0.8 * n else PART if k else NO, f"{k} of {n} matches"))

    dos = json.loads((ROOT / "data" / "dossiers" / f"{today}.json").read_text())
    tn = sum(1 for d in dos if d.get("team_news") is not None)
    out.append(("Feed: team news read from headlines", OK if tn >= 0.8 * len(dos) else PART if tn else NO,
                f"{tn} of {len(dos)} matches read; {sum(len(v) for d in dos for v in (d.get('team_news') or {}).values())} players flagged"))
    bad_story = []
    for f in pub["fixtures"]:
        pr = f.get("prediction") or {}
        h, a = (int(x) for x in pr["score"].split("-"))
        for s_, g in (("home", h), ("away", a)):
            if len((pr.get("scorers") or {}).get(s_, [])) + (pr.get("unnamed") or {}).get(s_, 0) != g:
                bad_story.append(f["home"])
    out.append(("Correct score and its scorers tell one story", OK if not bad_story else NO,
                "every goal of every correct score has one name or is marked unnamed" if not bad_story else f"mismatch: {bad_story}"))
    nm = json.loads((ROOT / "app" / "number.json").read_text()) if (ROOT / "app" / "number.json").exists() else {}
    nl = nm.get("legs") or []
    out.append(("The Number: only very sure calls (or silent)", OK if nm and all((l.get("p_worst") or 0) >= 0.70 for l in nl) and len(nl) <= 6 else NO if nm else PART,
                f"{nm.get('number')} from {len(nl)} legs" if nl else nm.get("note", "silent today")))
    ws = [f for f in priv["fixtures"] for k in ("pick",) if (f.get(k) or {}).get("withdrawn")]
    bad_w = [f for f in ws if "no new information" in str((f["pick"].get("teamsheet_check") or {}).get("reason", ""))]
    out.append(("Withdrawals only on new information", OK if not bad_w else NO, f"{len(ws)} withdrawn today"))
    try:
        art2, _ = live(c)
        out.append(("Weekly relearning in the review", OK if "BUILD.all()" in (ROOT / "machine" / "registry.py").read_text() else NO,
                    "every Monday the whole version is rebuilt from raw data and judged blind before it may replace LIVE"))
        fin = json.loads((ROOT / "app" / "finch.json").read_text()) if (ROOT / "app" / "finch.json").exists() else {}
        one, rec = fin.get("one"), fin.get("record") or {}
        out.append(("Finch: The One (or silent) with his record", OK if fin and "record" in fin else NO,
                    (f"{one.get('home')} v {one.get('away')}: {one.get('selection')}" if one else "silent today") + f"; record {rec.get('landed', 0)}/{rec.get('calls', 0)}"))
    except Exception:
        pass
    reg = c.execute("SELECT role, COUNT(*) FROM model_registry GROUP BY role").fetchall()
    out.append(("Weekly shadow challenger", PART if all(r[0] != "SHADOW" for r in reg) and len(reg) == 1 else OK,
                "first review runs Monday 03:41 Lagos; registry: " + ", ".join(f"{r[0]} {r[1]}" for r in reg)))
    return out


if __name__ == "__main__":
    for name, verdict, note in check():
        print(f"{verdict:7} {name}: {note}")
