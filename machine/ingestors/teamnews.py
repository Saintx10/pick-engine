"""Team news, read from the headlines like a person would: who is ruled out,
who is a doubt, who is back. Only players in the predicted XI are matched,
by surname, in headlines from the last 72 hours."""
from __future__ import annotations

import re
import urllib.parse
from datetime import datetime, timezone

from . import isolated
from .http import get

URL = "https://the-machine.showemimomichael99.workers.dev/api/headlines?q="
OUT = re.compile(r"\b(ruled out|out for|will miss|to miss|misses|sidelined|suspended|banned|injury blow|"
                 r"won't play|unavailable|out injured|set to miss|faces spell)\b", re.I)
DOUBT = re.compile(r"\b(doubt|doubtful|fitness test|race to be fit|race against time|sent for scans?|scan|late call|fitness concern|injury scare|limps off|sweating over)\b", re.I)
BACK = re.compile(r"\b(returns|return to training|back in (the )?squad|fit again|available again|back from injury)\b", re.I)


def _surname(name: str) -> str:
    parts = [p for p in re.split(r"[\s.]+", name) if len(p) > 2]
    return parts[-1] if parts else name


@isolated
def read(team: str, xi: list[str]) -> dict:
    body, _ = get(URL + urllib.parse.quote(team), timeout=40, retries=1)
    now = datetime.now(timezone.utc)
    status = {}
    for it in body.get("items", []):
        try:
            age = (now - datetime.fromisoformat(it["date"].replace("Z", "+00:00"))).total_seconds() / 3600
        except Exception:
            continue
        if age > 72:
            continue
        text = f"{it.get('title', '')}. {it.get('summary', '')}"
        for name in xi:
            sn = _surname(name)
            if len(sn) < 3 or not re.search(rf"\b{re.escape(sn)}\b", text, re.I):
                continue
            # a sentence about this player
            for sent in re.split(r"(?<=[.!?])\s+", text):
                if not re.search(rf"\b{re.escape(sn)}\b", sent, re.I):
                    continue
                if BACK.search(sent):
                    status.setdefault(name, ("back", it["title"]))
                elif OUT.search(sent):
                    status[name] = ("out", it["title"])
                elif DOUBT.search(sent) and status.get(name, ("",))[0] != "out":
                    status[name] = ("doubt", it["title"])
    return {n: {"status": s, "headline": h} for n, (s, h) in status.items()}
