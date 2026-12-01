"""Market audit on real match timelines (free: ESPN scoreboards).

ESPN's season scoreboards carry every goal and card with its minute and team,
plus full-time team stats. That lets the Machine settle goal-order and card
markets for thousands of past matches and check whether its simulator prices
them honestly. Goal expectations come from Pinnacle's closing odds, so the
test isolates the timing logic, not team strength.

    python -m machine.timeline          # writes data/state/market_audit.json
"""
from __future__ import annotations

import json
import math
import re
import urllib.request
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from .history import CACHE as HCACHE, load
from .market import anchor_goals
from .simulate import MatchExpectation, simulate
from .teams import match

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "data" / "state" / "market_audit.json"
CATALOG = ROOT / "machine" / "catalog" / "markets.json"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer"
SLUGS = {"E0": "eng.1", "SP1": "esp.1", "I1": "ita.1", "D1": "ger.1", "F1": "fra.1", "N1": "ned.1", "P1": "por.1"}
YEARS = (2024, 2025, 2026)

GOALS = {"hg", "ag", "tg", "hg1", "ag1", "tg1", "hg2", "ag2", "tg2"}
GOAL_ORDER = {"mlh", "mla", "trh", "tra", "fg", "fgm", "lg", "fg1", "fg2", "runh", "runa"}
CARDS = {"hbk", "abk", "bk", "bk1", "hbk1", "abk1", "bp", "bp1", "hbp", "abp", "cd", "cd1", "cd2",
         "rd", "rd1", "hr", "ar", "hr1", "ar1", "fb", "fb1"}
FT_STATS = {"hc", "ac", "tc", "hs", "as_", "ts", "hst", "ast", "tst", "hf", "af", "tf"}
SETTLEABLE = GOALS | GOAL_ORDER | CARDS | FT_STATS
# Half-time corners/shots/fouls/offsides, corner order and offsides need data
# no free source gives; those markets stay locked.


def _minute(disp: str) -> tuple[int, int]:
    """("45'+2'") -> (45, 1); ("67'") -> (67, 2). Stoppage time counts in its half."""
    m = re.match(r"(\d+)'(?:\+(\d+)')?", disp or "")
    if not m:
        return 0, 0
    base = int(m.group(1))
    return base, 1 if base <= 45 else 2


def season(slug: str, year: int) -> list[dict]:
    path = HCACHE / f"tl_{slug}_{year}.json"
    if path.exists() and year < 2026:
        return json.loads(path.read_text())
    req = urllib.request.Request(f"{ESPN}/{slug}/scoreboard?dates={year}&limit=1000",
                                 headers={"User-Agent": "Mozilla/5.0 (Vigil)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        events = json.loads(r.read()).get("events", [])
    out = [m for m in (parse_event(e) for e in events) if m]
    path.write_text(json.dumps(out))
    return out


def parse_event(e: dict) -> dict | None:
    """One finished ESPN event -> goals and cards with minutes, plus team stats."""
    c = e["competitions"][0]
    if not c["status"]["type"].get("completed"):
        return None
    side = {x["homeAway"]: x for x in c["competitors"]}
    hid = side["home"]["team"]["id"]
    goals, cards, scorers = [], [], []
    for x in c.get("details", []):
        mi, half = _minute(x.get("clock", {}).get("displayValue", ""))
        if mi > 90:          # extra time (a cup tie): markets settle on the 90 minutes
            continue
        t = 1 if x.get("team", {}).get("id") == hid else 2
        if x.get("scoringPlay") and not x.get("shootout"):
            goals.append((mi, half, t))
            who = (x.get("athletesInvolved") or [{}])[0].get("displayName", "")
            scorers.append((mi, half, t, who, bool(x.get("penaltyKick")), bool(x.get("ownGoal"))))
        elif x.get("yellowCard") or x.get("redCard"):
            cards.append((mi, half, t, bool(x.get("redCard"))))
    st = {}
    for k, x in side.items():
        st[k] = {s_["name"]: float(s_["displayValue"]) for s_ in x.get("statistics", [])
                 if s_.get("displayValue") not in (None, "")}
    return {"date": e["date"][:10], "kickoff": e["date"], "home": side["home"]["team"]["displayName"],
            "away": side["away"]["team"]["displayName"], "hg": int(side["home"]["score"]),
            "ag": int(side["away"]["score"]), "goals": goals, "cards": cards, "stats": st, "scorers": scorers}


def results_on(slug: str, day: str) -> list[dict]:
    """Finished matches of one ESPN competition on one date (free, for grading)."""
    req = urllib.request.Request(f"{ESPN}/{slug}/scoreboard?dates={day.replace('-', '')}",
                                 headers={"User-Agent": "Mozilla/5.0 (Vigil)"})
    with urllib.request.urlopen(req, timeout=40) as r:
        events = json.loads(r.read()).get("events", [])
    return [m for m in (parse_event(e) for e in events) if m]


def actual(m: dict) -> dict:
    """Settlement features for one real match (same names as the simulator)."""
    F = {}
    g = sorted(m["goals"], key=lambda x: (x[1], x[0]))
    hg = sum(1 for x in g if x[2] == 1); ag = len(g) - hg
    hg1 = sum(1 for x in g if x[2] == 1 and x[1] == 1); ag1 = sum(1 for x in g if x[2] == 2 and x[1] == 1)
    F.update(hg=hg, ag=ag, tg=hg + ag, hg1=hg1, ag1=ag1, tg1=hg1 + ag1, hg2=hg - hg1, ag2=ag - ag1,
             tg2=hg + ag - hg1 - ag1)
    diff, hi, lo, run, runh, runa, prev = 0, 0, 0, 0, 0, 0, 0
    for _, _, t in g:
        diff += 1 if t == 1 else -1
        hi, lo = max(hi, diff), min(lo, diff)
        run = run + 1 if t == prev else 1
        prev = t
        if t == 1:
            runh = max(runh, run)
        else:
            runa = max(runa, run)
    F.update(mlh=max(hi, 0), mla=max(-lo, 0), trh=lo < 0, tra=hi > 0, runh=runh, runa=runa,
             fg=g[0][2] if g else 0, fgm=g[0][0] if g else 0, lg=g[-1][2] if g else 0)
    for w in (10, 30, 50):
        F[f"g{w}"] = sum(1 for x in g if x[0] <= w)
    g1 = [x for x in g if x[1] == 1]; g2 = [x for x in g if x[1] == 2]
    F["fg1"] = g1[0][2] if g1 else 0
    F["fg2"] = g2[0][2] if g2 else 0
    c = sorted(m["cards"], key=lambda x: (x[1], x[0]))
    def cnt(t, red, half=None):
        return sum(1 for x in c if x[2] == t and x[3] == red and (half is None or x[1] == half))
    hy, ay, hy1, ay1 = cnt(1, False), cnt(2, False), cnt(1, False, 1), cnt(2, False, 1)
    hr, ar = min(cnt(1, True), 1), min(cnt(2, True), 1)
    hr1, ar1 = min(cnt(1, True, 1), 1), min(cnt(2, True, 1), 1)
    F.update(hr=hr, ar=ar, hr1=hr1, ar1=ar1, rd=hr + ar, rd1=hr1 + ar1)
    F.update(hbk=hy + 2 * hr, abk=ay + 2 * ar, hbk1=hy1 + 2 * hr1, abk1=ay1 + 2 * ar1)
    F["bk"], F["bk1"] = F["hbk"] + F["abk"], F["hbk1"] + F["abk1"]
    F.update(hbp=10 * hy + 25 * hr, abp=10 * ay + 25 * ar)
    F["bp"], F["bp1"] = F["hbp"] + F["abp"], 10 * (hy1 + ay1) + 25 * (hr1 + ar1)
    F["cd"], F["cd1"] = hy + ay + hr + ar, hy1 + ay1 + hr1 + ar1
    F["cd2"] = F["cd"] - F["cd1"]
    F["fb"] = c[0][2] if c else 0
    c1 = [x for x in c if x[1] == 1]
    F["fb1"] = c1[0][2] if c1 else 0
    F["pens"] = sum(1 for x in m.get("scorers", []) if x[4])
    sh, sa = m["stats"].get("home", {}), m["stats"].get("away", {})
    for key, name in (("c", "wonCorners"), ("s", "totalShots"), ("st", "shotsOnTarget"), ("f", "foulsCommitted")):
        if name in sh and name in sa:
            F["h" + key] = sh[name]
            F[("as_" if key == "s" else "a" + key)] = sa[name]
            F["t" + key] = sh[name] + sa[name]
    return {k: np.asarray([v]) for k, v in F.items()}


def player_actual(m: dict, name: str) -> dict:
    """One named player's goals in a real match (for player-market grading)."""
    from .teams import norm
    def same(a, b):
        a, b = norm(a), norm(b)
        return a == b or (a.split()[-1:] == b.split()[-1:] and a[:1] == b[:1])
    sc = sorted([x for x in m.get("scorers", []) if not x[5]], key=lambda x: (x[1], x[0]))
    allg = sorted(m.get("scorers", []), key=lambda x: (x[1], x[0]))
    mine = [x for x in sc if same(x[3], name)]
    side = mine[0][2] if mine else None
    team_first = next((x for x in allg if x[2] == side), None) if side else None
    a = lambda v: np.asarray([v])
    return {"pg": a(len(mine)), "pg1": a(sum(1 for x in mine if x[1] == 1)), "pg2": a(sum(1 for x in mine if x[1] == 2)),
            "pg10": a(sum(1 for x in mine if x[0] <= 10)),
            "pfirst": a(bool(allg) and same(allg[0][3], name) and not allg[0][5]),
            "plast": a(bool(allg) and same(allg[-1][3], name) and not allg[-1][5]),
            "pteamfirst": a(bool(team_first) and same(team_first[3], name) and not team_first[5])}


def _demargin(*odds):
    inv = [1 / o for o in odds]
    s = sum(inv)
    return [x / s for x in inv]


def joined() -> list[dict]:
    hist = load(leagues=list(SLUGS), first=2024, last=2026, refresh_current=True)
    hist["date"] = pd.to_datetime(hist["date"])
    out = []
    for code, slug in SLUGS.items():
        h = hist[hist["league"] == code] if "league" in hist else hist
        names = sorted(set(h["home"]) | set(h["away"]))
        alias = {}
        for y in YEARS:
            try:
                ms = season(slug, y)
            except Exception as exc:
                print("espn", slug, y, exc); continue
            for m in ms:
                for s in ("home", "away"):
                    if m[s] not in alias:
                        alias[m[s]] = match(m[s], names)
                hn, an = alias[m["home"]], alias[m["away"]]
                if not hn or not an:
                    continue
                d = pd.Timestamp(m["date"])
                r = h[(h["home"] == hn) & (h["away"] == an) & ((h["date"] - d).abs() <= pd.Timedelta(days=1))]
                if r.empty:
                    continue
                r = r.iloc[0]
                if int(r["hg"]) != m["hg"] or int(r["ag"]) != m["ag"]:
                    continue  # mismatched join: skip rather than guess
                oh, od, oa = r.get("ps_h"), r.get("ps_d"), r.get("ps_a")
                oo, ou = r.get("ps_o25"), r.get("ps_u25")
                if any(pd.isna(x) for x in (oh, od, oa, oo, ou)):
                    oh, od, oa, oo, ou = r.get("avg_h"), r.get("avg_d"), r.get("avg_a"), r.get("avg_o25"), r.get("avg_u25")
                if any(pd.isna(x) for x in (oh, od, oa, oo, ou)):
                    continue
                ph, _, pa = _demargin(oh, od, oa)
                po, _ = _demargin(oo, ou)
                out.append({**m, "league": code, "fair": {"1x2-home": ph, "1x2-away": pa, "over-under-over-2-5": po},
                            "yel": (float(r["hy"]) if not pd.isna(r.get("hy")) else None,
                                    float(r["ay"]) if not pd.isna(r.get("ay")) else None)})
    return out


def _one(args):
    m, rules, card_means = args
    exp, _ = anchor_goals(m["fair"], -0.05, 0.44, (1.4, 1.1))
    yh, ya = card_means
    exp = MatchExpectation(exp.lam_h, exp.lam_a, rho=-0.05, goal_1h_share=0.44,
                           stats={"yellows": (yh, ya, 20.0, 0.33)})
    F = simulate(exp, n=4000, seed=hash((m["date"], m["home"])) % 2**32)
    A = actual(m)
    env = {"__builtins__": {}}
    res = []
    for mid, rule, vars_ in rules:
        if not vars_ <= set(A):
            continue
        try:
            w = np.asarray(eval(rule["win"], env, F), bool)
            pu = np.asarray(eval(rule["push"], env, F), bool) if "push" in rule else np.zeros_like(w)
            aw = bool(np.asarray(eval(rule["win"], env, A), bool)[0])
            ap = bool(np.asarray(eval(rule["push"], env, A), bool)[0]) if "push" in rule else False
        except Exception:
            continue
        res.append((mid, float((w & ~pu).mean()), float(pu.mean()), aw and not ap, ap))
    return res


def audit(workers: int = 8) -> dict:
    cat = json.loads(CATALOG.read_text())
    rules = []
    for e in cat:
        if "rule" not in e:
            continue
        v = set(re.findall(r"[a-z_][a-z_0-9]*", e["rule"]["win"] + e["rule"].get("push", "")))
        if v <= SETTLEABLE and not v <= GOALS:  # goals-only markets were verified by the main backtest
            rules.append((e["id"], e["rule"], v))
    ms = joined()
    print("matches joined:", len(ms), "markets under test:", len(rules))
    # card means: league-season averages per side (the test is about timing/shape)
    acc = defaultdict(lambda: [0.0, 0.0, 0])
    for m in ms:
        if m["yel"][0] is not None:
            a = acc[(m["league"], m["date"][:4])]
            a[0] += m["yel"][0]; a[1] += m["yel"][1]; a[2] += 1
    jobs = []
    for m in ms:
        a = acc.get((m["league"], m["date"][:4]))
        cm = (a[0] / a[2], a[1] / a[2]) if a and a[2] else (1.9, 2.1)
        jobs.append((m, rules, cm))
    per = defaultdict(list)
    with ProcessPoolExecutor(workers) as ex:
        for res in ex.map(_one, jobs, chunksize=20):
            for mid, p, pu, w, ap in res:
                per[mid].append((p, pu, w, ap))
    byid = {e["id"]: e for e in cat}
    report = {}
    for mid, rows in per.items():
        a = np.array(rows, dtype=float)
        live = a[:, 3] == 0
        p = a[live, 0] / np.maximum(1 - a[live, 1], 1e-9)  # win chance given no refund
        y = a[live, 2]
        if len(y) < 300:
            continue
        base = y.mean()
        brier, brier0 = float(np.mean((p - y) ** 2)), float(np.mean((base - y) ** 2))
        bins = np.clip((p * 10).astype(int), 0, 9)
        ece = float(sum(abs(p[bins == b].mean() - y[bins == b].mean()) * (bins == b).sum()
                        for b in range(10) if (bins == b).any()) / len(y))
        report[mid] = {"market": byid[mid]["market"], "selection": byid[mid]["selection"],
                       "n": int(len(y)), "pred": round(float(p.mean()), 4), "hit": round(float(base), 4),
                       "brier": round(brier, 5), "brier_base": round(brier0, 5), "ece": round(ece, 4)}
    return report


def verdict(r: dict) -> bool:
    """Honest enough to bet: calibrated, and no worse than knowing the base rate."""
    return r["n"] >= 500 and r["ece"] <= 0.03 and abs(r["pred"] - r["hit"]) <= 0.025 and r["brier"] <= r["brier_base"] * 1.005


if __name__ == "__main__":
    rep = audit()
    for k, v in rep.items():
        v["pass"] = verdict(v)
    AUDIT.parent.mkdir(parents=True, exist_ok=True)
    AUDIT.write_text(json.dumps(rep, indent=0))
    fam = defaultdict(lambda: [0, 0])
    for v in rep.values():
        fam[v["market"]][0] += 1; fam[v["market"]][1] += v["pass"]
    for k, (n, ok) in sorted(fam.items()):
        print(f"{ok:3}/{n:<3} {k}")
    print("passed", sum(v["pass"] for v in rep.values()), "of", len(rep))
