"""The morning upgrade log for the app (app/upgrade.json): for each brain, the last duel and how often a new
one has taken over. Written after the morning duels (upgrade.yml) so THE MIND can show what happened.

    python -m machine.blackbox.upgrades
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BRAINS = [("versions2.json", "Match brain"), ("versions.json", "Simulation brain"), ("versions_nat.json", "National teams' brain")]
OUT = ROOT / "app" / "upgrade.json"


def export() -> dict:
    out = []
    for f, name in BRAINS:
        p = ROOT / "data" / "v1" / "blackbox" / f
        v = json.loads(p.read_text()) if p.exists() else []
        if not v:
            continue
        last, won = v[-1], [x for x in v if x.get("adopted")]
        out.append({"name": name, "date": last.get("date"), "took_over": bool(last.get("adopted")),
                    "tries": len(v), "wins": len(won), "last_win": won[-1]["date"] if won else None,
                    "version": (won[-1] if won else last).get("version")})
    doc = {"brains": out}
    OUT.write_text(json.dumps(doc, indent=1))
    return doc


if __name__ == "__main__":
    print(json.dumps(export(), indent=1))
