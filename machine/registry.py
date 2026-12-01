"""Versions of the Machine: sealing, the version log and the weekly challenger.

Finch built his machine 43 times. Vigil counts its versions the same way:
V1, V2, V3... A version is the score model, the scorer model and the pick
memory together, sealed with one SHA-256 fingerprint that is checked before
every run (a mismatch stops the Machine).

Every Monday (03:41 Lagos) a challenger is built from scratch on the
refreshed history: leak test, blind season-by-season learning, scorer
model, pick memory (with every call the Machine has had graded). It becomes
the next version only if it passes the leak test and, on the most recent
season neither has seen, it reads the scorelines at least as well as the
current one. Otherwise it is deleted and the current version stays sealed.

    python -m machine.registry init     # seal the current models as the LIVE version
    python -m machine.registry shadow   # the weekly challenger
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import date
from pathlib import Path

from . import db
from .v1 import memory_v1 as MEM
from .v1 import score as SC
from .v1 import scorer as SCO

ROOT = Path(__file__).resolve().parents[1]
# the version is its two models; pick memory keeps learning every night (sealed
# by the core seal after each refit), so it is not part of the fingerprint
from .v1 import markets as MKT
FILES = [SC.MODEL, SCO.MODEL, MKT.MODEL]
VERSIONS = ROOT / "data" / "v1" / "versions.json"
NOISE = 0.002     # scoreline log-loss per match within which two versions read the game equally well


def fingerprint() -> str:
    h = hashlib.sha256()
    for p in FILES:
        h.update(p.read_bytes() if p.exists() else b"-")
    return h.hexdigest()


def versions() -> list[dict]:
    return json.loads(VERSIONS.read_text()) if VERSIONS.exists() else []


def live(c=None):
    own = c is None
    c = c or db.connect()
    try:
        r = c.execute("SELECT * FROM model_registry WHERE role='LIVE' ORDER BY promoted_at_utc DESC LIMIT 1").fetchone()
        if not r or r["artifact_path"] != "data/v1":
            return None
        if fingerprint() != r["sha256_hash"]:
            raise RuntimeError(f"LIVE version {r['version_id']} fails its integrity check: refusing to run")
        return {"kind": "v1"}, r["version_id"]
    finally:
        if own:
            c.close()


def _register(c, role: str, name: str, metric, notes: str) -> None:
    if role == "LIVE":
        c.execute("UPDATE model_registry SET role='ARCHIVED' WHERE role='LIVE'")
    c.execute("INSERT OR REPLACE INTO model_registry VALUES (?,?,?,?,?,?,?,?,?)",
              (name, role, "data/v1", fingerprint(), None, metric, db.now(), 1, notes))
    c.commit()


def _log(name: str, rep: dict, scorer: dict, notes: str) -> None:
    v = versions()
    v.append({"version": name, "built": date.today().isoformat(), "notes": notes,
              "blind_matches": rep.get("blind_matches"), "scoreline_logloss": rep.get("scoreline_logloss"),
              "exact_score_hit": rep.get("exact_score_hit_top1"), "model_1x2_logloss": rep.get("model_1x2_logloss"),
              "early_odds_1x2_logloss": rep.get("early_odds_1x2_logloss"),
              "top_name_scored": scorer.get("top_name_scored")})
    VERSIONS.write_text(json.dumps(v, indent=1))


def init(notes: str = "V1: rebuilt from raw data; every probability learned") -> str:
    rep = json.loads(SC.REPORT.read_text())
    sco = json.loads(SCO.REPORT.read_text()) if SCO.REPORT.exists() else {}
    name = f"V{len(versions()) + 1}"
    with db.session() as c:
        _register(c, "LIVE", name, rep.get("scoreline_logloss"), notes)
    _log(name, rep, sco, notes)
    print(name)
    return name


def _latest(rep: dict | None):
    # judged on league matches only, so a version that also learned cups is compared like for like
    ps = (rep or {}).get("per_season_league") or (rep or {}).get("per_season") or {}
    if not ps:
        return None
    return ps[max(ps, key=int)]["logloss"]


def shadow():
    from .brain import data as DATA
    from .v1 import build as BUILD
    old = json.loads(SC.REPORT.read_text()) if SC.REPORT.exists() else None
    backup = {p: p.read_bytes() for p in FILES + [MEM.MEM, SC.REPORT, SCO.REPORT] if p.exists()}
    DATA.build(refresh_current=True)
    rep, sco = BUILD.all()
    ok = rep["leak_test"]["passed"] and (old is None or (_latest(rep) or 9) <= (_latest(old) or 9) + NOISE)
    name = f"V{len(versions()) + 1}"
    with db.session() as c:
        if ok:
            _register(c, "LIVE", name, rep.get("scoreline_logloss"), "weekly challenger promoted")
            _log(name, rep, sco, "weekly challenger: passed the leak test and read the latest unseen season at least as well")
        else:
            for p, b in backup.items():
                p.write_bytes(b)
            _register(c, "SHADOW", name + "-rejected", rep.get("scoreline_logloss"), "deleted; kept in the shadows")
    line = (f"\n## {date.today().isoformat()} weekly review\n- Challenger {name}: latest unseen season log-loss "
            f"{_latest(rep)} vs {_latest(old) if old else '-'}; leak test "
            f"{'passed' if rep['leak_test']['passed'] else 'FAILED'}. " + ("Promoted." if ok else "Deleted; the current version stays."))
    with open(ROOT / "data" / "journal" / "journal.md", "a") as fh:
        fh.write(line + "\n")
    print(line)


def reseal() -> None:
    """Re-fingerprint the LIVE version (after the fingerprint's definition changed)."""
    with db.session() as c:
        c.execute("UPDATE model_registry SET sha256_hash=? WHERE role='LIVE' AND artifact_path='data/v1'", (fingerprint(),))
        c.commit()


if __name__ == "__main__":
    {"init": init, "shadow": shadow, "reseal": reseal}[sys.argv[1] if len(sys.argv) > 1 else "shadow"]()
