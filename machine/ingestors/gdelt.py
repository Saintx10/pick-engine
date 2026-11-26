"""GDELT 2.0 DOC API (free, no key, one request every 5 seconds): how much the
world is writing about a club, and in what tone, against its own norm."""
from __future__ import annotations

import time
import urllib.parse

import numpy as np

from .. import db
from . import isolated
from .http import get

BASE = "https://api.gdeltproject.org/api/v2/doc/doc"
_last = [0.0]


def _pace():
    wait = 5.5 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()


RELAY = "https://the-machine.showemimomichael99.workers.dev/api/tone?q="


@isolated
def tone(team: str) -> dict | None:
    try:  # through Cloudflare first (GDELT throttles GitHub's shared servers)
        body, _ = get(RELAY + urllib.parse.quote(team), timeout=60, retries=0)
        if "error" in body:
            raise RuntimeError(body["error"])
        tl, vol = body["tone"], body["vol"]
    except Exception:
        q = urllib.parse.quote(f'"{team}" (football OR soccer)')
        _pace()
        tl, _ = get(f"{BASE}?query={q}&mode=timelinetone&timespan=14d&format=json", timeout=40, retries=0)
        _pace()
        vol, _ = get(f"{BASE}?query={q}&mode=timelinevolraw&timespan=14d&format=json", timeout=40, retries=0)
    with db.session() as c:
        db.spend(c, "gdelt", 2)
    t = [p["value"] for p in (tl.get("timeline") or [{}])[0].get("data", [])]
    v = [p["value"] for p in (vol.get("timeline") or [{}])[0].get("data", [])]
    if len(t) < 48:
        return None
    # timeline is in 15-minute steps: last 24h vs the 13 days before
    last, before = np.array(t[-96:]), np.array(t[:-96])
    sd = before.std() or 1.0
    return {"article_count_24h": int(sum(v[-96:])) if v else None, "avg_tone_score": float(last.mean()),
            "tone_zscore": float((last.mean() - before.mean()) / sd)}
