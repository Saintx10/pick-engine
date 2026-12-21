import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_slips_are_built_to_the_fixtures_and_odds_asked():
    r = json.loads(subprocess.run(["node", str(ROOT / "tests/slips.mjs"), str(ROOT / "app/core.js")],
                                  capture_output=True, text=True, check=True).stdout)
    assert r["ten"]["legs"] == 10 and r["ten"]["matches"] == 10 and 97 <= r["ten"]["tot"] <= 125
    assert r["three"]["legs"] == 3 and 9.7 <= r["three"]["tot"] <= 12.5
    assert r["five_low"]["legs"] == 0 and "1.30 or more" in r["five_low"]["say"]
    assert r["too_many"]["legs"] == 0 and "Only 12" in r["too_many"]["say"]
    assert r["any"]["legs"] >= 1 and 4.85 <= r["any"]["tot"] <= 6.25
    assert r["asks"] == [{"n": 10, "target": 100}, {"n": 3, "target": 10}, {"n": 5, "target": 1.5},
                         {"n": 0, "target": 20}, {"n": 0, "target": 7}]
