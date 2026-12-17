"""The five agents: internal staff of the Machine. Admin-only; nothing here reaches the user app.

    sentinel    security and privacy: secrets never committed, no personal data published, internals kept internal
    envoy       social intelligence: the day's voice for users (tone, humour), plain-language checks
    strategist  strategy and game theory: blind-tested calibration that the pick selection uses, portfolio reads
    mechanic    system maintenance: pipeline health, freshness, faults, self-tests
    archivist   data organisation: inventory, pruning, compaction, match tapes from event feeds

Each module exposes run(ctx) -> report (a JSON-able dict with "status": ok | watch | fault, and "findings").
`python -m machine.agents night` runs them all and files the reports with the worker (AGENT_KEY);
`python -m machine.agents gate` is the sentinel's pre-commit gate.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
TZ = ZoneInfo("Africa/Lagos")
OUT = ROOT / "data" / "agents"          # gitignored: reports are private (the repository is public)

ORDER = ("mechanic", "archivist", "strategist", "envoy", "sentinel")


def today() -> str:
    return datetime.now(TZ).date().isoformat()


def status(findings: list[dict]) -> str:
    lv = {f.get("level") for f in findings}
    return "fault" if "fault" in lv else "watch" if "watch" in lv else "ok"


def finding(level: str, what: str, **kw) -> dict:
    return {"level": level, "what": what, **kw}
