"""Team news, read from the headlines like a person would: who is ruled out,
who is a doubt, who is back. Two sources: injury news, and the reports of
the manager's press conference (what he said, as the papers wrote it up).
Only players in the predicted XI are matched, by surname, in items from the
last 72 hours. The press conference can also hint at rotation."""
from __future__ import annotations

import re
import os
import urllib.parse
from datetime import datetime, timezone

from . import isolated
from .http import get

URL = "https://the-machine.showemimomichael99.workers.dev/api/headlines?q="
OUT = re.compile(r"\b(ruled out|out for|will miss|to miss|misses|sidelined|suspended|banned|injury blow|"
                 r"won't play|unavailable|out injured|set to miss|faces spell|won't be risked|will not be risked|"
                 r"not be available|won't feature|will not feature|is out|are out|not in the squad|confirms .{0,30} out)\b", re.I)
DOUBT = re.compile(r"\b(doubt|doubtful|fitness test|race to be fit|race against time|sent for scans?|scan|late call|"
                   r"fitness concern|injury scare|limps off|sweating over|50-50|touch and go|being assessed|"
                   r"assess|game-time decision|we will see|day to day)\b", re.I)
BACK = re.compile(r"\b(returns|return to training|back in (the )?squad|fit again|available again|back from injury|"
                  r"in contention|fit to play|back available|will return|is available|are available)\b", re.I)
ROTATE = re.compile(r"\b(rotate|rotation|fresh legs|rest (some|a few|players)|changes to the (side|team)|"
                    r"manage (his|their|the) minutes|squad players)\b", re.I)


def _surname(name: str) -> str:
    parts = [p for p in re.split(r"[\s.]+", name) if len(p) > 2]
    return parts[-1] if parts else name


@isolated
def read(team: str, xi: list[str]) -> dict:
    items = []
    for kind in ("injury", "presser"):
        try:
            body, _ = get(URL + urllib.parse.quote(team) + ("&kind=presser" if kind == "presser" else ""),
                          timeout=40, retries=1,
                          headers={"Authorization": "Bearer " + os.environ["AGENT_KEY"]} if os.environ.get("AGENT_KEY") else None)
            items += [{**it, "kind": kind} for it in body.get("items", [])]
        except Exception as exc:
            print("teamnews", team, kind, exc)
    now = datetime.now(timezone.utc)
    status = {}
    rotation = None
    for it in items:
        try:
            age = (now - datetime.fromisoformat(it["date"].replace("Z", "+00:00"))).total_seconds() / 3600
        except Exception:
            continue
        if age > 72:
            continue
        text = f"{it.get('title', '')}. {it.get('summary', '')}"
        if it["kind"] == "presser" and ROTATE.search(text) and not rotation:
            rotation = it["title"]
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
    out = {n: {"status": s, "headline": h} for n, (s, h) in status.items()}
    if rotation:
        out["_rotation"] = {"status": "rotation hinted", "headline": rotation}
    return out
