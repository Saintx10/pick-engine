"""Finch's run (python -m thefinch.run [base]). Each run: price every match of today and tomorrow, forecast,
log every forecast before kickoff, grade what has finished, publish app/finch/today.json and record.json.
`base` (needs data/history from football-data.co.uk): the base rates and the favourite-longshot table from
30 seasons of closing prices, and each club's recent record against its prices."""
from __future__ import annotations

import glob
import gzip
import json
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import NormalDist
from zoneinfo import ZoneInfo

from . import (DELAY, FEE, KELLY, KELLY_STRONG, MAX_DRAWDOWN, MIN_ODDS, MODEL_ERROR, MODEL_WEIGHT, PRIOR_N, THEME_CAP,
               VERSION)
from . import stats as S

ROOT = Path(__file__).resolve().parents[1]
DATA, APP = ROOT / "data" / "finch", ROOT / "app" / "finch"
BASE, VARIANTS = DATA / "base.json", DATA / "variants.json"
TZ = ZoneInfo("Africa/Lagos")
# the Machine's market list, in its own order (machine/cortex/sim.py CATALOG): the model is indexed by it
INDEX = {e["id"]: i for i, e in enumerate(e for e in json.loads((ROOT / "machine/catalog/markets.json").read_text()) if e.get("rule"))}
BOARD = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={d}"
WIN = {"1X2|Home": lambda h, a, L: h > a, "1X2|Draw": lambda h, a, L: h == a, "1X2|Away": lambda h, a, L: h < a,
       "DC|Home/Draw": lambda h, a, L: h >= a, "DC|Home/Away": lambda h, a, L: h != a, "DC|Draw/Away": lambda h, a, L: h <= a,
       "Over": lambda h, a, L: None if h + a == L else h + a > L, "Under": lambda h, a, L: None if h + a == L else h + a < L}


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read())


def _load(p: Path, default):
    try:
        return json.loads(p.read_text())
    except Exception:
        return default


# ---------------------------------------------------------------- the matches and their prices
def slugs() -> list[str]:
    from machine.freefeed import _slugs
    return sorted(set(_slugs().values()))


def events(days: list) -> list[dict]:
    out = []
    for slug in slugs():
        for d in days:
            try:
                doc = _get(BOARD.format(slug=slug, d=f"{d:%Y%m%d}"))
            except Exception as exc:
                print("finch: board", slug, d, repr(exc)[:80])
                continue
            league = ((doc.get("leagues") or [{}])[0]).get("name", slug)
            for e in doc.get("events", []):
                comp = e["competitions"][0]
                side = {c["homeAway"]: c for c in comp["competitors"]}
                if "home" not in side or "away" not in side:
                    continue
                st = e["status"]["type"]
                out.append({"id": e["id"], "slug": slug, "league": league, "kickoff": e["date"], "state": st["state"],
                            "done": bool(st.get("completed")), "home": side["home"]["team"]["displayName"],
                            "away": side["away"]["team"]["displayName"], "hl": side["home"]["team"].get("logo"),
                            "al": side["away"]["team"].get("logo"),
                            "hg": int(side["home"].get("score") or 0), "ag": int(side["away"].get("score") or 0)})
    return list({e["id"]: e for e in out}.values())


def markets(slug: str, eid: str) -> dict:
    """{market: {selection: {"odds": the best price, "book": whose, "fair": the books' margin-free price, averaged}}}"""
    from machine import espnodds
    got = espnodds.odds(slug, eid)
    out: dict = {}
    for b in (got[0]["bookmakers"] if got else []):
        for bet in b["bets"]:
            vals = {v["value"]: float(v["odd"]) for v in bet["values"]}
            if bet["name"] == "Match Winner" and len(vals) == 3:
                m, k = "1X2", 1
            elif bet["name"] == "Double Chance" and len(vals) == 3:
                m, k = "DC", 2                                  # two outcomes win on every result
            elif bet["name"] == "Goals Over/Under" and len(vals) == 2:
                m, k = "OU" + next(iter(vals)).split()[-1], 1
            else:
                continue
            fair = S.fair([1 / o for o in vals.values()])        # c_i / S: the margin taken out
            for (s, o), f in zip(vals.items(), fair):
                cell = out.setdefault(m, {}).setdefault(s, {"odds": 0.0, "book": None, "fairs": []})
                cell["fairs"].append(f * k)
                if o > cell["odds"]:
                    cell["odds"], cell["book"] = o, b["name"]
    for sels in out.values():
        for c in sels.values():
            fs = c.pop("fairs")
            c["fair"] = sum(fs) / len(fs)
    return out


def sel_key(m: str, s: str) -> str:
    return f"{m}|{s}" if m in ("1X2", "DC") else s.split()[0]


def label(e: dict, m: str, s: str) -> str:
    h, a = e["home"], e["away"]
    return {"1X2|Home": f"{h} to win", "1X2|Draw": "Draw", "1X2|Away": f"{a} to win", "DC|Home/Draw": f"{h} or draw",
            "DC|Home/Away": f"{h} or {a}", "DC|Draw/Away": f"{a} or draw"}.get(f"{m}|{s}") or f"{s} goals"


def wins(m: str, s: str, hg: int, ag: int):
    L = float(m[2:]) if m.startswith("OU") else 0.0
    return WIN[sel_key(m, s)](hg, ag, L)


# ---------------------------------------------------------------- the probability: base rate, then Bayes
def bias_at(base: dict, kind: str, fair: float) -> float:
    """The favourite-longshot correction at this fair price, from our own 30 seasons: the mean of (outcome -
    price) in its bin, weighed by how much evidence the bin holds."""
    for mid, n, m, ci in base.get("bias", {}).get(kind, []):
        if abs(fair - mid) <= 0.025 + 1e-9:
            return m * n / (n + 500)
    return 0.0


def club_lr(base: dict, club: str | None, venue: str) -> float:
    """ln LR from the club's record against its own prices (last two seasons), shrunk toward the price by a
    prior worth PRIOR_N matches."""
    r = (base.get("clubs", {}).get(club) or {}).get(venue)
    if not r or not r[0]:
        return 0.0
    n, w, sp = r
    pbar = sp / n
    post = (w + PRIOR_N * pbar) / (n + PRIOR_N)
    return S.logit(post) - S.logit(pbar)


def cid_of(m: str, s: str) -> str | None:
    """The Machine's market id for a bookmaker line (machine/catalog/markets.json)."""
    if m == "1X2":
        return "1x2-" + s.lower()
    if m == "DC":
        return "double-chance-" + s.lower().replace("/", "-or-")
    if m.startswith("OU"):
        return f"over-under-{s.split()[0].lower()}-{m[2:].replace('.', '-')}"
    return None


def load_models() -> dict:
    """{ESPN event id: {"w": [...], "v": {...}}} from the Machine's last nights (machine/cortex/run.py finch_model)."""
    out = {}
    for f in sorted((APP / "model").glob("*.json")):
        out.update(json.loads(f.read_text()).get("m", {}))
    return out


def chance(model: dict | None, cid: str | None) -> tuple[float, float] | None:
    """(wins, voids) for one selection from a match's model, or None."""
    if not model or cid not in INDEX:
        return None
    i = INDEX[cid]
    w = model["w"][i] / 1000
    return (w, model["v"].get(str(i), model["v"].get(i, 0)) / 1000) if w else None


def own(model: dict, priced: dict) -> list[list]:
    """Finch's own odds for every market of a match, 1.20 and up, likeliest first: [catalog index, odds]. A market
    a bookmaker prices takes Finch's corrected chance (priced: {cid: p}); the rest are the Machine's fair odds."""
    out = []
    for cid, i in INDEX.items():
        c = chance(model, cid)
        if not c:
            continue
        w, v = c
        p = priced.get(cid, w)
        o = (1 - v) / p if p > 0 else 0
        if o >= MIN_ODDS:
            out.append([i, round(o, 2), round(p, 4)])
    return sorted(out, key=lambda x: -x[2])


def probabilities(e: dict, mk: dict, base: dict, names: dict, model: dict | None = None) -> dict:
    """{(market, selection): p}: the price's base rate and the clubs' records, then the Machine's chance (guide 04)."""
    p = {}
    x = mk.get("1X2", {})
    if all(x.get(s, {}).get("fair") for s in ("Home", "Draw", "Away")):
        raw = {s: x[s]["fair"] + bias_at(base, f"1X2-{s[0]}", x[s]["fair"]) for s in ("Home", "Draw", "Away")}
        raw["Home"] = S.bayes(raw["Home"], club_lr(base, names.get(e["home"]), "h"))
        raw["Away"] = S.bayes(raw["Away"], club_lr(base, names.get(e["away"]), "a"))
        t = sum(raw.values())
        for s in raw:
            p[("1X2", s)] = raw[s] / t
        for s, parts in (("Home/Draw", "HD"), ("Home/Away", "HA"), ("Draw/Away", "DA")):
            p[("DC", s)] = sum(p[("1X2", {"H": "Home", "D": "Draw", "A": "Away"}[c])] for c in parts)
    for m, sels in mk.items():
        if m.startswith("OU"):
            for s, c in sels.items():
                if c.get("fair"):
                    kind = "OU2.5-" + s[0] if m == "OU2.5" else None
                    p[(m, s)] = c["fair"] + (bias_at(base, kind, c["fair"]) if kind else 0.0)
    for k, q in p.items():
        c = chance(model, cid_of(*k))
        if c and 0 < q < 1:
            q = min(max(q, 1e-4), 1 - 1e-4)
            m_ = min(max(c[0] / max(1 - c[1], 1e-9), 1e-4), 1 - 1e-4)
            p[k] = S.bayes(q, MODEL_WEIGHT * (S.logit(m_) - S.logit(q)))
    return p


# ---------------------------------------------------------------- the ledger: every forecast, logged before kickoff
def ledger_files() -> list[Path]:
    return sorted(DATA.glob("ledger-*.jsonl.gz"))


def read_ledger() -> dict:
    rows = {}
    for f in ledger_files():
        with gzip.open(f, "rt") as fh:
            for line in fh:
                r = json.loads(line)
                rows[r["key"]] = r
    return rows


def write_ledger(rows: dict) -> None:
    by: dict = {}
    for r in rows.values():
        by.setdefault(r["kickoff"][:7], []).append(r)
    for month, rs in by.items():
        with gzip.open(DATA / f"ledger-{month}.jsonl.gz", "wt") as fh:
            for r in sorted(rs, key=lambda r: (r["kickoff"], r["key"])):
                fh.write(json.dumps(r, separators=(",", ":")) + "\n")


# ---------------------------------------------------------------- grading: the record, by the guide
def record(rows: dict) -> dict:
    g = [r for r in rows.values() if r.get("y") is not None]
    ps, ys, mkt = [r["p"] for r in g], [r["y"] for r in g], [r["fair"] for r in g]
    T = [r for r in g if r.get("trade")]
    x = [{"event": r["event"], "x": r["y"] - r["c"]} for r in T]
    xs = S.by_event(x)
    clvs = [{"event": r["event"], "x": S.clv(r["c"], r["close"])} for r in T if r.get("close")]
    cs = S.by_event(clvs)
    profit = sum((r["odds"] - 1) if r["y"] else -1.0 for r in T)
    t_edge, t_clv = S.t_stat(xs), S.t_stat(cs)
    m_edge = sum(xs) / len(xs) if xs else None
    m_clv = sum(cs) / len(cs) if cs else None
    lv = S.level(len(T), profit, t_edge, m_clv, t_clv)
    cal = S.calibration(ps, ys) if g else []
    err = (sum(n * abs(mp - fq) for _, n, mp, fq in cal) / len(g)) if len(g) >= 200 else MODEL_ERROR
    rets = [r["size"] * ((r["odds"] - 1) if r["y"] else -1.0) for r in T if r.get("size")]
    mc = S.bootstrap(rets, 100) if len(rets) >= 20 else {}
    variants = _load(VARIANTS, [])
    M = max(len(variants), 1)
    alpha = S.bonferroni(M)
    return {"at": datetime.now(timezone.utc).isoformat(timespec="minutes"), "version": VERSION,
            "forecasts": len(g), "brier": round(S.brier(ps, ys), 4) if g else None, "log_loss": round(S.log_loss(ps, ys), 4) if g else None,
            "brier_market": round(S.brier(mkt, ys), 4) if g else None, "skill": None if not g else round(S.brier_skill(ps, mkt, ys) or 0, 4),
            "calibration": cal, "trades": len(T), "events": len(xs), "won": sum(r["y"] for r in T), "profit_units": round(profit, 2),
            "mean_outcome_minus_price": None if m_edge is None else round(m_edge, 4), "t_edge": None if t_edge is None else round(t_edge, 2),
            "trades_needed": None if not m_edge or m_edge <= 0 else S.trades_needed(m_edge),
            "clv_mean": None if m_clv is None else round(m_clv, 4), "t_clv": None if t_clv is None else round(t_clv, 2), "clv_n": len(cs),
            "level": lv, "level_words": S.LEVELS[lv], "model_error": round(max(err, 0.01), 4),
            "monte_carlo": mc, "dd_scale": round(min(1.0, MAX_DRAWDOWN / mc["dd_1_in_20"]), 3) if mc.get("dd_1_in_20") else 1.0,
            "variants": M, "alpha": round(alpha, 5), "t_bar": round(NormalDist().inv_cdf(1 - alpha / 2), 2),
            "out_of_sample": "every forecast is logged before kickoff; nothing is refit on its own results"}


# ---------------------------------------------------------------- one run
def run(now: datetime | None = None) -> dict:
    DATA.mkdir(parents=True, exist_ok=True); APP.mkdir(parents=True, exist_ok=True)
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(TZ).date()
    base = _load(BASE, {})
    variants = _load(VARIANTS, [])
    if not variants or variants[-1]["version"] != VERSION:
        variants.append({"version": VERSION, "from": today.isoformat(), "kelly": KELLY, "prior_n": PRIOR_N, "theme_cap": THEME_CAP})
        VARIANTS.write_text(json.dumps(variants, indent=1))
    rows = read_ledger()
    models = load_models()
    evs = events([today - timedelta(days=1), today, today + timedelta(days=1)])
    # grade what has finished
    for e in evs:
        if not e["done"]:
            continue
        for r in rows.values():
            if r["event"] == e["id"] and r.get("y") is None:
                y = wins(r["market"], r["sel"], e["hg"], e["ag"])
                r["y"], r["score"] = (None if y is None else int(y)), f"{e['hg']}-{e['ag']}"
                if y is None:
                    r["void"] = True
    rec = record(rows)
    # the names Finch knows clubs by (football-data's)
    from machine.teams import match as name_match
    known = list(base.get("clubs", {}))
    names = {}
    cards = []
    for e in evs:
        ko = datetime.fromisoformat(e["kickoff"].replace("Z", "+00:00"))
        if e["state"] != "pre" or ko - now < timedelta(minutes=10) or ko - now > timedelta(hours=40):
            continue
        try:
            mk = markets(e["slug"], e["id"])
        except Exception as exc:
            print("finch: prices", e["id"], repr(exc)[:80])
            continue
        if not mk:
            continue
        for t in (e["home"], e["away"]):
            if t not in names:
                names[t] = name_match(t, known, strict=True) if known else None
        model = models.get(str(e["id"]))
        P = probabilities(e, mk, base, names, model)
        days = max((ko + timedelta(hours=2) - now).total_seconds() / 86400, 0.05)
        for (m, s), p in P.items():
            cell = mk.get(m, {}).get(s) or {}
            if not cell.get("odds") or not cell.get("fair"):
                continue
            c = 1.0 / cell["odds"]
            bar = FEE + DELAY + rec["model_error"]
            ed = S.edge(p, c, FEE)
            ok = ed > bar and cell["odds"] >= MIN_ODDS
            frac = KELLY_STRONG if rec["level"] >= 3 else KELLY
            size = S.kelly(p, c) * frac * rec["dd_scale"] if ok else 0.0
            key = f"{e['id']}|{m}|{s}"
            r = rows.get(key)
            if r is None and m in ("1X2", "OU2.5"):                         # every main forecast is graded
                r = rows[key] = {"key": key, "event": e["id"], "kickoff": e["kickoff"], "market": m, "sel": s,
                                 "p": round(p, 4), "c": round(c, 4), "fair": round(cell["fair"], 4), "odds": cell["odds"],
                                 "book": cell["book"], "at": now.isoformat(timespec="minutes"), "trade": False}
            if ok and r is not None and not r.get("trade"):                    # a trade: its price is the one taken now
                r.update(trade=True, p=round(p, 4), c=round(c, 4), odds=cell["odds"], book=cell["book"], fair=round(cell["fair"], 4),
                         at=now.isoformat(timespec="minutes"), size=round(size, 4))
            if r is not None:
                r["close"] = round(c, 4)                                        # the last price seen before kickoff
            R = S.ret(p, c)
            cards.append({"event": e["id"], "league": e["league"], "kickoff": e["kickoff"], "home": e["home"], "away": e["away"],
                          "hl": e["hl"], "al": e["al"], "market": m, "sel": s, "label": label(e, m, s), "odds": cell["odds"],
                          "book": cell["book"], "c": round(c, 4), "fair": round(cell["fair"], 4), "p": round(p, 4),
                          "id": cid_of(m, s), "model": (chance(model, cid_of(m, s)) or [None])[0],
                          "checks": {"price": round(c, 4), "probability": round(p, 4), "edge": bool(ed > bar),
                                     "evidence": rec["level"], "size": round(size, 4)},
                          "edge": round(ed, 4), "bar": round(bar, 4), "pass": ok, "kelly": round(S.kelly(p, c), 4),
                          "size": round(size, 4), "R": round(R, 4), "R_day": round(S.per_day(R, days), 5), "days": round(days, 2)})
    # one match is one theme: its stakes together stay under the cap
    passing = [c for c in cards if c["pass"]]
    capped = S.cap({i: c["size"] for i, c in enumerate(passing)}, {i: c["event"] for i, c in enumerate(passing)}, THEME_CAP)
    for i, c in enumerate(passing):
        c["size"] = round(capped[i], 4)
    near = sorted((c for c in cards if not c["pass"] and c["odds"] >= MIN_ODDS), key=lambda c: c["bar"] - c["edge"])[:12]
    write_ledger(rows)
    rec = record(rows)
    flb = base.get("bias", {})
    doc = {"at": now.isoformat(timespec="minutes"), "version": VERSION, "level": rec["level"], "level_words": rec["level_words"],
           "model_error": rec["model_error"], "kelly": KELLY_STRONG if rec["level"] >= 3 else KELLY, "theme_cap": THEME_CAP,
           "max_drawdown": MAX_DRAWDOWN, "priced": len(cards), "matches": len({c["event"] for c in cards}),
           "picks": sorted(passing, key=lambda c: -c["R_day"]), "near": near, "board": book_of(cards, evs, models)}
    (APP / "today.json").write_text(json.dumps(doc, separators=(",", ":")))
    (APP / "record.json").write_text(json.dumps({**rec, "bias": flb, "base_built": base.get("built"), "base_matches": base.get("matches")},
                                                separators=(",", ":")))
    print(f"finch: {len(cards)} prices on {doc['matches']} matches, {len(passing)} clear the bar; "
          f"{rec['forecasts']} graded, level {rec['level']}")
    return doc


# ---------------------------------------------------------------- the base: 30 seasons of closing prices
COLS = [("AvgCH", "AvgCD", "AvgCA"), ("PSCH", "PSCD", "PSCA"), ("AvgH", "AvgD", "AvgA"), ("BbAvH", "BbAvD", "BbAvA"), ("B365H", "B365D", "B365A")]
OU = [("AvgC>2.5", "AvgC<2.5"), ("Avg>2.5", "Avg<2.5"), ("BbAv>2.5", "BbAv<2.5"), ("B365>2.5", "B365<2.5")]


def build_base() -> dict:
    import pandas as pd
    from machine.history import read_any
    rows = []
    for f in sorted(glob.glob(str(ROOT / "data" / "history" / "*.csv"))):
        name = Path(f).stem
        if name.startswith(("es_", "nations_")) or "_" not in name:
            continue
        try:
            d = read_any(f)
        except Exception:
            continue
        if not {"HomeTeam", "AwayTeam", "FTHG", "FTAG", "Date"} <= set(d.columns):
            continue
        x = pd.DataFrame({"home": d.HomeTeam, "away": d.AwayTeam, "hg": pd.to_numeric(d.FTHG, errors="coerce"),
                          "ag": pd.to_numeric(d.FTAG, errors="coerce"), "date": pd.to_datetime(d.Date, dayfirst=True, errors="coerce")})
        for c in COLS:
            if set(c) <= set(d.columns):
                for k, col in zip("hda", c):
                    x[k] = pd.to_numeric(d[col], errors="coerce")
                break
        for c in OU:
            if set(c) <= set(d.columns):
                x["o"], x["u"] = pd.to_numeric(d[c[0]], errors="coerce"), pd.to_numeric(d[c[1]], errors="coerce")
                break
        rows.append(x)
    if not rows:
        print("finch: no history to build the base from")
        return {}
    m = pd.concat(rows, ignore_index=True).dropna(subset=["hg", "ag", "date"])
    out: dict = {"built": datetime.now(timezone.utc).date().isoformat(), "bias": {}, "clubs": {}}
    r3 = m.dropna(subset=["h", "d", "a"])
    r3 = r3[(r3[["h", "d", "a"]] > 1).all(axis=1)]
    inv = 1 / r3[["h", "d", "a"]]
    fair = inv.div(inv.sum(axis=1), axis=0)
    y = {"H": (r3.hg > r3.ag), "D": (r3.hg == r3.ag), "A": (r3.hg < r3.ag)}
    for k, col in (("H", "h"), ("D", "d"), ("A", "a")):
        out["bias"][f"1X2-{k}"] = S.bias_table(fair[col].tolist(), y[k].astype(int).tolist())
    ro = m.dropna(subset=["o", "u"])
    ro = ro[(ro[["o", "u"]] > 1).all(axis=1)]
    if len(ro):
        io = 1 / ro[["o", "u"]]
        fo = io.div(io.sum(axis=1), axis=0)
        out["bias"]["OU2.5-O"] = S.bias_table(fo["o"].tolist(), ((ro.hg + ro.ag) > 2.5).astype(int).tolist())
        out["bias"]["OU2.5-U"] = S.bias_table(fo["u"].tolist(), ((ro.hg + ro.ag) < 2.5).astype(int).tolist())
    recent = r3.assign(ph=fair["h"], pa=fair["a"])
    recent = recent[recent.date >= recent.date.max() - pd.Timedelta(days=730)]
    for team, g in recent.groupby("home"):
        out["clubs"].setdefault(team, {})["h"] = [len(g), int((g.hg > g.ag).sum()), round(float(g.ph.sum()), 3)]
    for team, g in recent.groupby("away"):
        out["clubs"].setdefault(team, {})["a"] = [len(g), int((g.ag > g.hg).sum()), round(float(g.pa.sum()), 3)]
    out["matches"] = int(len(r3))
    DATA.mkdir(parents=True, exist_ok=True)
    BASE.write_text(json.dumps(out, separators=(",", ":")))
    print(f"finch: base from {len(r3):,} priced matches, {len(out['clubs'])} clubs")
    return out


def book_of(cards: list[dict], evs: list[dict], models: dict) -> list[dict]:
    """Every match Finch can price, so a person can ask it for the odds: the bookmaker lines through the five checks
    ([label, odds, bookmaker, the market's fair chance, Finch's chance, clears the bar, catalog id]) and Finch's own
    odds for every market of the match ("own": [catalog index, odds, chance], app/finch/catalog.json names them)."""
    out = {}
    for c in cards:
        m = out.setdefault(c["event"], {"lines": []})
        m["lines"].append([c["label"], c["odds"], c["book"], c["fair"], c["p"], c["pass"], c["id"]])
    for e in evs:
        model = models.get(str(e["id"]))
        if e["state"] != "pre" or (not model and e["id"] not in out):
            continue
        m = out.setdefault(e["id"], {"lines": []})
        m.update({k: e[k] for k in ("home", "away", "kickoff", "league", "hl", "al")}, event=e["id"])
        priced = {ln[6]: ln[4] for ln in m["lines"] if ln[6]}
        m["own"] = own(model, priced) if model else []
    return sorted((m for m in out.values() if "home" in m), key=lambda m: m["kickoff"])


if __name__ == "__main__":
    if "base" in sys.argv:
        build_base()
    else:
        run()

