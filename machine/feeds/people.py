"""The people around a match: managers, referees, who's out.

    managers   football-data.org (free tier) lists every club's current coach in the
               competitions it covers (PL, Championship, La Liga, Serie A, Bundesliga,
               Ligue 1, Eredivisie, Primeira Liga, Champions League, Brazil). Saved
               nightly to data/v1/feeds/coaches.json with the day each coach was first
               seen, so a change of manager is noticed the next night. Past managers
               (Transfermarkt, to July 2026) are in data/v1/feeds/managers_history.csv.gz.
    referees   football-data.org names the referee for each match it covers.
    injuries   Fantasy Premier League: every Premier League player's status and news
               (injured, suspended, doubtful, left the club), saved to
               data/v1/feeds/injuries.json.
"""
from __future__ import annotations

import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "data" / "v1" / "feeds"
COACHES = DIR / "coaches.json"
INJURIES = DIR / "injuries.json"
COMPS = ["PL", "ELC", "PD", "SA", "BL1", "FL1", "DED", "PPL", "CL", "BSA"]
FPL = "https://fantasy.premierleague.com/api/bootstrap-static/"
ALIAS = {"FC Bayern München": "Bayern Munich", "Deportivo Alavés": "Alaves", "Club Atlético de Madrid": "Ath Madrid",
         "Athletic Club": "Ath Bilbao", "RCD Espanyol de Barcelona": "Espanol", "Borussia Dortmund": "Dortmund",
         "FC Internazionale Milano": "Inter", "Sport Lisboa e Benfica": "Benfica", "FC Porto": "Porto"}
FPL_ALIAS = {"Man Utd": "Man United", "Spurs": "Tottenham", "Nott'm Forest": "Nott'm Forest", "Man City": "Man City",
             "Wolves": "Wolves", "Newcastle": "Newcastle", "Brighton": "Brighton", "West Ham": "West Ham"}


def _get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Vigil)", **(headers or {})})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read())


def _load(p: Path, default):
    try:
        return json.loads(p.read_text())
    except Exception:
        return default


def _hist_name(name: str, league: str | None = None) -> str | None:
    from ..blackbox.live import name_in_history
    from ..elo import ESPN_ALIAS, norm
    alias = {norm(k): v for k, v in ESPN_ALIAS.items()}
    if name in ALIAS:
        return ALIAS[name]
    cands = [name, name.replace(" FC", "").replace("FC ", "").strip()]
    for cand in cands:                          # a known alias first ("Paris Saint-Germain" is "Paris SG")
        if norm(cand) in alias:
            return alias[norm(cand)]
    for cand in cands:
        hit = name_in_history(cand, league)
        if hit:
            return hit
    return None


def coaches() -> dict:
    """Managers now come from Wikipedia (machine/feeds/wiki.py), keyless; football-data.org needed a key."""
    return {"ok": False, "why": "managers come from Wikipedia (keyless)"}


def managers_now() -> dict:
    """club -> today's manager as the feeds know it."""
    return {k: v["coach"] for k, v in _load(COACHES, {}).items() if v.get("coach")}


def injuries() -> dict:
    try:
        b = _get(FPL)
    except Exception as exc:
        return {"ok": False, "why": repr(exc)[:120]}
    teams = {t["id"]: t["name"] for t in b["teams"]}
    out = {}
    for e in b["elements"]:
        if e["status"] == "a":
            continue
        name = teams.get(e["team"])
        club = FPL_ALIAS.get(name) or _hist_name(name, "E0") or name
        st = {"i": "injury", "s": "suspension", "d": "doubtful", "u": "unavailable", "n": "unavailable"}.get(e["status"], "doubtful")
        if e["status"] == "u" and "joined" in (e.get("news") or "").lower():
            continue                                  # left the club: not an absence
        out.setdefault(club, []).append({"player": e["web_name"], "reason": st, "news": e.get("news"),
                                          "chance": e.get("chance_of_playing_next_round"),
                                          "minutes": e.get("minutes"), "starts": e.get("starts")})
    DIR.mkdir(parents=True, exist_ok=True)
    doc = {"updated": datetime.now(timezone.utc).isoformat(timespec="minutes"), "clubs": out}
    INJURIES.write_text(json.dumps(doc, indent=1, ensure_ascii=False))
    # kept every day (9 Dec 2026): once a season of these exists, the brain can be taught who was missing
    import gzip
    (DIR / "archive").mkdir(exist_ok=True)
    with gzip.open(DIR / "archive" / f"injuries-{doc['updated'][:10]}.json.gz", "wt", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False)
    return {"ok": True, "clubs": len(out), "players": sum(len(v) for v in out.values())}


def absences(club: str | None) -> list[dict]:
    return (_load(INJURIES, {}).get("clubs") or {}).get(club or "", [])


def referees(day: str, until: str) -> list[dict]:
    from ..ingestors import referees as R        # ESPN match summaries, free and keyless
    return R.matches(day, until) or []

def apply(dossiers: list[dict], day: str, until: str) -> dict:
    """Tonight's referees and absences into the match files. Returns how many matches got each."""
    from ..teams import match
    from .. import finch as FI
    refs = referees(day, until)
    n_ref = n_out = 0
    for d in dossiers:
        if not d.get("referee_name"):
            for m in refs:
                if abs((datetime.fromisoformat(m["kickoff"].replace("Z", "+00:00"))
                        - datetime.fromisoformat(d["kickoff"])).total_seconds()) <= 6 * 3600 \
                        and match(d["home"]["name"], [m["home"]]) and match(d["away"]["name"], [m["away"]]):
                    d["referee_name"] = m["referee"]
                    break
        if d.get("referee_name"):
            n_ref += 1
            if not d.get("referee"):
                try:
                    d["referee"] = FI.referee_profile(d["referee_name"])
                except Exception:
                    pass
        inj = d.get("injuries") or {}
        for side in ("home", "away"):
            club = d[side].get("fd_name") or _hist_name(d[side]["name"])
            got = absences(club)
            if got and not inj.get(side):
                # the shape the rest of the Machine reads (a "Missing Fixture" also leaves the predicted XI)
                inj[side] = [{"name": a["player"], "player": a["player"],
                              "type": "Missing Fixture" if a["reason"] in ("injury", "suspension", "unavailable")
                              or a.get("chance") == 0 else "Questionable",
                              "reason": a.get("news") or a["reason"]} for a in got]
        if inj.get("home") or inj.get("away"):
            d["injuries"] = inj
            n_out += 1
    return {"referees": n_ref, "absences": n_out, "matches": len(dossiers)}
