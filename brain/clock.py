"""How long the robot has worked, for the owner's app: python -m brain.clock "Name of the run" <when it started, in seconds>. Nothing installed.
And when each brain last learned: python -m brain.clock --learned <folder of study/<sport>.json>."""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

FILE = Path(__file__).resolve().parents[1] / "public" / "robot.json"


def note(name: str, start: int, end: float, file: Path = FILE) -> dict:
    d = json.loads(file.read_text()) if file.exists() else {"months": {}, "runs": []}
    took, month = int(end - start) + 8, datetime.fromtimestamp(end, timezone.utc).strftime("%Y-%m")       # 8: GitHub's own coming and going
    d["months"][month] = d["months"].get(month, 0) + -(-took // 60)
    d["months"] = dict(sorted(d["months"].items())[-3:])
    d["runs"] = [{"name": name, "at": int(start) * 1000, "took": took}, *d["runs"]][:10]
    file.write_text(json.dumps(d, separators=(",", ":")))
    return d


def learned(folder: Path, file: Path = FILE.with_name("learned.json")) -> dict:
    d = json.loads(file.read_text()) if file.exists() else {}
    for p in folder.rglob("study/*.json"):
        x = json.loads(p.read_text()); d[p.stem] = {**x, "took_at": x["at"] if x["took"] else d.get(p.stem, {}).get("took_at")}
    file.write_text(json.dumps(d, separators=(",", ":")))
    return d


if __name__ == "__main__" and sys.argv[1] == "--learned":
    learned(Path(sys.argv[2]))
elif __name__ == "__main__":
    note(sys.argv[1], int(sys.argv[2]), time.time())
