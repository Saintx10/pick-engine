"""The new brain at work: tonight's matches through the black box.

    the feeds        every league and cup match on record (248,000+), as raw facts
    the memories     each club's last 20 matches, read by the learned memory
    the reading      every scoreline 0-0 .. 6-6 for each match tonight
    the markets      every goals-and-results call read straight off that reading

Weights live in data/v1/blackbox/ (two minds trained with different seeds; they
vote by averaging). The daily duel every morning (python -m machine.blackbox.live retrain, .github/workflows/upgrade.yml)
rebuilds them from scratch on everything up to that day and replaces them only if
it reads the most recent unseen weeks at least as well.
"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from . import feed as FD

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "data" / "v1" / "blackbox"
LOG = DIR / "versions.json"
SEEDS = (7, 11)
G = 11                                 # the market grid (scores 0..10), as in evidence.baseline
MARGIN_FAIR = 0.95                     # a fair price leaves the bookmaker a 5% margin, like the engine's own

_MIND, _MARKETS = {}, {}
STATS = {}            # what tonight's reading saw: matches in memory, clubs, leagues


def history(training: bool = False) -> pd.DataFrame:
    from ..brain import data as D
    from ..v1 import cups as CU
    h = CU.with_cups(D.load())
    if training and "src" in h:      # the brains learn only from football-data's record, never the ESPN top-up
        h = h[h["src"] != "espn"].reset_index(drop=True)
    return h


def markets():
    """Goals-and-results calls the black box settles off a scoreline: ids, win masks, void masks."""
    if not _MARKETS:
        from ..evidence import baseline as BL
        ids, W, P = [], [], []
        g = BL._grid()
        env = {"__builtins__": {}, "abs": np.abs, "min": np.minimum, "max": np.maximum}
        for cid, e in BL.catalog().items():
            if not BL.score_settled(cid) or e.get("tier") not in (1, 2) or "@" in cid:
                continue
            try:
                w = np.broadcast_to(np.asarray(eval(e["rule"]["win"], env, dict(g)), bool), (BL.G, BL.G))
                p = np.broadcast_to(np.asarray(eval(e["rule"]["push"], env, dict(g)), bool), (BL.G, BL.G)) \
                    if e["rule"].get("push") else np.zeros((BL.G, BL.G), bool)
            except Exception:
                continue
            ids.append(cid); W.append(w & ~p); P.append(p)
        _MARKETS.update(ids=ids, W=np.array(W, float), P=np.array(P, float), G=BL.G)
    return _MARKETS


def chances(grid7: np.ndarray) -> dict:
    """P(the call wins | it isn't void) for every goals-and-results call, from a 7x7 reading."""
    mk = markets()
    M = np.zeros((mk["G"], mk["G"]))
    M[:FD.GOALS, :FD.GOALS] = grid7
    pw = np.tensordot(mk["W"], M, axes=([1, 2], [0, 1]))
    pp = np.tensordot(mk["P"], M, axes=([1, 2], [0, 1]))
    p = pw / np.clip(1 - pp, 1e-9, None)
    return dict(zip(mk["ids"], p.tolist()))


def minds():
    if not _MIND:
        import torch
        from .model import BlackBox
        ms, leagues = [], None
        for s in SEEDS:
            f = DIR / f"mind-{s}.pt"
            if not f.exists():
                continue
            ck = torch.load(f, map_location="cpu")
            m = BlackBox(len(ck["leagues"]))
            m.load_state_dict(ck["state"])
            m.eval()
            ms.append(m)
            leagues = ck["leagues"]
        _MIND.update(minds=ms, leagues=leagues or {})
    return _MIND["minds"], _MIND["leagues"]


_NAMES = {}


def name_in_history(name: str, league: str | None, hist: pd.DataFrame | None = None) -> str | None:
    """A club the feed names differently ("Leeds United" for "Leeds"): its name in our match history by the
    careful matcher (machine/teams.match, strict), its own league's clubs first; None if nothing is surely it.
    9 Dec 2026: the old look-alike read FC Porto as Morton, Lens as a Spanish club, Stoke City as Bristol City."""
    from ..teams import match
    if not _NAMES:
        h = history() if hist is None else hist
        last = pd.concat([h[["home", "league", "date"]].rename(columns={"home": "team"}),
                          h[["away", "league", "date"]].rename(columns={"away": "team"})])
        last = last.sort_values("date").groupby("team").tail(1)
        _NAMES.update(dict(zip(last["team"], last["league"])))
    if name in _NAMES:                          # the same name: no guessing
        return name
    own = [t for t, lg in _NAMES.items() if league and lg == league]
    for careful in (False, True):               # exact names and aliases everywhere before any look-alike
        for pool in ((own, list(_NAMES)) if own else (list(_NAMES),)):
            hit = match(name, pool, strict=True, fuzzy=careful)
            if hit:
                return hit
    return None


def checked_name(d: dict, side: str) -> str | None:
    """The dossier's history name, only if it really is this club; otherwise found again carefully."""
    from ..teams import ALIASES, _same_club, norm
    name, fd = d[side]["name"], d[side].get("fd_name")
    if fd and (norm(fd) == norm(name) or _same_club(norm(name), norm(fd))
               or norm(fd) == ALIASES.get(norm(name)) or norm(fd) == ALIASES.get(_strip(norm(name)))):
        return fd
    return name_in_history(name, d.get("league_code"))


def _strip(n: str) -> str:
    import re
    return re.sub(r"\b(fc|cf|ac|afc|sc|ss|us|as|sv|rc|ogc|1\.)\b", "", n).strip()


def _fixture_rows(dossiers: list[dict]) -> pd.DataFrame:
    from ..v1 import cups as CU
    rows = []
    for d in dossiers:
        for side in ("home", "away"):
            fixed = checked_name(d, side)
            if fixed != d[side].get("fd_name"):
                print("name", d[side]["name"], ":", d[side].get("fd_name"), "->", fixed)
            d[side]["fd_name"] = fixed
        H, A = d["home"].get("fd_name"), d["away"].get("fd_name")
        if not (H and A):
            continue
        q = d.get("quotes") or {}
        med = lambda k: (q.get(k) or {}).get("median")
        code = CU.CODE_OF.get((d.get("competition") or {}).get("id"))
        rows.append({"fixture_id": d["fixture_id"], "league": code or d.get("league_code"), "home": H, "away": A,
                     "date": pd.Timestamp(d["kickoff"][:10]), "hg": np.nan, "ag": np.nan,
                     "p_h": med("1x2-home"), "p_d": med("1x2-draw"), "p_a": med("1x2-away"),
                     "p_o25": med("over-under-over-2-5"), "p_u25": med("over-under-under-2-5"),
                     "knockout": float(bool(code) and CU.knockout(d.get("round")))})
    return pd.DataFrame(rows)


def read(dossiers: list[dict], hist: pd.DataFrame | None = None) -> dict:
    """{fixture_id: {"grid": 7x7, "rates": [corners h, corners a, cards h, cards a], "chances": {...},
    "memory": {"home": [...], "away": [...]}}} for every fixture both clubs of which it has seen."""
    import torch
    ms, leagues = minds()
    if not ms:
        return {}
    T = _fixture_rows(dossiers)
    if T.empty:
        return {}
    hist = history() if hist is None else hist
    STATS.update(matches=int(len(hist)), clubs=int(pd.concat([hist["home"], hist["away"]]).nunique()),
                 leagues=int(hist["league"].nunique()), latest=str(pd.Timestamp(hist["date"].max()).date()),
                 tonight=int(len(T)))
    both = pd.concat([hist, T.drop(columns=["fixture_id"])], ignore_index=True)
    tag = np.r_[np.full(len(hist), -1), T["fixture_id"].to_numpy()]
    both["_fx"] = tag
    D = FD.build(both, leagues)
    fx = D["frame"]["_fx"].to_numpy()
    idx = np.where(fx >= 0)[0]
    known = D["seq_h"][idx, :, -1].sum(1) >= 5
    known &= D["seq_a"][idx, :, -1].sum(1) >= 5
    idx = idx[known]
    if not len(idx):
        return {}
    t = lambda a, dt=torch.float32: torch.as_tensor(a[idx], dtype=dt)
    with torch.no_grad():
        outs = [m(t(D["seq_h"]), t(D["seq_a"]), t(D["now"]), torch.as_tensor(np.clip(D["league"][idx], 0, None)))
                for m in ms]
    grids = np.mean([torch.softmax(o[0], 1).numpy() for o in outs], 0).reshape(-1, FD.GOALS, FD.GOALS)
    rates = np.mean([torch.exp(o[1]).numpy() for o in outs], 0)
    fr = D["frame"]
    out = {}
    for k, i in enumerate(idx):
        g = grids[k]
        out[int(fx[i])] = {"grid": g, "rates": rates[k].tolist(), "chances": chances(g),
                           "memory": {"home": _memory(fr, i, "home"), "away": _memory(fr, i, "away")}}
    return out


def _memory(fr: pd.DataFrame, i: int, side: str, n: int = 10) -> list[dict]:
    """What the club's memory holds, readably: its last n matches as they happened."""
    team, day = fr.at[i, side], fr.at[i, "date"]
    g = fr[((fr["home"] == team) | (fr["away"] == team)) & (fr["date"] < day)].dropna(subset=["hg", "ag"]).tail(n)
    out = []
    for r in g.itertuples():
        home = r.home == team
        s, c = (int(r.hg), int(r.ag)) if home else (int(r.ag), int(r.hg))
        out.append({"d": str(pd.Timestamp(r.date).date()), "v": "H" if home else "A", "o": r.away if home else r.home,
                    "s": s, "c": c, "r": "W" if s > c else "L" if s < c else "D"})
    return out


def view(bb: dict, seed: int = 0, n: int = 10000) -> dict:
    """What the app shows of one match: the clubs' memories, the reading, and n simulated matches
    drawn from the reading (actual draws, not arithmetic)."""
    g = np.asarray(bb["grid"])
    i, j = np.meshgrid(np.arange(FD.GOALS), np.arange(FD.GOALS), indexing="ij")
    flat = g.ravel() / g.sum()
    top = np.argsort(-flat)[:3]
    draws = np.random.default_rng(seed).choice(len(flat), size=n, p=flat)
    h, a = draws // FD.GOALS, draws % FD.GOALS
    r = lambda x: round(float(x), 3)
    return {"memory": bb["memory"],
            "reading": {"home": r((g * (i > j)).sum()), "draw": r((g * (i == j)).sum()), "away": r((g * (i < j)).sum()),
                        "over25": r((g * ((i + j) >= 3)).sum()), "btts": r((g * ((i > 0) & (j > 0))).sum()),
                        "xg": [r((g * i).sum()), r((g * j).sum())],
                        "top": [[f"{k // FD.GOALS}-{k % FD.GOALS}", r(flat[k])] for k in top],
                        "corners": [round(x, 1) for x in bb["rates"][:2]], "cards": [round(x, 1) for x in bb["rates"][2:]]},
            "sims": {"n": n, "home": int((h > a).sum()), "draw": int((h == a).sum()), "away": int((h < a).sum()),
                     "over25": int(((h + a) >= 3).sum()), "btts": int(((h > 0) & (a > 0)).sum()),
                     "common": sorted(([f"{s // FD.GOALS}-{s % FD.GOALS}", int(c)]
                                       for s, c in zip(*np.unique(draws, return_counts=True))), key=lambda x: -x[1])[:5]}}


def versions() -> list[dict]:
    return json.loads(LOG.read_text()) if LOG.exists() else []


# ------------------------------------------------------------------ the daily duel, every morning (.github/workflows/upgrade.yml)
EXAM_DAYS = 14          # Michael, 11 Dec 2026: the last two weeks (was 8), read blind by both brains
MIN_EXAM = 300          # fewer finished matches than this in the exam: no duel, the brain stays


def retrain(today: str | None = None, epochs: int = 13) -> dict:
    """Rebuild both minds from scratch on everything before the last EXAM_DAYS days; adopt them only if they
    read those days (which neither the challenger's training nor its stopping saw) better than the minds in charge."""
    import torch
    from . import train as TR
    today = np.datetime64(today or str(date.today()))
    hist = history(training=True)
    D = FD.build(hist)
    when = D["frame"]["date"].to_numpy("datetime64[D]")
    ok = D["scored"] & (when >= np.datetime64("2002-01-01"))
    judge = np.where(ok & (when >= today - np.timedelta64(EXAM_DAYS, "D")) & (when < today))[0]
    pool = np.where(ok & (when < today - np.timedelta64(EXAM_DAYS, "D")))[0]
    last = pool[when[pool] >= when[pool].max() - np.timedelta64(365, "D")]
    rng = np.random.default_rng(0)
    stop = rng.choice(last, len(last) // 10, replace=False)
    train_idx = np.setdiff1d(pool, stop)

    def loss(ms, leagues):
        if not ms:
            return float("inf")
        Dj = FD.build(hist, leagues)              # the same feed, read with the mind's own league map
        G, _ = zip(*[TR.predict(m, Dj, judge) for m in ms])
        P = np.mean(G, 0).reshape(len(judge), -1)
        y = Dj["hg"][judge] * FD.GOALS + Dj["ag"][judge]
        return float(-np.mean(np.log(np.clip(P[np.arange(len(judge)), y], 1e-9, 1))))

    cur_ms, cur_leagues = minds()
    if len(judge) < MIN_EXAM and cur_ms:
        entry = {"date": str(today), "judged_on": int(len(judge)), "adopted": False, "skipped": "too few matches to judge"}
        log = json.loads(LOG.read_text()) if LOG.exists() else []
        log.append(entry)
        LOG.write_text(json.dumps(log, indent=1))
        print(json.dumps(entry))
        return entry
    new = []
    for s in SEEDS:
        m, _ = TR.fit(D, train_idx, stop, epochs=epochs, seed=s, log=lambda x: print(x, flush=True))
        new.append(m)
    l_new, l_cur = loss(new, D["leagues"]), loss(cur_ms, cur_leagues)
    adopt = bool(np.isfinite(l_new)) and l_new < l_cur          # only if it reads the exam better
    log = json.loads(LOG.read_text()) if LOG.exists() else []
    entry = {"date": str(today), "challenger_loss": round(l_new, 4), "current_loss": round(l_cur, 4) if np.isfinite(l_cur) else None,
             "judged_on": int(len(judge)), "adopted": bool(adopt),
             "version": f"B{sum(1 for e in log if e.get('adopted')) + (1 if adopt else 0)}"}
    if adopt:
        DIR.mkdir(parents=True, exist_ok=True)
        for s, m in zip(SEEDS, new):
            torch.save({"state": m.state_dict(), "leagues": D["leagues"], "trained_until": str(today - np.timedelta64(EXAM_DAYS, "D"))}, DIR / f"mind-{s}.pt")
        _MIND.clear()
    log.append(entry)
    LOG.write_text(json.dumps(log, indent=1))
    print(json.dumps(entry))
    return entry


if __name__ == "__main__":
    if sys.argv[1:2] == ["retrain"]:
        retrain(sys.argv[2] if len(sys.argv) > 2 else None)
