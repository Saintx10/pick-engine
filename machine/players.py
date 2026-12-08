"""Player memory, predicted lineups and goalscorer chances, for every league.

Each morning the Machine fetches the player stats of each team's most
recent match (one request per team, never the same match twice). Over time
this builds its own player database: minutes, starts, goals, shots, shots on
target and penalties. From it:

  predicted XI    last XI, minus players ruled out, with the most-used
                  available player in the same position stepping in
  threat share    each player's share of his team's goal threat
                  (shots on target, shots and goals, recency-weighted,
                  shrunk toward a positional prior while data is thin)
  importance      how much attack a team loses when a player is out
  scorer chance   P(score) = 1 - exp(-team xG x share x minutes/90),
                  plus penalties for the team's penalty taker
"""
from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "data" / "players"
# share of a team's goal threat per 90 minutes, by position, before data
POS_PRIOR = {"F": 0.22, "M": 0.09, "D": 0.035, "G": 0.0}
PRIOR_WEIGHT = 3.0          # matches' worth of prior evidence
PENALTY_RATE = 0.11         # penalties awarded per team per match (approx.)
PENALTY_CONVERSION = 0.78
OWN_GOAL_SHARE = 0.03


def _match_path(fid: int) -> Path:
    return STORE / "matches" / f"{fid}.json"


def remember_match(api, fixture_id: int) -> list | None:
    """Fetch and store one finished match's player stats (cached forever)."""
    path = _match_path(fixture_id)
    if path.exists():
        return json.loads(path.read_text())
    data = api.get("fixtures/players", fixture=fixture_id)
    rows = []
    for block in data:
        tid = block["team"]["id"]
        for p in block.get("players", []):
            s = (p.get("statistics") or [{}])[0]
            g, sh, pen = s.get("games") or {}, s.get("shots") or {}, s.get("penalty") or {}
            goals = (s.get("goals") or {}).get("total") or 0
            rows.append({"team": tid, "id": p["player"]["id"], "name": p["player"]["name"],
                         "pos": g.get("position") or "M", "minutes": g.get("minutes") or 0,
                         "starter": not g.get("substitute", True), "goals": goals,
                         "shots": sh.get("total") or 0, "sot": sh.get("on") or 0,
                         "pen_scored": pen.get("scored") or 0, "pen_missed": pen.get("missed") or 0})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"fixture_id": fixture_id, "rows": rows}))
    index = STORE / "team_matches.json"
    idx = json.loads(index.read_text()) if index.exists() else {}
    for tid in {r["team"] for r in rows}:
        idx.setdefault(str(tid), [])
        if fixture_id not in idx[str(tid)]:
            idx[str(tid)].append(fixture_id)
    index.write_text(json.dumps(idx))
    return rows


def remember_rows(key: str, when: str, rows: list[dict]) -> None:
    """Store one match's player rows from any source (e.g. ESPN)."""
    path = _match_path(key)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"fixture_id": key, "date": when, "rows": rows}))
    else:   # the other club's players join the file (before 7 Dec they were dropped: only the first club was kept)
        doc = json.loads(path.read_text())
        have = {r["team"] for r in doc["rows"]}
        new = [r for r in rows if r["team"] not in have]
        if new:
            doc["rows"] += new
            path.write_text(json.dumps(doc))
    index = STORE / "team_matches.json"
    idx = json.loads(index.read_text()) if index.exists() else {}
    for tid in {r["team"] for r in rows}:
        lst = idx.setdefault(str(tid), [])
        if key not in [x if not isinstance(x, dict) else x["id"] for x in lst]:
            lst.append({"id": key, "date": when})
    index.write_text(json.dumps(idx))


def team_matches(team_id: int) -> list[list[dict]]:
    """Stored matches for a team, most recent first."""
    index = STORE / "team_matches.json"
    if not index.exists():
        return []
    entries = []
    for x in json.loads(index.read_text()).get(str(team_id), []):
        key = x["id"] if isinstance(x, dict) else x
        p = _match_path(key)
        if p.exists():
            doc = json.loads(p.read_text())
            entries.append((x.get("date") if isinstance(x, dict) else doc.get("date", str(key)), doc))
    out = []
    seen_dates = set()
    for when, doc in sorted(entries, key=lambda e: str(e[0]), reverse=True):
        day = str(when)[:10]
        if day in seen_dates:  # the same match stored from two sources
            continue
        seen_dates.add(day)
        out.append([r for r in doc["rows"] if r["team"] == team_id])
    return out[:12]


def profile(team_id: int) -> dict:
    """Per-player recency-weighted profile."""
    matches = team_matches(team_id)
    players = {}
    for k, rows in enumerate(matches):
        w = 0.85 ** k
        team_threat = sum(r["sot"] + 0.3 * r["shots"] + 1.5 * r["goals"] for r in rows) or 1.0
        for r in rows:
            p = players.setdefault(r["id"], {"id": r["id"], "name": r["name"], "pos": r["pos"],
                                             "w": 0.0, "minutes": 0.0, "starts": 0.0, "threat": 0.0,
                                             "apps": 0.0, "pens": 0.0, "goals": 0})
            p["w"] += w
            p["minutes"] += w * r["minutes"]
            p["starts"] += w * (1 if r["starter"] else 0)
            p["apps"] += w * (1 if r["minutes"] else 0)
            threat = r["sot"] + 0.3 * r["shots"] + 1.5 * r["goals"]
            if r["minutes"]:
                p["threat"] += w * threat / team_threat * 90 / max(r["minutes"], 15)
            p["pens"] += w * (r["pen_scored"] + r["pen_missed"])
            p["goals"] += r["goals"]
    total_w = sum(0.85 ** k for k in range(len(matches))) or 1.0
    for p in players.values():
        prior = POS_PRIOR.get(p["pos"], 0.08)
        # threat share per 90, shrunk toward the positional prior
        p["share90"] = (p["threat"] + PRIOR_WEIGHT * prior) / (p["apps"] + PRIOR_WEIGHT) if p["apps"] else prior
        p["start_rate"] = p["starts"] / total_w
        p["avg_minutes"] = p["minutes"] / max(p["apps"], 1e-9) if p["apps"] else 0.0
    return {"matches": len(matches), "players": players,
            "last_xi": [r["id"] for r in (matches[0] if matches else []) if r["starter"]]}


def predicted_xi(team_id: int, absent_names: set[str]) -> dict:
    """Predicted starters: last XI minus absentees, replaced like-for-like."""
    prof = profile(team_id)
    pl = prof["players"]
    if not prof["last_xi"]:
        return {"known": False, "xi": [], "out": [], "in": [], "profile": prof}

    def absent(p):
        return any(_same_person(p["name"], n) for n in absent_names)

    xi, out, came_in = [], [], []
    for pid in prof["last_xi"]:
        p = pl.get(pid)
        if p and absent(p):
            out.append(p)
        elif p:
            xi.append(p)
    for p in out:  # most-used available player in the same position
        bench = [q for q in pl.values() if q["id"] not in {x["id"] for x in xi} and not absent(q)
                 and q["pos"] == p["pos"] and q["id"] not in prof["last_xi"]]
        if bench:
            sub = max(bench, key=lambda q: (q["start_rate"], q["minutes"]))
            xi.append(sub); came_in.append(sub)
    return {"known": True, "xi": xi, "out": out, "in": came_in, "profile": prof}


def _same_person(a: str, b: str) -> bool:
    a, b = a.lower().replace(".", "").split(), b.lower().replace(".", "").split()
    return bool(a and b) and a[-1] == b[-1] and a[0][0] == b[0][0]


def importance_out(pred: dict) -> float:
    """Share of goal threat the team loses (replacements recover about half)."""
    lost = sum(p["share90"] * min(1, p["avg_minutes"] / 90) for p in pred["out"])
    regained = sum(p["share90"] * min(1, p["avg_minutes"] / 90) for p in pred["in"])
    return max(0.0, lost - 0.5 * regained)


def scorers(pred: dict, team_xg: float, top: int = 3) -> list[dict]:
    """Anytime-scorer chances for the predicted XI and likely substitutes."""
    if not pred["known"]:
        return []
    pl = pred["profile"]["players"]
    on = {p["id"]: min(1.0, max(p["avg_minutes"], 60) / 90) for p in pred["xi"]}
    for p in pl.values():  # likely substitutes play ~20 minutes
        if p["id"] not in on and p["apps"] > p["starts"] and p["pos"] != "G":
            on[p["id"]] = 0.22 * min(1.0, (p["apps"] - p["starts"]) / max(p["w"], 1e-9) + 0.3)
    weights = {pid: pl[pid]["share90"] * frac for pid, frac in on.items()}
    # a full side's shares add up to about 1; never let a short or partly
    # known lineup inflate individual chances
    tot = max(sum(weights.values()), 0.9)
    open_play_xg = team_xg * (1 - OWN_GOAL_SHARE) - PENALTY_RATE * PENALTY_CONVERSION
    open_play_xg = max(open_play_xg, team_xg * 0.75)
    taker = max(pred["xi"], key=lambda p: p["pens"], default=None)
    taker_id = taker["id"] if taker and taker["pens"] > 0 else None
    out = []
    for pid, w in weights.items():
        lam = open_play_xg * w / tot
        if pid == taker_id:
            lam += PENALTY_RATE * PENALTY_CONVERSION
        out.append({"name": pl[pid]["name"], "p": round(1 - math.exp(-lam), 3),
                    "penalties": pid == taker_id, "starts": pid in {p["id"] for p in pred["xi"]}})
    return sorted(out, key=lambda x: -x["p"])[:top]


def repair_from_espn_cache() -> dict:
    """Rebuild the player rows lost before 7 Dec (only the first club of each match was kept) from the ESPN
    match summaries already cached in data/players/espn. No download."""
    from .espn import CACHE, match_rows
    from .freefeed import OFFSET
    idx = json.loads((STORE / "team_matches.json").read_text())
    fixed = 0
    for tid, lst in idx.items():
        for x in lst:
            key = x["id"] if isinstance(x, dict) else x
            if not str(key).startswith("espn-"):
                continue
            p = _match_path(key)
            if not p.exists():
                continue
            doc = json.loads(p.read_text())
            if any(str(r["team"]) == str(tid) for r in doc["rows"]):
                continue
            eid = str(key)[5:]
            if not (CACHE / f"{eid}.json").exists():
                continue
            try:
                _, rows = match_rows("", eid, str(int(tid) - OFFSET), int(tid), {})
            except Exception:
                continue
            if rows:
                doc["rows"] += rows
                p.write_text(json.dumps(doc))
                fixed += 1
    return {"matches_repaired": fixed}


def has_match(key: str, team_id: int) -> bool:
    """Stored already, with this club's rows and the final score?"""
    p = _match_path(key)
    if not p.exists():
        return False
    doc = json.loads(p.read_text())
    return bool(doc.get("score")) and any(r["team"] == team_id for r in doc["rows"])


def remember_score(key: str, score: dict) -> None:
    p = _match_path(key)
    if p.exists() and score:
        doc = json.loads(p.read_text())
        doc["score"] = {str(k): v for k, v in score.items()}
        p.write_text(json.dumps(doc))


def season(team_id: int, since: str) -> list[dict]:
    """The club's stored matches since `since`, oldest first: {"date", "rows" (its players), "gf", "ga"}.
    Goals from the stored score, or (older files) from the players' goals."""
    index = STORE / "team_matches.json"
    if not index.exists():
        return []
    out, seen = [], set()
    for x in json.loads(index.read_text()).get(str(team_id), []):
        key = x["id"] if isinstance(x, dict) else x
        p = _match_path(key)
        if not p.exists():
            continue
        doc = json.loads(p.read_text())
        when = str((x.get("date") if isinstance(x, dict) else None) or doc.get("date", ""))
        if when[:10] < since or when[:10] in seen:
            continue
        mine = [r for r in doc["rows"] if r["team"] == team_id]
        if not mine:
            continue
        seen.add(when[:10])
        sc = doc.get("score") or {}
        others = [k for k in sc if k != str(team_id)]
        if str(team_id) in sc and others:
            gf, ga = sc[str(team_id)], sc[others[0]]
        else:
            opp = [r for r in doc["rows"] if r["team"] != team_id]
            if not opp:
                continue                   # no opponent rows and no score: the result is unknown
            gf, ga = sum(r["goals"] for r in mine), sum(r["goals"] for r in opp)
        out.append({"date": when[:10], "rows": mine, "gf": gf, "ga": ga})
    return sorted(out, key=lambda m: m["date"])
