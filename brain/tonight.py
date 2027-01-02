"""THE OTHER SPORTS, every day: find the games, think, price, pick, mark. What brain/run.py does for football.

A game is picked once it is on sale and last night's games are over: what a team did last night, and whether it played at all, matters.
Games up to eight in the morning belong to the night before: that is when America plays.
Every pick is kept in store/games/picks/<day>.json and never changed, unless a mistake of ours is found before the game (`again`): then what stood
before is kept with it, and slips that carry it are still marked.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import torch

from . import boom, every, weak
from . import games as G
from . import markets as K
from . import players as P
from . import sense as S
from . import tour
from .choose import decide
from .collect import TROUBLE, get
from .features import FLOOR

TZ = ZoneInfo("Africa/Lagos")
PICKS = G.HOLD / "picks"
DAWN = 8


# ------------------------------------------------------------------ what is on, and what it costs
def fixtures(sport: str, now: pd.Timestamp, until: pd.Timestamp) -> list[dict]:
    """Every game that starts between now and then, from the same pages its history came from. While last night's games are still
    going, only those of the night itself: the next ones wait until everything before them is known."""
    out, going, dawn = {}, False, until - pd.Timedelta(days=1)
    days = pd.date_range((now - pd.Timedelta(hours=14)).date(), until.date())
    for lg, (slug, extra, *_) in G.SPORTS[sport]["leagues"].items():
        for d in ([days[0]] if sport == "tennis" else days):                  # a tennis page holds the whole tournament
            rows, who = G.rows(get(f"{G.ESPN}/{slug}/scoreboard?dates={d:%Y%m%d}&limit=400{extra}"), sport, lg)
            for r in rows:
                ko = pd.Timestamp(r["ko"]).tz_convert(TZ)
                going |= sport != "tennis" and ko < dawn and (r["state"] == "in" or r["state"] == "pre" and r["status"] == "STATUS_SCHEDULED" and now - ko < pd.Timedelta(hours=3))
                if r["state"] == "pre" and r["status"] == "STATUS_SCHEDULED" and r["timed"] and now < ko < until:
                    out[r["id"]] = {**r, "ko": ko, "sport": sport, "h": who[r["home"]], "a": who[r["away"]]}
    return [r for r in out.values() if not going or r["ko"] < dawn]


def shelf(sport: str) -> list[dict]:
    """Every game of ours on the site now, with the price of each claim: (market, line, pick) -> (price, the site's own chance)"""
    want = {c["site"] for c in S.CLAIMS[sport]}
    ids = "%2C".join(sorted({w[0] for w in want}, key=int))
    out = []
    for p in range(1, 9):
        b = get(f"{K.SITES['Football.com']}/pcUpcomingEvents?sportId=sr%3Asport%3A{G.SPORTS[sport]['site']}&marketId={ids}&pageSize=100&pageNum={p}")
        t = ((json.loads(b) if b else {}).get("data") or {}).get("tournaments") or []
        for x in t:
            if not re.search(G.SITE_NAMES[sport], f"{x['categoryName']}/{x['name']}"):
                continue
            for e in x["events"]:
                q = {}
                for m in e.get("markets") or []:
                    for o in m.get("outcomes") or []:
                        k = (str(m["id"]), m.get("specifier") or "", o["desc"].replace(e["homeTeamName"], "Home").replace(e["awayTeamName"], "Away"))
                        if k in want and str(o.get("isActive")) == "1":
                            q[k] = (float(o["odds"]), float(o.get("probability") or 0))
                out.append({"id": e["eventId"], "home": e["homeTeamName"], "away": e["awayTeamName"], "ms": e["estimateStartTime"], "prices": q, "path": K.address(x["categoryName"], x["name"], e["homeTeamName"], e["awayTeamName"], e["eventId"])})
        if len(t) == 0:
            break
    return out


def words(t: str) -> set:
    import unicodedata
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    return {w for w in re.split(r"[^a-z0-9]+", t) if len(w) > 1}


def same(sport: str, a: str, b: str) -> float:
    """Are these two names one side? ("Prizmic, Dino" and "Dino Prizmic"; "LA Clippers" and "Los Angeles Clippers")"""
    if sport == "rugby":                                                    # "Stade Toulousain" is Toulouse, "Aviron Bayonnais" is Bayonne
        x, y = ({w[:5] for w in words(z) if len(w) > 2 and w not in ("rugby", "stade", "club", "union", "sport", "the", "asm", "usa", "olympique")} for z in (a, b))
        return len(x & y) / max(min(len(x), len(y)), 1)
    x, y = words(a), words(b)
    return len(x & y) / max(min(len(x), len(y)), 1)


def put_on_sale(fx: list[dict], stall: list[dict]) -> None:
    """Find each game on the site. Where the site names the sides the other way round (tennis, neutral grounds), ours turns to match."""
    slack = 6 * 3600e3 if fx and fx[0]["sport"] == "tennis" else 45 * 60e3      # tennis starts when the court is free
    for r in fx:
        ms, best = r["ko"].timestamp() * 1000, []
        for e in stall:
            if abs(e["ms"] - ms) <= slack:
                straight = min(same(r["sport"], r["h"]["name"], e["home"]), same(r["sport"], r["a"]["name"], e["away"]))
                turned = min(same(r["sport"], r["h"]["name"], e["away"]), same(r["sport"], r["a"]["name"], e["home"]))
                if r["sport"] == "rugby" and max(straight, turned) < .5 and abs(e["ms"] - ms) < 6e5:      # one side known for certain at the same minute: nobody plays two games at once
                    straight = .5 * (max(same("rugby", r["h"]["name"], e["home"]), same("rugby", r["a"]["name"], e["away"])) == 1)
                best.append((max(straight, turned), turned > straight, -abs(e["ms"] - ms), e))
        best = sorted((z for z in best if z[0] >= .5), key=lambda z: (-z[0], -z[2]))
        if not best or (len(best) > 1 and best[1][0] == best[0][0] and best[1][3]["id"] != best[0][3]["id"] and r["sport"] != "tennis"):
            continue
        _, turn, _, e = best[0]
        if turn:
            r["home"], r["away"], r["h"], r["a"] = r["away"], r["home"], r["a"], r["h"]
        r |= {"site_id": e["id"], "site_names": (e["home"], e["away"]), "site_path": e["path"], "prices": e["prices"], "turned": turn, "off": abs(e["ms"] - ms)}
    seen = {}                                                                # a page now and then lists a game twice, once with a side nobody knows: the nearer one is the game
    for r in sorted((r for r in fx if r.get("site_id")), key=lambda r: (r["turned"], r["off"])):
        if seen.setdefault(r["site_id"], r) is not r:
            r.pop("prices")


def heard(r: dict) -> dict:
    """What the bookmaker expects, in the terms the brain studied: chance to win, handicap, total"""
    q, sport = r.get("prices") or {}, r["sport"]
    ids = {"basketball": ("219", "223", "225"), "gridiron": ("219", "223", "225"), "hockey": ("406", "410", "412"), "tennis": ("186", "187", "189"), "rugby": ("11", "16", "18")}.get(sport)
    if not ids:
        return {"win": np.nan, "hcp": np.nan, "tot": np.nan}
    w = (q.get((ids[0], "", "Home")) or (0, 0))[1]
    even = lambda mid, side, key: min(((abs(v[1] - .5), k[1]) for k, v in q.items() if k[0] == mid and k[2].startswith(side) and v[1] > 0), default=(1, None))
    dh, h = even(ids[1], "Home", "hcp"); dt, t = even(ids[2], "Over", "total")
    num = lambda x: float(x.split("=")[1])
    return {"win": w if 0 < w < 1 else np.nan, "hcp": num(h) if h and dh < .12 else np.nan, "tot": num(t) if t and dt < .12 else np.nan}


def catalogue(sport: str, games: list[dict]) -> dict:
    """Every market the site offers on these games, added to what we already hold: its name, its rule in the site's words, its picks"""
    p = G.HOLD / f"{sport}_markets.json"
    cat = json.loads(p.read_text())["markets"] if p.exists() else {}
    for r in games:
        rows = K.event(r["site_id"])
        for m in rows:                                                       # some are named after tonight's teams
            m["name"] = (m.get("name") or m.get("desc") or "").replace(r["site_names"][0], "Home").replace(r["site_names"][1], "Away")
        K.learn_names(cat, rows, "Football.com")
    known = {c["site"][0] for c in S.CLAIMS[sport]}
    for i, c in cat.items():
        c["worked_out"] = i in known
    p.write_text(json.dumps({"count": len(cat), "worked_out": sum(c["worked_out"] for c in cat.values()), "markets": dict(sorted(cat.items(), key=lambda z: int(z[0])))}, indent=0, ensure_ascii=False))
    return cat


# ------------------------------------------------------------------ thinking
def night(ko: pd.Timestamp) -> pd.Timestamp:
    """The day a game belongs to, counted exactly as in the history (games.load): a night's games are one day, wherever they are played"""
    return (ko.tz_convert("UTC").tz_localize(None) - pd.Timedelta(hours=9)).normalize()


def remember(sport: str, fx: list[dict]) -> None:
    """Tennis and rugby: nobody gives away old prices, so Nod keeps the ones it sees, the way round its table has them (brain/sense.py, DEAF)"""
    if sport not in S.DEAF:
        return
    p = G.HOLD / f"{sport}_odds_new.csv"; old, new = pd.read_csv(p, dtype={"id": str}) if p.exists() else pd.DataFrame(columns=["id", "win", "hcp", "tot"]), []
    for r in fx:
        x, back = heard(r), int(r["home"].split(":")[-1]) > int(r["away"].split(":")[-1]) if sport == "tennis" else bool(r.get("turned"))
        if x["win"] == x["win"]:
            new.append({"id": r["id"], "win": 1 - x["win"] if back else x["win"], "hcp": -x["hcp"] if back else x["hcp"], "tot": x["tot"]})
    if new:
        l = [x for x in (old, pd.DataFrame(new)) if len(x)]; pd.concat(l).drop_duplicates("id", keep="last").round(4).to_csv(p, index=False)


def think(sport: str, fx: list[dict], d: pd.DataFrame, held: dict | None = None) -> list[dict]:
    """Every game through every mind, then one pick each, with the case for and against it. `held`: picks already made (game -> bet), which stay"""
    today = night(min(r["ko"] for r in fx))
    f = pd.DataFrame([{**{k: r.get(k) for k in ("id", "comp", "season", "post", "neutral", "home", "away", "bo", "ko")}, **heard(r)} for r in fx])
    net, comps = S.minds(sport)
    d = d[d.day < today - pd.Timedelta(days=0)] if sport != "tennis" else d
    H = S.Past(d, sport, sides=sorted(set(d.home) | set(d.away) | set(f.home) | set(f.away)), comps=comps, sd=net.sd.numpy())
    W, claims = S.won(H.x, sport), S.CLAIMS[sport]
    si = {c: i for i, c in enumerate(H.sides)}
    kin = np.array([S.kind(sport, c, b) for c, b in zip(f.comp, f.bo)])
    nor = np.stack([H.normal_now.get(k, H.normal[-1]) for k in kin])
    f["bo"] = pd.to_numeric(f.bo, errors="coerce")
    h, a, dn = f.home.map(si).to_numpy(), f.away.map(si).to_numpy(), (today - pd.Timestamp("2000-01-01")).days
    on = H.grounds(f) if sport == "tennis" else [""] * len(f)
    near = torch.from_numpy(np.stack([np.stack([H.see_now(x, dn, g), H.see_now(y, dn, g)]) for x, y, g in zip(h, a, on)]).astype("float32"))
    c = torch.tensor([comps.index(z) if z in comps else 0 for z in f.comp])
    facts, price, normal = torch.from_numpy(H.facts(f)), torch.from_numpy(H.price(f if H.hears else f[["home"]], nor)), torch.from_numpy(nor.astype("float32"))
    lib = int((H.day < S.num(S.LIBRARY)).sum())
    with torch.no_grad():
        (mem, met), seen, _ = S.live(net, H, out=lib, looks=(0, 1) if H.hears else (0,), late=(year := int((H.day < dn - 365).sum())))
        side = lambda i: torch.where(torch.from_numpy(met[i])[None, :, None], mem[:, i], net.born[:, c])
        s1, s2 = side(h), side(a)
        ask = lambda s1=s1, s2=s2, n=near, q=facts, p=price: S.said(net, *net.judge(s1, s2, c, n, q, normal, p))
        eyes, told = ask(p=price * 0), ask(); pic = net.judge(s1, s2, c, near, facts, normal, price)[0]
        same_day = near.clone(); same_day[:, :, :3] = torch.tensor([np.log1p(3) / 3, 0., .5])
        plain = torch.stack([mem[:, torch.from_numpy(np.flatnonzero(met & (H_last(H, k, sport, dn))))].mean(1) if H_last(H, k, sport, dn).any() else mem.mean(1) for k in f.comp], 1)
        flat = near.clone(); flat[:, 0, 4:] = 0; flat2 = near.clone(); flat2[:, 1, 4:] = 0
        level = near.clone(); level[:, :, 10:12] = 0; level[:, :, 16:] = level[:, :, 16:].mean(1, keepdim=True); court = near.clone(); court[:, :, 17:] = court[:, :, 16:17] * .55
        what = {"home": ask(s1=plain, n=flat, p=price * 0), "away": ask(s2=plain, n=flat2, p=price * 0), "rest": ask(n=same_day, p=price * 0), "ground": ask(s1=s2, s2=s1, n=near.flip(1), p=price * 0)} | ({"rank": ask(n=level, p=price * 0), "court": ask(n=court, p=price * 0)} if sport == "tennis" else {})
    n = len(claims)
    juries = np.stack([S.jury(sport, eyes[i][:, n:], seen[0][i][:, n:], W[lib:], kin, H.kin[lib:]) for i in range(net.k)])
    eyes, told, what = eyes[..., :n], told[..., :n].copy(), {k: v[..., :n].mean(0) for k, v in what.items()}; raw = eyes; eyes = eyes.copy()
    for k in set(kin):                                                       # each mind's own leaning of the last twelve months, taken out (sense.heal)
        at, was = np.flatnonzero(kin == k), np.flatnonzero((H.kin[lib:] == k) & (H.day[lib:] >= dn - 365))
        eyes[:, at], told[:, at] = S.heal(sport, eyes[:, at], seen[0][:, was, :n], W[lib:][was]), S.heal(sport, told[:, at], seen[1][:, was + lib - year, :n], W[lib:][was]) if H.hears else told[:, at]
    if not price[:, 3:].any():
        told = eyes
    voices = np.concatenate([eyes, told])
    U = np.stack([S.usual(W, H.kin, H.day, k, dn) for k in kin])
    cost = np.array([[(r["prices"].get(q["site"]) or (0,))[0] for q in claims] for r in fx], float)
    can = np.tile(S.earned(sport), (len(fx), 1)); may = can & (cost >= FLOOR) & ~np.isnan(U)      # it speaks only where it has a recent record to go by
    j, firm, stands = decide(voices, juries, U, may, may.any(1))
    trust, out, cat = np.concatenate([voices, juries]).min(0), [], json.loads(p.read_text())["markets"] if (p := G.HOLD / f"{sport}_markets.json").exists() else {}
    fair = np.array([[(r["prices"].get(q["site"]) or (0, 0))[1] for q in claims] for r in fx], float); order = boom.sure(fair, trust)
    best = np.where(may & stands & (trust > np.nan_to_num(U, nan=9.)), order, 0); there = best.max(1) > 0      # of all it stands behind here, the one likeliest to land
    j, firm = np.where(there, best.argmax(1), j), firm | there
    for i, r in enumerate(fx):
        if held and r["id"] in held:
            j[i] = next(z for z, q in enumerate(claims) if q["key"] == held[r["id"]])
        elif not may[i].any():
            continue                                                         # nothing it may say is on sale yet: later
        b, q = int(j[i]), claims[j[i]]
        name = {"h": short(sport, r["h"]), "a": short(sport, r["a"])}
        own = raw.mean(0)[i, b]
        push = {k: float(own - v[i, b]) for k, v in what.items() if k != "ground"} | {"price": float(told.mean(0)[i, b] - eyes.mean(0)[i, b])}
        MORE[r["id"]] = every.safely(lambda: more(sport, r, q["site"], every.sheets(sport, pic, i), dict(zip([z["site"] for z in claims], told.mean(0)[i])), cat, name), TROUBLE)
        out.append({"id": f"{r['id']}", "sport": sport, "kickoff": r["ko"].isoformat(timespec="minutes"), "league": r["event"] if sport == "tennis" else r["comp"], "slug": G.SPORTS[sport]["leagues"][r["comp"].split()[0] if sport == "tennis" else r["comp"]][0],
                    "home": r["h"]["name"], "away": r["a"]["name"], "side_h": r["home"], "side_a": r["away"], "short_h": name["h"], "short_a": name["a"], "logo_h": r["h"].get("logo"), "logo_a": r["a"].get("logo"), "bo": int(r.get("bo") or 0) or None,
                    "pick": say(q, name), "bet": q["key"], "about": q["family"], "market": dict(zip(("id", "line", "pick"), q["site"])), "firm": bool(firm[i]), "odds": round(cost[i, b], 2), "odds_made": round(cost[i, b], 2),
                    **argue(sport, r, q, name, push, juries[:, i, b], H, W, kin[i], b), "site_id": r["site_id"], "site_path": r["site_path"],
                    "claims": [{"bet": claims[k]["key"], "say": say(claims[k], name), "about": claims[k]["family"], "market": list(claims[k]["site"]), "odds": round(cost[i, k], 2), "weight": int(round(-1000 * np.log(order[i, k])))}
                               for k in pickable(order[i], stands[i] & can[i] & (cost[i] > 1.05) & (trust[i] > np.nan_to_num(U[i], nan=9.)), claims)],
                    "score": "-".join(map(str, (sc := MORE[r["id"]]["score"])["full"])), "half": sc.get("part"), "sets": sc.get("sets"),
                    "sides": [record(H, r["home"], r["comp"]), record(H, r["away"], r["comp"])], "missing": {"h": [], "a": []},
                    "result": None, "final": None, "made": datetime.now(TZ).isoformat(timespec="minutes")})
    return out


MORE: dict = {}                                                              # the answer in every other market, by game (brain/every.py)


def more(sport: str, r: dict, pick: tuple, sheet: dict, known: dict, cat: dict, name: dict) -> dict:
    sc = every.score(sport, sheet, pick, int(r.get("bo") or 3)); sale, look, back = {}, {}, {}
    cat = {i: {k: v for k, v in x.items() if v} for i, x in cat.items()}
    for m in r.get("rows") or []:
        here = (m.get("name") or m.get("desc") or "").replace(r["site_names"][0], "Home").replace(r["site_names"][1], "Away"); cat[str(m["id"])] = {"name": here, "group": m.get("group") or "Main"} | cat.get(str(m["id"]), {})
        for o in m.get("outcomes") or []:
            if str(o.get("isActive")) == "1":
                k = (str(m["id"]), m.get("specifier") or "", o["desc"].replace(r["site_names"][0], "Home").replace(r["site_names"][1], "Away")); sale[k] = float(o["odds"]); back[k] = (sale[k], float(o.get("probability") or 0))
    at = {"full": sc["full"]} | ({"sets": sc["full"], "games": [sum(z[s] for z in sc["sets"]) for s in (0, 1)], "set1": sc["sets"][0]} if "sets" in sc else {}) | ({"h1": sc["part"][1:]} if (sc.get("part") or [""])[0] == "half-time" else {}) | {"reg": [min(sc["full"])] * 2 if sc.get("ot") else sc["full"]}
    def chance(k):
        x = look.setdefault(k, every.meaning(sport, k))
        if x is None or x[0] not in sheet:
            return None
        if k in known:
            return float(known[k])
        w, v = x[1](*sheet[x[0]][:-1]); return float(sheet[x[0]][-1] @ w) / max(1e-6, 1 - float(sheet[x[0]][-1] @ v))
    fits = lambda k: look[k][0] not in at or look[k][1](*[np.array([z]) for z in at[look[k][0]]])[0][0] > .5
    l = every.answers({k: v for k, v in weak.good(sport, sale).items() if k[0] != "14"}, chance, fits, cat, (name["h"], name["a"]));
    b = boom.find(back, lambda k: None if k[0] == "14" else chance(k), cat, (name["h"], name["a"]))
    for q in l + b:                                                            # the same question twice, with overtime and without it: say which
        if look[tuple(q["key"])][0] == "reg":
            q["n"] += ", normal time"
    f = at["reg"] if sport == "hockey" else sc["full"]
    exact = next(((k, v) for k, v in sale.items() if k[0] == "199" and k[2] == f"{f[0]}:{f[1]}"), None)
    return {"score": sc, **({"s": {"key": list(exact[0]), "odds": exact[1]}} if exact else {}), "m": l, "brave": every.brave(l), "b": b}


def H_last(H, comp: str, sport: str, dn: int) -> np.ndarray:
    """The sides playing in this league these days: together, the everyday side of it"""
    k = (H.day > dn - 60) & ((H.kin == S.kind(sport, comp)) if sport != "tennis" else np.array([x[:3] == comp[:3] for x in H.kin]))
    out = np.zeros(len(H.sides), bool); out[np.r_[H.h[k], H.a[k]]] = True
    return out


def pickable(trust, ok, claims) -> list[int]:
    """The claims worth offering, surest first: a line has dozens of neighbours, so no more than six of a kind"""
    seen, out = {}, []
    for k in np.argsort(-trust):
        if ok[k]:
            q = (claims[k]["part"], claims[k]["var"], claims[k]["up"])
            seen[q] = seen.get(q, 0) + 1
            if seen[q] <= 6:
                out.append(int(k))
    return out[:40]


def short(sport: str, x: dict) -> str:
    return x["name"].split(" ", 1)[1] if sport == "tennis" and " " in x["name"] else x.get("short") or x["name"]


def say(q: dict, name: dict) -> str:
    return q["say"].format(**name)


# ------------------------------------------------------------------ the case, in facts anyone can check
def lately(H, side: str, n: int = 10) -> pd.DataFrame:
    x = H.d[(H.d.home == side) | (H.d.away == side)].tail(n)
    mine = (x.home == side).to_numpy()
    return pd.DataFrame({"f": np.where(mine, x.hs, x["as"]), "a": np.where(mine, x["as"], x.hs), "home": mine, "day": x.day.to_numpy()}, index=x.index)


def record(H, side: str, comp: str) -> dict:
    """This season so far, and the last five"""
    d = H.d[(H.d.home == side) | (H.d.away == side)]
    if not len(d):
        return {}
    d = d[(d.season == d.season.iloc[-1]) & (d.day > d.day.iloc[-1] - pd.Timedelta(days=330))]
    x = lately(H, side, len(d)); w = x.f > x.a
    r = lambda q: f"{int(w[q].sum())}-{int((~w[q]).sum())}"
    return {"won": r(x.home | True), "home": r(x.home), "away": r(~x.home), "last": ["W" if z else "L" for z in w.tail(5)]}


def argue(sport, r, q, name, push, past, H, W, kin, b) -> dict:
    good, bad = [], []
    unit = {"basketball": "points", "gridiron": "points", "hockey": "goals", "tennis": "games", "rugby": "points"}[sport]
    usual_ = H.normal_now.get(kin, H.normal[-1])[0]
    def word(k):
        """The fact, and whether it speaks for the pick (None: a fact cannot say)"""
        if k in ("home", "away"):
            side, show = (r["home"], name["h"]) if k == "home" else (r["away"], name["a"])
            x = lately(H, side)
            if len(x) < 5:
                return f"It hardly knows {show} yet", False
            if q["var"] in ("t", "h", "a") and sport != "tennis":
                whole, own = q["var"] == "t", (q["var"] == "h") == (k == "home")
                v = (x.f + x.a if whole else x.f if own else x.a).mean()
                more, how = v > usual_ / (1 if whole else 2), "games average" if whole else "average" if own else "let in"
                return f"{show} {how} {v:.{0 if v > 20 else 1}f} {unit}, {'more' if more else 'fewer'} than most", more == q["up"]
            n = int((x.f > x.a).sum())
            if n * 2 == len(x) or q["var"] == "t":
                return None, None                                            # says nothing either way
            return f"{show} won {'all' if n == len(x) else n or 'none'} of the last {len(x)}", (n * 2 > len(x)) == ((k == "home") == (q["up"] if q["var"] in "mh" else not q["up"]))
        if k == "rest":
            z = [(night(r["ko"]) - lately(H, s, 1).day.iloc[-1]).days if len(lately(H, s, 1)) else None for s in (r["home"], r["away"])]
            if None in z or z[0] == z[1]:
                return None, None
            t = [n for n, s in zip((name["h"], name["a"]), z) if s <= 1]
            return f"{t[0]} played last night" if len(t) == 1 and sport in ("basketball", "hockey") else f"{name['h']} rested {z[0]} days, {name['a']} {z[1]}" if max(z) < 40 else None, None
        if k == "rank":
            z = [H.known.rank(s, (night(r["ko"]) - pd.Timestamp("2000-01-01")).days) for s in (r["home"], r["away"])]; at = lambda x: f"number {x}" if x else "outside the top 150"
            return (f"{name['h']} is {at(z[0])} in the world, {name['a']} {at(z[1])}".replace("top 150 in the world", "world's top 150"), None) if any(z) else (None, None)
        if k == "court":
            g, e = H.grounds(pd.DataFrame([{"comp": r["comp"], "ko": r["ko"]}]))[0], [H.there[H.sides.index(s), :] - .55 * H.strength[H.sides.index(s)] for s in (r["home"], r["away"])]; i = S.GROUNDS.index(g); best = name["h"] if e[0][i] > e[1][i] else name["a"]
            return f"{best} likes it better {'indoors' if g == 'indoor' else f'on {g}' + (' courts' if g == 'hard' else '')}", None
        return "Bookmakers agree" if push["price"] > 0 else "Bookmakers doubt it", None
    for k in sorted(push, key=lambda k: -abs(push[k])):
        if abs(push[k]) >= .015:
            t, speaks = word(k)
            if t and speaks in (None, push[k] > 0):                          # a fact that points the other way explains nothing
                (good if push[k] > 0 else bad).append(t)
    n = int(round(float(np.mean(past)) * 64))
    (good if n > 32 else bad).append(f"{n} of 64 similar games went this way")
    return {"why": good[:4], "against": bad[:3], "changes_if": []}


def injured(sport: str, picks: list[dict]) -> None:
    """Who is out, as the league's own page has it. Shown beside the pick; the bookmakers' price already knows."""
    for slug in {r["slug"] for r in picks if sport in ("basketball", "hockey", "gridiron") and "college" not in r["slug"]}:
        b = get(f"{G.ESPN}/{slug}/injuries")
        out = {t["displayName"]: [{"name": i["athlete"]["displayName"], "why": i.get("status", "").lower()} for i in t.get("injuries") or [] if str(i.get("status")).lower() in ("out", "injured reserve", "doubtful")] for t in (json.loads(b) if b else {}).get("injuries") or []}
        for r in picks:
            if r["slug"] == slug:
                r["missing"] = {"h": out.get(r["home"], [])[:6], "a": out.get(r["away"], [])[:6]}


# ------------------------------------------------------------------ the day
def read(day: str) -> dict:
    p = PICKS / f"{day}.json"
    return json.loads(p.read_text()) if p.exists() else {"day": day, "picks": []}


def write(doc: dict) -> None:
    PICKS.mkdir(parents=True, exist_ok=True)
    doc["picks"].sort(key=lambda r: (r["kickoff"], r["id"]))
    (PICKS / f"{doc['day']}.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False))


def pick(day: str, fresh: bool = True, only: list | None = None) -> int:
    """Pick everything that starts before tomorrow's dawn, is on sale and has no pick yet."""
    now = pd.Timestamp.now(tz=TZ); end = pd.Timestamp(day, tz=TZ) + pd.Timedelta(days=1, hours=DAWN)
    docs, n = {}, 0
    doc = lambda k: docs.setdefault(k, read(k))
    for sport in only or G.ON:
        try:
            if not (G.HOLD / "minds" / f"{sport}.pt").exists():
                continue
            fx = [r for r in fixtures(sport, now + pd.Timedelta(minutes=10), end) if all(z["id"] != r["id"] for z in doc(r["ko"].date().isoformat())["picks"])]
            if not fx:
                continue
            put_on_sale(fx, shelf(sport))
            fx = [r for r in fx if r.get("prices")]
            if fresh and fx:
                catalogue(sport, sorted(fx, key=lambda r: -len(r["prices"]))[:2])      # a market never seen before joins the list
            for r in fx:
                r["rows"] = K.event(r["site_id"])                              # everything on sale on it
            remember(sport, fx)
            if sport == "tennis" and fresh and fx:
                tour.fresh({z for r in fx for z in (r["home"], r["away"])})
            MORE.clear(); new = think(sport, fx, G.load(sport, fresh=True)[0]) if fx else []
            injured(sport, new); beside(sport, fx, new)
            for r in new:
                doc(r["kickoff"][:10])["picks"].append(r)
            n += len(new); print(sport, len(fx), "on sale,", len(new), "picked")
        except Exception as e:                                                # one sport in trouble never stops the others
            TROUBLE.append(f"{sport}: {type(e).__name__} {e}")
    for d in docs.values():
        if d["picks"]:
            d["made"] = d.get("made") or now.isoformat(timespec="minutes"); write(d)
    return n


def beside(sport: str, fx: list[dict], new: list[dict]) -> None:
    """What goes beside the picks: every other market, and the players, kept under the day the game is on"""
    if sport in P.MARKETS and new and (sport != "basketball" or any("nba" in r["slug"].split("/")[-1] for r in new)):
        try:
            slug = P.SPORTS[sport][0]; got = P.today(sport, [{"id": r["id"], "ko": r["ko"], "home": r["h"]["name"], "away": r["a"]["name"], "rows": r["rows"]} for r in fx if r["id"] in {z["id"] for z in new if z["slug"] == slug}])
            for i, l in got.items():
                MORE[i]["p"] = l
        except Exception as e:                                               # the players are an extra: never at the cost of a pick
            TROUBLE.append(f"players {sport}: {type(e).__name__} {e}")
    for r in fx:
        if r["id"] in MORE:
            boom.fair(MORE[r["id"]], boom.prices(r.get("rows") or []))
    for d in {r["kickoff"][:10] for r in new}:
        every.keep(d, {r["id"]: MORE[r["id"]] for r in new if r["kickoff"][:10] == d and r["id"] in MORE})


def fill(day: str) -> int:
    """Picks already made that have nothing beside them yet: thought through again, the pick itself untouched"""
    now, n = pd.Timestamp.now(tz=TZ), 0; end = pd.Timestamp(day, tz=TZ) + pd.Timedelta(days=1, hours=DAWN)
    docs = {d: read(d) for d in (day, (pd.Timestamp(day) + pd.Timedelta(days=1)).date().isoformat())}; side = {d: every.read(d) for d in docs}
    held = {r["id"]: r for d, doc in docs.items() for r in doc["picks"] if "b" not in side[d].get(r["id"], {}) and now + pd.Timedelta(minutes=10) < pd.Timestamp(r["kickoff"]) < end}
    for sport in dict.fromkeys(r["sport"] for r in held.values()):
        try:
            fx = [r for r in fixtures(sport, now + pd.Timedelta(minutes=10), end) if r["id"] in held]; put_on_sale(fx, shelf(sport)); fx = [r for r in fx if r.get("prices") and r["home"] == held[r["id"]]["side_h"]]
            for r in fx:
                r["rows"] = K.event(r["site_id"])
            MORE.clear(); new = think(sport, fx, G.load(sport, fresh=True)[0], {i: r["bet"] for i, r in held.items()}) if fx else []; beside(sport, fx, new)
            for r in new:
                n += 1
                if not any(r["id"] in x for x in side.values()):               # what was said first stays
                    held[r["id"]] |= {k: r[k] for k in ("score", "half", "sets")}
        except Exception as e:
            TROUBLE.append(f"filling {sport}: {type(e).__name__} {e}")
    for doc in docs.values():
        if doc["picks"]:
            write(doc)
    return n


def again(day: str) -> list[tuple]:
    """Only by hand, after a mistake in the thinking was found and put right: think again about every game that hasn't started.
    -> (the game, what was picked, what is picked now)"""
    now = pd.Timestamp.now(tz=TZ); end = pd.Timestamp(day, tz=TZ) + pd.Timedelta(days=1, hours=DAWN)
    docs, out = {d: read(d) for d in (day, (pd.Timestamp(day) + pd.Timedelta(days=1)).date().isoformat())}, []
    held = {r["id"]: (d, i) for d, doc in docs.items() for i, r in enumerate(doc["picks"])}
    for sport in G.ON:
        fx = [r for r in fixtures(sport, now + pd.Timedelta(minutes=20), end) if r["id"] in held]
        if not fx:
            continue
        put_on_sale(fx, shelf(sport))
        new = think(sport, fx, G.load(sport, fresh=True)[0]) if (fx := [r for r in fx if r.get("prices")]) else []
        injured(sport, new)
        for r in new:
            d, i = held[r["id"]]; old = docs[d]["picks"][i]; mine = {c["bet"] for c in r["claims"]}
            was = [*old["claims"], *([] if any(c["bet"] == old["bet"] for c in old["claims"]) else [{"bet": old["bet"], "say": old["pick"], "odds": old["odds"]}]), *old.get("before", [])]
            r["before"], r["picked_before"] = [{"bet": c["bet"], "say": c["say"], "odds": c["odds"], **({"market": c["market"]} if c.get("market") else {})} for c in was if c["bet"] not in mine], old["pick"]
            docs[d]["picks"][i] = r; out.append((f"{r['home']} v {r['away']}", old["pick"], r["pick"]))
    for doc in docs.values():
        if doc["picks"]:
            write(doc)
    return out


def moved(r: dict, when: str | None, state: str | None) -> bool:
    """A match that didn't start when it should have, and has a new time. The same day: it is waited for. Another day: the stakes come back"""
    if state != "pre" or not when:
        return False
    ko = pd.Timestamp(when).tz_convert(TZ)
    if ko <= pd.Timestamp(r["kickoff"]) + pd.Timedelta(minutes=30):
        return False
    if ko.date() == pd.Timestamp(r["kickoff"]).date():
        r["was_at"], r["kickoff"] = r.get("was_at") or r["kickoff"], ko.isoformat(timespec="minutes")
    else:
        for z in (r, *(r.get("claims") or []), *(r.get("before") or [])):
            z["result"] = "void"
    return True


def settle(day: str) -> int:
    """What has finished: every claim, not only the picks."""
    doc, now, n = read(day), pd.Timestamp.now(tz=TZ), 0
    wait = {r["id"]: r for r in doc["picks"] if r["result"] is None and now - pd.Timestamp(r["kickoff"]) > pd.Timedelta(minutes=60)}
    if not wait:
        return 0
    pages = {}
    for r in wait.values():
        t = pd.Timestamp(r["kickoff"])
        for d in {(t.tz_convert("America/New_York") - pd.Timedelta(days=z)).strftime("%Y%m%d") for z in ((0,) if r["sport"] not in ("tennis", "rugby") else (0, 1))}:
            pages.setdefault((r["sport"], r["slug"], d), None)
    got = {}
    for (sport, slug, d) in pages:
        lg = next(k for k, v in G.SPORTS[sport]["leagues"].items() if v[0] == slug)
        rows, _ = G.rows(get(f"{G.ESPN}/{slug}/scoreboard?dates={d}&limit=400{G.SPORTS[sport]['leagues'][lg][1]}"), sport, lg)
        got |= {x["id"]: x for x in rows}
    for i, r in wait.items():                                                # long gone and not on its day's page: asked for by itself, it may have been moved
        if (i not in got or got[i]["state"] == "pre") and now - pd.Timestamp(r["kickoff"]) > pd.Timedelta(hours=4) and r["sport"] != "tennis" and (b := get(f"{G.ESPN}/{r['slug']}/scoreboard/{i}")):
            lg = next(k for k, v in G.SPORTS[r["sport"]]["leagues"].items() if v[0] == r["slug"]); e = json.loads(b)
            got |= {x["id"]: x for x in G.rows(json.dumps({"events": [e]}), r["sport"], lg)[0]}
            n += moved(r, e.get("date"), (((e.get("status") or (e.get("competitions") or [{}])[0].get("status")) or {}).get("type") or {}).get("state"))
    beside_ = every.read(day); marked = 0
    for i, r in wait.items():
        x = got.get(i)
        if not x or x["state"] != "post":
            continue
        dead = re.search("CANCEL|POSTPON|WALKOVER|FORFEIT|SUSPEND|ABANDON", str(x["status"])) or x.get("quit")
        if dead:                                                             # called off, or a player gave up: the stake comes back
            for z in (r, *r["claims"], *r.get("before", [])):
                z["result"] = "void"
            r["final"] = None; n += 1
            continue
        if x["home"] != r["side_h"]:                                         # we had turned the sides to match the site
            x = {**x, "home": x["away"], "away": x["home"], "hs": x["as"], "as": x["hs"], **{f"p{q}{s}": x.get(f"p{q}{'a' if s == 'h' else 'h'}") for q in range(1, 6) for s in "ha"}}
        t = pd.DataFrame([x]).reindex(columns=G.COLS)
        for c in G.COLS[8:]:
            t[c] = pd.to_numeric(t[c], errors="coerce")
        w = dict(zip([c["key"] for c in S.CLAIMS[r["sport"]]], S.won(S.scores(t, r["sport"]), r["sport"])[0]))
        tell = lambda k: None if (v := w.get(k)) is None or v != v else "won" if v else "lost"
        r["final"] = f"{int(x['hs'])}-{int(x['as'])}"
        r["result"] = tell(r["bet"]) or "void"
        if i in beside_:
            marked += every.mark(r["sport"], beside_[i], every.parts(r["sport"], S.scores(t, r["sport"])))
        for c in (*r["claims"], *r.get("before", [])):
            c["result"] = tell(c["bet"]) or "void"
        n += 1
    if marked:
        every.write(day, beside_)
    if n:
        write(doc)
    return n


def reprice(day: str) -> int:
    doc, now, n = read(day), pd.Timestamp.now(tz=TZ), 0
    for sport in {r["sport"] for r in doc["picks"] if pd.Timestamp(r["kickoff"]) > now}:
        stall = {e["id"]: e for e in shelf(sport)}
        for r in doc["picks"]:
            if r["sport"] == sport and pd.Timestamp(r["kickoff"]) > now and (e := stall.get(r["site_id"])):
                for c in r["claims"]:
                    c["odds"] = (e["prices"].get(tuple(c["market"])) or (c["odds"],))[0]
                r["odds"] = (e["prices"].get(tuple(r["market"].values())) or (r["odds"],))[0]; n += 1
    if n:
        doc["priced"] = now.isoformat(timespec="minutes"); write(doc)
    return n
