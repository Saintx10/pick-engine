"""The one league list (worker/leagues.json): the brain, Finch and the every-match list read the same competitions."""
import json
import re
from pathlib import Path

from machine import config as C
from machine import freefeed as F

ROOT = Path(__file__).resolve().parents[1]
L = json.loads((ROOT / "worker" / "leagues.json").read_text())
ALL = [x for g in ("top", "europe", "americas", "nations") for x in L[g]]


def test_owner_list():
    assert len(L["top"]) == 11 and len(L["europe"]) == 3 and len(L["americas"]) == 4 and L["nations"]
    assert len({x["id"] for x in ALL}) == len(ALL) and len({x["slug"] for x in ALL}) == len(ALL)


def test_brain_and_finch_read_it():
    assert C.WATCH == {x["id"] for x in ALL}
    assert set(F._slugs().values()) == {x["slug"] for x in ALL}      # Finch and the night run fetch these and only these


def test_worker_reads_it():
    js = (ROOT / "worker" / "index.js").read_text()
    assert 'import LEAGUES from "./leagues.json"' in js
    m = re.search(r"const FX_PARTS = (.+);", js)
    assert m and '"' not in m.group(1)                              # no hand-written slugs left in the every-match list
