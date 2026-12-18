"""app/brain.json: what the brain did and how it is teaching itself, for every user's CORE screen.

Public by design (the repository and the app are public): only counts, chances and dates. No ids beyond the
night's own fixtures, no secrets, no internals the Sentinel keeps private.

    run      tonight's work: fixtures studied, matches read, futures played, picks published
    curve    the mirror: what it said against what landed, by band, before and after the strategist's correction
    loop     the strategist's blind test (how much each correction helped on nights it never saw)
    nights   the last 14 graded nights: picks and how many landed
    brains   the morning duels (rebuilt from scratch; the new one stays only if it reads the last two weeks better)

    python -m machine.showcase
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
PICKS, APP = ROOT / "data" / "picks", ROOT / "app"
TZ = ZoneInfo("Africa/Lagos")
BANDS = [(0.50, 0.60), (0.60, 0.65), (0.65, 0.70), (0.70, 0.75), (0.75, 0.80), (0.80, 0.85), (0.85, 0.97)]


def _j(p: Path, default=None):
    try:
        return json.loads(p.read_text())
    except Exception:
        return default


def curve(rows: list[dict]) -> list[dict]:
    from .agents import strategist as SG
    out = []
    for lo, hi in BANDS:
        b = [r for r in rows if lo <= r["p"] < hi]
        if len(b) < 20:
            continue
        said = sum(r["p"] for r in b) / len(b)
        fixed = sum(SG.chance(r["p"], None, r.get("normal")) for r in b) / len(b)
        out.append({"said": round(said, 3), "fixed": round(fixed, 3), "landed": round(sum(r["won"] for r in b) / len(b), 3),
                    "n": len(b)})
    return out


def nights(k: int = 14) -> list[dict]:
    out = []
    for f in sorted(PICKS.glob("20??-??-??.json"))[::-1]:
        doc = _j(f, {}) or {}
        res = [r["pick"].get("result") for r in doc.get("fixtures") or [] if r.get("pick")]
        done = [x for x in res if x in ("win", "lose")]
        if done:
            out.append({"day": f.stem, "picks": len(done), "landed": done.count("win")})
        if len(out) >= k:
            break
    return out[::-1]


def run_stats() -> dict:
    b = _j(APP / "latest.json", {}) or {}
    fx = b.get("fixtures") or []
    return {"date": b.get("date"), "at": b.get("generated_at"), "studied": b.get("studied") or len(fx) + len(b.get("irrelevant") or []),
            "read": len(fx) + len(b.get("irrelevant") or []), "picks": sum(1 for r in fx if r.get("market") or r.get("pick")),
            "futures_each": 60000, "scenarios": 12}


def build() -> dict:
    from .agents import strategist as SG
    from . import loop as LP
    days = LP.memory()
    rows = [{"day": d, "p": p, "normal": n, "won": y} for d, v in days.items() for p, n, y in v]
    st = SG.state()
    up = _j(APP / "upgrade.json", {}) or {}
    doc = {"made": datetime.now(TZ).isoformat(timespec="minutes"), "run": run_stats(), "curve": curve(rows),
           "loop": {"graded": len(rows), "nights": len({r["day"] for r in rows}), "adopted": st.get("adopted", "none"),
                    "echo": st.get("echo"), "blind": st.get("blind") or {}, "learned_at": st.get("learned_at")},
           "nights": nights(), "brains": up.get("brains") or []}
    (APP / "brain.json").write_text(json.dumps(doc, indent=1))
    return doc


if __name__ == "__main__":
    d = build()
    print(f"brain.json: {len(d['curve'])} bands, {len(d['nights'])} nights, {d['loop']['graded']} graded options")
