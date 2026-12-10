"""The daytime manager watch (Admin, 9 Dec 2026: "it should know that they've sacked this person today").

Every two hours from morning to late evening (.github/workflows/wiki.yml), Wikipedia is read again for the
clubs playing today. If a club's manager changed after its call was published and the match hasn't kicked
off, brain v2 reads the match again with the new man in charge:

    still more likely than not, and it survives its questioning   the call stands, with a note
    otherwise                                                      the call is withdrawn, with the reason

Every product is checked the same way: the Machine's picks, Admin's One and The Number's legs.

    python -m machine.feeds.wiki update today
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
TZ = ZoneInfo("Africa/Lagos")


def _load(p: Path, default):
    try:
        return json.loads(p.read_text())
    except Exception:
        return default


def todays_clubs(day: str) -> dict:
    """club name (as the feeds spell it) -> the dossier of its match today, for matches not yet started."""
    now = datetime.now(timezone.utc)
    out = {}
    for d in _load(ROOT / "data" / "dossiers" / f"{day}.json", []):
        if datetime.fromisoformat(d["kickoff"]) > now:
            out[d["home"]["name"]] = d
            out[d["away"]["name"]] = d
    return out


def changes_since(day: str) -> list[dict]:
    from .feeds import wiki as W
    out = []
    if W.CHANGES.exists():
        for line in W.CHANGES.read_text().splitlines():
            try:
                c = json.loads(line)
            except Exception:
                continue
            if c.get("what") == "manager" and c.get("day") == day:
                out.append(c)
    return out


def verdict(bb: dict, mid: str) -> dict:
    """What brain v2 says of one call, now that it knows the new manager."""
    from .blackbox import live2 as L2
    p = (bb.get("chances") or {}).get(mid)
    if p is not None:
        p = L2.win_chance(bb, mid, p)          # R18: the chance the bet wins
    if p is None:
        return {"holds": False, "p": None, "why": "the brain can no longer read this call"}
    if L2.collapses(bb, mid):
        return {"holds": False, "p": round(p, 4), "why": "it collapses under its own questioning"}
    if p < L2.MORE_LIKELY:
        return {"holds": False, "p": round(p, 4), "why": f"now {round(100 * p)}%: no longer more likely than not"}
    return {"holds": True, "p": round(p, 4), "why": f"still {round(100 * p)}%"}


def run(day: str | None = None) -> dict:
    from .feeds import wiki as W
    from .feeds.__main__ import record
    day = day or datetime.now(TZ).date().isoformat()
    clubs = todays_clubs(day)
    if not clubs:
        return {"day": day, "clubs": 0, "note": "no matches left today"}
    try:
        r = W.update(only=set(clubs))
    except Exception as exc:
        record("manager watch", False, f"failed: {repr(exc)[:100]}")
        raise
    done = apply(day, clubs)
    try:
        W.board(day)                            # the app's Wikipedia panel, with the day's changes
    except Exception as exc:
        print("wiki board", repr(exc))
    record("manager watch", bool(r.get("ok")),
           f"{r.get('read', 0)} of today's {len(clubs)} clubs read again; "
           + (f"{len(done)} calls re-read after a manager change" if done else "no manager changes since the calls"),
           day)
    return {"day": day, "clubs": len(clubs), "read": r.get("read"), "acted": done}


def apply(day: str, clubs: dict) -> list[dict]:
    """Re-read every call on a match whose club changed manager after the call was published."""
    from .blackbox import live2 as L2
    picks_path = ROOT / "data" / "picks" / f"{day}.json"
    doc = _load(picks_path, {})
    if not doc:
        return []
    published = doc.get("generated_at") or ""
    hits = {}
    for c in changes_since(day):
        if c["club"] in clubs and (c.get("at") or "") > _utc(published):
            hits.setdefault(clubs[c["club"]]["fixture_id"], []).append(c)
    if not hits:
        return []
    dossiers = [d for d in {id(v): v for v in clubs.values()}.values() if d["fixture_id"] in hits]
    reads = L2.read(dossiers) if L2.ready() else {}
    done = []

    def judge(fid: int, call: dict, product: str) -> None:
        if not call or call.get("withdrawn") or call.get("manager_check"):
            return
        news = hits[fid]
        v = verdict(reads.get(fid) or {}, call["id"])
        said = "; ".join(f"{c['club']}: {c['from']} out, {c['to']} in" for c in news)
        call["manager_check"] = {"news": said, "p_now": v["p"], "holds": v["holds"], "why": v["why"],
                                 "checked_at": datetime.now(timezone.utc).isoformat(timespec="minutes")}
        if not v["holds"]:
            call["withdrawn"], call["withdrawn_reason"] = True, f"new manager ({said}): {v['why']}"
        done.append({"product": product, "fixture_id": fid, "call": call["id"], **call["manager_check"]})

    for r in doc.get("fixtures") or []:
        if r["fixture_id"] in hits and r.get("classification") == "RELEVANT":
            judge(r["fixture_id"], r.get("pick"), "the Machine")
    picks_path.write_text(json.dumps(doc, indent=1))
    one_p = ROOT / "app" / "finch.json"
    one = _load(one_p, {})
    if one.get("date") == day and one.get("one") and one["one"]["fixture_id"] in hits:
        judge(one["one"]["fixture_id"], one["one"], "Admin's One")
        one_p.write_text(json.dumps(one, indent=1))
    num_p = ROOT / "app" / "number.json"
    num = _load(num_p, {})
    if num.get("date") == day:
        for leg in num.get("legs") or []:
            if leg["fixture_id"] in hits:
                judge(leg["fixture_id"], leg, "The Number")
        num_p.write_text(json.dumps(num, indent=1))
    if done:
        try:
            from . import finch as FI
            FI.public(doc)                      # the app shows the Machine's picks as they stand now
        except Exception as exc:
            print("republish", repr(exc))
    return done


def _utc(iso: str) -> str:
    """A published time ('2026-12-09T13:28+01:00') in UTC, to compare with a change's time."""
    try:
        return datetime.fromisoformat(iso).astimezone(timezone.utc).isoformat(timespec="minutes")
    except Exception:
        return ""
