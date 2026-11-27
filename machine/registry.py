"""Model registry, sealing and the weekly Shadow Challenger, for the own brain.

LIVE     the sealed brain the daily run uses: its SHA-256 (mind + pick
         memory) is checked before every run; a mismatch stops the Machine
SHADOW   a challenger built in the weekly window that was not promoted
ARCHIVED every brain that used to be LIVE

Weekly (Monday 03:41 Lagos):
    1. the history is refreshed with the week's results
    2. a challenger brain is rebuilt from scratch: point-in-time replay, the
       leak test, blind season-by-season learning, trust per league
    3. pick memory is refit with the Machine's own graded picks on top
    4. the challenger replaces LIVE only if it passes the leak test and its
       blind results are no worse than LIVE's (within noise); its trust in
       itself may move at most MAX_STEP per league per week
    5. the journal records what changed

    python -m machine.registry init     # register the current brain as LIVE
    python -m machine.registry shadow   # the weekly window
"""
from __future__ import annotations

import hashlib
import json
import pickle
import shutil
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from . import db
from .brain import mind as M
from .brain import memory as MEMO

ROOT = Path(__file__).resolve().parents[1]
FILES = [M.MIND, MEMO.MEM]
MAX_STEP = 0.05
NOISE = 0.0005    # log-loss per match within which two brains are "the same"


def fingerprint() -> str:
    h = hashlib.sha256()
    for p in FILES:
        h.update(p.read_bytes() if p.exists() else b"-")
    return h.hexdigest()


def live(c=None) -> tuple[dict, str] | None:
    """The sealed LIVE brain, after checking its fingerprint:
    -> ({"kind": "brain", "trust": ..., "cal": pick-memory model}, version)."""
    own = c is None
    c = c or db.connect()
    try:
        r = c.execute("SELECT * FROM model_registry WHERE role='LIVE' ORDER BY promoted_at_utc DESC LIMIT 1").fetchone()
        if not r or r["artifact_path"] != "data/brain":
            return None
        if fingerprint() != r["sha256_hash"]:
            raise RuntimeError(f"LIVE brain {r['version_id']} fails its integrity check: refusing to run")
        art = M.load()
        return {"kind": "brain", "trust": art["trust"]["w"], "earned": art["trust"]["verdict"],
                "cal": MEMO.model()}, r["version_id"]
    finally:
        if own:
            c.close()


def register(c, role: str, report: dict, notes: str = "") -> str:
    version = "b" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M")
    if role == "LIVE":
        c.execute("UPDATE model_registry SET role='ARCHIVED' WHERE role='LIVE'")
    c.execute("INSERT OR REPLACE INTO model_registry VALUES (?,?,?,?,?,?,?,?,?)",
              (version, role, "data/brain", fingerprint(), None, report.get("own_logloss_1x2"),
               db.now(), 1, notes))
    c.commit()
    return version


def init():
    rep = json.loads(M.REPORT.read_text())
    with db.session() as c:
        v = register(c, "LIVE", rep, "first own brain")
    print(v)


def _cap(new: dict, old: dict) -> dict:
    return {lg: round(min(old.get(lg, 0.0) + MAX_STEP, max(old.get(lg, 0.0) - MAX_STEP, w)), 3)
            for lg, w in new.items()}


def shadow():
    from .brain import data as DATA
    old_rep = json.loads(M.REPORT.read_text()) if M.REPORT.exists() else None
    old_art = M.load()
    backup = {p: p.read_bytes() for p in FILES + [M.REPORT] if p.exists()}
    DATA.build(refresh_current=True)
    new_rep = M.build()                      # writes mind.pkl + report
    M._ART = None
    art = M.load()
    if old_art:                              # trust moves at most MAX_STEP a week
        art["trust"]["w"] = _cap(art["trust"]["w"], old_art["trust"]["w"])
        with open(M.MIND, "wb") as fh:
            pickle.dump(art, fh)
    MEMO.refresh()
    ok = new_rep["leak_test"]["passed"] and (
        old_rep is None or new_rep["own_logloss_1x2"] <= old_rep["own_logloss_1x2"] + NOISE)
    with db.session() as c:
        if ok:
            v = register(c, "LIVE", new_rep, "promoted: passed the leak test, blind results held up")
        else:
            v = register(c, "SHADOW", new_rep, "kept in the shadows")
            for p, b in backup.items():      # LIVE stays exactly as sealed
                p.write_bytes(b)
    line = (f"\n## {date.today().isoformat()} weekly review\n- Challenger brain {v}: blind 1X2 log-loss "
            f"{new_rep['own_logloss_1x2']} (market {new_rep['market_logloss_1x2']}); leak test "
            f"{'passed' if new_rep['leak_test']['passed'] else 'FAILED'}. " + ("Promoted." if ok else "Not promoted.") +
            f" Trust earned in: {', '.join(new_rep['leagues_earned']) or 'no league yet'}.")
    with open(ROOT / "data" / "journal" / "journal.md", "a") as fh:
        fh.write(line + "\n")
    print(line)


if __name__ == "__main__":
    {"init": init, "shadow": shadow}[sys.argv[1] if len(sys.argv) > 1 else "shadow"]()
