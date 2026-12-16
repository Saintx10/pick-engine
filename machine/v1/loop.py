"""The feedback loop: what the Machine knows about itself, every night.

Nightly (after grading):
    every market it took seriously is graded (the slate), confident misses
    are written down as blind spots, and pick memory is refit with them.
Weekly: the challenger (registry.shadow) relearns everything from scratch.

    python -m machine.v1.loop nightly
    python -m machine.v1.loop learn     # learn from the days before V1 existed
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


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


if __name__ == "__main__":
    {"nightly": nightly, "learn": learn}[sys.argv[1]]()
