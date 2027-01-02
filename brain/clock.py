"""How long the robot has worked, for the owner's app: python -m brain.clock "Name of the run" <when it started, in seconds>. Nothing installed.
And when each brain last learned: python -m brain.clock --learned <folder of study/<sport>.json>.
And what the helpers did from here: --did <who> <how> <words>, and how a repair stands: --fix <key> <state> <file with said, why, edits>."""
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


def did(who: str, how: str, what: str, file: Path = FILE) -> dict:
    d = json.loads(file.read_text()) if file.exists() else {"months": {}, "runs": []}
    d["did"] = [{"who": who, "how": how, "what": what[:240], "n": 1, "at": int(time.time() * 1000)}, *d.get("did", [])][:30]
    file.write_text(json.dumps(d, separators=(",", ":")))
    return d


def fix(key: str, state: str, about: dict, file: Path = FILE) -> dict:
    """ready: every test passed. failed: one didn't. live and gone: the owner decided."""
    d = json.loads(file.read_text()) if file.exists() else {"months": {}, "runs": []}
    old = next((x for x in d.get("fixes", []) if x["key"] == key), {})
    d["fixes"] = [{**old, **about, "key": key, "state": state, "at": int(time.time() * 1000)}, *[x for x in d.get("fixes", []) if x["key"] != key]][:12]
    file.write_text(json.dumps(d, separators=(",", ":")))
    return d


if __name__ == "__main__" and sys.argv[1] == "--learned":
    learned(Path(sys.argv[2]))
elif __name__ == "__main__" and sys.argv[1] == "--did":
    did(*sys.argv[2:5])
elif __name__ == "__main__" and sys.argv[1] == "--fix":
    fix(sys.argv[2], sys.argv[3], json.loads(Path(sys.argv[4]).read_text()) if len(sys.argv) > 4 else {})
elif __name__ == "__main__":
    note(sys.argv[1], int(sys.argv[2]), time.time())
