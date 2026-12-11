"""The Machine, Finch's architecture. One run a day just after the API resets
(00:05 UTC), plus near-kickoff rechecks.

    python -m machine.finch run [--date D]   # the day's inference
    python -m machine.finch recheck          # late price check on Relevant picks
    python -m machine.finch grade            # free grading into the audit ledger

Flow (V1): midnight reset -> integrity check of the LIVE version -> free
scan of every eligible fixture -> spend API-Football calls on the most
promising (at least 12) -> the match row -> the learned models (machine/v1)
-> 100,000 futures -> pick memory -> the learned adversary -> a call or
silence -> the one future (correct score + scorers) -> the Machine, Finch
(about 4.00) and The Number (about 10.00). At night every studied market is
graded and fed back. Every row is stored with its ingestion time.
"""
from __future__ import annotations

import argparse
import json
import os
import math
import re
import time
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

from . import db, elo
from . import players as PL
from .funnel import N
from .v1.engine import MIN_ODDS
from .anomaly import scan
from .freefeed import FreeFeed


def feed(day=None):
    """Fixtures, line-ups and results: the free feeds (ESPN and football-data.org). No paid API."""
    return FreeFeed(day=day)
from .config import COMPETITIONS, MLS, TIMEZONE
from .daily import (ALL_COMPS, NATIONAL_COMPS, NEUTRAL_COMPS, PICKS, ROOT, TZ, apply_elo, gather, save_dossiers,
                    load_dossiers, window_end)
from .decide import eligible, goalscorers, predicted_scores
from .history import load
from .ingestors import football_data_org, fpl, odds_api, teamnews
from .market import market_probs
from .models import fit_league
from .registry import live as live_model
from .statlines import anchor_stats
from .future import one_future
from .v1 import engine as V1E
from . import jury as JU
from . import labels as LB
from .blackbox import live as BB



SURE = 0.50            # Admin, 5 Dec: "as long as it's confident and sure": more likely to land than not


def prefer(survivors: list[dict]) -> list[dict]:
    """The trusted calls on one match that are more likely to land than not, at the odds floor or more,
    furthest above an ordinary match first. Admin, 7 Dec: the price never orders them."""
    survivors = [c for c in survivors if (c.get("p_base") or 0) >= SURE and (c.get("min_odds") or 0) >= DOCTRINE.min_odds]
    return sorted(survivors, key=lambda c: -(c.get("above_normal") or 0))
from .v1 import memory_v1 as V1M
from .v1 import score as V1S
from .brain import ratings as RT
from .simulate import DEFAULT_STATS, MatchExpectation
from .teams import match

CATALOG = {e["id"]: e for e in json.loads((ROOT / "machine" / "catalog" / "markets.json").read_text()) if "rule" in e}
ACTIVE = [e for e in CATALOG.values() if e.get("is_supported") and not e.get("live_only")]
# Scope (R2): top flights and the Championship; the Champions, Europa and Conference
# League at every stage; domestic cups and international tournaments only from the
# quarter-finals. No lower divisions, no early cup rounds, no friendlies or qualifiers.
OUT_OF_SCOPE = {41, 42, 43, 180, 79, 136, 141, 62}         # lower divisions (national teams: in, 9 Dec 2026)
LATE_STAGE_ONLY = {45, 48, 143, 137, 81, 181, 90}           # domestic cups
LATE_STAGES = ("quarter", "semi", "final")


def late_stage(round_name: str | None) -> bool:
    r = str(round_name or "").lower().replace("_", "-")
    if "round-of" in r or "round of" in r or "1/8" in r or "1/16" in r:
        return False
    return any(w in r for w in LATE_STAGES)


def in_scope(f: dict) -> bool:
    from .config import WATCH
    lid = f["league"]["id"]
    if lid not in WATCH or lid in OUT_OF_SCOPE:      # 9 Dec 2026: the watch list (config.WATCH)
        return False
    if lid in LATE_STAGE_ONLY:
        return late_stage(f["league"].get("round"))
    return True


MIN_STUDY, MAX_STUDY = 12, 40   # 40: room for the proven cups on a busy league day
ESPN_LEAGUE = {39: "eng.1", 140: "esp.1", 135: "ita.1", 78: "ger.1", 61: "fra.1", 88: "ned.1", 94: "por.1",
               253: "usa.1", 40: "eng.2", 41: "eng.3", 42: "eng.4", 43: "eng.5", 179: "sco.1", 180: "sco.2",
               79: "ger.2", 136: "ita.2", 141: "esp.2", 62: "fra.2", 144: "bel.1", 197: "gre.1", 203: "tur.1",
               218: "aut.1", 119: "den.1", 103: "nor.1", 283: "rou.1", 113: "swe.1", 207: "sui.1", 128: "arg.1",
               71: "bra.1", 98: "jpn.1", 262: "mex.1", 357: "irl.1", 244: "fin.1", 169: "chn.1"}


def apply_team_news(d: dict) -> None:
    """Read each club's latest headlines for its predicted XI: a starter
    reported ruled out leaves the XI (the next man from the bench comes in);
    doubts are noted for the Machine to learn from."""
    news = {}
    for side in ("home", "away"):
        lu = (d.get("lineup") or {}).get(side) or {}
        xi = lu.get("xi") or []
        names = [p["name"] for p in xi]
        got = teamnews.read(d[side]["name"], names) or {}
        # the Premier League's own availability list outranks the headlines
        from . import mind
        if mind.trusts("injuries"):          # unless the mind has found it keeps being wrong
            got.update(fpl.read(d[side]["name"], names) or {})
        news[side] = got
        out = {n for n, v in got.items() if v["status"] == "out"}
        if out and xi:
            bench = [p for p in (lu.get("in") or []) if p["name"] not in out]
            keep = [p for p in xi if p["name"] not in out]
            lu["xi"] = keep + bench[:len(xi) - len(keep)]
            lu["news_out"] = sorted(out)
    d["team_news"] = news


def espn_teamsheet(d: dict) -> dict | None:
    """Confirmed starting XIs from ESPN (published about an hour before kickoff)."""
    from .ingestors.http import get as hget
    slug = _slug(d["competition"]["id"])
    if not slug:
        return None
    from zoneinfo import ZoneInfo as _Z
    ko = datetime.fromisoformat(d["kickoff"])
    events = []
    for day in dict.fromkeys([ko.astimezone(timezone.utc).strftime("%Y%m%d"), ko.astimezone(_Z("America/New_York")).strftime("%Y%m%d")]):
        sb, _ = hget(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={day}")
        events += sb.get("events", [])   # ESPN files late kickoffs under the American date
    for ev in events:
        comp = ev["competitions"][0]
        side = {x["homeAway"]: x["team"]["displayName"] for x in comp["competitors"]}
        if match(d["home"]["name"], [side.get("home", "")]) and match(d["away"]["name"], [side.get("away", "")]):
            sm, _ = hget(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/summary?event={ev['id']}")
            xi = {}
            for r in sm.get("rosters", []):
                st = [x["athlete"]["displayName"] for x in r.get("roster", []) if x.get("starter")]
                if len(st) >= 11:
                    xi[r["homeAway"]] = st
            return xi if len(xi) == 2 else None
    return None


FROZEN = True          # a published call is final: checks are recorded, nothing is withdrawn or changed
HYSTERESIS = 0.02   # a published pick is only pulled when it falls clearly below its bar
PRICE_SHOCK = 0.03  # ... and only because of new information: a real XI change or a real price move


def rejudge(old: dict, new: dict, d: dict, xi: dict | None) -> dict:
    """Should a published pick be withdrawn? Only on NEW information (the
    confirmed XI differs from the predicted one, or the price moved by 3+
    points against it), and only if, with that information, its worst case
    falls clearly below its bar. Re-running the same day with nothing new
    never withdraws anything: that was the old bug (the 26 Nov rerun pulled
    9 picks with no new information; 4 of the 5 graded ones won)."""
    reasons = []
    changed = 0
    for side in ("home", "away"):
        pred = {p["name"] for p in ((d.get("_predicted_xi") or {}).get(side) or [])}
        if xi and pred:
            got = set(xi.get(side) or [])
            changed += sum(1 for n in pred if not any(match(n, [g]) for g in got))
    if changed >= 2:
        reasons.append(f"{changed} predicted starters not in the confirmed XI")
    q = (d.get("quotes") or {}).get(old["id"]) or {}
    nv_now = q.get("novig")
    if nv_now is not None and old.get("p_novig") is not None and old["p_novig"] - nv_now >= PRICE_SHOCK:
        reasons.append(f"market moved {old['p_novig']:.3f} -> {nv_now:.3f}")
    if not reasons:
        return {"withdraw": False, "reason": "no new information", "checked_at": db.now()}
    row = (new.get("_rows") or {}).get(old["id"])
    pw = row["p_worst"] if row else (new.get("_forced_base") or {}).get(old["id"])
    fails = pw is None or pw < old["bar"] - HYSTERESIS
    return {"withdraw": bool(fails), "p_worst_now": None if pw is None else round(pw, 4),
            "reason": ("; ".join(reasons) + (" -> worst case below bar" if fails else " -> still holds")),
            "checked_at": db.now()}


def teamsheet(lo: int = 25, hi: int = 95):
    """About an hour before kickoff: confirmed XIs and one fresh price for each
    of the day's picks (and The Number's legs). A pick that no longer holds up is
    withdrawn; the goalscorers and correct score are re-read from the real XI."""
    now = datetime.now(TZ)
    day = now.date().isoformat()
    path = PICKS / f"{day}.json"
    if not path.exists():
        return
    doc = json.loads(path.read_text())
    legs = set()
    for f in ("number.json", "finch.json"):
        s = json.loads((ROOT / "app" / f).read_text()) if (ROOT / "app" / f).exists() else {}
        legs |= {l["fixture_id"] for l in s.get("legs", [])} if s.get("date") == day else set()
    soon = [r for r in doc["fixtures"] if (r.get("pick") or r["fixture_id"] in legs) and not r.get("teamsheet")
            and lo <= (datetime.fromisoformat(r["kickoff"]) - now).total_seconds() / 60 <= hi]
    if not soon:
        print("no picks kick off soon"); return
    art, version = live_model()
    history = load(refresh_current=False)
    models = {code: fit_league(history, code, pd.Timestamp(day)) for code in {c[2] for c in ALL_COMPS.values() if c[2]}}
    ds = {d["fixture_id"]: d for d in load_dossiers(day, models)}
    api = feed(day=day)
    from .market import parse_odds
    refs = _late_referees(day, [ds[r["fixture_id"]] for r in soon if r["fixture_id"] in ds])
    for r in soon:
        d = ds.get(r["fixture_id"])
        if not d:
            continue
        xi = None
        try:
            xi = espn_teamsheet(d)
        except Exception as exc:
            print("teamsheet", r["home"], exc)
        d["_predicted_xi"] = {s: list(((d.get("lineup") or {}).get(s) or {}).get("xi") or []) for s in ("home", "away")}
        if xi:
            for side in ("home", "away"):
                lu = (d.setdefault("lineup", {})).setdefault(side, {})
                pool = {p["name"]: p for p in (lu.get("xi") or []) + (lu.get("in") or []) + (lu.get("out") or [])}
                lu["xi"] = [pool.get(n) or next((p for k, p in pool.items() if match(n, [k])), None) or
                            {"name": n, "pos": "M", "share90": 0.05, "avg_minutes": 80, "pens": 0.0} for n in xi[side]]
                lu["known"], lu["confirmed"] = True, True
        if api.remaining > 6:
            try:
                d["quotes"] = parse_odds(api.get("odds", fixture=r["fixture_id"]))
            except Exception as exc:
                print("odds", exc)
        ids = tuple(x["id"] for x in (r.get("pick"),) if x)
        new = analyse([d], art, version, models, force={r["fixture_id"]: ids}, record=False)[0]
        r["teamsheet"] = {"checked_at": db.now(), "confirmed_xi": bool(xi), "referee": refs.get(r["fixture_id"])}
        if xi:                                  # the line-ups are out: every regular left out is named too
            r["xi"] = xi
            try:
                from . import absences as AB
                from .feeds.wiki import same_person
                fresh = AB.judge(d, None, backfill=False, xi=xi)
                old_a = r.get("absences") or {}
                for side in ("home", "away"):
                    have = (fresh.get(side) or {}).get("out") or []
                    keep = [o for o in ((old_a.get(side) or {}).get("out") or [])
                            if not any(same_person(o["name"], h["name"]) for h in have)]
                    fresh.setdefault(side, {})["out"] = have + keep
                lines = [x for x in (fresh.get("warning"), old_a.get("warning")) if x]
                fresh["warning"] = ". ".join(dict.fromkeys(". ".join(lines).split(". "))) or None
                r["absences"] = fresh
            except Exception as exc:
                print("absences with the XI", r["home"], repr(exc)[:120])
        # the correct score and scorers, re-read with the real XI, still telling the same story as the pick
        fut = (new.get("_futures") or {}).get((r.get("pick") or {}).get("id")) or new.get("prediction")
        if fut and not FROZEN:
            r["prediction"] = fut
        for key in ("pick",):
            old = r.get(key)
            if not old or old.get("withdrawn"):
                continue
            verdict = rejudge(old, new, d, xi)
            # the second read, an hour before kickoff with what is now known (for the evidence; never changes the call)
            again = next((c for c in [new.get("pick")] + list(new.get("options") or []) + list(new.get("survivors") or [])
                          if c and c.get("id") == old.get("id")), None)
            if again:
                verdict["p_base_t60"], verdict["p_worst_t60"] = again.get("p_base"), again.get("p_worst")
            verdict["confirmed_xi"] = bool(xi)
            old["teamsheet_check"] = verdict
            if FROZEN:
                continue
            if verdict["withdraw"] and key == "pick":
                old["withdrawn"], old["withdrawn_reason"] = True, verdict["reason"]
                with db.session() as c:
                    c.execute("UPDATE black_box_outputs SET withdrawn_at_utc=? WHERE output_id=?", (db.now(), f"o:{r['fixture_id']}"))
            elif verdict["withdraw"]:
                old["withdrawn"], old["withdrawn_reason"] = True, verdict["reason"]
    path.write_text(json.dumps(doc, indent=1, default=float))
    (PICKS / "latest.json").write_text(path.read_text())
    public(doc)


BLIND_SPOTS = ROOT / "data" / "v1" / "blind_spots.jsonl"


def blind_spots(day: str, r: dict) -> None:
    """Where the Machine was blind: it was confident (72%+) and it was wrong.
    Written down with what it saw, so the weekly relearning (and you) can see
    the kind of match that fooled it."""
    lost = [o for o in (r.get("slate") or []) if o.get("result") == "lose" and (o.get("p_base") or 0) >= 0.72]
    if r.get("pick") and r["pick"].get("result") == "lose":
        lost = [r["pick"]] + lost
    if not lost:
        return
    BLIND_SPOTS.parent.mkdir(parents=True, exist_ok=True)
    with open(BLIND_SPOTS, "a") as fh:
        fh.write(json.dumps({"day": day, "fixture_id": r["fixture_id"], "match": f"{r['home']} v {r['away']}",
                             "competition": r["competition"], "final": r.get("final_score"), "lam": r.get("lam"),
                             "seen": r.get("seen"), "was_pick": bool(r.get("pick") and r["pick"].get("result") == "lose"),
                             "missed": [{"market": o["market"], "selection": o.get("selection"), "p": o.get("p_base")}
                                        for o in lost[:6]]}) + "\n")


def _late_referees(day: str, dossiers: list[dict]) -> dict:
    """football-data.org names referees only on match day, after the night run has decided
    (7 Dec: none at 00:47 or 09:18 UTC, all 42 by 20:01 UTC). The team-sheet check, about
    an hour before kickoff, asks again for the matches that still have none.
    Returns {fixture_id: referee name}; never raises."""
    todo = [d for d in dossiers if not d.get("referee_name")]
    out = {d["fixture_id"]: d["referee_name"] for d in dossiers if d.get("referee_name")}
    if not todo:
        return out
    try:
        fdo = football_data_org.matches(day, window_end(day).date().isoformat()) or []
    except Exception as exc:
        print("late referees", repr(exc)[:120])
        return out
    for d in todo:
        for m in fdo:
            if m.get("referee") and m["kickoff"][:10] == d["kickoff"][:10] \
                    and match(d["home"]["name"], [m["home"]]) and match(d["away"]["name"], [m["away"]]):
                d["referee_name"] = m["referee"]
                try:
                    d["referee"] = referee_profile(m["referee"]) or d.get("referee")
                except Exception:
                    pass
                out[d["fixture_id"]] = m["referee"]
                break
    try:
        from .feeds.__main__ import record
        if out:
            record("referees", True, f"{len(out)} of {len(dossiers)} matches kicking off soon (team-sheet check)", day)
    except Exception:
        pass
    print(f"late referees: {len(out)} of {len(dossiers)}")
    return out


def referee_profile(name: str) -> dict | None:
    """The referee agent: cards per game against the average, from the
    Machine's own graded matches (all leagues), shrunk towards average."""
    with db.session() as c:
        rid = db.resolve(c, "referee", "api_football", name, create=False)
        rows = c.execute("SELECT home_cards + away_cards FROM matches WHERE referee_id=? AND home_cards IS NOT NULL",
                         (rid,)).fetchall() if rid else []
        avg = c.execute("SELECT AVG(home_cards + away_cards) FROM matches WHERE home_cards IS NOT NULL").fetchone()[0]
    if len(rows) < 3 or not avg:
        return {"name": name, "games": len(rows)}
    mean = float(np.mean([r[0] for r in rows]))
    n = len(rows)
    return {"name": name, "games": n, "cards_ratio": round((n * mean / avg + 10) / (n + 10), 3)}


def squad_shares(d: dict, lam_h: float, lam_a: float) -> dict:
    """Each likely scorer's share of his team's goals, for the timeline."""
    sc = goalscorers(d, lam_h, lam_a, top=14)
    out = {}
    for side, lam in (("home", lam_h), ("away", lam_a)):
        rows = []
        for p in sc.get(side) or []:
            if lam > 0 and p["p"] > 0:
                rows.append((p["name"], -math.log(max(1 - p["p"], 1e-6)) / lam))
        tot = sum(sh for _, sh in rows)
        if tot > 0.95:
            rows = [(nm, sh * 0.95 / tot) for nm, sh in rows]
        if rows:
            out[side] = sorted(rows, key=lambda r: -r[1])
    return out


def key_share(d: dict, lam_h: float, lam_a: float) -> tuple[dict, dict]:
    sc = goalscorers(d, lam_h, lam_a)
    share = {}
    for side, lam in (("home", lam_h), ("away", lam_a)):
        top = (sc.get(side) or [None])[0]
        if top and lam > 0:
            share[side] = min(0.6, -math.log(max(1 - top["p"], 1e-6)) / lam)
    return share, sc


# ------------------------------------------------------------- scanning
def _rank(pool: list, history: pd.DataFrame, day: str) -> list:
    """Free pre-screen: matches with a bookmaker market near 1.50 first (The
    Odds API, if its key is set), then competition priority. No club bias."""
    near = {}
    leagues = sorted({f["league"]["id"] for f in pool}, key=lambda l: (ALL_COMPS[l][1], l))  # priority order: the credit allowance stops the tail
    events = odds_api.snapshot(leagues, "prescreen") or []
    # the free feed reads its prices from this same snapshot: no credit is spent twice
    free = ROOT / "data" / "cache" / day / "free"
    free.mkdir(parents=True, exist_ok=True)
    for lid in leagues:
        (free / f"oddsapi_{lid}.json").write_text(json.dumps([e for e in events if e["league_id"] == lid]))
    for f in pool:
        h, a = f["teams"]["home"]["name"], f["teams"]["away"]["name"]
        for ev in events:
            if ev["league_id"] != f["league"]["id"]:
                continue
            if match(h, [ev["home"]]) and match(a, [ev["away"]]):
                c = odds_api.consensus(ev)
                with db.session() as con:  # morning market snapshot (for market movement later)
                    db.insert(con, "odds_snapshots", [{"match_id": str(f["fixture"]["id"]), "source": "odds_api",
                                                       "bookmaker": "consensus", "market_type": k.split("@")[0],
                                                       "selection": k, "no_vig_prob": v, "snapshot_utc": db.now()}
                                                      for k, v in c.items()])
                gaps = [abs(1 / max(p, 1e-6) / 1.05 - 1.50) for k, p in c.items() if "@" not in k]
                near[f["fixture"]["id"]] = min(gaps) if gaps else 9
                break
    from .v1 import cups as CU
    from .v1 import markets as MK
    proven = set((MK.load() or {}).get("proven_comps") or [])
    still_learning = lambda f: CU.CODE_OF.get(f["league"]["id"]) not in (None, *proven)
    # a competition still learning is studied only when there is room left
    return sorted(pool, key=lambda f: (still_learning(f), near.get(f["fixture"]["id"], 5),
                                       ALL_COMPS[f["league"]["id"]][1], f["fixture"]["date"]))


def _store(c, d: dict, x: dict, sim: dict | None, cls: dict, no_vig: dict, version: str):
    mid = str(d["fixture_id"])
    comp = d["competition"]
    db.insert(c, "competitions", {"id": str(comp["id"]), "name": comp["name"]}, replace=True)
    hid = db.resolve(c, "team", "api_football", d["home"]["name"], str(d["home"]["id"]))
    aid = db.resolve(c, "team", "api_football", d["away"]["name"], str(d["away"]["id"]))
    v = d.get("venue") or {}
    vid = db.resolve(c, "venue", "api_football", v.get("name") or f"{d['home']['name']} ground") if v else None
    if vid and v.get("city"):
        c.execute("UPDATE venues SET city = COALESCE(city, ?) WHERE id = ?", (v.get("city"), vid))
    ref = (d.get("referee") or {}).get("name") or d.get("referee_name")
    rid = db.resolve(c, "referee", "api_football", ref) if ref else None
    db.insert(c, "matches", {"id": mid, "competition_id": str(comp["id"]), "home_team_id": hid, "away_team_id": aid,
                             "venue_id": vid, "referee_id": rid, "kickoff_utc": d["kickoff"], "status": "NS"}, replace=True)
    rows = []
    for side, tid in (("home", hid), ("away", aid)):
        for p in (d.get("injuries") or {}).get(side, []):
            rows.append({"match_id": mid, "team_id": tid, "player_name": p["name"],
                         "status": "injured" if "injur" in (p.get("reason") or "").lower() else
                         "suspended" if "card" in (p.get("reason") or "").lower() or "suspen" in (p.get("reason") or "").lower()
                         else "doubtful" if p.get("type") == "Questionable" else "out", "is_starter": 0,
                         "detail": p.get("reason")})
        for p in ((d.get("lineup") or {}).get(side) or {}).get("xi", []):
            rows.append({"match_id": mid, "team_id": tid, "player_id": p.get("id"), "player_name": p["name"],
                         "status": "predicted", "is_starter": 1})
    db.insert(c, "match_lineups_and_injuries", rows)
    stamp = db.now()
    db.insert(c, "odds_snapshots", [{"match_id": mid, "source": "api_football", "bookmaker": "median",
                                     "market_type": CATALOG.get(k, {}).get("market", k), "selection": k,
                                     "decimal_odds": q["median"], "no_vig_prob": no_vig.get(k), "snapshot_utc": stamp}
                                    for k, q in (d.get("quotes") or {}).items()])
    for side, tid in (("home", hid), ("away", aid)):
        r = (d.get("elo") or {}).get(side)
        if r:
            db.insert(c, "team_elo_snapshots", {"team_id": tid, "source": "vigil", "elo_rating": r,
                                                "snapshot_date": stamp[:10]})
    if d.get("referee"):
        db.insert(c, "referee_snapshots", {"match_id": mid, "referee_id": rid, "games": d["referee"].get("games"),
                                           "strictness": d["referee"].get("cards_ratio")})
    run_id = f"{mid}:{stamp}"
    top = lambda P: dict(sorted(((k, round(v, 4)) for k, v in P.items()), key=lambda kv: -kv[1])[:60])
    db.insert(c, "simulation_runs", {"run_id": run_id, "match_id": mid, "model_version_id": version,
                                     "iterations_count": N if sim else 0,
                                     "base_probs_json": json.dumps({"probs": top(sim["base"]) if sim else {}, "x": x,
                                                                    "lam": sim["lam"] if sim else None}),
                                     "adversarial_min_probs_json": json.dumps(top(sim["worst"]) if sim else {}),
                                     "market_edge": (cls["pick"].get("room") if cls.get("pick") else None),
                                     "classification": cls["classification"], "run_at_utc": stamp})
    return run_id


# ----------------------------------------------------------------- run
def run(day: str | None = None):
    from .core import reset
    print(json.dumps(reset()))
    now = datetime.now(TZ)
    day = day or now.date().isoformat()
    lm_ = live_model()
    if lm_ is None:
        raise SystemExit("No sealed LIVE brain: run `python -m machine.brain build` then `python -m machine.registry init`")
    art, version = lm_
    history = load(refresh_current=True)
    JU.use(history)
    models = {code: fit_league(history, code, pd.Timestamp(day)) for code in {c[2] for c in ALL_COMPS.values() if c[2]}}
    api = feed(day=day)
    until = window_end(day)
    pool = api.get("fixtures", date=day, timezone=TIMEZONE)
    try:
        pool += api.get("fixtures", date=until.date().isoformat(), timezone=TIMEZONE)
    except Exception as exc:
        print("tomorrow:", exc)
    # a re-run studies what it hasn't studied yet (what it has is frozen anyway)
    done = {r["fixture_id"] for r in json.loads((PICKS / f"{day}.json").read_text()).get("fixtures", [])} \
        if (PICKS / f"{day}.json").exists() and os.environ.get("VIGIL_REBUILD_DAY") != "1" else set()
    seen, elig = set(done) | yesterdays_matches(day), []   # a match studied yesterday is not decided again
    for f in pool:
        if f["league"]["id"] in ALL_COMPS and in_scope(f) and f["fixture"]["status"]["short"] == "NS" and f["fixture"]["id"] not in seen \
                and now < datetime.fromisoformat(f["fixture"]["date"]) <= until:
            seen.add(f["fixture"]["id"]); elig.append(f)
    ranked = _rank(elig, history, day)
    room = (api.remaining - 6 - 4) // 2  # two calls per match, keep a reserve and room for rechecks
    n = max(min(MIN_STUDY, len(ranked)), min(MAX_STUDY, room, len(ranked)))
    chosen = ranked[:n]
    print(f"{len(elig)} eligible fixtures; studying {len(chosen)} (budget left {api.remaining})")
    dossiers = gather(api, day, now, models, history, fixtures=chosen, lineup_api=False)
    fdo = football_data_org.matches(day, until.date().isoformat()) or []
    for d, f in zip(dossiers, chosen):
        d["corner"] = "main"
        d["referee_name"] = f["fixture"].get("referee")
        for m in fdo:  # football-data.org names the referee when API-Football doesn't
            if not d["referee_name"] and m.get("referee") and m["kickoff"][:10] == d["kickoff"][:10] \
                    and match(d["home"]["name"], [m["home"]]) and match(d["away"]["name"], [m["away"]]):
                d["referee_name"] = m["referee"]
        if d["referee_name"] and not d.get("referee"):
            d["referee"] = referee_profile(d["referee_name"])
    for d in dossiers:
        apply_team_news(d)
    try:                               # referees (football-data.org) and absences (FPL) into every match file
        from .feeds import people as PF
        from .feeds.__main__ import record
        got = PF.apply(dossiers, day, until.date().isoformat())
        record("referees", got["referees"] > 0,
               f"{got['referees']} of {got['matches']} matches tonight" if got["referees"] else
               f"none named yet for tonight's {got['matches']} matches; they come with the check an hour before kickoff",
               day if got["referees"] else None)
        record("line-ups", True, f"{sum(1 for d in dossiers if d.get('lineup'))} of {len(dossiers)} matches with a predicted XI", day)
        print("feeds", got)
    except Exception as exc:
        print("feeds", repr(exc))
    save_dossiers(day, dossiers)
    out = analyse(dossiers, art, version, models)
    # a re-run during the day keeps every match that has already kicked off as it was published
    old = json.loads((PICKS / f"{day}.json").read_text()) if (PICKS / f"{day}.json").exists() else {"fixtures": []}
    ids = {r["fixture_id"] for r in out}
    keep = [r for r in old.get("fixtures", []) if datetime.fromisoformat(r["kickoff"]) <= now and r["fixture_id"] not in ids]
    publish(day, keep + out, version, len(elig), dossiers)


from .doctrine.lang import current as _doctrine
DOCTRINE = _doctrine()   # the Machine's way of thinking, in its own language (data/v1/doctrine)
FAMILY_CAP = DOCTRINE.limits["others"]   # variety: one kind of market may carry at most this many picks a day


def cap_for(family: str) -> int:
    return DOCTRINE.limits["cards"] if family == "Cards" else DOCTRINE.limits["corners"] if family == "Corners" \
        else DOCTRINE.limits["others"]


def _family(market: str) -> str:
    """Kind of market for variety. Every bookings/cards market counts as one kind,
    every corners market as another, so neither can fill the day."""
    if re.search(r"Booking|Card|Sending Off", market):
        return "Cards"
    if "Corner" in market:
        return "Corners"
    return re.sub(r"\s*[-(].*$", "", market).strip() if not market.startswith(("1st Half", "2nd Half")) \
        else " ".join(market.split()[:2])


MIN_LOSING_FUTURES = 500   # fewer futures where the Machine's pick loses than this: independence can't be read


_HIST = {}


def _history_pair(pick_id: str, cand_id: str) -> float | None:
    """From 240,000 real matches: how a call's chance changes when the other call
    loses, P(cand wins | pick lost) / P(cand wins). Real football, not the simulation:
    the simulation draws cards and corners apart from the score, real matches don't."""
    if "@" in pick_id or "@" in cand_id:
        return None                      # player calls have no history of their own
    key = (pick_id, cand_id)
    if key in _HIST:
        return _HIST[key]
    try:
        if "_A" not in _HIST:
            from .brain import data as BD
            from .brain import ratings as RT_
            from .v1 import markets as MK
            _HIST["_A"] = MK.actuals(RT_._cards(BD.load()))
            _HIST["_E"] = {e["id"]: e for fam in MK.families().values() for e in fam}
        from .v1 import markets as MK
        A, E = _HIST["_A"], _HIST["_E"]
        if pick_id not in E or cand_id not in E:
            _HIST[key] = None
            return None
        yp, okp = MK.labels(E[pick_id], A)
        yc, okc = MK.labels(E[cand_id], A)
        both = okp & okc
        lost = both & (yp == 0)
        base = yc[both].mean() if both.sum() else 0
        _HIST[key] = float(yc[lost].mean() / base) if lost.sum() >= 2000 and base > 0 else None
    except Exception as exc:
        print("history pair", pick_id, cand_id, exc)
        _HIST[key] = None
    return _HIST[key]


def independence(sim: dict) -> None:
    """For every other call on a match the Machine picked: its chance where the
    Machine's pick loses. Read two ways, and the lower one counts:
      - this match's own futures (exact for anything the score decides: a call
        that falls with the pick, like Draw No Bet next to a win, shows ~0);
      - real history: how much that kind of call fades when that kind of pick
        loses, applied to its worst case (so cards or corners next to a result
        are judged on how real matches behave, not on the simulation).
    Finch and The Number may only use a call that still holds there."""
    masks, pick = sim.pop("_masks", {}), sim.get("pick")
    for c in (sim.get("survivors") or []) + (sim.get("machine_survivors") or []):
        c["is_pick"] = bool(pick) and c["id"] == pick["id"]
        c["p_if_pick_loses"] = None
        if not pick or c["is_pick"]:
            continue
        reads = []
        if pick["id"] in masks and c["id"] in masks:
            n = len(masks[pick["id"]]) * 8
            lose = ~np.unpackbits(masks[pick["id"]])[:n].astype(bool)
            if lose.sum() >= MIN_LOSING_FUTURES:
                reads.append(float(np.unpackbits(masks[c["id"]])[:n].astype(bool)[lose].mean()))
        ratio = _history_pair(pick["id"], c["id"])
        if ratio is not None:
            reads.append(min(1.0, c["p_worst"] * ratio))
        elif "@" not in c["id"] + pick["id"]:
            continue                     # no history to judge it by: not used next to the pick
        if reads:
            c["p_if_pick_loses"] = round(min(reads), 4)


def _rules_version() -> str:
    try:
        from .evidence.rules import version
        return version()
    except Exception:
        return "unregistered"


def free_of_pick(r: dict, c: dict, bar: float | None = None, hold: float | None = None) -> bool:
    """May Finch or The Number use call c on match r? Freely if the Machine
    made no pick there; otherwise only a different call that, in the futures
    where the Machine's pick loses, still holds at `bar` (an absolute chance)
    or keeps `hold` of its own worst case (barely moved by the Machine losing)."""
    pick = r.get("pick")
    if not pick:
        return True
    if c.get("is_pick") or c["id"] == pick["id"]:
        return False
    p_if = c.get("p_if_pick_loses") or 0
    if hold is not None:
        return p_if >= hold * (c.get("p_worst") or 1)
    return p_if >= bar


def lean(sim: dict) -> dict | None:
    """Where the Machine stays silent, its strongest read anyway, clearly marked as such.
    What it knows but held back (the day was full of that kind, or the price under the floor)
    comes first; otherwise the call furthest above an ordinary match at a price of at least
    the floor with an honest chance of 45% or more. Never counted as one of its calls; kept
    as the control group the evidence compares the real calls against."""
    floor = DOCTRINE.min_odds
    held = [c for c in sim.get("survivors") or [] if (c.get("min_odds") or 0) >= floor]
    if held:
        return {**held[0], "lean_kind": "held back"}
    if "hung" in sim:            # R5: the Jury's near-verdict, short by one juror; nothing else
        return {**sim["hung"], "lean_kind": "hung jury"} if sim["hung"] else None
    rows = [c for c in (sim.get("rows") or {}).values() if "@" not in c["id"] and (c.get("min_odds") or 0) >= floor
            and (c.get("p_base") or 0) >= 0.45 and (c.get("above_normal") or 0) > 0]
    if not rows:
        return None
    best = max(rows, key=lambda c: c["above_normal"])
    return {**best, "lean_kind": "below its bar"}


def diversify(sims: list[dict]) -> None:
    """Greedy across the day: the most robust picks claim their market family
    first; once a family has FAMILY_CAP picks, later matches take their next
    survivor from another family (if they have one)."""
    used: dict[str, int] = {}
    order = sorted([s for s in sims if s and s.get("survivors")],
                   key=lambda s: -s["survivors"][0].get("rank", s["survivors"][0].get("strength", s["survivors"][0]["room"])))
    for s in order:
        if s["survivors"][0].get("branch") in ("brain2", "sim"):       # R10: no caps, no favourites: its surest call stands
            if s.get("pick") is None:
                s["classification"] = "IRRELEVANT"
            continue
        s["pick"] = next((c for c in s["survivors"] if used.get(_family(c["market"]), 0) < cap_for(_family(c["market"]))
                          and (c.get("min_odds") or 0) >= DOCTRINE.min_odds), None)
        if s["pick"] is None:     # all it knows here is of a kind the day is full of, or priced below the floor
            s["classification"] = "IRRELEVANT"
            continue
        used[_family(s["pick"]["market"])] = used.get(_family(s["pick"]["market"]), 0) + 1


def analyse(dossiers: list[dict], art: dict, version: str, models: dict, force: dict | None = None,
            record: bool = True) -> list[dict]:
    """V1: every probability comes from the learned models (machine/v1)."""
    items = []  # (dossier, what it saw, sim, no-vig)
    R = RT.load_state()
    sart, cal = V1S.load(), V1M.model()
    # R9: the new brain (machine/blackbox) reads every match first; its reading of goals and
    # results replaces the old models' for those markets (blind test, 5 Dec 2026)
    # the Reader reads team news first (only with a key, inside its budget; nothing depends on it)
    try:
        from . import reader as RD
        news = RD.read_day(datetime.now(TZ).date().isoformat(), dossiers)
    except Exception as exc:
        print("reader", repr(exc))
        news = {}
    # R10: brain v2 decides (machine/blackbox/live2.py): every market read the same way
    try:
        from .blackbox import live2 as L2
        brain2 = L2.read(dossiers) if L2.ready() else {}
    except Exception as exc:          # if v2 can't read, the Machine carries on as before
        print("brain v2", repr(exc))
        brain2 = {}
    try:
        brain = BB.read(dossiers)
    except Exception as exc:          # a brain that can't read leaves the old models in charge
        print("blackbox", repr(exc))
        brain = {}
    for d in dossiers:
        sim = None
        d["_blackbox"] = brain.get(d["fixture_id"])
        d["_reader"] = news.get(d["fixture_id"])
        d["_brain2"] = brain2.get(d["fixture_id"])
        try:
            sim = V1E.analyse(d, ACTIVE, CATALOG, sart, R, cal, force=tuple((force or {}).get(d["fixture_id"], ())))
        except Exception as exc:
            print("v1", d["home"]["name"], "v", d["away"]["name"], repr(exc))
        if sim is None:
            items.append((d, {}, None, {}))
            continue
        # R8: the Machine decides again: of the trusted calls at the odds floor or more, the one furthest
        # above an ordinary match (Admin, 7 Dec: never the shortest price); the Jury rides along only.
        sim["survivors"] = prefer(sim.get("survivors") or [])
        sim["machine_survivors"] = []
        if sim["survivors"]:
            sim["pick"] = sim["survivors"][0]
        else:                         # nothing it trusts is more likely than not: silent
            sim["pick"], sim["classification"] = None, "IRRELEVANT"
        if d.get("_brain2"):          # Admin, 7 Dec: the call furthest above an ordinary match at 1.30+, by its own price
            from .blackbox import live2 as L2
            rows = sim.get("rows") or {}
            normal_now = {k: v.get("normal") for k, v in rows.items()}
            if d["_brain2"].get("national"):     # an ordinary international, from the national brain's own history
                normal_now = d["_brain2"].get("normal") or {}
            # R21 (Admin, 10 Dec 2026): the new Machine. The brain's four readings are played out at three tempos
            # (12 scenarios, 60,000 simulated matches); the pattern is what they keep saying; every selection is
            # settled on every simulated match; a pick must be backed by the pattern, hold in all 12 scenarios and
            # pay 1.30+ (machine/sim/live.py). Of those, the brain's surest.
            from .sim import live as SL
            testimonies = None
            if d["_brain2"].get("_hear"):          # the Hearing: what the fixture itself says (machine/hearing)
                try:
                    from . import hearing as HR
                    fr_, i_, mg_ = d["_brain2"]["_hear"]
                    testimonies = HR.hear(fr_, i_, mg_, live={"reader": d.get("_reader")})
                except Exception as exc:
                    print("hearing", repr(exc)[:160])
            M = SL.decide(d["_brain2"], CATALOG, d["home"]["name"], d["away"]["name"], quotes=d.get("quotes"),
                          floor=DOCTRINE.min_odds, testimonies=testimonies)

            try:                     # the price ledger: every bookmaker price beside the Machine's own chance (machine/mind/prices.py)
                from .mind import prices as MP
                MP.keep(d, d["_brain2"], CATALOG)
            except Exception as exc:
                print("price ledger", repr(exc)[:160])

            def as_call(c):
                base = rows.get(c["id"], {})
                book = c["priced_by"] == "bookmakers"
                return {**base, "id": c["id"], "market": c["market"], "selection": c["selection"],
                        "p_said": c["_p"], "p_raw": c["_p"], "p_base": c["_p"], "p_worst": c["_worst"],
                        "normal": base.get("normal"), "above_normal": None,
                        "min_odds": c["price"], "odds_seen": c["price"] if book else None, "priced": book,
                        "priced_by": c["priced_by"], "knows": True, "held": c["held"], "held_in": c["held_in"],
                        "reliability": 1.0, "strength": c["_p"], "rank": c["_p"], "room": None, "branch": "sim",
                        "questions": L2.questioned(d["_brain2"], c["id"]), "refund": c.get("refund") or None,
                        "hearing": c.get("hearing")}
            sim["survivors"] = [as_call(c) for c in M["calls"]]
            sim["machine_survivors"] = []
            sim["v2_pool"] = True
            sim["pick"] = sim["survivors"][0] if M["pick"] else None
            sim["classification"] = "RELEVANT" if M["pick"] else "IRRELEVANT"
            sim["story"], sim["scenarios"], sim["n_sims"] = M["story"], M["scenarios"], M["n_sims"]
            sim["testimony"] = M.get("testimony")
            sim["top"] = M["calls"][:5]
        try:
            notes = JU.notes(d, sim.get("rows") or {})
        except Exception as exc:      # a jury that can't sit changes nothing
            print("jury", d["home"]["name"], "v", d["away"]["name"], repr(exc))
            notes = {}
        for c in sim["survivors"]:
            if c["id"] in notes:
                js = notes[c["id"]]
                c["jury"] = js
                c["verdict"] = f"{sum(j['yes'] is True for j in js)}-{sum(j['yes'] is False for j in js)}"
        known = {s_: bool(((d.get("lineup") or {}).get(s_) or {}).get("known")) for s_ in ("home", "away")}
        tell = lambda c: one_future(sim["F"], [], 0.0, c, CATALOG.get(c["id"].partition("@")[0], {}).get("rule") if c else None,
                                    known, doubt_scores=sim["doubt_scores"], chance=sim["chance"], name_p=V1E.NAME_P,
                                    tail=(sart or {}).get("constants", {}).get("tail"))
        sim["futures"] = {c["id"]: tell(c) for c in (sim.get("survivors") or [])[:8]
                          + ([sim["hung"]] if sim.get("hung") else [])}
        sim["futures"][None] = tell(None)
        # where each call wins, future by future (to keep Finch and The Number free of the Machine's pick)
        from .future import _pick_mask
        sim["_masks"] = {}
        for c in (sim.get("survivors") or []) + sim["machine_survivors"]:
            m = _pick_mask(sim["F"], c, CATALOG.get(c["id"].partition("@")[0], {}).get("rule"))
            if m is not None:
                sim["_masks"][c["id"]] = np.packbits(m)
        del sim["F"]  # 100,000 futures per match: keep only what is needed
        quotes = d.get("quotes") or {}
        nv = {k: q["novig"] for k, q in quotes.items() if q.get("novig")}
        items.append((d, sim["x"], sim, nv))
    diversify([s_ for _, _, s_, _ in items if s_])
    for _, _, s_, _ in items:
        if s_:
            independence(s_)
            if not s_.get("pick"):
                s_["lean"] = lean(s_)
    for _, _, s_, _ in items:
        if s_:
            fut = s_["futures"].get((s_.get("pick") or {}).get("id")) or s_["futures"][None]
            s_["prediction"] = fut
    out = []
    with db.session() as c:
        for d, x, sim, nv in items:
            cls = {"classification": sim["classification"] if sim else "IRRELEVANT", "pick": sim["pick"] if sim else None}
            run_id = _store(c, d, x, sim, cls, nv, version) if record else None
            rec = {"fixture_id": d["fixture_id"], "kickoff": d["kickoff"], "competition": d["competition"]["name"],
                   "league_id": d["competition"].get("id"),
                   "competition_id": d["competition"]["id"], "round": d.get("round"),
                   "home": d["home"]["name"], "away": d["away"]["name"], "home_logo": d["home"].get("logo"),
                   "away_logo": d["away"].get("logo"), "classification": cls["classification"], "run_id": run_id}
            if d.get("_reader"):
                rec["reader"] = d["_reader"]
            try:                       # who's missing and whether it matters: a warning only, never the pick
                from . import absences as AB
                rec["absences"] = AB.judge(d, d.get("_reader"))
            except Exception as exc:
                print("absences", d["home"]["name"], repr(exc)[:120])
            if d.get("_brain2"):
                rec["file"] = d["_brain2"].get("file")
                rec.update(score_view(d["_brain2"].get("grid")))
                rec["top"] = (sim or {}).get("top")
                if (sim or {}).get("story"):           # R21: the pattern in words and the 12 scenarios it was tried in
                    rec["story"], rec["scenarios"], rec["n_sims"] = sim["story"], sim["scenarios"], sim["n_sims"]
                    rec["testimony"] = sim.get("testimony")
            if sim:
                rec["contender"] = sim.get("contender")
                rec["lam"] = [round(v, 3) for v in sim["lam"]]
                # every market that survived the adversary (for The Number)
                rec["options"] = [{k: c.get(k) for k in ("id", "market", "selection", "p_said", "p_base", "p_worst", "bar",
                                                         "room", "odds_seen", "priced", "min_odds", "memory", "knows",
                                                         "reliability", "normal", "above_normal",
                                                         "p_if_pick_loses", "is_pick", "questions", "held", "held_in",
                                                         "priced_by", "refund", "hearing")}
                                  for c in (((sim.get("survivors") or []) + (sim.get("machine_survivors") or []))
                                            if sim.get("v2_pool") else
                                            ((sim.get("survivors") or [])[:8]
                                             + [l for l in (sim.get("legs") or []) if (l.get("min_odds") or 0) >= 1.45][:8]
                                             + (sim.get("legs") or [])[:4]))]
                if sim.get("lean"):     # graded with the options, published apart, never one of its calls
                    lid = sim["lean"]["id"]
                    rec["lean"] = {k: sim["lean"].get(k) for k in ("id", "market", "selection", "p_base", "p_worst",
                                                                   "normal", "above_normal", "min_odds", "odds_seen",
                                                                   "priced", "knows", "reliability", "lean_kind", "jury",
                                                                   "verdict")}
                    if lid not in {o["id"] for o in rec["options"]}:
                        rec["options"].append({k: sim["lean"].get(k) for k in rec["options"][0].keys()} if rec["options"]
                                              else {k: sim["lean"].get(k) for k in ("id", "market", "selection", "p_base")})
                rec["seen"] = x
                rec["slate"] = sim.get("slate") or []
                rec["_rows"] = {k: v for k, v in sim["rows"].items() if k in (force or {}).get(d["fixture_id"], ())}
                rec["_forced_base"] = sim.get("forced_base") or {}
                rec["prediction"] = sim["prediction"]
            if not record:
                rec["pick"] = cls["pick"]
                rec["_futures"] = (sim or {}).get("futures") or {}
                out.append(rec)
                continue
            rec.pop("_rows", None); rec.pop("_forced_base", None)
            if cls["pick"]:
                rec["pick"] = cls["pick"]
                oid = f"o:{d['fixture_id']}"
                db.insert(c, "black_box_outputs", {"output_id": oid, "match_id": str(d["fixture_id"]), "run_id": run_id,
                                                   "market_pick": f"{cls['pick']['market']}: {cls['pick']['selection']}",
                                                   "selection_id": cls["pick"]["id"], "min_fair_odds": cls["pick"]["min_odds"],
                                                   "goalscorers_json": json.dumps(rec["prediction"]["scorers"]),
                                                   "correct_score": rec["prediction"]["score"],
                                                   "published_at_utc": db.now()}, replace=True)
            out.append(rec)
    return out


def publish(day: str, recs: list[dict], version: str, eligible_n: int, dossiers: list[dict] | None = None):
    PICKS.mkdir(parents=True, exist_ok=True)
    path = PICKS / f"{day}.json"
    # Once the day is published it is final: a later run (or a re-run) can add
    # matches it hadn't studied, never remove or change one already published.
    stamp = datetime.now(TZ).isoformat(timespec="minutes")
    from . import judge as JG
    for r in recs:                      # when each call first went out (a re-run adds later ones)
        r.setdefault("published_at", stamp)
        if "stretch" not in r:          # the longer one (machine/judge.py), chosen once and kept with the day
            try:
                r["stretch"] = JG.stretch(r)
            except Exception as exc:
                print("stretch", repr(exc)[:120])
                r["stretch"] = None
    from .v1 import markets as MK
    bar = DOCTRINE.speak if (MK.load() or {}).get("families") else None
    if not bar:
        # Without the blind-tested bar nothing can ever qualify; publishing that would
        # freeze a silent day by mistake. Fail loudly instead and publish nothing.
        raise RuntimeError("market models carry no pick_bar (the blind selection test did not run)")
    broken = False
    if path.exists() and os.environ.get("VIGIL_REBUILD_DAY") == "1":
        # Admin's rebuild: everything not yet kicked off is decided again; calls on matches
        # already under way stand as published (they went out before kickoff and get graded)
        old = json.loads(path.read_text())
        now_ = datetime.now(TZ)
        begun = [r for r in old.get("fixtures", []) if datetime.fromisoformat(r["kickoff"]) <= now_
                 and r.get("classification") == "RELEVANT" and r.get("pick")]
        have = {r["fixture_id"] for r in begun}
        recs = begun + [r for r in recs if r["fixture_id"] not in have]
    if path.exists() and os.environ.get("VIGIL_REBUILD_DAY") != "1":
        old = json.loads(path.read_text())
        # A day made without the bar published nothing; only what was published is final.
        broken = "pick_bar" not in old and old.get("architecture") == "v1"
        if broken:
            old["fixtures"] = [r for r in old.get("fixtures", []) if r.get("classification") == "RELEVANT"]
        if old.get("fixtures"):
            have = {r["fixture_id"] for r in old["fixtures"]}
            recs = old["fixtures"] + [r for r in recs if r["fixture_id"] not in have]
            version, eligible_n = old.get("model_version", version), max(old.get("eligible", 0), eligible_n)
    doc = {"date": day, "generated_at": datetime.now(TZ).isoformat(timespec="minutes"), "model_version": version,
           "architecture": "v1", "eligible": eligible_n, "studied": len(recs), "fixtures": recs, "pick_bar": bar,
           "rules": _rules_version()}
    if path.exists() and os.environ.get("VIGIL_REBUILD_DAY") != "1" and not broken:
        prev = json.loads(path.read_text())
        for k in ("the_one", "the_one_silent", "generated_at"):
            if k in prev:
                doc[k] = prev[k]               # The One and the publication time are final too
    path.write_text(json.dumps(doc, indent=1, default=float))
    if "the_one" not in doc and not doc.get("the_one_silent"):
        one = the_one(doc)
        doc["the_one"] = one.get("one")
        doc["the_one_silent"] = one.get("one") is None
        path.write_text(json.dumps(doc, indent=1, default=float))
    (PICKS / "latest.json").write_text(path.read_text())
    public(doc)
    print(f"{day}: {len(recs)} studied, {sum(r['classification'] == 'RELEVANT' for r in recs)} relevant -> {path}")


NUMBER_LO, NUMBER_HI, NUMBER_LEGS = 9.5, 11.0, 8
SLIP_KIND_CAP = DOCTRINE.number_kinds   # at most this many cards legs (and corners legs) in a slip


def slip(doc: dict, lo: float, hi: float, max_legs: int, leg_ok=lambda c: True) -> dict:
    """One slip whose total odds land in [lo, hi], at most one leg per match
    (so the legs don't lean on each other), with the highest chance that every
    leg holds in its worst case. Exact search over (log-odds, legs)."""
    now = datetime.now(TZ)
    matches = []
    for r in doc["fixtures"]:
        if datetime.fromisoformat(r["kickoff"]) <= now:
            continue
        opts = []
        for c in r.get("options") or []:
            odds = c["odds_seen"] if c.get("priced") and c.get("odds_seen") else c.get("min_odds")
            if not odds or odds < MIN_ODDS or not c.get("p_worst") or not leg_ok(c):
                continue
            opts.append((math.log(odds), math.log(max(c["p_worst"], 1e-6)), odds, c))
        if opts:
            matches.append((r, opts))
    STEP = 0.01
    best = {(0, 0, 0, 0): (0.0, 0.0, [])}  # (log-odds bucket, legs, cards legs, corners legs) -> (log chance, exact log odds, legs)
    for r, opts in matches:
        nxt = dict(best)
        for (b, n, nc, nk), (lp, s0, legs) in best.items():
            if n >= max_legs:
                continue
            for lo_, lpw, odds, c in opts:
                s = s0 + lo_
                if s > math.log(hi):
                    continue
                kind = _family(c["market"])
                c2, k2 = nc + (kind == "Cards"), nk + (kind == "Corners")
                if c2 > SLIP_KIND_CAP or k2 > SLIP_KIND_CAP:   # no slip leans on one kind of market
                    continue
                key = (int(s / STEP), n + 1, c2, k2)
                cand = (lp + lpw, s, legs + [(r, c, odds)])
                if key not in nxt or cand[0] > nxt[key][0]:
                    nxt[key] = cand
        best = nxt
    ok = [(v[0], k, v[2]) for k, v in best.items() if math.log(lo) <= v[1] <= math.log(hi) and v[2]]
    if not ok:
        return {"date": doc["date"], "number": None, "legs": [], "note": "silent"}
    lp, _, legs = max(ok, key=lambda x: x[0])
    total, out = 1.0, []
    for r, c, odds in sorted(legs, key=lambda x: x[0]["kickoff"]):
        total *= odds
        out.append({"fixture_id": r["fixture_id"], "kickoff": r["kickoff"], "competition": r["competition"],
                    "home": r["home"], "away": r["away"], "home_logo": r.get("home_logo"), "away_logo": r.get("away_logo"),
                    "market": c["market"], "selection": c["selection"], "min_odds": round(odds, 2), "id": c["id"],
                    "label": LB.label(c["market"], c["selection"], r["home"], r["away"]), "live": live_rule(r, c),
                    "questions": c.get("questions")})
    return {"date": doc["date"], "generated_at": doc["generated_at"], "number": round(total, 2), "legs": out}


NUMBER_SURE, NUMBER_MAX = DOCTRINE.number_sure, DOCTRINE.number_legs


def _leg(r: dict, c: dict) -> dict:
    odds = c["odds_seen"] if c.get("priced") and c.get("odds_seen") else c.get("min_odds")
    return {"fixture_id": r["fixture_id"], "kickoff": r["kickoff"], "competition": r["competition"],
            "home": r["home"], "away": r["away"], "home_logo": r.get("home_logo"), "away_logo": r.get("away_logo"),
            "market": c["market"], "selection": c["selection"], "label": LB.label(c["market"], c["selection"], r["home"], r["away"]),
            "min_odds": round(odds, 2), "p_worst": c.get("p_worst"), "p_base": c.get("p_base"), "priced": bool(c.get("priced")),
            "priced_by": c.get("priced_by"), "held": c.get("held"), "held_in": c.get("held_in"), "story": r.get("story"),
            "testimony": r.get("testimony"), "hearing": c.get("hearing"),
            "scenarios": r.get("scenarios"), "n_sims": r.get("n_sims"), "id": c["id"],
            "live": live_rule(r, c), "questions": c.get("questions"), "refund": c.get("refund")}


def _odds(c: dict) -> float:
    return (c["odds_seen"] if c.get("priced") and c.get("odds_seen") else c.get("min_odds")) or 0


def number(doc: dict) -> dict:
    """NORTHERN LIGHTS (R21, Admin 10 Dec 2026): an acca of 6 to 8 legs worth at most 10.00. On each match still to
    start, its surest selection (backed by its pattern, held in all 12 scenarios, 1.30+); the surest legs go in
    first while the price stays at or under 10.00, up to 8. Fewer than 6 legs and there is no acca that day.
    Blind test, 82 unseen days: legs won 76%, the whole acca landed 1 day in 6 at about 8.2."""
    now = datetime.now(TZ)
    best = []
    for r in doc["fixtures"]:
        if datetime.fromisoformat(r["kickoff"]) <= now:
            continue
        cands = [c for c in (r.get("options") or []) if c.get("knows") and not c.get("withdrawn")
                 and _odds(c) >= DOCTRINE.min_odds and (c.get("p_base") or 0) >= 0.5]
        if cands:
            c = max(cands, key=lambda c: c.get("p_base") or 0)
            best.append((c.get("p_base") or 0, r, c))
    best.sort(key=lambda x: -x[0])
    legs, total = [], 1.0
    for _, r, c in best:
        if len(legs) == LIGHTS_MAX:
            break
        if total * _odds(c) > LIGHTS_CAP:
            continue
        legs.append((r, c))
        total *= _odds(c)
    if len(legs) < LIGHTS_MIN:
        return {"date": doc["date"], "number": None, "legs": [], "note": "silent"}
    out = [_leg(r, c) for r, c in sorted(legs, key=lambda x: x[0]["kickoff"])]
    return {"date": doc["date"], "generated_at": doc["generated_at"], "number": round(total, 2), "legs": out,
            "name": "NORTHERN LIGHTS"}


LIGHTS_MIN, LIGHTS_MAX, LIGHTS_CAP = 6, 8, 10.0
ASSET_LO, ASSET_HI = 1.40, 1.70


FINCH_LEDGER = ROOT / "data" / "v1" / "finch_ledger.json"


FINCH_LO, FINCH_HI = DOCTRINE.one_lo, DOCTRINE.one_hi   # Admin's One: 1.50 or more, no upper limit (7 Dec)
FINCH_HOLD = DOCTRINE.one_hold  # on a match the Machine picked: keeps 90% of its chance even where the Machine's pick loses


def the_one(doc: dict) -> dict:
    """THE ASSET (R21, Admin 10 Dec 2026): about 1.50 for the day, one selection. Of every match still to start,
    the selections the new Machine would publish (backed by the pattern, held in all 12 scenarios) priced 1.40
    to 1.70; the one the brain is surest of. None in that band: no Asset that day.
    Blind test, 101 unseen days: won 69% at about 1.41."""
    now = datetime.now(TZ)
    cands = [(c.get("p_base") or 0, r, c) for r in doc["fixtures"] if datetime.fromisoformat(r["kickoff"]) > now
             for c in (r.get("options") or []) if c.get("knows") and not c.get("withdrawn")
             and ASSET_LO <= _odds(c) <= ASSET_HI and (c.get("p_base") or 0) >= 0.5]
    if not cands:
        return {"date": doc["date"], "one": None, "note": "silent"}
    _, r, c = max(cands, key=lambda x: x[0])
    return {"date": doc["date"], "generated_at": doc["generated_at"], "name": "THE ASSET",
            "one": {**_leg(r, c), "normal": c.get("normal"), "file": r.get("file")}}


def ledger(day: str, o: dict | None) -> None:
    """Finch's public record: every One, landed or not."""
    if not o or o.get("result") not in ("win", "lose"):
        return
    led = json.loads(FINCH_LEDGER.read_text()) if FINCH_LEDGER.exists() else {}
    led[day] = {"match": f"{o['home']} v {o['away']}", "call": f"{o['market']}: {o['selection']}",
                "result": o["result"], "odds": o["min_odds"]}
    FINCH_LEDGER.parent.mkdir(parents=True, exist_ok=True)
    FINCH_LEDGER.write_text(json.dumps(led, indent=1))


def _settle_one(path: Path, doc: dict) -> None:
    old = json.loads(path.read_text()) if path.exists() else {}
    if doc.get("the_one") is not None or doc.get("the_one_silent"):
        s = {"date": doc["date"], "one": doc.get("the_one"), **({"note": "silent"} if doc.get("the_one_silent") else {})}
    elif old.get("date") == doc["date"] and "one" in old:
        s = old                              # once published, The One is final
    else:
        s = the_one(doc)
    o = s.get("one")
    if o:
        r = next((f for f in doc["fixtures"] if f["fixture_id"] == o["fixture_id"]), None)
        c = next((c for c in [r.get("pick")] + list(r.get("options") or []) if c and c.get("id") == o.get("id")), None) if r else None
        if c and c.get("result"):
            o["result"] = c["result"]
        if r and r.get("final_score"):
            o["final_score"] = r["final_score"]
        ledger(doc["date"], o)
    led = json.loads(FINCH_LEDGER.read_text()) if FINCH_LEDGER.exists() else {}
    days = sorted(led)
    streak = 0
    for d in reversed(days):
        if led[d]["result"] != "win":
            break
        streak += 1
    s["record"] = {"calls": len(days), "landed": sum(led[d]["result"] == "win" for d in days), "streak": streak,
                   "last": [{"date": d, **led[d]} for d in reversed(days[-10:])]}
    path.write_text(json.dumps(s, indent=1, default=float))


def _settle_slip(path: Path, doc: dict, make) -> None:
    old = json.loads(path.read_text()) if path.exists() else {}
    if old.get("date") != doc["date"] or not old.get("legs") or os.environ.get("VIGIL_REBUILD_DAY") == "1":
        s = make(doc)              # once the day's slip is published it is final (a silent day may still fill)
    else:
        s = old
    for leg in s.get("legs", []):  # results as they come in
        r = next((f for f in doc["fixtures"] if f["fixture_id"] == leg["fixture_id"]), None)
        o = next((c for c in (r or {}).get("options") or [] if c["id"] == leg["id"]), None) if r else None
        if o and o.get("result") and not leg.get("withdrawn"):     # a withdrawn leg is out of the slip
            leg["result"] = o["result"]
        if r and r.get("final_score"):
            leg["final_score"] = r["final_score"]
    res = [l.get("result") for l in s.get("legs", []) if not l.get("withdrawn")]
    if res and all(x in ("win", "push") for x in res):
        s["result"] = "win"
    elif "lose" in res:
        s["result"] = "lose"
    path.write_text(json.dumps(s, indent=1, default=float))
    from .record import keep_number
    keep_number(s)                  # 10 Dec: each day's Number is kept, so the record can settle it


def _pub_prediction(pr: dict) -> dict:
    """The one future as published. Records made before the one-future logic
    (a list of likely scorers) are shown as a score with no names."""
    if "score" not in pr:
        score = ((pr.get("scores") or [{}])[0]).get("score") or "0-0"
        h, a = (int(x) for x in score.split("-"))
        return {"score": score}
    return {"score": pr["score"], "result": pr.get("result")}     # the score only: no goalscorer predictions


def live_rule(r: dict, c: dict) -> dict | None:
    """What the app needs to colour a call while the match is played: the
    market's settlement rule and where ESPN shows the match live."""
    from .freefeed import EUROPE, CUP_SLUGS
    slug = {**ESPN_LEAGUE, **EUROPE, **CUP_SLUGS}.get(r.get("league_id"))
    base, _, who = (c.get("id") or "").partition("@")
    rule = (CATALOG.get(base) or {}).get("rule")
    if not slug or not rule or r["fixture_id"] < 400000000:   # only ESPN-numbered fixtures can be followed live
        return None
    return {"slug": slug, "event": str(r["fixture_id"]), "win": rule["win"], "push": rule.get("push"), "player": who or None}


CARRY_FROM_HOURS = 3   # yesterday's calls kicking off within 3 hours before midnight, or after it


def carried(day: str) -> list[dict]:
    """The day before's calls on matches still to play (or in play) when this day's board is made:
    a 01:30 kickoff picked yesterday stays visible, graded and live-coloured until it is settled."""
    prev = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
    p = PICKS / f"{prev}.json"
    if not p.exists():
        return []
    doc = json.loads(p.read_text())
    start = datetime.fromisoformat(f"{day}T00:00:00").replace(tzinfo=TZ) - timedelta(hours=CARRY_FROM_HOURS)
    late = lambda r: datetime.fromisoformat(r["kickoff"]) >= start
    by_id = {r["fixture_id"]: r for r in doc.get("fixtures", [])}
    out = []
    for r in doc.get("fixtures", []):
        if r.get("classification") == "RELEVANT" and r.get("pick") and late(r):
            out.append(("Machine", r, r["pick"]))
    o = doc.get("the_one")
    if o and o.get("fixture_id") in by_id and late(by_id[o["fixture_id"]]):
        r = by_id[o["fixture_id"]]
        c = next((c for c in [r.get("pick")] + list(r.get("options") or []) if c and c.get("id") == o.get("id")), o)
        out.append(("Admin's One", r, c))
    sp = ROOT / "data" / "v1" / "slips" / f"number-{prev}.json"
    if sp.exists():
        for leg in json.loads(sp.read_text()).get("legs") or []:
            r = by_id.get(leg["fixture_id"])
            if r and late(r):
                c = next((c for c in list(r.get("options") or []) if c.get("id") == leg["id"]), leg)
                out.append(("The Number", r, c))
    return [{k: r.get(k) for k in ("fixture_id", "kickoff", "competition", "home", "away", "final_score")} |
            {"from": prev, "product": prod,
             "pick": {"market": c["market"], "selection": c["selection"], "min_odds": c.get("min_odds"),
                      "label": LB.label(c["market"], c["selection"], r["home"], r["away"]),
                      "result": c.get("result"), "withdrawn": c.get("withdrawn", False),
                      "chance": c.get("p_base"), "normal": c.get("normal")},
             "live": live_rule(r, c), "prediction": _pub_prediction(r["prediction"]) if r.get("prediction") else None}
            for prod, r, c in out]


def yesterdays_matches(day: str) -> set:
    """Every match the day before already studied and kicking off on this day: decided once, never twice."""
    prev = PICKS / f"{(date.fromisoformat(day) - timedelta(days=1)).isoformat()}.json"
    if not prev.exists():
        return set()
    return {r["fixture_id"] for r in json.loads(prev.read_text()).get("fixtures", [])}


def _feed_board() -> list[dict]:
    try:
        from .feeds.__main__ import board
        return board()
    except Exception as exc:
        print("feed board", repr(exc))
        return []


def _versions() -> list[dict]:
    try:
        from .blackbox import live2 as L2
        v2 = [{**v, "brain": "v2"} for v in L2.versions()]
    except Exception:
        v2 = []
    return sorted(BB.versions() + v2, key=lambda v: v["date"])


def _reader_status() -> dict:
    try:
        from . import reader as RD
        b = RD.budget()
        return {"on": b["on"], "spent": round(b["spent"], 2), "cap": b["total_cap"], "left": b["left"], "matches": b["matches"]}
    except Exception:
        return {"on": False}


def score_view(grid) -> dict:
    """The correct score, honestly (9 Dec 2026): the brain's three likeliest scorelines with their chances, and
    each side's expected goals, from its whole score grid; one 'projected' score was nearly always 1-1."""
    if grid is None:
        return {}
    g = np.asarray(grid, dtype=float)
    g = g / g.sum()
    n = g.shape[0]
    top = sorted(((g[i, j], i, j) for i in range(n) for j in range(n)), reverse=True)[:3]
    lab = lambda k: f"{k}+" if k == n - 1 else str(k)
    return {"scores": [{"score": f"{lab(i)}-{lab(j)}", "p": round(float(p), 3)} for p, i, j in top],
            "xg": [round(float((g.sum(1) * np.arange(n)).sum()), 2), round(float((g.sum(0) * np.arange(n)).sum()), 2)]}


def _watch() -> dict:
    from .config import WATCH_CUPS, WATCH_EUROPE, WATCH_INTERNATIONAL, WATCH_LEAGUES
    return {"leagues": list(WATCH_LEAGUES.values()), "europe": list(WATCH_EUROPE.values()),
            "cups": list(WATCH_CUPS.values()), "international": list(WATCH_INTERNATIONAL.values())}


def mind_view(doc: dict) -> None:
    """app/mind.json, for the MIND screen: who the Machine listens to and how far it trusts each, its feeds,
    its witnesses, its rules and its rebuilds. Replaces the old BRAIN screen (brain.json)."""
    from . import hearing as HR
    from . import mind
    rules = []
    try:
        hist = json.loads((ROOT / "data" / "v1" / "rules.json").read_text())["history"]
        rules = [{"version": h["version"], "from": h["from"], "what": h.get("note", "").split(". ")[0][:220]} for h in hist[-6:]][::-1]
    except Exception as exc:
        print("rules view", repr(exc))
    seats = {}
    for k, v in HR.seats().items():
        w = k.split(":")[0]
        x = seats.setdefault(w, {"witness": w, "leans": 0, "seated": 0, "tested": v.get("tested")})
        x["leans"] += 1
        x["seated"] += bool(v.get("seat"))
    feeds = [{k: f.get(k) for k in ("feed", "name", "light", "latest")} | {"detail": None if f["feed"] == "track" else f.get("detail")}
             for f in _feed_board()]
    v2 = [v for v in _versions() if v.get("brain") == "v2"]
    out = {"date": doc["date"], "generated_at": datetime.now(TZ).isoformat(timespec="minutes"),
           "sources": mind.view(), "feeds": feeds, "witnesses": list(seats.values()), "rules": rules,
           "rebuilds": v2[-5:][::-1], "reader": _reader_status(), "watch": _watch(), "studied": doc.get("studied")}
    (ROOT / "app" / "mind.json").write_text(json.dumps(out, default=float, ensure_ascii=False))


def public(doc: dict):
    """Black box: market pick (min odds), goalscorers, correct score. Nothing else."""
    core = {}
    try:
        lock = json.loads((ROOT / "data" / "state" / "core.lock").read_text())
        core = {"version": doc.get("model_version"), "sealed_at": lock.get("sealed_at")}
    except Exception:
        pass
    from . import judge as JG

    def longer(r):                     # the longer one, with its result once graded
        st = r.get("stretch")
        if not st:
            return None
        graded = next((o for o in r.get("options") or [] if o.get("id") == st["id"]), {})
        return {**{k: st.get(k) for k in ("market", "selection", "chance", "worth_at")},
                "label": LB.label(st["market"], st["selection"], r["home"], r["away"]),
                "result": None if graded.get("withdrawn") else graded.get("result")}

    fx = []
    for r in doc["fixtures"]:
        if r["classification"] != "RELEVANT":
            continue
        p, pr = r["pick"], r["prediction"]
        jc = JG.judged(p.get("p_base"), p.get("normal"), p.get("market") or "")
        fx.append({k: r.get(k) for k in ("fixture_id", "kickoff", "competition", "round", "home", "away",
                                         "home_logo", "away_logo", "final_score", "scores", "xg", "xi")} |
                  {"corner": "main", "absences": r.get("absences"),
                   "pick": {"market": p["market"], "selection": p["selection"], "min_odds": p["min_odds"],
                            "label": LB.label(p["market"], p["selection"], r["home"], r["away"]),
                            "result": p.get("result"), "withdrawn": p.get("withdrawn", False),
                            "proven_value": p.get("proven_value", False),
                            "chance": p.get("p_base"), "normal": p.get("normal"), "above_normal": p.get("above_normal"),
                            "jury": p.get("jury"), "verdict": p.get("verdict"), "questions": p.get("questions"),
                            "withdrawn_reason": p.get("withdrawn_reason"), "manager_check": p.get("manager_check"),
                            "refund": p.get("refund"), "held": p.get("held"), "held_in": p.get("held_in"),
                            "priced_by": p.get("priced_by"), "hearing": p.get("hearing"),
                            "judged": jc, "worth_at": JG.worth_at(jc)},
                   "stretch": longer(r),
                   "story": r.get("story"), "testimony": r.get("testimony"), "scenarios": r.get("scenarios"), "n_sims": r.get("n_sims"),
                   "file": r.get("file"), "context": (r.get("reader") or {}).get("context"),
                   "live": live_rule(r, p),
                   "prediction": _pub_prediction(pr)})
    quiet = []     # the matches it observed and stayed silent on: its lean, clearly not a call
    for r in doc["fixtures"]:
        if r["classification"] == "RELEVANT" or not r.get("lean"):
            continue
        ln = r["lean"]
        graded = next((o for o in r.get("options") or [] if o.get("id") == ln["id"]), {})
        quiet.append({k: r.get(k) for k in ("fixture_id", "kickoff", "competition", "home", "away", "final_score", "absences",
                                            "scores", "xg", "story", "n_sims")} |
                     {"lean": {"market": ln["market"], "selection": ln["selection"], "min_odds": ln.get("min_odds"),
                               "label": LB.label(ln["market"], ln["selection"], r["home"], r["away"]),
                               "chance": ln.get("p_base"), "normal": ln.get("normal"), "kind": ln.get("lean_kind"),
                               "jury": ln.get("jury"),
                               "judged": JG.judged(ln.get("p_base"), ln.get("normal"), ln.get("market") or ""),
                               "result": graded.get("result")},
                      "stretch": longer(r),
                      "live": live_rule(r, ln), "prediction": _pub_prediction(r["prediction"]) if r.get("prediction") else None})
    pub = {"date": doc["date"], "generated_at": doc["generated_at"], "core": core, "studied": doc["studied"], "pick_bar": doc.get("pick_bar"),
           "eligible": doc.get("eligible"), "fixtures": fx, "irrelevant": quiet, "carried": carried(doc["date"])}
    (ROOT / "app" / "latest.json").write_text(json.dumps(pub, indent=1, default=float))
    try:                                  # the live track record and its own light (machine/trackrecord.py)
        from . import trackrecord as TR
        from .feeds.__main__ import record
        ok, line = TR.light()
        record("track", ok, line, datetime.now(TZ).date().isoformat())
    except Exception as exc:
        print("track record", repr(exc))
    mind_view(doc)
    _settle_slip(ROOT / "app" / "number.json", doc, number)
    try:   # an outside clock on the day's calls (OpenTimestamps)
        from .evidence.stamp import record
        if doc.get("fixtures"):
            record(doc["date"])
    except Exception as exc:
        print("stamp", exc)
    try:   # the slip of every day is kept, for the evidence
        arc = ROOT / "data" / "v1" / "slips"
        arc.mkdir(parents=True, exist_ok=True)
        s = json.loads((ROOT / "app" / "number.json").read_text())
        if s.get("date"):
            (arc / f"number-{s['date']}.json").write_text(json.dumps(s, indent=1))
    except Exception as exc:
        print("slip archive", exc)
    _settle_one(ROOT / "app" / "finch.json", doc)


def feeds(day: str | None = None):
    """Refresh every feed that needs no API-Football call (The Odds API,
    football-data.org referees) for today's studied matches, then
    republish. Matches that have kicked off are left alone."""
    day = day or datetime.now(TZ).date().isoformat()
    now = datetime.now(TZ)
    ds = load_dossiers(day)
    todo = [d for d in ds if datetime.fromisoformat(d["kickoff"]) > now]
    pseudo = [{"fixture": {"id": d["fixture_id"], "date": d["kickoff"]}, "league": {"id": d["competition"]["id"]},
               "teams": {"home": {"name": d["home"]["name"]}, "away": {"name": d["away"]["name"]}}} for d in todo]
    _rank(pseudo, None, day)  # stores the Odds API snapshot for every match it can find
    until = window_end(day)
    fdo = football_data_org.matches(day, until.date().isoformat()) or []
    for d in todo:
        apply_team_news(d)
        for m in fdo:
            if m.get("referee") and m["kickoff"][:10] == d["kickoff"][:10] \
                    and match(d["home"]["name"], [m["home"]]) and match(d["away"]["name"], [m["away"]]):
                d["referee_name"] = d.get("referee_name") or m["referee"]
        if d.get("referee_name") and not (d.get("referee") or {}).get("cards_ratio"):
            d["referee"] = referee_profile(d["referee_name"]) or d.get("referee")
    save_dossiers(day, ds)
    republish(day)


def republish(day: str | None = None):
    """Re-run the day's analysis from the archived raw odds: no API calls."""
    import glob
    import gzip
    from .market import parse_odds
    day = day or datetime.now(TZ).date().isoformat()
    raw = {}
    for f in sorted(glob.glob(str(ROOT / "data" / "raw" / day / "api_football" / "*.gz"))):
        d = json.load(gzip.open(f, "rt"))
        m = re.match(r"odds\?fixture=(\d+)", d["endpoint"])
        if m and d["payload"]:
            raw[int(m.group(1))] = d["payload"]
    art, version = live_model()
    history = load(refresh_current=False)
    models = {code: fit_league(history, code, pd.Timestamp(day)) for code in {c[2] for c in ALL_COMPS.values() if c[2]}}
    ds = load_dossiers(day, models)
    now = datetime.now(TZ)
    ds = [d for d in ds if datetime.fromisoformat(d["kickoff"]) > now]  # never re-decide a match that has started
    for d in ds:
        if d["fixture_id"] in raw:
            d["quotes"] = parse_odds(raw[d["fixture_id"]])
    out = analyse(ds, art, version, models)
    old = json.loads((PICKS / f"{day}.json").read_text()) if (PICKS / f"{day}.json").exists() else {"fixtures": []}
    keep = [r for r in old.get("fixtures", []) if datetime.fromisoformat(r["kickoff"]) <= now]
    with db.session() as c:
        ids = {str(r["fixture_id"]) for r in out if r["classification"] != "RELEVANT"}
        for mid in ids:
            c.execute("DELETE FROM black_box_outputs WHERE match_id=? AND published_at_utc LIKE ?", (mid, day[:8] + "%"))
    publish(day, keep + out, version, old.get("eligible") or len(out), ds)


# --------------------------------------------------------------- recheck
def recheck(window_h: float = 5.0):
    """Close to kickoff: one fresh price per Relevant pick. If the market has
    moved so the worst case no longer holds, the pick is withdrawn."""
    now = datetime.now(TZ)
    day = now.date().isoformat()
    path = PICKS / f"{day}.json"
    if not path.exists():
        return
    doc = json.loads(path.read_text())
    api = feed(day=day)
    from .market import parse_odds
    changed = False
    with db.session() as c:
        for r in doc["fixtures"]:
            p = r.get("pick")
            if not p or p.get("rechecked") or p.get("withdrawn"):
                continue
            ko = datetime.fromisoformat(r["kickoff"])
            if not (now < ko <= now + timedelta(hours=window_h)) or api.remaining <= 6:
                continue
            try:
                q = parse_odds(api.get("odds", fixture=r["fixture_id"]))
            except Exception as exc:
                print("recheck", r["fixture_id"], exc); continue
            nv = (q.get(p["id"]) or {}).get("novig") if "@" not in p["id"] else None
            p["rechecked"] = db.now()
            if nv is not None:
                p["odds_late"] = (q.get(p["id"]) or {}).get("median")
                p["p_novig_late"] = round(nv, 4)
                db.insert(c, "odds_snapshots", {"match_id": str(r["fixture_id"]), "source": "api_football",
                                                "bookmaker": "median", "market_type": p["market"], "selection": p["id"],
                                                "decimal_odds": p["odds_late"], "no_vig_prob": nv, "snapshot_utc": db.now()})
                moved = (p.get("p_novig") or nv) - nv
                if not FROZEN and p.get("priced") and moved >= PRICE_SHOCK and nv < p["bar"] - HYSTERESIS:  # a real move, clearly below its bar
                    p["withdrawn"] = True
                    p["withdrawn_reason"] = f"market moved {p.get('p_novig')} -> {round(nv, 4)}"
                    c.execute("UPDATE black_box_outputs SET withdrawn_at_utc=? WHERE output_id=?",
                              (db.now(), f"o:{r['fixture_id']}"))
            changed = True
    if changed:
        path.write_text(json.dumps(doc, indent=1, default=float))
        (PICKS / "latest.json").write_text(path.read_text())
        public(doc)


# ----------------------------------------------------------------- grade
def _slug(comp_id: int) -> str | None:
    from .espn import COMP_SLUG
    return ESPN_LEAGUE.get(comp_id) or COMP_SLUG.get(comp_id)


def grade(days_back: int = 3):
    """Free grading from ESPN into the append-only ledger; results also fill
    the matches table so the weekly review can measure calibration."""
    from .grade import grade_rule
    from .timeline import actual, results_on
    now = datetime.now(timezone.utc)
    cache: dict = {}
    for k in range(days_back + 1):
        day = (datetime.now(TZ).date() - timedelta(days=k)).isoformat()
        path = PICKS / f"{day}.json"
        if not path.exists():
            continue
        doc = json.loads(path.read_text())
        if doc.get("architecture") not in ("finch", "v1"):
            continue
        changed = False
        with db.session() as c:
            graded = {r[0] for r in c.execute("SELECT output_id FROM audit_ledger")}
            for r in doc["fixtures"]:
                ko = datetime.fromisoformat(r["kickoff"])
                settled = r.get("final_score") and (not r.get("pick") or r["pick"].get("result"))
                if ko.astimezone(timezone.utc) + timedelta(hours=2, minutes=30) > now or settled:
                    continue
                slug = _slug(r.get("competition_id"))
                if not slug:
                    continue
                m = None
                # ESPN files a match under its American date: a late kickoff in Lagos is the day before there
                from zoneinfo import ZoneInfo as _Z
                for dd in {ko.astimezone(timezone.utc).date().isoformat(), ko.date().isoformat(),
                           ko.astimezone(_Z("America/New_York")).date().isoformat()}:
                    key = (slug, dd)
                    if key not in cache:
                        try:
                            cache[key] = results_on(slug, dd)
                        except Exception as exc:
                            print("espn", key, exc); cache[key] = []
                    for ev in cache[key]:
                        if match(r["home"], [ev["home"]]) and match(r["away"], [ev["away"]]):
                            m = ev
                if not m:
                    continue
                F = actual(m)
                # the score markets settle on: 90 minutes (a cup tie's extra time is left out)
                r["final_score"] = f"{int(np.ravel(F['hg'])[0])}-{int(np.ravel(F['ag'])[0])}" if "hg" in F else f"{m['hg']}-{m['ag']}"
                c.execute("UPDATE matches SET status='FT', home_goals=?, away_goals=?, home_corners=?, away_corners=?, "
                          "home_cards=?, away_cards=? WHERE id=?",
                          (m["hg"], m["ag"], int(F["hc"][0]) if "hc" in F else None, int(F["ac"][0]) if "ac" in F else None,
                           int(F["cd"][0] - sum(1 for x in m["cards"] if x[2] == 2)), sum(1 for x in m["cards"] if x[2] == 2),
                           str(r["fixture_id"])))
                changed = True
                pr = r.get("prediction") or {}
                if pr.get("score"):  # the one future, judged: the score, and each named scorer
                    from .timeline import player_actual
                    named = [n for s_ in ("home", "away") for n in (pr.get("scorers") or {}).get(s_, [])]
                    hits = []
                    for n in dict.fromkeys(named):
                        hits.append({"name": n, "need": named.count(n), "scored": int(player_actual(m, n)["pg"][0])})
                    pr["result"] = {"score": "win" if pr["score"] == r["final_score"] else "lose",
                                    "scorers": [{"name": h["name"], "result": "win" if h["scored"] >= h["need"] else "lose"}
                                                for h in hits]}
                from .timeline import player_actual
                # every survivor and the whole slate: the feedback loop grades all it took seriously
                for o in list(r.get("options") or []) + list(r.get("slate") or []):
                    ob, _, ow = o["id"].partition("@")
                    if ob in CATALOG:
                        try:
                            o["result"] = grade_rule({**F, **(player_actual(m, ow) if ow else {})}, CATALOG[ob]["rule"])
                        except Exception:
                            o["result"] = None
                blind_spots(day, r)
                cn = r.get("contender")
                if cn and not r.get("pick"):  # the strongest near-miss: graded for pick memory, not in the ledger
                    cb, _, cw = cn["id"].partition("@")
                    if cb in CATALOG:
                        from .timeline import player_actual
                        cn["result"] = grade_rule({**F, **(player_actual(m, cw) if cw else {})}, CATALOG[cb]["rule"])
                p = r.get("pick")
                oid = f"o:{r['fixture_id']}"
                if p and oid in graded and not p.get("result"):     # the pick's own record always gets its result
                    bid, _, who = p["id"].partition("@")
                    if not p.get("withdrawn"):
                        p["result"] = grade_rule(F, CATALOG[bid]["rule"]) if bid in CATALOG and not who else None
                if p and oid not in graded:
                    bid, _, who = p["id"].partition("@")
                    if who and bid in CATALOG:
                        from .timeline import player_actual
                        res = grade_rule({**F, **player_actual(m, who)}, CATALOG[bid]["rule"])
                    else:
                        res = grade_rule(F, CATALOG[bid]["rule"]) if bid in CATALOG else None
                    # 10 Dec 2026: a withdrawn call has no result (it was never a call); what it would have done is kept apart
                    if p.get("withdrawn"):
                        p["result"], p["result_if_played"] = None, res
                        res = f"withdrawn ({res})"
                    else:
                        p["result"] = res
                    clv = (p["odds_seen"] / p["odds_late"] - 1) if p.get("odds_late") and p.get("odds_seen") else None
                    db.insert(c, "audit_ledger", {"output_id": oid, "match_id": str(r["fixture_id"]),
                                                  "actual_result": r["final_score"], "market_won": res,
                                                  "p_worst": p["p_worst"], "p_novig": p.get("p_novig"),
                                                  "odds_taken": p.get("odds_seen") or p["min_odds"], "closing_line_value": clv,
                                                  "graded_at_utc": db.now()})
        if changed:
            o = doc.get("the_one")
            if o:
                r1 = next((f for f in doc["fixtures"] if f["fixture_id"] == o["fixture_id"]), None)
                c1 = next((c for c in [(r1 or {}).get("pick")] + list((r1 or {}).get("options") or [])
                           if c and c.get("id") == o.get("id")), None)    # its own call, never the Machine's
                if c1 and c1.get("result"):
                    o["result"] = c1["result"]
                ledger(day, o)
            path.write_text(json.dumps(doc, indent=1, default=float))
            if json.loads((PICKS / "latest.json").read_text()).get("date") == day:
                (PICKS / "latest.json").write_text(path.read_text())
                public(doc)
            else:      # yesterday's late matches live on today's board: refresh their results there
                try:
                    today_doc = json.loads((PICKS / "latest.json").read_text())
                    if today_doc.get("fixtures") is not None and today_doc.get("date", "") > day:
                        public(today_doc)
                except Exception as exc:
                    print("republish after grading", exc)
    try:                     # the mind checks what it was told about the finished days (machine/mind)
        from . import mind
        for k in range(1, days_back + 1):
            mind.check((datetime.now(TZ).date() - timedelta(days=k)).isoformat())
        (ROOT / "app" / "mind.json").write_text(json.dumps(mind.view(), ensure_ascii=False))
    except Exception as exc:
        print("mind", repr(exc)[:200])
    summarise()


def summarise():
    """Record tab: results only, straight from the append-only ledger."""
    with db.session() as c:
        rows = c.execute("SELECT market_won, odds_taken, graded_at_utc FROM audit_ledger").fetchall()
    live = [r for r in rows if r[0] in ("win", "lose")]
    wins = sum(r[0] == "win" for r in live)
    units = sum((r[1] - 1) if r[0] == "win" else -1 for r in live)
    rec = {"graded": len(live), "wins": wins, "units": round(units, 2)}
    (ROOT / "app" / "summary.json").write_text(json.dumps({"record": rec, "all_picks": rec,
                                                           "updated": datetime.now(TZ).isoformat(timespec="minutes")}))
    days = []
    for p in sorted(PICKS.glob("20*.json"), reverse=True)[:45]:
        doc = json.loads(p.read_text())
        if doc.get("architecture") not in ("finch", "v1"):
            continue
        fx = [f for f in doc["fixtures"] if f.get("pick")]
        st = [f for f in fx if f["pick"].get("result") in ("win", "lose")]
        days.append({"date": doc["date"], "picks": len(fx), "settled": len(st),
                     "wins": sum(f["pick"]["result"] == "win" for f in st), "studied": doc.get("studied")})
    (ROOT / "app" / "history.json").write_text(json.dumps({"days": days}, indent=1))
    try:
        from .record import build as record_build
        record_build()              # 10 Dec: app/record.json, every day's calls and how they ended
    except Exception as exc:
        print("record", repr(exc))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "recheck", "grade", "republish", "feeds", "teamsheet"])
    ap.add_argument("--date")
    a = ap.parse_args()
    {"run": lambda: run(a.date), "recheck": recheck, "grade": grade, "republish": lambda: republish(a.date), "feeds": lambda: feeds(a.date), "teamsheet": teamsheet}[a.cmd]()
