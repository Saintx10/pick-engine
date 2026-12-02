"""An outside clock on every day's calls.

When a day is published, its calls (the Machine's picks, The One, The Number)
are written to data/v1/stamps/<day>-<HHMM>.json and stamped with
OpenTimestamps: the file's fingerprint goes to public calendar servers and,
within hours, into a Bitcoin block. Anyone can later check that this exact
file existed at that time (before kickoff) with the free `ots verify` tool,
without trusting Vigil, GitHub or us. Nightly, pending stamps are upgraded
to their finished Bitcoin proofs.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "data" / "v1" / "stamps"
TZ = ZoneInfo("Africa/Lagos")
KEEP = ("fixture_id", "kickoff", "competition", "home", "away", "market", "selection", "id", "p_base", "p_worst",
        "min_odds")


def _ots() -> str | None:
    return shutil.which("ots")


def record(day: str) -> Path | None:
    """Write and stamp the day's calls as they stand now (only if they changed since the last stamp)."""
    doc = json.loads((ROOT / "data" / "picks" / f"{day}.json").read_text())
    calls = {"date": day, "rules": doc.get("rules"), "model": doc.get("model_version"),
             "machine": [{**{k: r.get(k) for k in KEEP if k in r}, **{k: (r.get("pick") or {}).get(k) for k in KEEP
                                                                       if k in (r.get("pick") or {})}}
                         for r in doc.get("fixtures", []) if r.get("classification") == "RELEVANT" and r.get("pick")],
             "the_one": doc.get("the_one")}
    try:
        calls["the_number"] = json.loads((ROOT / "app" / "number.json").read_text())
        if calls["the_number"].get("date") != day:
            calls["the_number"] = None
    except Exception:
        calls["the_number"] = None
    body = json.dumps(calls, sort_keys=True, indent=1, default=str)
    DIR.mkdir(parents=True, exist_ok=True)
    prev = sorted(DIR.glob(f"{day}-*.json"))
    if prev and prev[-1].read_text() == body:
        return prev[-1]
    path = DIR / f"{day}-{datetime.now(TZ).strftime('%H%M')}.json"
    path.write_text(body)
    if _ots():
        try:
            subprocess.run([_ots(), "stamp", str(path)], check=True, capture_output=True, timeout=120)
        except Exception as exc:
            print("stamp", exc)
    else:
        print("stamp: OpenTimestamps client not installed; file kept unstamped")
    return path


def upgrade() -> int:
    """Turn pending stamps into finished Bitcoin proofs (they need a few hours)."""
    if not _ots():
        return 0
    n = 0
    for p in DIR.glob("*.ots"):
        r = subprocess.run([_ots(), "upgrade", str(p)], capture_output=True, text=True, timeout=120)
        n += "Success" in (r.stdout + r.stderr)
        for bak in DIR.glob("*.ots.bak"):
            bak.unlink()
    return n
