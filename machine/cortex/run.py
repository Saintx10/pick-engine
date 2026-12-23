"""The night run of the new brain, and its grading.

    python -m machine.cortex run [--date D]     think about every match of the day and publish the board
    python -m machine.cortex grade              settle what has finished, and learn from it

A published call is final (FROZEN): a later run only adds matches it hadn't seen. The one exception is the admin's
rebuild (VIGIL_REBUILD_DAY=1), which thinks again about every match not yet under way.
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from .. import labels as LB
from ..freefeed import slug_of
from ..freefeed import CUP_SLUGS, EUROPE, FreeFeed
from ..market import parse_odds
from ..crew import kemi, tunde
from . import anchor, know as K, learn, news, pick, sim, story as S
from .echo import Echo
from .ledger import Ledger

ROOT = Path(__file__).resolve().parents[2]
PICKS, APP, HIST = ROOT / "data" / "picks", ROOT / "app", ROOT / "data" / "history"
TZ = ZoneInfo("Africa/Lagos")
FROZEN = True
BOARD_DAYS = 45


def frame() -> pd.DataFrame:
    """Every match the memory holds (machine/memory.py writes it), with the national teams' since 1990."""
    p = HIST / "frame.csv.gz"
    if not p.exists():
        from .. import memory
        memory.build()
    f = pd.read_csv(p, parse_dates=["date"], low_memory=False)
    n = HIST / "nations_results.csv"
    if n.exists():
        r = pd.read_csv(n, parse_dates=["date"])
        r = r[r.date.dt.year >= 1990]
        f = pd.concat([f, pd.DataFrame({"date": r.date, "home": r.home_team, "away": r.away_team, "hg": r.home_score,
                                        "ag": r.away_score, "comp": "INT", "ko": r.tournament.ne("Friendly")})], ignore_index=True)
    return f


class Brain:
    def __init__(self, day: str):
        self.day = date.fromisoformat(day)
        f = frame()
        self.L, self.E, self.W = Ledger(f, pd.Timestamp(day)), Echo(f[f.date < pd.Timestamp(day)]), learn.load()
        self.out = news.absences()

    def think(self, fx: dict, quotes: dict) -> dict:
        t = fx["teams"]
        names = [K.name(t[s]["name"]) or t[s]["name"] for s in ("home", "away")]
        code = (K.club(names[0]).get("lg") or ("INT" if K.nation(names[0]) else None))
        cup = fx["league"]["id"] in {**EUROPE, **CUP_SLUGS} or code == "INT"
        m = {"home": names[0], "away": names[1], "show": (t["home"]["name"], t["away"]["name"]), "comp": code, "ko": cup,
             "referee": fx["fixture"].get("referee"), "out": {"h": self.out.get(names[0], []), "a": self.out.get(names[1], [])}}
        P0 = S.params(m, self.L, [])
        kind = S.kind(P0["g"], code or "", m["ko"])
        T = S.threads(m, self.L, self.day)
        P1 = S.params(m, self.L, T, learn.weights(self.W, kind))
        seed = int(fx["fixture"]["id"]) % 100000
        f = anchor.fair(quotes)                                  # the price sets the goals; the story shapes the rest
        if f:
            P1["g"] = anchor.goals(f, sum(P1["g"]))
        F = sim.simulate(P1, 12000, seed)
        F = anchor.settle(F, f, seed) if f else F
        R = sim.read(F)
        x = f or [R[k][0] for k in anchor.KEYS]
        E = self.E.read(self.E.near(x[0], x[2], x[3])) if len(self.E) > 1000 else {}
        D = tunde.check(pick.decide(R, E, quotes, F), P1, f, quotes, seed)
        return {"m": m, "kind": kind, "threads": T, "P0": P0, "P1": P1, "R1": R, "D": D, "model": pick.model(R, E, quotes), "known": self.L.knows(names[0]) and self.L.knows(names[1])}


def record(fx: dict, th: dict) -> dict:
    t, D, R1 = fx["teams"], th["D"], th["R1"]
    home, away = t["home"]["name"], t["away"]["name"]
    c = pick.CATALOG.get(D.get("id")) or {}
    call = {"id": D.get("id"), "market": c.get("market"), "selection": c.get("selection"), "min_odds": D.get("price"),
            "priced": bool(D.get("book")), "priced_by": D.get("book"), "p_said": round(D.get("chance", 0), 3),
            "result": None, "withdrawn": False} if c else None
    label = LB._line(c["market"], c["selection"], home, away) if c else None
    g = lambda k: round(R1.get(k, (0, 0))[0], 3)
    return {"fixture_id": fx["fixture"]["id"], "kickoff": fx["fixture"]["date"], "competition": fx["league"]["name"],
            "competition_id": fx["league"]["id"], "slug": (fx.get("_espn") or {}).get("slug") or slug_of({"competition_id": fx["league"]["id"]}), "home": home, "away": away,
            "home_logo": t["home"].get("logo"), "away_logo": t["away"].get("logo"), "final_score": None,
            "classification": "RELEVANT" if D.get("call") else "IRRELEVANT",
            "pick": call if D.get("call") else None, "lean": None if D.get("call") else call, "label": label,
            "story": kemi.story(D, label, (home, away), S.reasons(th["threads"], S.about(sim.names(c["rule"])) if c else None,
                                                                  th["P1"], (home, away)), int(fx["fixture"]["id"])),
            "tunde": D.get("tunde"), "prediction": {"score": D.get("score")},
            "fits": D.get("fits"), "considered": D.get("considered"),
            "reads": {"o": [g("1x2-home"), g("1x2-draw"), g("1x2-away")], "over": g("over-under-over-2-5"), "btts": g("gg-ng-yes")},
            "lam": [round(x, 2) for x in th["P1"]["g"]], "prof": [[round(x, 3) for x in k] for k in th["P1"]["prof"]],
            "lead": [round(x, 3) for x in th["P1"]["lead"]], "trail": [round(x, 3) for x in th["P1"]["trail"]],
            "out": {"home": th["m"]["out"]["h"], "away": th["m"]["out"]["a"]}, "base": {k: th["P0"][k] for k in ("g", "y", "c")},
            "kind": th["kind"], "threads": th["threads"], "known": th["known"],
            "options": [option(o) for o in D.get("thoughts") or []],
            "ladder": [{"id": o["id"], "price": o["price"], "book": o["book"], "p": o["chance"]} for o in D.get("ladder") or [] if o["id"] != D.get("id")],
            "published_at": datetime.now(TZ).isoformat(timespec="minutes")}


def finch_model(day: str, models: dict) -> None:
    """Finch prices every market from the Machine's own chances (thefinch/run.py): the day's model, the market list
    it is indexed by, and nothing older than two days."""
    d = APP / "finch" / "model"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{day}.json").write_text(json.dumps({"day": day, "m": models}, separators=(",", ":")))
    for old in d.glob("*.json"):
        if old.stem < (date.fromisoformat(day) - timedelta(days=2)).isoformat():
            old.unlink()
    cat = APP / "finch" / "catalog.json"
    rows = json.dumps([[e["market"], e["selection"], e["id"]] for e in sim.CATALOG], separators=(",", ":"))
    if not cat.exists() or cat.read_text() != rows:
        cat.write_text(rows)


def option(t: dict) -> dict:
    """A thought as the slip builders read it (machine/tickets.py)."""
    c = pick.CATALOG[t["id"]]
    return {**t, "market": c["market"], "selection": c["selection"], "p_said": round(t["chance"], 4),
            "priced": bool(t["book"]), "priced_by": t["book"], "odds_seen": t["price"]}


def run(day: str | None = None) -> dict:
    day = day or datetime.now(TZ).date().isoformat()
    PICKS.mkdir(parents=True, exist_ok=True)
    path = PICKS / f"{day}.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    now, rebuild = datetime.now(TZ), os.environ.get("VIGIL_REBUILD_DAY") == "1"
    started = lambda r: datetime.fromisoformat(r["kickoff"]) <= now
    switch = old and old.get("architecture") != "cortex"           # the day the new brain takes over
    keep = {r["fixture_id"]: r for r in old.get("fixtures") or []
            if (FROZEN and not rebuild and not switch) or started(r)}
    api = FreeFeed(day)
    brain, recs = Brain(day), dict(keep)
    mpath = APP / "finch" / "model" / f"{day}.json"
    models = json.loads(mpath.read_text())["m"] if mpath.exists() else {}
    for fx in api.fixtures(day):
        fid = fx["fixture"]["id"]
        if fid in recs or fx["fixture"]["status"]["short"] != "NS":
            continue
        try:
            quotes = parse_odds(api.get("odds", fixture=fid))
            th = brain.think(fx, quotes)
            recs[fid] = record(fx, th)
            if th["known"]:
                models[str(fid)] = th["model"]
        except Exception as exc:
            print("cortex:", fx["teams"]["home"]["name"], "v", fx["teams"]["away"]["name"], repr(exc)[:200])
    for fid, r in recs.items():                                     # the board's check: nothing that clashes goes out
        why = None if fid in keep else pick.audit(r)
        if why:
            print("cortex: held", r["home"], "v", r["away"], why)
            recs[fid] = {**r, "classification": "IRRELEVANT", "pick": None, "lean": None, "label": None, "held": why}
    doc = {"date": day, "generated_at": old.get("generated_at") if keep and not switch else now.isoformat(timespec="minutes"),
           "architecture": "cortex", "studied": len(recs), "pick_bar": pick.CALL,
           "fixtures": sorted(recs.values(), key=lambda r: r["kickoff"])}
    path.write_text(json.dumps(doc, indent=1, default=float))
    (PICKS / "latest.json").write_text(path.read_text())
    public(doc)
    finch_model(day, models)
    print(f"cortex {day}: {len(recs)} matches, {sum(r['classification'] == 'RELEVANT' for r in recs.values())} calls")
    return doc


# ---------------------------------------------------------------- the board the app reads
def live_rule(r: dict, c: dict) -> dict | None:
    rule = (pick.CATALOG.get(c.get("id")) or {}).get("rule")
    if not slug_of(r) or not rule or int(r["fixture_id"]) < 400000000:
        return None
    return {"slug": slug_of(r), "event": str(r["fixture_id"]), "win": rule["win"], "push": rule.get("push"), "player": None}


def board(doc: dict) -> dict:
    def item(r, c):
        return {k: r.get(k) for k in ("fixture_id", "kickoff", "competition", "home", "away", "home_logo", "away_logo",
                                       "final_score", "story", "reads", "lam", "prof", "lead", "trail")} | {
            "id": c.get("id"), "market": c["market"], "selection": c["selection"], "odds": c.get("min_odds"),
            "book": c.get("priced_by") if c.get("priced") else None,
            "label": r.get("label") or LB._line(c["market"], c["selection"], r["home"], r["away"]),
            "p": c.get("p_said"), "result": c.get("result"), "withdrawn": bool(c.get("withdrawn")),
            "live": live_rule(r, c), "predicted": (r.get("prediction") or {}).get("score"),
            "out": {s: [x[0] for x in (r.get("out") or {}).get(s, [])][:4] for s in ("home", "away")},
            "more": [more(r, o) for o in r.get("ladder") or [] if o["id"] in pick.CATALOG]}
    read = [r for r in doc["fixtures"] if r.get("known") is not False]      # clubs the memory doesn't know: never shown
    none = [{k: r.get(k) for k in ("fixture_id", "kickoff", "competition", "home", "away", "home_logo", "away_logo", "final_score", "story")}
            | {"predicted": (r.get("prediction") or {}).get("score")} for r in read if not r.get("pick") and not r.get("lean")]
    fx = [item(r, r["pick"]) for r in read if r.get("classification") == "RELEVANT" and r.get("pick")]
    quiet = [item(r, r["lean"]) for r in read if r.get("classification") != "RELEVANT" and r.get("lean")]
    return {"date": doc["date"], "generated_at": doc.get("generated_at"), "studied": len(read),
            "pick_bar": doc.get("pick_bar"), "matches": len(read), "fixtures": fx, "irrelevant": quiet, "none": none}


def more(r: dict, o: dict) -> dict:
    """One of the match's other answers, as a slip leg the worker follows live."""
    c = pick.CATALOG[o["id"]]
    return {"id": o["id"], "market": c["market"], "selection": c["selection"], "odds": o["price"], "book": o["book"], "p": o["p"],
            "label": LB._line(c["market"], c["selection"], r["home"], r["away"]), "live": live_rule(r, {"id": o["id"]})}


def machine_record(upto: str, days: int = 30) -> dict:
    """Calls of the last `days` days: landed of played, overall and by kind of bet (counts only)."""
    from ..tickets import kind
    start, total, kinds, since = (date.fromisoformat(upto) - timedelta(days=days)).isoformat(), [0, 0], {}, None
    for p in sorted(PICKS.glob("20*.json")):
        if not start <= p.stem <= upto:
            continue
        for r in json.loads(p.read_text()).get("fixtures") or []:
            c = r.get("pick") if r.get("classification") == "RELEVANT" else None
            if not c or c.get("withdrawn") or c.get("result") not in ("win", "lose"):
                continue
            since = since or p.stem
            for t in (total, kinds.setdefault(kind(c.get("market") or ""), [0, 0])):
                t[0] += c["result"] == "win"
                t[1] += 1
    return {"since": since, "landed": total[0], "played": total[1],
            "kinds": {k: {"landed": v[0], "played": v[1]} for k, v in sorted(kinds.items(), key=lambda x: -x[1][1])}}


def public(doc: dict) -> None:
    pub = board(doc)
    pub["record"], pub["score_rule"] = machine_record(doc["date"]), 4      # 4: the story's likeliest score with the pick
    pub["note"] = kemi.morning(pub)                                          # the morning alert (worker/index.js)
    if json.loads((PICKS / "latest.json").read_text()).get("date", "") <= doc["date"]:
        (APP / "latest.json").write_text(json.dumps(pub, indent=1, default=float))
    out = APP / "boards"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{doc['date']}.json").write_text(json.dumps(pub, separators=(",", ":"), default=float))
    index()


def index() -> None:
    """app/boards/index.json: every day kept, newest first (tomorrow's early look marked "preview")."""
    out = APP / "boards"
    days = sorted((f.stem for f in out.glob("20*.json")), reverse=True)
    for d in days[BOARD_DAYS:]:
        (out / f"{d}.json").unlink(missing_ok=True)
    idx = []
    for d in days[:BOARD_DAYS]:
        b = json.loads((out / f"{d}.json").read_text())
        rs = [x.get("result") for x in b.get("fixtures") or []]
        idx.append({"date": d, "picks": len(rs), "landed": rs.count("win"), "fell": rs.count("lose"), "preview": bool(b.get("preview"))})
    (out / "index.json").write_text(json.dumps(idx, separators=(",", ":")))


# ---------------------------------------------------------------- grading and learning
def grade(days_back: int = 3) -> None:
    from ..teams import match
    from ..timeline import actual, results_on
    now, cache, W, cal = datetime.now(timezone.utc), {}, learn.load(), pick.load_cal()
    untaught = not W["seen"]             # no lesson ever kept: matches already graded are read again for theirs
    for k in range(days_back, -1, -1):
        day = (datetime.now(TZ).date() - timedelta(days=k)).isoformat()
        path = PICKS / f"{day}.json"
        doc = json.loads(path.read_text()) if path.exists() else {}
        if doc.get("architecture") != "cortex":
            continue
        changed = False
        for r in doc["fixtures"]:
            ko = datetime.fromisoformat(r["kickoff"])
            if not r.get("slug") and slug_of(r):
                r["slug"] = slug_of(r)
            if (r.get("final_score") and not untaught) or not r.get("slug") or ko.astimezone(timezone.utc) + timedelta(hours=2, minutes=30) > now:
                continue
            m = None
            for dd in {ko.astimezone(timezone.utc).date().isoformat(), ko.date().isoformat(),
                       ko.astimezone(ZoneInfo("America/New_York")).date().isoformat()}:
                if (r["slug"], dd) not in cache:
                    try:
                        cache[(r["slug"], dd)] = results_on(r["slug"], dd)
                    except Exception as exc:
                        print("espn", r["slug"], dd, exc)
                        cache[(r["slug"], dd)] = []
                m = m or next((e for e in cache[(r["slug"], dd)] if match(r["home"], [e["home"]]) and match(r["away"], [e["away"]])), None)
            if not m:
                continue
            F = actual(m)
            r["final_score"] = f"{int(np.ravel(F['hg'])[0])}-{int(np.ravel(F['ag'])[0])}"
            for c in [r.get("pick"), r.get("lean"), *(r.get("options") or [])]:
                if c and c.get("id") in pick.CATALOG:
                    c["result"] = sim.settle(F, pick.CATALOG[c["id"]]["rule"])
            if not r.get("calibrated"):                 # each market learns how its said chances really landed
                for o in r.get("options") or []:
                    if o.get("result") in ("win", "lose") and o.get("p") is not None and o["id"] in pick.CATALOG:
                        pick.calibrate(cal, o["p"], o["result"] == "win", o["id"])
                r["calibrated"] = True
            if r.get("prediction"):
                r["prediction"]["result"] = "win" if r["prediction"].get("score") == r["final_score"] else "lose"
            flat = {k: np.ravel(v)[0] for k, v in F.items()}
            late = [sum(1 for g in m["goals"] if g[2] == s and g[1] == 2 and g[0] >= 76) for s in (1, 2)]
            r["learned"] = learn.update(W, r, flat, late)
            changed = True
        if changed:
            learn.save(W)                       # first: a match marked graded is never read for its lesson again
            pick.CAL_PATH.write_text(json.dumps(cal, indent=1))
            path.write_text(json.dumps(doc, indent=1, default=float))
            if json.loads((PICKS / "latest.json").read_text()).get("date") == day:
                (PICKS / "latest.json").write_text(path.read_text())
            public(doc)


def preview(day: str | None = None) -> dict:
    """Tomorrow's early look (app/boards/<day>.json, "preview"): the same thinking on the prices out now. Not kept as
    the day's picks: that night's run thinks again with the morning's team news and prices, and replaces it."""
    day = day or (datetime.now(TZ).date() + timedelta(days=1)).isoformat()
    api, brain, recs, models = FreeFeed(day), Brain(day), [], {}
    for fx in api.fixtures(day):
        try:
            th = brain.think(fx, parse_odds(api.get("odds", fixture=fx["fixture"]["id"])))
            recs.append(record(fx, th))
            if th["known"]:
                models[str(fx["fixture"]["id"])] = th["model"]
        except Exception as exc:
            print("preview:", fx["teams"]["home"]["name"], "v", fx["teams"]["away"]["name"], repr(exc)[:200])
    doc = {"date": day, "generated_at": datetime.now(TZ).isoformat(timespec="minutes"), "studied": len(recs),
           "fixtures": sorted(recs, key=lambda r: r["kickoff"])}
    out = APP / "boards" / f"{day}.json"
    if out.exists() and not json.loads(out.read_text()).get("preview"):
        return doc                                    # the day's own board is out: the early look is over
    finch_model(day, models)
    pub = board(doc) | {"preview": True}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(pub, separators=(",", ":"), default=float))
    index()
    print(f"preview {day}: {len(recs)} matches, {len(pub['fixtures'])} calls")
    return doc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "grade", "preview"])
    ap.add_argument("--date")
    a = ap.parse_args()
    {"run": run, "grade": lambda d=None: grade(), "preview": preview}[a.cmd](a.date)


if __name__ == "__main__":
    main()
