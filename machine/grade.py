"""Grade finished fixtures: rebuild the real match as 'features' and settle
the pick, the NO BET near-misses, the ghost picks and the challenger's
choices with the same rules the simulator uses.

    python -m machine.grade --date 2026-11-21
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

from .apifootball import ApiFootball
from .config import RESERVED_REQUESTS, TIMEZONE

# grading must leave enough requests for the morning research and checks
GRADE_RESERVE = 45 + RESERVED_REQUESTS

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data" / "journal" / "ledger.csv"
CATALOG = {e["id"]: e for e in json.loads((ROOT / "machine/catalog/markets.json").read_text())}
FIELDS = ["date", "fixture_id", "match", "kind", "brain", "corner", "league_code", "home_fd", "away_fd",
          "selection_id", "market", "selection", "licence", "p", "p_market", "p_market_sim", "edge",
          "research_score", "min_odds", "drivers", "result", "clv"]
STAT_NAMES = {"Corner Kicks": ("hc", "ac"), "Total Shots": ("hs", "as_"),
              "Shots on Goal": ("hst", "ast"), "Fouls": ("hf", "af"), "Offsides": ("ho", "ao")}


def actual_features(fx: dict) -> dict:
    """Features (as length-1 arrays) for a finished fixture."""
    hid = fx["teams"]["home"]["id"]
    F = {}
    hg, ag = fx["goals"]["home"], fx["goals"]["away"]
    ht = fx["score"]["halftime"]
    F.update(hg=hg, ag=ag, tg=hg + ag, hg1=ht["home"], ag1=ht["away"], tg1=ht["home"] + ht["away"])
    F.update(hg2=hg - F["hg1"], ag2=ag - F["ag1"], tg2=F["tg"] - F["tg1"])
    if fx.get("events") is None:
        return {k: np.array([v]) for k, v in F.items()}
    goals, cards = [], []
    for ev in fx.get("events", []):
        half1 = (ev["time"]["elapsed"] or 0) <= 45
        team = 1 if ev["team"]["id"] == hid else 2
        if ev["type"] == "Goal" and ev.get("detail") != "Missed Penalty":
            goals.append((ev["time"]["elapsed"] or 0, ev["time"].get("extra") or 0, team, half1))
        if ev["type"] == "Card":
            cards.append((team, half1, "Red" in ev.get("detail", "") or "Second" in ev.get("detail", "")))
    goals.sort()
    diff = mlh = mla = 0; trh = tra = False; run = {1: 0, 2: 0}; cur, prev = 0, 0
    for _, _, t, _ in goals:
        diff += 1 if t == 1 else -1
        mlh, mla = max(mlh, diff), max(mla, -diff)
        trh, tra = trh or diff < 0, tra or diff > 0
        cur = cur + 1 if t == prev else 1
        prev = t; run[t] = max(run[t], cur)
    F.update(mlh=mlh, mla=mla, trh=trh, tra=tra, runh=run[1], runa=run[2])
    F["fg"] = goals[0][2] if goals else 0
    F["fgm"] = goals[0][0] if goals else 0
    F["lg"] = goals[-1][2] if goals else 0
    g1 = [g for g in goals if g[3]]; g2 = [g for g in goals if not g[3]]
    F["fg1"] = g1[0][2] if g1 else 0
    F["fg2"] = g2[0][2] if g2 else 0
    # cards from events: yellow = 1 booking, red = 2 (owner-confirmed)
    for side, t in (("h", 1), ("a", 2)):
        y1 = sum(1 for c in cards if c[0] == t and c[1] and not c[2])
        y2 = sum(1 for c in cards if c[0] == t and not c[1] and not c[2])
        r1 = min(1, sum(1 for c in cards if c[0] == t and c[1] and c[2]))
        r = min(1, sum(1 for c in cards if c[0] == t and c[2]))
        F[f"{side}r1"], F[f"{side}r"] = r1, r
        F[f"{side}bk"], F[f"{side}bk1"] = y1 + y2 + 2 * r, y1 + 2 * r1
        F[f"{side}bp"] = 10 * (y1 + y2) + 25 * r
        F[f"_{side}y"], F[f"_{side}y1"] = y1 + y2, y1
    F["rd"], F["rd1"] = F["hr"] + F["ar"], F["hr1"] + F["ar1"]
    F["bk"], F["bk1"] = F["hbk"] + F["abk"], F["hbk1"] + F["abk1"]
    F["bp"] = F["hbp"] + F["abp"]
    F["bp1"] = 10 * (F["_hy1"] + F["_ay1"]) + 25 * F["rd1"]
    F["cd"] = F["_hy"] + F["_ay"] + F["rd"]
    F["cd1"] = F["_hy1"] + F["_ay1"] + F["rd1"]
    F["cd2"] = F["cd"] - F["cd1"]
    if cards:
        first = cards[0][0]
        F["fb"] = first
        c1 = [c for c in cards if c[1]]
        F["fb1"] = c1[0][0] if c1 else 0
    else:
        F["fb"] = F["fb1"] = 0
    # full-match team stats (half splits are not available)
    for block in fx.get("statistics") or []:
        side = "h" if block["team"]["id"] == hid else "a"
        for s in block.get("statistics", []):
            if s["type"] in STAT_NAMES:
                key = STAT_NAMES[s["type"]][0 if side == "h" else 1]
                F[key] = int(s["value"] or 0)
    for tot, (h, a) in {"tc": ("hc", "ac"), "ts": ("hs", "as_"), "tst": ("hst", "ast"),
                        "tf": ("hf", "af"), "to": ("ho", "ao")}.items():
        if h in F and a in F:
            F[tot] = F[h] + F[a]
    return {k: np.array([v]) for k, v in F.items()}


def grade_rule(F: dict, rule: dict) -> str | None:
    names = set(re.findall(r"[a-z_][a-z_0-9]*", rule["win"] + rule.get("push", "")))
    if any(n not in F for n in names):
        return None  # this market can't be settled from free data
    env = {"__builtins__": {}}
    if "push" in rule and bool(eval(rule["push"], env, F)[0]):
        return "push"
    return "win" if bool(eval(rule["win"], env, F)[0]) else "lose"


def rows_for(day: str, doc: dict, brain: str, results: dict) -> list[dict]:
    rows = []
    for f in doc["fixtures"] if "fixtures" in doc else doc:
        fid = f["fixture_id"]
        F = results.get(fid)
        if F is None:
            continue
        items = []
        if f.get("verdict") == "PICK":
            kind = "pick" if f.get("tier", "Strong") == "Strong" else "lean"
            if (f.get("thesis_check") or {}).get("status") == "BROKEN":
                kind = "pick_withdrawn"
            items.append((kind, f["pick"]))
        elif f.get("nearest"):
            items.append(("nobet_nearest", f["nearest"]))
        if f.get("sharp"):
            items.append(("sharp", f["sharp"]))
        for g in f.get("ghost_picks", [])[:3]:
            items.append(("ghost", g))
        for kind, c in items:
            e = CATALOG.get(c["id"])
            if not e or "rule" not in e:
                continue
            res = grade_rule(F, e["rule"])
            if res is None:
                continue
            rows.append({"date": day, "fixture_id": fid, "match": f"{f.get('home', '')} v {f.get('away', '')}",
                         "kind": kind, "brain": brain, "corner": f.get("corner", "main"),
                         "league_code": f.get("league_code"), "home_fd": f.get("home_fd"), "away_fd": f.get("away_fd"),
                         "p_market_sim": c.get("p_market_sim"), "clv": None,
                         "selection_id": c["id"], "market": e["market"],
                         "selection": e["selection"], "licence": e["licence"], "p": c["p"],
                         "p_market": c["p_market"], "edge": c["edge"],
                         "research_score": f.get("research_score"), "min_odds": c.get("min_odds"),
                         "drivers": json.dumps(c.get("drivers", [])), "result": res})
    return rows


def grade_day(day: str, api: ApiFootball) -> int:
    picks_path = ROOT / "data" / "picks" / f"{day}.json"
    if not picks_path.exists():
        return 0
    if LEDGER.exists() and any(r["date"] == day for r in csv.DictReader(open(LEDGER))):
        return 0  # already graded
    doc = json.loads(picks_path.read_text())
    # wait until every match of that day has finished (late MLS games run
    # past 1am), so a day is graded once, completely
    now = datetime.now(ZoneInfo(TIMEZONE))
    if any(datetime.fromisoformat(f["kickoff"]) + timedelta(hours=3) > now for f in doc["fixtures"]):
        print(day, "has matches still to finish: grading later")
        return 0
    # free plan: one request gives the day's scores; events/stats are per fixture
    # matches after midnight (e.g. MLS) sit on the next day's list
    dates = sorted({f["kickoff"][:10] for f in doc["fixtures"]} | {day})
    day_fx = {}
    for dd in dates:
        for f in api.get("fixtures", reserve=GRADE_RESERVE, date=dd, timezone=TIMEZONE):
            day_fx[f["fixture"]["id"]] = f
    results, need = {}, {}
    for f in doc["fixtures"]:
        fx = day_fx.get(f["fixture_id"])
        if not fx or fx["fixture"]["status"]["short"] not in ("FT", "AET", "PEN") or fx["goals"]["home"] is None:
            continue
        ids = [x["id"] for x in [f.get("pick"), f.get("nearest"), *f.get("ghost_picks", [])[:3]] if x]
        groups = {CATALOG[i].get("group", "goals") for i in ids if i in CATALOG}
        fx = dict(fx)
        try:
            fx["events"] = api.get("fixtures/events", reserve=GRADE_RESERVE, fixture=f["fixture_id"])
        except Exception as exc:
            print("events", f["fixture_id"], exc)
            fx["events"] = None
        if groups - {"goals", "cards", "cards_half"}:
            try:
                fx["statistics"] = api.get("fixtures/statistics", reserve=GRADE_RESERVE, fixture=f["fixture_id"])
            except Exception as exc:
                print("statistics", f["fixture_id"], exc)
        results[f["fixture_id"]] = actual_features(fx)
    rows = rows_for(day, doc, "champion", results)
    ch = ROOT / "data" / "journal" / "challenger" / f"{day}.json"
    if ch.exists():
        shadow = json.loads(ch.read_text())
        names = {f["fixture_id"]: f for f in doc["fixtures"]}
        for s in shadow:
            src = names.get(s["fixture_id"], {})
            for k in ("home", "away", "corner", "league_code", "home_fd", "away_fd"):
                s[k] = src.get(k)
        rows += rows_for(day, shadow, "challenger", results)
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    new = not LEDGER.exists()
    with open(LEDGER, "a", newline="") as fh:
        w = csv.DictWriter(fh, FIELDS)
        if new:
            w.writeheader()
        w.writerows(rows)
    # write results back onto the day's picks for the app
    for f in doc["fixtures"]:
        F = results.get(f["fixture_id"])
        if F is not None:
            f["final_score"] = f"{int(F['hg'][0])}-{int(F['ag'][0])}"
            if f.get("verdict") == "PICK":
                f["pick"]["result"] = grade_rule(F, CATALOG[f["pick"]["id"]]["rule"])
    picks_path.write_text(json.dumps(doc, indent=1))
    latest = ROOT / "data" / "picks" / "latest.json"
    if latest.exists() and json.loads(latest.read_text()).get("date") == day:
        latest.write_text(json.dumps(doc, indent=1))
        (ROOT / "app" / "latest.json").write_text(json.dumps(doc, indent=1))
    if LEDGER == ROOT / "data" / "journal" / "ledger.csv":  # never from tests
        from .feed import build_history
        build_history()
    return len(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date")
    a = ap.parse_args()
    today = datetime.now(ZoneInfo(TIMEZONE)).date()
    days = [a.date] if a.date else [(today - timedelta(days=k)).isoformat() for k in (3, 2, 1)]
    api = ApiFootball(day=today.isoformat())
    for d in days:
        print(d, "graded rows:", grade_day(d, api))


if __name__ == "__main__":
    main()
