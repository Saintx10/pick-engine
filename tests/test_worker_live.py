import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_livescore_stands_in_for_espn(tmp_path):
    out = subprocess.run(["node", str(ROOT / "tests/worker_live.mjs"), str(ROOT / "worker/index.js"), str(tmp_path / "w.mjs")],
                         capture_output=True, text=True, check=True).stdout.splitlines()
    e, r = json.loads(out[0]), json.loads(out[1])
    assert e["state"] == "in" and e["detail"] == "45'+2'" and e["score"] == "1-1" and e["hg1"] == 1
    assert e["goals"] == [[36, 1, 1], [59, 2, 2]] and e["cards"] == [[40, 1, 2, False], [70, 2, 1, True]]
    assert e["hc"] == 6 and e["ts"] == 19 and e["hr"] == 1
    assert r["live"] == "1-1" and r["options"] > 0
