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
BUZZ = "https://the-machine.showemimomichael99.workers.dev/api/buzz?q="


def buzz(team: str) -> dict | None:
    """Fallback when GDELT refuses: Bing News headlines, counted and toned."""
    body, _ = get(BUZZ + urllib.parse.quote(team), timeout=40, retries=1)
    rows = body.get("items") or []
    if not rows:
        return None
    last = [r["tone"] for r in rows if r["age_h"] <= 24]
    before = [r["tone"] for r in rows if 24 < r["age_h"] <= 24 * 14]
    sd = float(np.std(before)) if len(before) > 2 else 1.0
    t_last = float(np.mean(last)) if last else 0.0
    return {"article_count_24h": len(last), "avg_tone_score": t_last,
            "tone_zscore": (t_last - (float(np.mean(before)) if before else 0.0)) / (sd or 1.0)}


@isolated
def tone(team: str) -> dict | None:
    try:
        return _gdelt(team)
    except Exception:
        return buzz(team)


def _gdelt(team: str) -> dict | None:
    """GDELT through the Cloudflare relay (GDELT throttles GitHub's servers)."""
    body, _ = get(RELAY + urllib.parse.quote(team), timeout=60, retries=0)
    if "error" in body:
        raise RuntimeError(body["error"])
    tl, vol = body["tone"], body["vol"]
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
