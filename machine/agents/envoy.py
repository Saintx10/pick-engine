"""Envoy: social intelligence, communication, humour.

1  THE VOICE    reads how the last graded day went and what tonight holds, and writes the day's voice for the
                app (app/voice.json): a headline and a few lines, warm after a good day, humble after a bad one,
                never boastful, never pushing anyone to stake more. The app shows one line; that is all users see.
2  PLAIN WORDS  every label users read is checked for bookmaker jargon and length; offenders are listed for the
                admin with a plainer wording.
(The worker-side Envoy reads how people use the app: daily users, who came back, which screens they open.)
"""
from __future__ import annotations

import hashlib
import json

from . import ROOT, finding, status, today

VOICE = ROOT / "app" / "voice.json"
JARGON = {"GG/NG": "both teams to score", "DNB": "draw no bet", "O/U": "over/under", "HT/FT": "half-time/full-time",
          "1X2": "match result", "X.5": "goal line", "Multigoals": "total goals range"}

LINES = {
    "high": ["Yesterday went our way. Same discipline tonight: no chasing, no heroes.",
             "Good day yesterday. The trick is to act like it never happened.",
             "Yesterday behaved. Tonight we see if football remembers its manners."],
    "steady": ["Steady as she goes. The board is in, the kettle is on.",
               "Another night, another set of numbers that don't care about our feelings.",
               "Football is chaos. We just bring a clipboard."],
    "humble": ["Yesterday humbled us. The numbers took notes; we took a walk.",
               "Some days the ball is round in the wrong direction. Fresh board tonight.",
               "Bad night. We don't double down; we read it again, calmly."],
    "quiet": ["Quiet board tonight. Saying nothing is also a pick.",
              "Not much worth saying tonight, so we're saying less."],
}
CARE = "Bet only what you can lose. Picks are reads, never promises."


def _last_day() -> dict | None:
    try:
        idx = json.loads((ROOT / "app" / "boards" / "index.json").read_text())
    except Exception:
        return None
    return next((d for d in idx if d["date"] < today() and d.get("landed", 0) + d.get("fell", 0) > 0), None)


def mood(last: dict | None, picks_tonight: int) -> str:
    if picks_tonight == 0:
        return "quiet"
    if not last:
        return "steady"
    r = last["landed"] / (last["landed"] + last["fell"])
    return "high" if r >= 0.75 else "steady" if r >= 0.55 else "humble"


def voice(write: bool = True) -> dict:
    try:
        board = json.loads((ROOT / "app" / "latest.json").read_text())
    except Exception:
        board = {}
    n = len(board.get("fixtures") or [])
    last = _last_day()
    m = mood(last, n)
    day = today()
    pool = LINES[m]
    line = pool[int(hashlib.sha1(day.encode()).hexdigest(), 16) % len(pool)]
    head = (f"{n} {'pick' if n == 1 else 'picks'} tonight" if n else "No picks tonight")
    if last:
        head += f" · yesterday {last['landed']} of {last['landed'] + last['fell']} landed"
    v = {"date": day, "mood": m, "headline": head, "line": line, "care": CARE}
    if write:
        VOICE.write_text(json.dumps(v, indent=1))
    return v


def plain_words() -> list[dict]:
    try:
        board = json.loads((ROOT / "app" / "latest.json").read_text())
    except Exception:
        return []
    out = []
    for r in board.get("fixtures") or []:
        for lab in [r.get("label") or ""] + [m.get("label") or "" for m in r.get("more") or []]:
            hits = [k for k in JARGON if k in lab]
            if hits or len(lab) > 80:
                out.append(finding("watch", f"hard to read: '{lab}'", suggest={k: JARGON[k] for k in hits}))
    return out[:12]


def run(ctx: dict | None = None) -> dict:
    v = voice()
    found = plain_words()
    return {"status": status(found), "findings": found, "voice": v, "summary": f"mood {v['mood']}: {v['line']}"}
