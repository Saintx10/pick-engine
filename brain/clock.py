"""How long the robot has worked, for the owner's app: python -m brain.clock "Name of the run" <when it started, in seconds>. Nothing installed.
And when each brain last learned: python -m brain.clock --learned <folder of study/<sport>.json>.
And what the helpers did from here: --did <who> <how> <words>, and how a repair stands: --fix <key> <state> <file with said, why, edits>.
And how the exams went: --exams, which the Coach in the owner's app reads (public/exams.json)."""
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


def exams(store: Path = FILE.parents[1] / "store", file: Path = FILE.with_name("exams.json")) -> dict:
    """What each sport's brain may pick from, and how it did on games it had never seen. What it lost or won back since last time is said aloud."""
    old, out = json.loads(file.read_text()) if file.exists() else {}, {}
    for p in [store / "exam.json", *sorted((store / "games").glob("*_exam.json"))]:
        x, sport = json.loads(p.read_text()), p.stem.split("_")[0] if "_" in p.stem else "football"
        if sport in ("hockey", "rugby"):                                              # taken out (games.ON)
            continue
        s = x["subjects"]; r = x.get("firm") or x["leagues"]
        out[sport] = {"landed": r["landed"], "missed": r["missed"], "to": x["exam_to"], "may": [k for k, v in s.items() if v.get("earned")], "not": [k for k, v in s.items() if not v.get("earned")]}
        was = old.get(sport)
        if was and was != out[sport]:
            lost, back = [k for k in was["may"] if k in out[sport]["not"]], [k for k in was["not"] if k in out[sport]["may"]]
            did("coach", "look" if lost else "fine", f"{sport.capitalize()} sat its exam again: {r['landed']:,} landed, {r['missed']:,} missed" + (f". It may no longer pick from {', '.join(lost)}" if lost else "") + (f". It may pick from {', '.join(back)} again" if back else ""))
    file.write_text(json.dumps(out, separators=(",", ":")))
    return out


if __name__ == "__main__" and sys.argv[1] == "--exams":
    exams()
elif __name__ == "__main__" and sys.argv[1] == "--learned":
    learned(Path(sys.argv[2]))
elif __name__ == "__main__" and sys.argv[1] == "--did":
    did(*sys.argv[2:5])
elif __name__ == "__main__" and sys.argv[1] == "--fix":
    fix(sys.argv[2], sys.argv[3], json.loads(Path(sys.argv[4]).read_text()) if len(sys.argv) > 4 else {})
elif __name__ == "__main__":
    note(sys.argv[1], int(sys.argv[2]), time.time())
