"""python -m machine.agents night | gate | <agent>

night  run all five, keep the reports in data/agents/ (never committed), file them with the worker
gate   the sentinel's pre-commit check over the staged files (redacts any secret found; exit 1 if it had to)
"""
from __future__ import annotations

import importlib
import json
import os
import sys
import time
import traceback
import urllib.request

from . import ORDER, OUT, today

SITE = os.environ.get("BLACKBOX_URL", "https://the-machine.showemimomichael99.workers.dev")


def run_one(name: str) -> dict:
    t = time.time()
    try:
        rep = importlib.import_module(f"machine.agents.{name}").run({})
    except Exception as exc:
        rep = {"status": "fault", "findings": [{"level": "fault", "what": "the agent itself failed",
                                                "error": "".join(traceback.format_exception_only(exc)).strip()[:300]}]}
    rep["took_s"] = round(time.time() - t, 2)
    return rep


def file_reports(day: str, reports: dict) -> str:
    key = os.environ.get("AGENT_KEY")
    if not key:
        return "AGENT_KEY not set: kept locally only"
    body = json.dumps({"day": day, "reports": reports}, default=str).encode()
    req = urllib.request.Request(f"{SITE}/api/admin/ingest", data=body, method="POST",
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                                          "User-Agent": "blackbox-agents"})
    try:
        return urllib.request.urlopen(req, timeout=30).read().decode()[:200]
    except Exception as exc:
        return f"filing failed: {exc!r}"[:200]


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "night"
    if cmd == "gate":
        from .sentinel import gate
        found = gate()
        for f in found:
            print("SENTINEL:", f["what"], f.get("kinds"))
        return 1 if found else 0
    names = ORDER if cmd == "night" else [cmd]
    day = today()
    reports = {n: run_one(n) for n in names}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{day}.json").write_text(json.dumps(reports, indent=1, default=str))
    for n, r in reports.items():
        print(f"{n:10s} {r.get('status'):6s} {r.get('summary', '')}")
    if cmd == "night":
        print("filed:", file_reports(day, reports))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
