"""The five agents work around the clock and the app can see it: a day of minute beats on a real SQLite."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_every_agent_works_all_day_and_says_so(tmp_path):
    out = subprocess.run(["node", "--no-warnings", str(ROOT / "tests" / "mind.mjs"), str(ROOT / "worker"), str(tmp_path)],
                         capture_output=True, text=True, check=True).stdout
    d = json.loads(out.strip().splitlines()[-1])
    assert set(d["crew"]) == {"ade", "kemi", "tunde", "bisi", "femi"}
    for k, a in d["crew"].items():
        assert a["on"] and a["last"] and a["fresh"], k                       # on duty, and its latest line is recent
        assert a["rounds"] >= 0.8 * 24 * 60 / a["every"] * 11 / 24, k          # since the Lagos day began (11:00 UTC)
