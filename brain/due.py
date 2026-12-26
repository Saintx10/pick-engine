"""Is any match with a pick about to start and still waiting for its final look? Says yes or no, in a second, with nothing installed."""
import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo


def due(now: datetime, folder: Path = Path(__file__).resolve().parents[1] / "store" / "picks") -> bool:
    p = folder / f"{now.date().isoformat()}.json"
    return p.exists() and any(not r.get("late") and timedelta(0) < datetime.fromisoformat(r["kickoff"]) - now < timedelta(minutes=70) for r in json.loads(p.read_text())["picks"])


if __name__ == "__main__":
    print("yes" if due(datetime.now(ZoneInfo("Africa/Lagos"))) else "no")
