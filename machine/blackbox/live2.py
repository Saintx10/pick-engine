"""Brain v2 at work: every market read the same way, and the call it is most sure of.

    python -m machine.blackbox.live2 retrain [YYYY-MM-DD]     # the self-upgrade (every 3 days, .github/workflows/upgrade.yml)

For each match tonight it gets: both clubs' last 20 matches, the fixture's last 8 meetings,
the detective file (runs and records, managers, the table, rest) and the morning prices.
It answers with a chance for every one of the 1,143 markets it knows, and then:

    the number    the call with the highest chance among those priced at 1.30 or more
                  (the bookmakers' price where they quote it, its own fair price otherwise)
    relevant      when that chance is at least SURE
    no favourites no market needs a bigger edge, has its chance trimmed, or is capped per day
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from .. import labels as LB
from . import context as CX
from . import feed as FD
from .live import DIR, MARGIN_FAIR, _fixture_rows, history, view  # noqa: F401

SEEDS = (7, 11)
LOG = DIR / "versions2.json"
FLOOR = 1.30
QUESTIONS = {   # the Socratic step: each asks the brain the same thing with one support taken away
    "no_meetings": "Without this fixture's past meetings?",
    "no_file": "Without the file (managers, table, rest, runs)?",
    "last5": "On the last five matches only?",
}
COLLAPSE = 0.20         # a call whose chance falls this far under any one question rested on that one support
MORE_LIKELY = 0.50      # Admin, 5 Dec: a call must be more likely to land than not
_M = {}


def minds(kind: str = "club"):
    """The brain's weights: 'club' (brain v2) or 'nat' (national teams, machine/blackbox/nations.py)."""
    if kind not in _M:
        import torch
        from .model import BlackBox2
        ms, meta = [], None
        for s in SEEDS:
            f = DIR / (f"v2-mind-{s}.pt" if kind == "club" else f"nat-mind-{s}.pt")
            if not f.exists():
                continue
            ck = torch.load(f, map_location="cpu")
            m = BlackBox2(len(ck["leagues"]), len(ck["ids"]), ck["n_now"])
            m.load_state_dict(ck["state"])
            m.eval()
            ms.append(m)
            meta = ck
        _M[kind] = (ms, meta)
    return _M[kind]


def ready() -> bool:
    return bool(minds()[0])


def _labels(frame: pd.DataFrame, ids: list[str]):
    from ..brain import memory as BM
    from ..v1 import markets as MK
    cat = {e["id"]: e for e in BM.GRADEABLE}
    A = MK.actuals(frame)
    Y = np.zeros((len(frame), len(ids)), np.uint8)
    OK = np.zeros_like(Y)
    for k, i in enumerate(ids):
        y, ok = MK.labels(cat[i], A)
        Y[:, k], OK[:, k] = y, ok
    return Y, OK


def market_ids() -> list[str]:
    from ..brain import memory as BM
    return [e["id"] for e in BM.GRADEABLE if e.get("tier") in (1, 2) and "@" not in e["id"]]


def _facts(fr: pd.DataFrame, i: int, mgr_live: dict) -> dict:
    """The detective file in words, for the app: meetings, runs and records, managers, the table."""
    H, A, day = fr.at[i, "home"], fr.at[i, "away"], fr.at[i, "date"]
    past = fr[(fr["date"] < day)].dropna(subset=["hg", "ag"])
    meet = past[((past["home"] == H) & (past["away"] == A)) | ((past["home"] == A) & (past["away"] == H))].tail(5)
    meetings = [{"d": str(pd.Timestamp(r.date).date()), "home": r.home, "away": r.away, "score": f"{int(r.hg)}-{int(r.ag)}"}
                for r in meet.itertuples()][::-1]
    runs = {}
    for side, team in (("home", H), ("away", A)):
        g = past[(past["home"] == team) | (past["away"] == team)]
        gf = np.where(g["home"] == team, g["hg"], g["ag"])
        ga = np.where(g["home"] == team, g["ag"], g["hg"])
        tests = {"unbeaten": gf >= ga, "without a win": gf <= ga, "scoring": gf > 0, "keeping clean sheets": ga == 0,
                 "conceding": ga > 0, "with both teams scoring": (gf > 0) & (ga > 0), "with 3+ goals": gf + ga >= 3}
        notes = []
        for name, hit in tests.items():
            cur = 0
            for h in hit[::-1]:
                if not h:
                    break
                cur += 1
            best = run = 0
            for h in hit:
                run = run + 1 if h else 0
                best = max(best, run)
            if cur >= 3:
                notes.append({"run": name, "now": int(cur), "record": int(best)})
        runs[side] = sorted(notes, key=lambda x: -x["now"])[:4]
    lg = fr.at[i, "league"]
    season = past[(past["league"] == lg) & (past["date"] >= day - pd.Timedelta(days=300))]
    if "season" in season and len(season):
        season = season[season["season"] == season["season"].max()]
    pts, n = defaultdict(float), defaultdict(int)
    for r in season.itertuples():
        for t, a, b in ((r.home, r.hg, r.ag), (r.away, r.ag, r.hg)):
            pts[t] += 3 if a > b else 1 if a == b else 0
            n[t] += 1
    order = sorted([t for t in n if n[t] >= 3], key=lambda t: -pts[t] / n[t])
    table = {s: ({"pos": order.index(t) + 1, "of": len(order), "ppg": round(pts[t] / n[t], 2)} if t in order else None)
             for s, t in (("home", H), ("away", A))}
    return {"meetings": meetings, "runs": runs, "table": table,
            "managers": {"home": mgr_live.get(H), "away": mgr_live.get(A)}}


VACANT = {"vago", "vacant", "vacante", "vacancy", "vakant", "vacance", "tbd", "tba", "n/a", "none", "-", "—", "?"}


def real_manager(name) -> bool:
    return isinstance(name, str) and len(name.strip()) > 2 and name.strip().lower() not in VACANT


def _live_managers(hist: pd.DataFrame) -> dict:
    """Each club's manager today. Weakest to strongest: Transfermarkt's latest record (to July 2026),
    football-data.org's coaches (lag weeks), the research notes, then Wikipedia read every day, which wins.
    Where Wikipedia says the post is vacant, the manager is unknown (None), never a man who has left."""
    out = {}
    try:
        mg = CX.managers(hist)
        if mg is not None:
            for col, side in (("mgr_h", "home"), ("mgr_a", "away")):
                s = pd.DataFrame({"team": hist[side], "date": hist["date"], "m": mg[col]}).dropna()
                out.update(s.sort_values("date").groupby("team")["m"].last().to_dict())
    except Exception as exc:
        print("managers", repr(exc))
    from ..feeds.wiki import history_name, same_person
    names = (set(hist["home"]) | set(hist["away"])) if len(hist.columns) else set()
    locked = set()

    def take(newer: dict, lock: bool = False, override: bool = True) -> None:
        # a later source replaces a manager only when it names a different person: another spelling of
        # the same man ('Inigo Perez' for 'Iñigo Pérez') must not look like a new manager (found 7 Dec).
        # 9 Dec: club names are put in the history's spelling first ('Tottenham Hotspur' -> 'Tottenham'), and
        # a word for "vacant" ('vago', 'vacante') is never a manager
        for team, name in newer.items():
            if not real_manager(name):
                continue
            team = team if team in names else (history_name(team) or team)
            if team in locked and not override:
                continue
            if out.get(team) is None or not same_person(out.get(team), name):
                if override or team not in locked:
                    out[team] = name
            if lock:
                locked.add(team)
    try:
        from ..feeds import people
        take(people.managers_now())                # football-data.org: today's coaches (lags weeks: Palace, Fenerbahce)
    except Exception as exc:
        print("coaches", repr(exc))
    try:
        from .. import reader as RD
        take(RD.managers())                        # the research notes, when they have read the club
    except Exception:
        pass
    try:
        from ..feeds import wiki
        take(wiki.managers_now(), lock=True)       # Wikipedia, read every day: right where the others lag (9 Dec
        for team in wiki.vacant_now():             # checked: Pochettino at United, Frank at Palace, Belozoglu at Fenerbahce)
            out[team] = None
    except Exception as exc:
        print("wiki managers", repr(exc))
    return out


def national(d: dict) -> bool:
    from ..daily import NATIONAL_COMPS
    return (d.get("competition") or {}).get("id") in NATIONAL_COMPS


def read(dossiers: list[dict], hist: pd.DataFrame | None = None) -> dict:
    """{fixture_id: {"chances": {market id: p}, "grid": 7x7, "rates": [...], "memory": ..., "file": ...}}
    Club matches go to brain v2, national teams to their own brain (9 Dec 2026)."""
    clubs = [d for d in dossiers if not national(d)]
    nats = [d for d in dossiers if national(d)]
    out = {}
    if clubs and minds("club")[0]:
        T = _fixture_rows(clubs)
        if not T.empty:
            out.update(_think("club", T, history() if hist is None else hist))
    if nats and minds("nat")[0]:
        try:
            out.update(_think("nat", _national_rows(nats), None))
        except Exception as exc:
            print("national brain", repr(exc))
    return out


def _national_rows(dossiers: list[dict]) -> pd.DataFrame:
    from ..daily import NEUTRAL_COMPS
    from . import nations as N
    rows = []
    for d in dossiers:
        cid = (d.get("competition") or {}).get("id")
        name = (d.get("competition") or {}).get("name") or ""
        code = N.kind("Friendly" if cid == 10 else name if "qualif" in name.lower() or "nations league" in name.lower()
                      else "tournament") + ("N" if cid in NEUTRAL_COMPS else "")
        rows.append({"fixture_id": d["fixture_id"], "league": code, "home": N.name(d["home"]["name"]),
                     "away": N.name(d["away"]["name"]), "date": pd.Timestamp(d["kickoff"][:10]), "hg": np.nan, "ag": np.nan,
                     "knockout": float(code.startswith("INTT"))})
    return pd.DataFrame(rows)


def _think(kind: str, T: pd.DataFrame, hist: pd.DataFrame | None) -> dict:
    import torch
    ms, meta = minds(kind)
    if kind == "nat":
        from . import nations as N
        hist = N.frame()
    both = pd.concat([hist, T.drop(columns=["fixture_id"])], ignore_index=True)
    both["_fx"] = np.r_[np.full(len(hist), -1), T["fixture_id"].to_numpy()]
    D = FD.build(both, meta["leagues"])
    fr = D["frame"]
    mgr_live = _live_managers(hist) if kind == "club" else {}
    try:                                   # the night's own record of who is in charge (context.LEDGER)
        tn = both[both["_fx"] >= 0]
        CX.remember([(str(r.date.date()), team, mgr_live.get(team)) for r in tn.itertuples()
                     for team in (r.home, r.away) if mgr_live.get(team)])
    except Exception as exc:
        print("managers ledger", repr(exc))
    K = CX.build(fr, D["step"], CX.managers(fr) if kind == "club" else None, live_mgr=mgr_live)
    fx = fr["_fx"].to_numpy()
    idx = np.where(fx >= 0)[0]
    idx = idx[(D["seq_h"][idx, :, -1].sum(1) >= 5) & (D["seq_a"][idx, :, -1].sum(1) >= 5)]
    if not len(idx):
        return {}
    t = lambda a: torch.as_tensor(a[idx], dtype=torch.float32)
    now = torch.cat([t(D["now"]), t(K["now"])], 1)
    with torch.no_grad():
        outs = [m(t(D["seq_h"]), t(D["seq_a"]), t(K["fixture"]), now, torch.as_tensor(np.clip(D["league"][idx], 0, None)))
                for m in ms]
    P = np.mean([torch.sigmoid(o[2]).numpy() for o in outs], 0)
    # the questioning (Socratic step, 9 Dec 2026): the same question asked again with one support taken away
    asked = {}
    hist_rows = np.where(fx < 0)[0]
    ctx_mean = K["now"][hist_rows[-50000:]].mean(0).astype(np.float32)
    for how in QUESTIONS:
        sh, sa, fxx, ctx = t(D["seq_h"]), t(D["seq_a"]), t(K["fixture"]), t(K["now"])
        if how == "no_meetings":
            fxx = torch.zeros_like(fxx)
        elif how == "no_file":
            ctx = torch.as_tensor(np.broadcast_to(ctx_mean, ctx.shape).copy())
        elif how == "last5":
            sh, sa = sh.clone(), sa.clone()
            sh[:, :-5], sa[:, :-5] = 0, 0
        with torch.no_grad():
            o2 = [m(sh, sa, fxx, torch.cat([t(D["now"]), ctx], 1), torch.as_tensor(np.clip(D["league"][idx], 0, None))) for m in ms]
        asked[how] = np.mean([torch.sigmoid(o[2]).numpy() for o in o2], 0)
    G = np.mean([torch.softmax(o[0], 1).numpy() for o in outs], 0).reshape(-1, FD.GOALS, FD.GOALS)
    R = np.mean([torch.exp(o[1]).numpy() for o in outs], 0)
    from .live import _memory
    out = {}
    for k, i in enumerate(idx):
        out[int(fx[i])] = {"chances": dict(zip(meta["ids"], P[k].tolist())), "grid": G[k], "rates": R[k].tolist(),
                           "asked": {h: dict(zip(meta["ids"], asked[h][k].tolist())) for h in QUESTIONS},
                           "refund": _grid_refunds(G[k], meta["ids"]),
                           "memory": {"home": _memory(fr, i, "home"), "away": _memory(fr, i, "away")},
                           "file": _facts(fr, i, mgr_live)}
        if kind == "nat":                  # an ordinary international, and only the calls its history can answer
            ans = set(meta.get("answerable") or [])
            out[int(fx[i])]["chances"] = {m_: p for m_, p in out[int(fx[i])]["chances"].items() if m_ in ans}
            out[int(fx[i])]["normal"] = meta.get("normal")
            out[int(fx[i])]["national"] = True
            out[int(fx[i])]["file"]["table"] = {"home": None, "away": None}
    return out


# ------------------------------------------------------------------ R18 (10 Dec 2026): one scale, the chance the bet WINS
REFUNDS = DIR / "refunds.json"     # how often each refund market was refunded in the history (machine.blackbox.live2.refund_rates)
_RB: dict = {}


def refund_rates(kind: str = "club") -> dict:
    """{market id: how often it was refunded}, for markets with a refund (Draw No Bet, handicap 0, whole lines)."""
    if not _RB:
        try:
            _RB.update(json.loads(REFUNDS.read_text()))
        except Exception:
            pass
    return _RB.get(kind) or {}


def save_refund_rates() -> dict:
    """Count, from the whole history, how often each refund market was refunded (run with every retrain)."""
    from ..brain import memory as BM
    from ..v1 import markets as MK
    from . import nations as N
    cat = {e["id"]: e for e in BM.GRADEABLE}
    out = {}
    for kind, frame in (("club", history(training=True)), ("nat", N.frame())):
        A = MK.actuals(frame)
        S = {k: np.nan_to_num(v).astype(int) for k, v in A.items()}
        rates = {}
        for mid in market_ids():
            e = cat[mid]
            if e["_push"] is None:
                continue
            ok = np.ones(len(frame), bool)
            for v in e["_names"]:
                ok &= ~np.isnan(A[v])
            if ok.sum() >= 200:
                rates[mid] = round(float(np.asarray(eval(e["_push"], {"__builtins__": {}}, S), bool)[ok].mean()), 4)
        out[kind] = rates
    REFUNDS.write_text(json.dumps(out))
    _RB.clear()
    return {k: len(v) for k, v in out.items()}


def _grid_refunds(G: np.ndarray, ids: list[str]) -> dict:
    """The chance of a refund from the score grid, for markets settled by the full-time score alone."""
    from ..brain import memory as BM
    cat = {e["id"]: e for e in BM.GRADEABLE}
    hg, ag = np.meshgrid(np.arange(FD.GOALS), np.arange(FD.GOALS), indexing="ij")
    env = {"hg": hg, "ag": ag, "tg": hg + ag}
    g = np.asarray(G, float).reshape(-1)
    g = g / g.sum()
    out = {}
    for mid in ids:
        e = cat.get(mid)
        if e and e["_push"] is not None and e["_names"] <= {"hg", "ag", "tg"}:
            out[mid] = float(g[np.asarray(eval(e["_push"], {"__builtins__": {}}, env), bool).reshape(-1)].sum())
    return out


def refund(bb: dict, mid: str) -> float:
    """This match's chance that the call is refunded: from its score grid, else the market's usual rate."""
    r = (bb.get("refund") or {}).get(mid)
    if r is None:
        r = refund_rates("nat" if bb.get("national") else "club").get(mid, 0.0)
    return float(r)


def win_chance(bb: dict, mid: str, p: float | None = None) -> float:
    """The chance the bet wins. The brain learns a refund market without its refunded matches, so its own
    number is "if it isn't refunded"; times the chance it isn't refunded, it is the chance of winning."""
    p = bb["chances"][mid] if p is None else p
    return p * (1.0 - refund(bb, mid))


def normal_win(bb: dict, mid: str, normal: float) -> float:
    return normal * (1.0 - refund_rates("nat" if bb.get("national") else "club").get(mid, 0.0))


def questioned(bb: dict, mid: str) -> list[dict]:
    """The questioning of one call, in words: what the brain says when each support is taken away."""
    p = bb["chances"].get(mid)
    out = []
    for how, q in QUESTIONS.items():
        a = (bb.get("asked") or {}).get(how, {}).get(mid)
        if p is None or a is None:
            continue
        pw, aw = win_chance(bb, mid, p), win_chance(bb, mid, a)          # R18: on the win scale
        out.append({"q": q, "p": round(aw, 4), "fell": round(pw - aw, 4), "held": bool(aw >= MORE_LIKELY and p - a < COLLAPSE)})
    return out


def collapses(bb: dict, mid: str) -> bool:
    """True when one question alone knocks the call's chance down by COLLAPSE or more. Blind test, 9 Dec 2026,
    Jul 2024-Nov 2026, 2.9M calls: those said 60% and landed 21% (150 calls); every other call landed as said."""
    p = bb["chances"].get(mid)
    return p is not None and any(p - (a.get(mid) if a.get(mid) is not None else p) >= COLLAPSE
                                 for a in (bb.get("asked") or {}).values())


def decide(bb: dict, quotes: dict, by_id: dict, normal: dict, bar: float, floor: float = FLOOR) -> tuple[dict | None, list[dict]]:
    """(the pick or None, its five strongest calls). Admin, 7 Dec 2026: a pick is never chosen because its
    price is short. Every call at `floor` or more (by its own price) that is more likely to land than not
    is weighed by one thing: how far its chance stands above an ordinary match's (`normal`: what this
    market does in an ordinary match). The furthest wins, if it clears the Doctrine's bar; a 2.00 call
    that knows something beats a 1.30 call that only looks safe."""
    calls = []
    for mid, p in bb["chances"].items():
        e = by_id.get(mid)
        if e is None or not LB.allowed(e["market"], e["selection"]):   # no booking points, no "No" side of an OR call
            continue
        if normal.get(mid) is None:          # without an ordinary match to measure against, it can't be judged
            continue
        price = MARGIN_FAIR / max(p, 1e-6)     # its own price (a refund returns the stake); never the bookmakers'
        pw, nw = win_chance(bb, mid, p), normal_win(bb, mid, normal[mid])     # R18: the chance the bet WINS
        if price < floor or pw < MORE_LIKELY or collapses(bb, mid):     # R16: it must survive its own questioning
            continue
        calls.append({"id": mid, "market": e["market"], "selection": e["selection"], "p": round(pw, 4),
                      "p_if_not_refunded": round(p, 4), "refund": round(refund(bb, mid), 4),
                      "price": round(price, 2), "booked": False, "normal": round(nw, 4),
                      "above_normal": round(pw - nw, 4)})
    # R20 (Admin, 10 Dec): the match is relevant when the Machine knows something (a call clears the Doctrine's
    # bar above an ordinary match); the call it makes is the one most likely to WIN. Blind test, 17,251 relevant
    # unseen matches at 1.30+: won 72.5% (said 72.8%) at 1.31 vs 61.6% (said 63.5%) at 1.49
    relevant = any(c["above_normal"] >= bar for c in calls)
    calls.sort(key=lambda c: (-c["p"], -c["above_normal"]))
    top = calls[:5]
    return (top[0] if top and relevant else None), top


def pool(bb: dict, by_id: dict, normal: dict, floor: float = FLOOR, n: int = 16) -> list[dict]:
    """The calls Admin's One and The Number choose from on this match (9 Dec 2026): brain v2's own, by the same
    rule as decide (more likely than not, its own price at `floor`+, furthest above an ordinary match first),
    with room for the One's 1.50+ band. Blind test, 9 Dec, Jul 2024-Nov 2026: the One 58.1% landed vs 56.1%
    from the old models at the same 1.65; every call at 1.30+ 62.7% vs 60.7%."""
    calls = []
    for mid, p in bb["chances"].items():
        e = by_id.get(mid)
        if e is None or not LB.allowed(e["market"], e["selection"]) or normal.get(mid) is None:
            continue
        price = MARGIN_FAIR / max(p, 1e-6)     
        pw, nw = win_chance(bb, mid, p), normal_win(bb, mid, normal[mid])     # R18: the chance the bet WINS
        if price < floor or pw < MORE_LIKELY or collapses(bb, mid):     # R16: it must survive its own questioning
            continue
        calls.append({"id": mid, "market": e["market"], "selection": e["selection"], "p": round(pw, 4),
                      "p_if_not_refunded": round(p, 4), "refund": round(refund(bb, mid), 4),
                      "price": round(price, 2), "booked": False, "normal": round(nw, 4),
                      "above_normal": round(pw - nw, 4)})
    calls.sort(key=lambda c: (-c["p"], -c["above_normal"]))      # R20: most likely to win first
    wide = [c for c in calls if c["price"] >= 1.50]
    out, seen = [], set()
    for c in calls[:n] + wide[:n // 2]:
        if c["id"] not in seen:
            seen.add(c["id"])
            out.append(c)
    return out


# ------------------------------------------------------------------ the self-upgrade, every 3 days (.github/workflows/upgrade.yml)
def retrain(today: str | None = None, epochs: int = 12) -> dict:
    import torch
    try:
        save_refund_rates()                     # R18: how often each refund market is refunded, kept current
    except Exception as exc:
        print("refund rates", repr(exc))
    from . import train2 as TR
    today = np.datetime64(today or str(date.today()))
    hist = history(training=True)
    D = FD.build(hist)
    K = CX.build(D["frame"], D["step"], CX.managers(D["frame"]))
    D.update(ctx=K["now"], fixture=K["fixture"])
    ids = market_ids()
    Y, OK = _labels(D["frame"], ids)
    L = {"Y": Y, "OK": OK}
    when = D["frame"]["date"].to_numpy("datetime64[D]")
    ok = D["scored"] & (when >= np.datetime64("2002-01-01"))
    judge = np.where(ok & (when >= today - np.timedelta64(56, "D")) & (when < today))[0]
    pool = np.where(ok & (when < today - np.timedelta64(56, "D")))[0]
    last = pool[when[pool] >= when[pool].max() - np.timedelta64(365, "D")]
    stop = np.random.default_rng(0).choice(last, len(last) // 10, replace=False)
    train_idx = np.setdiff1d(pool, stop)

    def loss(ms):
        if not ms:
            return float("inf")
        Ps = [TR.predict(m, D, L, judge)[0] for m in ms]
        P = np.clip(np.mean(Ps, 0), 1e-6, 1 - 1e-6)
        y, o = L["Y"][judge].astype(float), L["OK"][judge].astype(bool)
        return float(-np.mean((y * np.log(P) + (1 - y) * np.log(1 - P))[o]))

    new = [TR.fit(D, L, train_idx, stop, epochs=epochs, seed=s, log=lambda x: print(x, flush=True))[0] for s in SEEDS]
    cur, meta = minds()
    same = meta is not None and meta.get("ids") == ids
    l_new, l_cur = loss(new), (loss(cur) if same else float("inf"))
    adopt = l_new <= l_cur + 1e-5
    log = json.loads(LOG.read_text()) if LOG.exists() else []
    entry = {"date": str(today), "challenger_loss": round(l_new, 5), "current_loss": round(l_cur, 5) if np.isfinite(l_cur) else None,
             "judged_on": int(len(judge)), "adopted": bool(adopt),
             "version": f"V2.{sum(1 for e in log if e.get('adopted')) + (1 if adopt else 0)}"}
    if adopt:
        DIR.mkdir(parents=True, exist_ok=True)
        n_now = D["now"].shape[1] + D["ctx"].shape[1]
        for s, m in zip(SEEDS, new):
            torch.save({"state": m.state_dict(), "leagues": D["leagues"], "ids": ids, "n_now": n_now,
                        "trained_until": str(today)}, DIR / f"v2-mind-{s}.pt")
        _M.pop("club", None)
    log.append(entry)
    LOG.write_text(json.dumps(log, indent=1))
    print(json.dumps(entry))
    return entry


def versions() -> list[dict]:
    return json.loads(LOG.read_text()) if LOG.exists() else []


if __name__ == "__main__":
    if sys.argv[1:2] == ["retrain"]:
        retrain(sys.argv[2] if len(sys.argv) > 2 else None)
