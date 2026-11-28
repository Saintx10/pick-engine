"""The Machine's core and its guardrails (Finch's rules).

Core memory  = who the Machine is: parameter weights and gates, calibrated
               signal coefficients, market licences, the market audit.
               It changes ONLY in the weekly dream, and only through a gate.
Short-term   = what it saw today: the API cache, working files, moods.
               Wiped every night at midnight (Lagos), before the day's run.

Every dream ends with `seal()`: a fingerprint of the core is written to
core.lock and a snapshot is kept. Every midnight `reset()` checks the
fingerprint. If anything (or anyone, me included) changed the core outside a
dream, the Machine restores its last sealed self and writes that down.

    python -m machine.core reset    # nightly
    python -m machine.core seal     # end of the weekly dream
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from .config import TIMEZONE

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "data" / "state"
SNAP = STATE / "core_snapshot"
LOCK = STATE / "core.lock"
SHORT = [ROOT / "data" / "cache", STATE / "short"]
# the core: the own brain, its pick memory and the market audit (paths from the repo root)
# (the score model itself is too large for the snapshot; it is sealed by the
# version fingerprint checked before every run, and lives on the models branch)
CORE = ["data/v1/scorer_model.pkl", "data/v1/memory.json", "data/state/market_audit.json"]
JOURNAL = ROOT / "data" / "journal" / "journal.md"


def _hash(p: Path) -> str | None:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def _now() -> str:
    return datetime.now(ZoneInfo(TIMEZONE)).isoformat(timespec="minutes")


def _journal(text: str):
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    with open(JOURNAL, "a") as fh:
        fh.write(text + "\n")


def seal(reason: str = "weekly dream") -> dict:
    SNAP.mkdir(parents=True, exist_ok=True)
    lock = {"sealed_at": _now(), "reason": reason, "files": {}}
    for name in CORE:
        p = ROOT / name
        if p.exists():
            shutil.copy2(p, SNAP / name.replace("/", "__"))
            lock["files"][name] = _hash(p)
    LOCK.write_text(json.dumps(lock, indent=1))
    return lock


def reset() -> dict:
    """Midnight: forget the day, verify the core, rebuild from it.
    Safe to call on every run: the wipe happens once per Lagos day."""
    today = _now()[:10]
    marker = STATE / "last_reset.json"
    done = json.loads(marker.read_text()).get("day") == today if marker.exists() else False
    wiped = 0
    for d in ([] if done else SHORT):
        if d.exists():
            wiped += sum(1 for f in d.rglob("*") if f.is_file())
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps({"day": today}))
    report = {"at": _now(), "wiped_files": wiped, "restored": [], "already_reset_today": done}
    if not LOCK.exists():
        seal("first seal")
        report["note"] = "core sealed for the first time"
    lock = json.loads(LOCK.read_text())
    for name, h in lock["files"].items():
        p = ROOT / name if "/" in name else STATE / name
        snap = SNAP / name.replace("/", "__")
        if _hash(p) != h and snap.exists():
            shutil.copy2(snap, p)
            report["restored"].append(name)
    from . import db
    with db.session() as c:
        r = c.execute("SELECT version_id FROM model_registry WHERE role='LIVE' ORDER BY promoted_at_utc DESC LIMIT 1").fetchone()
    report["identity"] = {"version": r[0] if r else None, "sealed_at": lock["sealed_at"]}
    line = (f"\n## {report['at'][:10]} midnight\n- Short-term memory wiped ({wiped} files). "
            f"Rebuilt from core v{report['identity']['version']} sealed {lock['sealed_at']}.")
    if report["restored"]:
        line += " Core had been changed outside a dream: restored " + ", ".join(report["restored"]) + "."
    if not done or report["restored"]:
        _journal(line)
    return report


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "reset"
    print(json.dumps(reset() if cmd == "reset" else seal(" ".join(sys.argv[2:]) or "manual seal"), indent=1))
