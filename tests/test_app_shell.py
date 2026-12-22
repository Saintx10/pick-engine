import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_the_service_worker_lets_club_crests_through():
    """Until 22 Dec 2026 it fetched ESPN's crests itself, which the page's own security policy refuses: no club had one."""
    r = json.loads(subprocess.run(["node", str(ROOT / "tests/shell.mjs"), str(ROOT / "app")],
                                  capture_output=True, text=True, check=True).stdout)
    assert r == {"crest": False, "own": True, "missing": []}


def test_the_page_may_load_pictures_from_the_crest_host():
    assert "https://a.espncdn.com" in re.search(r"img-src ([^;]*)", (ROOT / "app/_headers").read_text())[1]


def test_worker_and_app_name_the_same_version():
    app = re.search(r'const C = "([^"]+)"', (ROOT / "app/sw.js").read_text())[1]
    assert f'APP_CACHE = "{app}"' in (ROOT / "worker/index.js").read_text()


def test_the_club_directory_holds_crests_and_colours():
    d = json.loads((ROOT / "app/clubs.json").read_text())
    assert d["clubs"]["Arsenal"][:2] == ["359", "e20520"] and d["leagues"]["eng.1"][1] == "23"
    assert len(d["clubs"]) > 1500 and sum(1 for c in d["clubs"].values() if c[0]) > 1100
    assert all(re.fullmatch(r"([0-9a-f]{6})?", h) for c in d["clubs"].values() for h in c[1:3])
