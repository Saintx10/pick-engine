"""Small public feeds for the app (no engine internals)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build_history(picks_dir: Path | None = None, out: Path | None = None, days: int = 45) -> dict:
    """Day-by-day results for the Record tab: picks won, Pick of the Day."""
    picks_dir = picks_dir or ROOT / "data" / "picks"
    out = out or ROOT / "app" / "history.json"
    rows = []
    for path in sorted(picks_dir.glob("20*.json"), reverse=True)[:days]:
        doc = json.loads(path.read_text())
        fx = [f for f in doc.get("fixtures", []) if f.get("verdict") == "PICK"]
        settled = [f for f in fx if f["pick"].get("result") in ("win", "lose")]
        potd = next((f for f in fx if f.get("pick_of_the_day")), None)
        rows.append({"date": doc["date"], "picks": len(fx), "settled": len(settled),
                     "wins": sum(1 for f in settled if f["pick"]["result"] == "win"),
                     "potd": {"match": f"{potd['home']} v {potd['away']}",
                              "selection": f"{potd['pick']['market']}: {potd['pick']['selection']}",
                              "result": potd["pick"].get("result")} if potd else None})
    feed = {"days": rows}
    out.write_text(json.dumps(feed, indent=1))
    return feed


if __name__ == "__main__":
    print(json.dumps(build_history(), indent=1)[:600])
