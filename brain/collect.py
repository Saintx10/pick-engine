"""COLLECT: every free match we can reach, in one growing table (store/matches.csv.gz).

    football-data.co.uk   results, half-times, shots, corners, cards, xG and bookmakers' prices (opening and closing)
    ESPN                  European and domestic cups, stats for the Americas, today's fixtures and prices
    martj42 on GitHub     every men's international

The first run downloads everything; later runs fetch only the current season and add it, so the store keeps growing.
Nothing here is keyed or paid. A source that fails is reported and skipped: what we already hold stays.
"""
from __future__ import annotations

import gzip
import io
import json
import sys
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .leagues import AMERICAS, CUPS, EUROPE, NATIONS, SECOND, SHOWN, TOP, WIDER

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "store"
RAW = STORE / "raw"                       # downloads, kept between runs (not committed)
FD, ESPN = "https://www.football-data.co.uk", "https://site.api.espn.com/apis/site/v2/sports/soccer"
INTL = "https://raw.githubusercontent.com/martj42/international_results/master/results.csv"
FIRST = 2005
STATS = ["ht", "s", "st", "c", "f", "y", "r", "xg"]      # half-time goals, shots, on target, corners, fouls, yellows, reds, xG
COLS = ["date", "comp", "home", "away", "hg", "ag", "neutral"] + [f"{x}{s}" for x in STATS for s in ("h", "a")] \
    + ["o1", "ox", "o2", "oo", "ou", "c1", "cx", "c2", "co", "cu", "ref", "season"]      # prices: o = when we'd pick, c = at kickoff
ONEFILE = [v[1] for v in AMERICAS.values()] + [c for c in WIDER.values() if len(c) == 3]   # one file, all seasons
TROUBLE: list[str] = []


def get(url: str, tries: int = 3) -> bytes | None:
    for i in range(tries):
        try:
            q = urllib.request.Request(url, headers={"User-Agent": "pick-engine/1.0 (+https://github.com/Saintx10/pick-engine)", "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(q, timeout=60) as r:
                b = r.read()
            return gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
        except Exception as e:
            err = e
            if getattr(e, "code", 0) in (400, 404):
                break
            time.sleep(2 * (i + 1))
    TROUBLE.append(f"{url}: {err}")
    return None


def keep(url: str, name: str, old: bool) -> bytes | None:
    """A download that is kept. `old`: it can no longer change, so once held it is never fetched again."""
    p = RAW / name
    if old and p.exists():
        return p.read_bytes()
    b = get(url)
    if b:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
        return b
    return p.read_bytes() if p.exists() else None


# ------------------------------------------------------------------ football-data.co.uk
def _csv(b: bytes) -> pd.DataFrame:
    t = b.decode("utf-8-sig", "replace") if b[:3] == b"\xef\xbb\xbf" else b.decode("latin-1")
    lines = [x.rstrip("\r") for x in t.split("\n") if x.strip(",\r\n ")]
    n = len(lines[0].split(","))
    return pd.read_csv(io.StringIO("\n".join(",".join(x.split(",")[:n]) for x in lines)), low_memory=False)


def _first(d: pd.DataFrame, names: list[str]) -> pd.Series:
    out = pd.Series(np.nan, index=d.index)
    for n in names:
        if n in d:
            out = out.fillna(pd.to_numeric(d[n], errors="coerce"))
    return out.where(out > 1) if names[0][-1] in "HDA5" and "Avg" in names[0] else out


PRICE = {"o1": ["AvgH", "BbAvH", "B365H", "WHH"], "ox": ["AvgD", "BbAvD", "B365D", "WHD"], "o2": ["AvgA", "BbAvA", "B365A", "WHA"],
         "oo": ["Avg>2.5", "BbAv>2.5", "B365>2.5"], "ou": ["Avg<2.5", "BbAv<2.5", "B365<2.5"],
         "c1": ["AvgCH", "PSCH", "B365CH"], "cx": ["AvgCD", "PSCD", "B365CD"], "c2": ["AvgCA", "PSCA", "B365CA"],
         "co": ["AvgC>2.5", "PC>2.5", "B365C>2.5"], "cu": ["AvgC<2.5", "PC<2.5", "B365C<2.5"]}
FIELD = {"hg": ["FTHG", "HG"], "ag": ["FTAG", "AG"], "hth": ["HTHG"], "hta": ["HTAG"], "sh": ["HS"], "sa": ["AS"],
         "sth": ["HST"], "sta": ["AST"], "ch": ["HC"], "ca": ["AC"], "fh": ["HF"], "fa": ["AF"], "yh": ["HY"], "ya": ["AY"],
         "rh": ["HR"], "ra": ["AR"], "xgh": ["HxG"], "xga": ["AxG"]}


def fd_table(b: bytes, comp: str) -> pd.DataFrame:
    d = _csv(b)
    d = d.rename(columns={"HomeTeam": "Home", "AwayTeam": "Away"}).dropna(subset=["Home", "Away", "Date"])
    out = pd.DataFrame({"date": pd.to_datetime(d["Date"], dayfirst=True, format="mixed", errors="coerce"),
                        "comp": comp, "home": d["Home"].astype(str).str.strip(), "away": d["Away"].astype(str).str.strip(), "neutral": 0})
    for k, names in {**FIELD, **PRICE}.items():
        out[k] = _first(d, names)
    if "Season" in d:                                      # one file, all seasons
        out["season"] = d["Season"].astype(str).str[:4]
    if "Referee" in d:
        out["ref"] = d["Referee"]
    if comp in ONEFILE:         # these files hold only kickoff prices: they stand for both
        for a, c in zip(("o1", "ox", "o2"), ("c1", "cx", "c2")):
            out[a] = out[c]
    return out.dropna(subset=["date"])


def football_data(now: date) -> pd.DataFrame:
    season, jobs = now.year if now.month >= 7 else now.year - 1, []
    for code in [v[1] for v in TOP.values()] + SECOND + ["G1"]:
        for y in range(FIRST, season + 1):
            s = f"{y % 100:02d}{(y + 1) % 100:02d}"
            jobs.append((f"{FD}/mmz4281/{s}/{code}.csv", f"fd/{s}-{code}.csv", y < season, code))
    jobs += [(f"{FD}/new/{c}.csv", f"fd/{c}.csv", False, c) for c in ONEFILE]
    with ThreadPoolExecutor(6) as ex:
        got = list(ex.map(lambda j: keep(*j[:3]), jobs))
    out = []
    for b, j in zip(got, jobs):
        if b:
            t = fd_table(b, j[3])
            if "season" not in t:
                t["season"] = "20" + j[1][3:5]
            out.append(t)
    return pd.concat(out, ignore_index=True)


# ------------------------------------------------------------------ ESPN
ESTAT = {"totalShots": "s", "shotsOnTarget": "st", "wonCorners": "c", "foulsCommitted": "f"}


def espn_event(e: dict, slug: str) -> dict:
    c = e["competitions"][0]
    side = {t["homeAway"]: t for t in c["competitors"]}
    h, a = side["home"], side["away"]
    r = {"date": pd.Timestamp(e["date"]).tz_convert(None), "slug": slug, "home": h["team"]["displayName"], "away": a["team"]["displayName"],
         "id": e["id"], "neutral": int(bool(c.get("neutralSite"))), "status": e["status"]["type"]["name"],
         "done": bool(e["status"]["type"].get("completed")), "logo_h": h["team"].get("logo"), "logo_a": a["team"].get("logo")}
    if r["done"]:
        r["hg"], r["ag"] = float(h.get("score") or 0), float(a.get("score") or 0)
        for s, t in (("h", h), ("a", a)):
            for x in t.get("statistics") or []:
                if x["name"] in ESTAT:
                    r[ESTAT[x["name"]] + s] = float(x.get("displayValue") or 0)
            if r.get("s" + s) == 0 and not r.get("f" + s):       # ESPN writes 0 where it never counted
                for k in ESTAT.values():
                    r[k + s] = np.nan
        d = c.get("details") or []
        clock = lambda g: (g.get("clock") or {}).get("value")
        if len([g for g in d if g.get("scoringPlay") and not g.get("shootout")]) == r["hg"] + r["ag"] and all(clock(g) is not None for g in d):
            for s, t in (("h", h), ("a", a)):
                mine = [g for g in d if str((g.get("team") or {}).get("id")) == str(t["team"]["id"])]
                r["ht" + s] = sum(bool(g.get("scoringPlay")) and not g.get("shootout") and clock(g) <= 2700 for g in mine)
                r["r" + s] = sum(bool(g.get("redCard")) for g in mine)
                r["y" + s] = sum(bool(g.get("yellowCard")) for g in mine)
        if e["status"]["type"]["name"] in ("STATUS_FINAL_AET", "STATUS_FINAL_PEN"):
            late = [g for g in d if g.get("scoringPlay") and not g.get("shootout") and (clock(g) or 0) > 5400 + 1]
            if len([g for g in d if g.get("scoringPlay") and not g.get("shootout")]) != r["hg"] + r["ag"]:
                r["hg"] = r["ag"] = np.nan                       # extra time was played and we can't tell the 90-minute score
            for s, t in (("h", h), ("a", a)):                    # what counts is the score after 90 minutes
                r[s + "g"] -= sum(str((g.get("team") or {}).get("id")) == str(t["team"]["id"]) for g in late)
    for o in c.get("odds") or []:
        if o:
            r.update(espn_price(o))
            break
    return r


def _dec(x) -> float | None:
    """American odds -> decimal."""
    try:
        v = float(str(x).replace("+", "").replace("EVEN", "100"))
        return round(1 + (v / 100 if v > 0 else 100 / -v), 3) if v else None
    except ValueError:
        return None


def espn_price(o: dict) -> dict:
    ml, tot, out = o.get("moneyline") or {}, o.get("total") or {}, {}
    now = lambda d, k: _dec((((d.get(k) or {}).get("close") or (d.get(k) or {}).get("open")) or {}).get("odds"))
    p = {"o1": now(ml, "home"), "ox": now(ml, "draw") or _dec((o.get("drawOdds") or {}).get("moneyLine")), "o2": now(ml, "away")}
    if all(p.values()):
        out.update(p)
    if o.get("overUnder") == 2.5:
        q = {"oo": now(tot, "over"), "ou": now(tot, "under")}
        if all(q.values()):
            out.update(q)
    return out


def espn(slug: str, when: str, old: bool) -> list[dict]:
    b = keep(f"{ESPN}/{slug}/scoreboard?dates={when}&limit=1000", f"espn/{slug}-{when}.json", old)
    out = []
    for e in (json.loads(b).get("events") or []) if b else []:
        try:
            out.append(espn_event(e, slug))
        except Exception as x:
            TROUBLE.append(f"espn {slug} {e.get('id')}: {x!r}")
    return out


def espn_past(now: date) -> pd.DataFrame:
    jobs = [(s, y) for s in [*EUROPE, *CUPS, *AMERICAS] for y in range(2008, now.year + 1)] \
        + [(s, y) for s in [*TOP, *WIDER] for y in range(now.year - 2, now.year + 1)] + [(s, y) for s in NATIONS for y in range(now.year - 1, now.year + 1)]
    with ThreadPoolExecutor(8) as ex:
        got = list(ex.map(lambda j: espn(j[0], str(j[1]), j[1] < now.year - (now.month < 2)), jobs))
    return pd.DataFrame([r for g in got for r in g])


# ------------------------------------------------------------------ one name per club
def same_clubs(e: pd.DataFrame, m: pd.DataFrame) -> dict[tuple[str, str], str]:
    """ESPN's names -> ours, learned from the matches themselves: two names that keep playing on the same days with the
    same scores are the same club. No hand-written list of names to go stale. -> {espn name: our name}"""
    code = {s: v[1] for s, v in {**TOP, **AMERICAS}.items()} | {s: "INT" for s in NATIONS} | WIDER
    e = e[e.slug.isin(code) & e.done].copy()
    e["comp"] = e.slug.map(code)
    votes: dict[str, Counter] = {}
    idx: dict[tuple, list] = {}
    for r in m[m.date >= e.date.min() - pd.Timedelta(days=2)].itertuples():
        for side, name, s in (("h", r.home, (r.hg, r.ag)), ("a", r.away, (r.hg, r.ag))):
            idx.setdefault((r.comp, r.date.toordinal(), side, s), []).append(name)
    for r in e.itertuples():
        for side, name in (("h", r.home), ("a", r.away)):
            for dd in (-1, 0, 1):
                for n in set(idx.get((r.comp, r.date.toordinal() + dd, side, (r.hg, r.ag)), [])):
                    votes.setdefault((r.comp == "INT", name), Counter())[n] += 1
    out, words = {}, lambda s: set("".join(c if c.isalnum() else " " for c in s.lower()).split())
    known = set(m.home) | set(m.away)
    for (intl, name), v in votes.items():
        top = v.most_common(2)
        if name in known and name in v:
            out[name] = name
        elif top[0][1] >= 4 and (len(top) == 1 or top[0][1] >= 1.5 * top[1][1]):
            out[name] = top[0][0]
        elif intl or top[0][1] >= 2:
            near = [n for n, _ in v.most_common() if words(n) & words(name)]
            if near:
                out[name] = near[0]
    return out


# ------------------------------------------------------------------ the one table
def build(now: date | None = None) -> pd.DataFrame:
    now = now or datetime.now(timezone.utc).date()
    f = football_data(now)
    b = keep(INTL, "intl.csv", False)
    n = pd.read_csv(io.BytesIO(b), parse_dates=["date"]).dropna(subset=["home_score"])
    n = n[n.date.dt.year >= FIRST]
    n = pd.DataFrame({"date": n.date, "comp": "INT", "home": n.home_team, "away": n.away_team, "hg": n.home_score, "ag": n.away_score,
                      "neutral": n.neutral.astype(str).str.upper().eq("TRUE").astype(int)})
    f = pd.concat([f, n], ignore_index=True).dropna(subset=["hg", "ag"])
    f["date"] = f.date.dt.normalize()
    f = f.drop_duplicates(["date", "home", "away"])
    e = espn_past(now)
    names = same_clubs(e, f)
    (STORE / "names.json").write_text(json.dumps(names, indent=0, ensure_ascii=False, sort_keys=True))
    e["home"], e["away"] = e.home.map(lambda x: names.get(x, x)), e.away.map(lambda x: names.get(x, x))
    e = e[e.done & ~e.status.isin(["STATUS_ABANDONED", "STATUS_FORFEIT"])]
    # ESPN fills in the stats football-data lacks (the Americas), then adds the cups it alone has
    amer = e[e.slug.isin(AMERICAS)].copy()
    amer["day"] = amer.date.dt.normalize()
    stat = [c for c in COLS if c[:-1] in STATS and c in amer]
    for off in (0, 1, -1):
        t = amer.assign(date=amer.day + pd.Timedelta(days=off)).drop_duplicates(["date", "home", "away"]).set_index(["date", "home", "away"])[stat]
        got = t.reindex(pd.MultiIndex.from_frame(f[["date", "home", "away"]]))
        for c in stat:
            f[c] = f[c].fillna(pd.Series(got[c].to_numpy(), index=f.index))
    cups = e[e.slug.isin([*EUROPE, *CUPS])].copy()
    cups["comp"], cups["date"] = cups.slug, cups.date.dt.normalize()
    # last night's scores: ESPN has them at once, the other files a few days later (and then theirs are used)
    code = {s: v[1] for s, v in {**TOP, **AMERICAS}.items()} | {s: "INT" for s in NATIONS} | WIDER
    new = e[e.slug.isin(code) & (e.date >= pd.Timestamp(now) - pd.Timedelta(days=60))].copy()
    new["comp"], new["date"] = new.slug.map(code), new.date.dt.normalize()
    held = {(h, a, d.toordinal() + k) for h, a, d in zip(f.home, f.away, f.date) if d >= new.date.min() - pd.Timedelta(days=3) for k in (-2, -1, 0, 1, 2)} if len(new) else set()
    new = new[[(h, a, d.toordinal()) not in held for h, a, d in zip(new.home, new.away, new.date)]]
    f = pd.concat([f, new, cups], ignore_index=True)
    f = saved_prices(f)
    over = 1 / f.o1 + 1 / f.ox + 1 / f.o2
    f.loc[(over < 0.95) | (over > 1.35), ["o1", "ox", "o2"]] = np.nan                                   # a misprinted price
    f = f[(f.hg >= 0) & (f.ag >= 0)]
    f = f.reindex(columns=COLS).drop_duplicates(["date", "home", "away"]).sort_values(["date", "comp", "home"], ignore_index=True)
    league = f.comp.isin({v[1] for v in {**TOP, **AMERICAS}.values()} | set(SECOND) | set(WIDER.values()))
    f.loc[league, "season"] = f[league].groupby("comp").season.ffill()         # last night's scores belong to the season under way
    STORE.mkdir(exist_ok=True)
    f.to_csv(STORE / "matches.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    return f


PRICES = STORE / "prices.csv"               # the prices we saw before kickoff: nobody else keeps these, so we do


def save_prices(rows: list[dict]) -> None:
    new = pd.DataFrame([{"date": r["ko"].date().isoformat(), "home": r["home"], "away": r["away"], **{k: r.get(k) for k in ("o1", "ox", "o2", "oo", "ou")}}
                        for r in rows if r.get("o1")])
    if len(new):
        old = pd.read_csv(PRICES) if PRICES.exists() else new.iloc[:0]
        pd.concat([old, new]).drop_duplicates(["date", "home", "away"], keep="last").to_csv(PRICES, index=False)


def saved_prices(f: pd.DataFrame) -> pd.DataFrame:
    if not PRICES.exists():
        return f
    p = pd.read_csv(PRICES, parse_dates=["date"])
    p = pd.concat([p.assign(date=p.date + pd.Timedelta(days=k)) for k in (0, -1, 1)]).drop_duplicates(["date", "home", "away"]).set_index(["date", "home", "away"])
    got = p.reindex(pd.MultiIndex.from_frame(f[["date", "home", "away"]]))
    for c in ("o1", "ox", "o2", "oo", "ou"):
        f[c] = f[c].fillna(pd.Series(got[c].to_numpy(), index=f.index)) if c in f else got[c].to_numpy()
    return f


def fixtures(day: str) -> list[dict]:
    """Every match of a Lagos day in the shown competitions, with the prices we can see."""
    d = date.fromisoformat(day)
    names = json.loads((STORE / "names.json").read_text())
    want, out = [(d + timedelta(days=k)).strftime("%Y%m%d") for k in (-1, 0, 1)], {}
    with ThreadPoolExecutor(8) as ex:
        for g in ex.map(lambda j: espn(j[0], j[1], False), [(s, w) for s in SHOWN for w in want]):
            for r in g:
                r["ko"] = r["date"].tz_localize("UTC").tz_convert("Africa/Lagos")
                if r["ko"].date() == d:
                    out[r["id"]] = r
    b = get(f"{FD}/fixtures.csv")
    px = fd_table(b, "") if b else pd.DataFrame()
    code = {s: v[1] or ("INT" if s in NATIONS else s) for s, v in SHOWN.items()}
    for r in out.values():
        r["show_h"], r["show_a"] = r["home"], r["away"]
        r["home"], r["away"] = names.get(r["home"], r["home"]), names.get(r["away"], r["away"])
        r["comp"], r["league"] = code[r["slug"]], SHOWN[r["slug"]][0]
        if len(px):
            q = px[(px.home == r["home"]) & (px.away == r["away"])]
            if len(q) and q.iloc[0][["o1", "ox", "o2"]].notna().all():      # the average of many bookmakers beats one
                r.update({k: float(q.iloc[0][k]) for k in ("o1", "ox", "o2", "oo", "ou") if pd.notna(q.iloc[0][k])})
    from .markets import offers
    offers(list(out.values()))
    return sorted(out.values(), key=lambda r: (r["ko"], r["home"]))


if __name__ == "__main__":
    t = build()
    print(len(t), "matches", t.date.min().date(), "to", t.date.max().date())
    print("\n".join(TROUBLE[:20]), file=sys.stderr)
