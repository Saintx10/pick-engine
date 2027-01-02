"""THE NIGHT, start to finish, by itself.

    python -m brain.run                 collect, grade what has finished, think about today's matches
    python -m brain.run --day D         the same for another day
    python -m brain.run --late          the final look: line-ups and referees are out, does each pick still stand?
    python -m brain.run --no-collect    use the data already here

A pick, once made, is never changed; the final look is written beside it. Everything is in store/picks/<day>.json, and
public/board.json is what the app reads. No percentages anywhere: a pick, the reasons for it, and what speaks against it.
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import torch

from . import choose as C
from . import clubs as towns
from . import boom, codes, collect, every, people, players, portrait, tonight, weak
from . import side as others
from . import markets as K
from .collect import ROOT, STORE
from .features import FLOOR, set_day
from .learn import LIBRARY, earned, minds, usual
from .markets import alike
from .mind import MANNER, History, gaps, live, load, look

TZ = ZoneInfo("Africa/Lagos")
PICKS, PUBLIC = STORE / "picks", ROOT / "public"


# ------------------------------------------------------------------ thinking
def think(fx: list[dict], m: pd.DataFrame, held: dict | None = None) -> list[dict]:
    """Every fixture through every mind, then one pick each, with the argument for and against it. `held`: picks already made (match -> bet), which stay."""
    f = pd.DataFrame([{k: v for k, v in r.items() if k != "site"} for r in fx])
    day = pd.Timestamp(f.ko.iloc[0].date())
    pages = m.attrs["pages"]
    m = m[m.date < day].reset_index(drop=True)                       # nothing from the day itself is ever seen
    m.attrs["pages"] = pages
    clubs = sorted(set(m.home) | set(m.away) | set(f.home) | set(f.away))
    team = minds()
    comps = team[0][1]
    H = History(m, clubs, comps)
    W = C.won(H.x)
    x, U = look(f), np.stack([usual(m, W, c, day) for c in f.comp])
    x["price"][(f.comp == "INT").to_numpy()] = 0                   # it has never studied prices for national teams, and misreads them
    d, ci = (day - pd.Timestamp("2000-01-01")).days, {c: i for i, c in enumerate(clubs)}
    h, a = f.home.map(ci).to_numpy(), f.away.map(ci).to_numpy()
    c = torch.tensor([comps.index(z) for z in f.comp])
    who = people_today(fx, H.house, day.toordinal() if hasattr(day, "toordinal") else day.date().toordinal())
    maybe, sure, ref = (torch.from_numpy(np.stack([w[k] for w in who])) for k in ("maybe", "sure", "ref"))
    late = np.array([w["late"] for w in who])
    p, n, nor = torch.from_numpy(x["price"]), torch.from_numpy(x["neutral"]), torch.from_numpy(H.normal[c.numpy()].astype("float32"))
    tab, men, art = H.town
    rnd = torch.from_numpy(np.stack([towns.around(tab, men, art, r["comp"], towns.season_of(r["comp"], day.date()), r["home"], r["away"], day.date().toordinal()) for r in fx]))
    rnd = torch.cat([rnd, torch.from_numpy(np.concatenate([H.ways_now[h], H.ways_now[a]], 1))], 1)
    known = portrait.paint(m, H.house, H.town, day.date())
    lib = int((m.date < pd.Timestamp(LIBRARY)).sum())
    said, memory, cells, tells, whatif = [], [], [], [], {}
    with torch.no_grad():
        for net, _ in team:
            (S, last, met), seen, _ = live(net, H, out=lib, read=lambda q, c, v: v.numpy(), looks=(0,))
            born = net.born(c)
            S1 = torch.where(torch.from_numpy(met[h])[:, None], S[h], born)
            S2 = torch.where(torch.from_numpy(met[a])[:, None], S[a], born)
            g = torch.from_numpy(np.concatenate([gaps(last[h], d), gaps(last[a], d)], 1))
            ask = lambda s1=S1, s2=S2, g=g, n=n, p=p, w=maybe, r=ref * 0, o=rnd: net.judge(s1, s2, c, g, n, p, nor, w, r, o)
            eyes, told = ask(p=p * 0), ask()
            full = ask(w=sure, r=ref)
            said += [C.chances(*eyes[:2]), C.chances(*told[:2])] + ([C.chances(*full[:2])] if late.any() else [])
            memory.append(C.recall(eyes[2].numpy(), seen[0], W[lib:]))
            cells.append((full if late.any() else told)[0].exp().numpy().astype(float)); tells.append((full if late.any() else told)[:2])
            plain = torch.stack([ordinary(S, last, met, H, int(k), d, net) for k in c])
            week = torch.from_numpy(np.tile(gaps(np.array([d - 7]), d), (len(f), 2)))
            for k, q in {"home": ask(s1=plain, p=p * 0), "away": ask(s2=plain, p=p * 0), "ground": ask(n=1 - n, p=p * 0), "rest": ask(g=week, p=p * 0),
                         "missing": ask(w=torch.cat([maybe[:, :0], maybe * torch.tensor(([0.] * 6 + [1., 1.]) * 2)], 1), p=p * 0), "table": ask(o=without(rnd, 0, 1, 2, 3, 4, 8, 9, 10, 11, 12), p=p * 0), "manager": ask(o=without(rnd, 5, 6, 7, 13, 14, 15), p=p * 0),
                         "journey": ask(o=without(rnd, 16, 17, 18), p=p * 0), "way_h": ask(o=without(rnd, *range(towns.SIZE, towns.SIZE + W2)), p=p * 0), "way_a": ask(o=without(rnd, *range(towns.SIZE + W2, towns.SIZE + 2 * W2)), p=p * 0), "own": eyes, "all": told}.items():
                whatif.setdefault(k, []).append(C.chances(*q[:2]))
    whatif = {k: np.mean(v, 0) for k, v in whatif.items()}
    can = np.tile(earned(), (len(fx), 1))                            # only subjects it has proved itself on...
    price = np.array([[((r.get("site") or {}).get(C.SITE[s]) or (0,))[0] for s in C.NAMES] for r in fx], float)
    fair = np.array([[((r.get("site") or {}).get(C.SITE[s]) or (0, 0))[1] for s in C.NAMES] for r in fx], float)
    may = can & (price >= FLOOR)                                     # ...and only bets really on sale, at a price worth taking
    priced = may.any(1)
    may[~priced] = can[~priced]
    juries = np.concatenate(memory)
    j, firm, stands = C.decide(np.stack(said), juries, U, may, priced)
    trust = np.concatenate([np.stack(said), juries]).min(0)          # a claim is only as good as its least convinced voice
    cells, out = np.mean(cells, 0), []
    sheet = {k: np.mean([C.picture(*t)[k].numpy() for t in tells], 0) for k in ("goals", *C.COUNT)}
    cat = json.loads(K.CATALOGUE.read_text())["markets"] if K.CATALOGUE.exists() else {}
    try:
        team_ = players.today("football", [{"id": r["id"], "ko": r["ko"], "home": r["show_h"], "away": r["show_a"], "rows": r["rows"]} for r in fx if r.get("rows") and not r.get("page")])
    except Exception as e:                                                   # the players are an extra: never at the cost of a pick
        team_ = {}; collect.TROUBLE.append(f"players football: {type(e).__name__} {e}")
    for i, r in enumerate(fx):
        if held and r["id"] in held:
            j[i] = C.NAMES.index(held[r["id"]])
        b, s = int(j[i]), C.NAMES[j[i]]
        name = {"h": r["show_h"], "a": r["show_a"]}
        sc = every.football_score(cells[i], C.SITE[s])                   # the final score it pictures with the pick landing
        MORE[r["id"]] = every.safely(lambda: more(r, sc, {k: v[i] for k, v in sheet.items()}, cat, name, team_.get(r["id"])), collect.TROUBLE); boom.fair(MORE[r["id"]], boom.prices(r.get("rows") or []))
        push = {k: float(whatif["own"][i, b] - whatif[k][i, b]) for k in ("home", "away", "ground", "rest", "missing", "table", "manager", "journey", "way_h", "way_a")}
        push["price"] = float(whatif["all"][i, b] - whatif["own"][i, b])
        out.append({"id": r["id"], "kickoff": r["ko"].isoformat(timespec="minutes"), "league": r["league"], "slug": r["slug"], "home": r["show_h"], "away": r["show_a"],
                    "club_h": r["home"], "club_a": r["away"], "logo_h": r.get("logo_h"), "logo_a": r.get("logo_a"),
                    "pick": C.SAY[s].format(**name), "bet": s, "about": str(C.FAMILY[b]), "market": dict(zip(("id", "line", "pick"), C.SITE[s])),
                    "firm": bool(firm[i]), "score": f"{sc['full'][0]}-{sc['full'][1]}", "half": sc["part"], "odds": (o := ((r.get("site") or {}).get(C.SITE[s]) or (None,))[0]), "odds_made": o,
                    **argue(r, name, b, push, juries[:, i, b], i, whatif, who[i], m, [known.get(r["home"]), known.get(r["away"])], rnd[i].numpy()), "standing": [n for n, z in zip(C.NAMES, stands[i]) if z], "site_id": r.get("site_id"), "site_path": r.get("site_path"),
                    "claims": claims(i, name, price, boom.sure(fair, trust), stands & can & (trust > np.nan_to_num(U, nan=9.))), "clubs": {z: {q: k[q] for q in ("now", "manager", "in_charge_since", "how_they_play", "how_they_fare")} if (k := known.get(r[y])) and k["league"] == r["league"] else None for z, y in (("h", "home"), ("a", "away"))},
                    "missing": who[i]["names"], "watch": who[i]["watch"],
                    "result": None, "final": None, "made": datetime.now(TZ).isoformat(timespec="minutes")})
    return out


W2 = 2 * len(MANNER)
MORE: dict = {}                                                  # what it would answer in every other market, by match: saved beside the picks (brain/every.py)


def more(r: dict, sc: dict, sheet: dict, cat: dict, name: dict, people_: list | None) -> dict:
    """The score, the answer in every market that agrees with it, and the players"""
    site, look_ = r.get("site") or {}, {}
    def chance(k):
        x = look_.setdefault(k, K.meaning(*k)); return None if x is None else float(sheet[x[0]] @ x[1]) / max(1e-6, 1 - float(sheet[x[0]] @ x[2]))
    l = every.answers({k: v[0] for k, v in weak.good("football", site).items()}, chance, lambda k: look_[k][0] != "goals" or look_[k][1][sc["cell"]] > .5, cat, (name["h"], name["a"]))
    exact = site.get(("45", "", f"{sc['full'][0]}:{sc['full'][1]}"))
    return {"score": {k: v for k, v in sc.items() if k != "cell"}, **({"s": {"key": ["45", "", f"{sc['full'][0]}:{sc['full'][1]}"], "odds": exact[0]}} if exact else {}), "m": l, "brave": every.brave(l), "b": boom.find(site, lambda k: c if (c := chance(k)) is not None and look_[k][0] == "goals" else None, cat, (name["h"], name["a"])), **({"p": people_} if people_ else {})}


def without(x: torch.Tensor, *cols) -> torch.Tensor:
    """The same match, as if these things were not known"""
    x = x.clone()
    x[:, list(cols)] = 0
    return x


def ordinary(S, last, met, H, comp: int, d: int, net):
    """The everyday club of a competition, to ask: what if it weren't them?"""
    here = np.zeros(len(H.clubs), bool)
    here[np.r_[H.h[H.c == comp], H.a[H.c == comp]]] = True
    k = np.flatnonzero(here & met & (last > d - 60))
    return S[torch.from_numpy(k)].mean(0) if len(k) else net.born.weight[comp]


def claims(i: int, name: dict, price, trust, stands) -> list[dict]:
    """Everything the brain stands behind about this match that is on sale, surest first: what the features are built from.
    `weight` only puts claims in order (lower is surer); it is never shown."""
    k = [j for j in np.argsort(-trust[i]) if stands[i, j] and price[i, j] > 1.05]
    return [{"bet": C.NAMES[j], "say": C.SAY[C.NAMES[j]].format(**name), "about": str(C.FAMILY[j]), "market": list(C.SITE[C.NAMES[j]]), "odds": round(float(price[i, j]), 2),
             "weight": int(round(-1000 * np.log(trust[i, j])))} for j in k]


def people_today(fx: list[dict], house: people.Clubhouse, day: int) -> list[dict]:
    """Who is missing in each of today's matches: from the line-ups so far, the Premier League's own list, and, once they are
    out, the real line-ups and the referee."""
    rows = people.news() if any(r["slug"] == "eng.1" for r in fx) else []
    official = {r["club"] for r in rows}
    out = []
    for r in fx:
        w = {"maybe": [], "sure": [], "names": {}, "watch": {}, "late": False, "ref": house.referee((r.get("page") or {}).get("ref")), "referee": (r.get("page") or {}).get("ref")}
        for s, club, show in (("h", r["home"], r["show_h"]), ("a", r["away"], r["show_a"])):
            reg = house.regulars(club, day)
            names = people.who_is(reg) if reg else {}
            note, fit = {}, set()
            if r["slug"] == "eng.1" and rows:
                mine = max(official, key=lambda t: alike(show, t) + (t.lower() == club.lower()))
                note, fit = people.match_news([z for z in rows if z["club"] == mine], reg, names)
            gone = house.expected(reg, out=note, fit=fit)
            w["maybe"].append(house.weigh(reg, gone, False))
            page = (r.get("page") or {}).get(s) or {}
            xi = {z[0] for z in page.get("xi") or []}
            if len(xi) == 11:
                squad = xi | {z[0] for z in page["bench"]}
                w["late"] = True
                w["sure"].append(house.weigh(reg, house.absent(reg, xi), True))
                w["names"][s] = [{"name": names.get(i, "?"), "why": "not in the squad" if i not in squad else "on the bench"} for i in reg if i not in xi and reg[i][0] >= .5]
            else:
                w["sure"].append(w["maybe"][-1])
                w["names"][s] = [{"name": names.get(i, "?"), "why": people.plain_note(note.get(i)) or ("sent off last time" if reg[i][5] else "out of the squad lately")}
                                 for i in sorted(gone, key=lambda i: -reg[i][0]) if reg[i][0] >= .3 and (gone[i] > .5 or i in note)]
            here = [i for i in reg if i not in gone and (not xi or i in xi)]
            top = max(here, key=lambda i: reg[i][2] + reg[i][3], default=None)
            w["watch"][s] = names.get(top) if top is not None else None
        w["maybe"], w["sure"] = np.concatenate(w["maybe"]), np.concatenate(w["sure"])
        out.append(w)
    return out


# ------------------------------------------------------------------ the argument, in words
def recent(m: pd.DataFrame, club: str, n: int = 6) -> str | None:
    x = m[(m.home == club) | (m.away == club)].tail(n)
    if len(x) < n:
        return None
    f, a = np.where(x.home == club, x.hg, x.ag), np.where(x.home == club, x.ag, x.hg)
    w, l = int((f > a).sum()), int((f < a).sum())
    return f"last {n} matches: won {w}, drew {n - w - l}, lost {l}, scored {int(f.sum())}, let in {int(a.sum())}"


def listed(x: list[str]) -> str:
    return x[0] if len(x) == 1 else ", ".join(x[:-1]) + " and " + x[-1]


def rates(show: str, up: float, x: str) -> str:
    """Its view of a club beside the club's last few results; where the two disagree it says so."""
    won, lost = (int(re.search(rf"{z} (\d+)", x)[1]) for z in ("won", "lost"))
    view = f"{show} {'above' if up > 0 else 'below'} the usual side in this competition"
    return f"It still rates {view}, whatever the recent results ({x})" if (won - lost) * up < 0 else f"It rates {view} ({x})"


def argue(r, name, b, push, past, i, whatif, who, m, known, near) -> dict:
    """The case for the pick, the case against it, and what would change its mind. The order comes from asking the brain "what if
    this were different?"; the words are facts anyone can check."""
    def say(k: str) -> str | None:
        try:
            return word(k)
        except Exception as e:                                       # a reason it cannot put into words is left out, never the pick
            collect.TROUBLE.append(f"no words for {k} in {r['home']} v {r['away']}: {e!r}")
            return None

    def word(k: str) -> str | None:
        if k in ("home", "away"):
            club, show = (r["home"], name["h"]) if k == "home" else (r["away"], name["a"])
            x, w = recent(m, club), C.NAMES.index("home" if k == "home" else "away")
            up = whatif["own"][i, w] - whatif[k][i, w]                # how it rates them against the usual side of this competition
            if not x or abs(up) < .02:
                return f"{show}, {x}" if x else None
            return rates(show, up, x)
        if k == "ground":
            return "It is played on neutral ground" if r.get("neutral") else f"{name['h']} are at home"
        if k == "rest":
            rest = {}
            for s, club in (("h", r["home"]), ("a", r["away"])):
                z = m[(m.home == club) | (m.away == club)].date
                rest[s] = (pd.Timestamp(r["ko"].date()) - z.iloc[-1]).days if len(z) else None
            return f"Rest: {name['h']} last played {rest['h']} days ago, {name['a']} {rest['a']} days ago" if None not in rest.values() else None
        if k == "missing":
            z = [f"{name[s]} are without {listed([p['name'] for p in who['names'][s][:3]])}" for s in "ha" if who["names"].get(s)]
            return "; ".join(z) or None
        same = all(z and z["league"] == r["league"] for z in known)
        if k == "table":
            return f"The table: {name['h']} are {known[0]['now']}; {name['a']} are {known[1]['now']}" if same else None
        if k == "manager":
            new = [f"{z['manager']} has only been in charge of {name[s]} since {z['in_charge_since']}" for z, s in zip(known, "ha") if z and z["in_charge_since"] and (r["ko"].date() - datetime.fromisoformat(z["in_charge_since"]).date()).days < 90]
            return "; ".join(new) or None
        if k in ("way_h", "way_a"):
            z, s = known[k == "way_a"], k[-1]
            return f"How {name[s]} play: they {listed(z['how_they_play'][:3])}" if z and z["how_they_play"] else None
        if k == "journey":
            km = float(np.expm1(near[17] * 7)) if near[16] else None
            return None if km is None else "They are neighbours: a local derby" if km < 20 else f"{name['a']} travel about {round(km, -2 if km >= 1000 else -1):.0f} km" if km > 300 else None
        return {"price": "The bookmakers see it the same way" if push["price"] > 0 else "The bookmakers are less convinced"}[k]
    order = sorted(push, key=lambda k: -abs(push[k]))
    good = [s for k in order if push[k] >= .02 and (s := say(k))][:5]
    bad = [s for k in order if push[k] <= -.02 and (s := say(k))][:3]
    (good if (past > .5).all() else bad).append("It has seen many matches like this one before, and " + ("that is how they usually went" if (past > .5).all() else "they did not always go this way"))
    if who["late"] and who["referee"] and abs(who["ref"][0]) > .1 and C.FAMILY[b] in ("cards", "timing", "shots"):
        good.append(f"The referee, {who['referee']}, books {'more' if who['ref'][0] > 0 else 'fewer'} players than most")
    for s, club in (("h", r["home"]), ("a", r["away"])):
        if int(((m.home == club) | (m.away == club)).sum()) < 15:
            bad.append(f"It hardly knows {name[s]} yet")
    turn = [k for k in ("home", "away", "ground", "rest", "missing") if whatif["own"][i, b] > .5 >= whatif[k][i, b]]
    words = {"home": f"{name['h']} play below themselves", "away": f"{name['a']} play below themselves", "ground": "the ground counted for nothing", "rest": "tired legs didn't matter", "missing": "the missing players were back"}
    return {"why": good, "against": bad, "changes_if": [words[k] for k in turn[:2]]}


# ------------------------------------------------------------------ the record
def grade(m: pd.DataFrame) -> int:
    x = m[m.date >= pd.Timestamp.now() - pd.Timedelta(days=40)].reset_index(drop=True)
    W, n = C.won(look(x)), 0
    at = {(h, a, d.toordinal()): i for i, (h, a, d) in enumerate(zip(x.home, x.away, x.date))}
    for p in sorted(PICKS.glob("20*.json")):
        doc = json.loads(p.read_text())
        for r in doc["picks"]:
            if r["result"] is None:
                o = pd.Timestamp(r["kickoff"]).tz_convert("UTC").tz_localize(None).toordinal()
                i = next((at[k] for k in ((r["club_h"], r["club_a"], o + z) for z in (0, -1, 1)) if k in at), None)
                if i is None:
                    continue
                r["final"], w = f"{int(x.hg[i])}-{int(x.ag[i])}", W[i, C.NAMES.index(r["bet"])]
                if w == w:                                             # corners, bookings and shots can arrive a day or two later
                    r["result"] = "won" if w else "lost"
                    n += 1
        p.write_text(json.dumps(doc, indent=1, ensure_ascii=False))
    return n


def settle(day: str) -> int:
    """The same afternoon: what has finished, straight from the match pages. Every claim is settled, not only the picks, so a
    slip someone saved can be marked too."""
    path = PICKS / f"{day}.json"
    doc = json.loads(path.read_text()) if path.exists() else {"picks": []}
    now = pd.Timestamp.now(tz="Africa/Lagos")
    wait = {r["id"]: r for r in doc["picks"] if r["result"] is None and now - pd.Timestamp(r["kickoff"]) > pd.Timedelta(minutes=105)
            or any(c.get("result") is None for c in r.get("claims") or []) and pd.Timedelta(minutes=105) < now - pd.Timestamp(r["kickoff"]) < pd.Timedelta(hours=30)}
    n, rows = 0, []
    for slug, when in sorted({(r["slug"], (pd.Timestamp(r["kickoff"]).tz_convert("America/New_York")).strftime("%Y%m%d")) for r in wait.values()}):
        for e in collect.espn(slug, when, False):
            r = wait.get(e["id"])
            if r and e["status"] in ("STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_ABANDONED", "STATUS_FORFEIT"):
                for z in [r, *(r.get("claims") or [])]:
                    z["result"] = z.get("result") or "void"
            elif r and e["done"] and e.get("hg") == e.get("hg"):
                g = people.page(slug, e["id"]) or {}
                x = {k: v for k, v in e.items() if k[:-1] in ("s", "st", "c", "f", "y", "r", "ht") or k in ("hg", "ag")}
                goals, cards, corners = g.get("goals") or [], g.get("cards") or [], g.get("corners")
                if len(goals) == e["hg"] + e["ag"]:
                    x["first"] = 0 if not goals else 1 if goals[0][2] == "h" else 2
                for s in "ha":
                    if cards or e.get("y" + s) == 0:
                        x["b1" + s] = sum((z[2] == s) * (1 + z[4]) for z in cards if z[1] == 1)
                    if corners is not None and len(corners) == e.get("ch", -1) + e.get("ca", -1):
                        x["k1" + s] = sum(z[1] == s and z[2] for z in corners)
                rows.append((r, x))
    for r in wait.values():                                          # long gone and nowhere to be found: it may have been moved
        if r["result"] is None and not r.get("final") and now - pd.Timestamp(r["kickoff"]) > pd.Timedelta(hours=4) and all(r is not q for q, _ in rows) and (b := collect.get(f"{collect.ESPN}/{r['slug']}/scoreboard/{r['id']}")):
            e = json.loads(b); n += tonight.moved(r, e.get("date"), (((e.get("competitions") or [{}])[0].get("status") or {}).get("type") or {}).get("state"))
    if rows:
        seen_ = look(pd.DataFrame([x for _, x in rows])); W, beside, marked = C.won(seen_), every.read(day), 0
        say = lambda w: None if w != w else "won" if w else "lost"
        for at, ((r, x), w) in enumerate(zip(rows, W)):
            if r["id"] in beside:
                cell = {"goals": int(seen_["y"][at])} if seen_["known"][at] else {}
                for q, k in enumerate(C.COUNT):
                    if not np.isnan(z := seen_["count"][at, q]).any():
                        cap = K.CAP[k]; cell[k] = int(min(z[0], cap - 1) * cap + min(z[1], cap - 1))
                marked += every.mark("football", beside[r["id"]], cell)
            r["final"] = f"{int(x['hg'])}-{int(x['ag'])}"
            if x.get("hth") == x.get("hth") and x.get("hth") is not None and x.get("hta") is not None:
                r["ht"] = f"{int(x['hth'])}-{int(x['hta'])}"                  # a pick on one half can only be understood with the score at the break
            for c in r.get("claims") or []:
                c["result"] = c.get("result") or say(w[C.NAMES.index(c["bet"])])
            if r["result"] is None:
                r["result"] = say(w[C.NAMES.index(r["bet"])])
                n += r["result"] is not None
        if marked:
            every.write(day, beside)
    if wait:
        path.write_text(json.dumps(doc, indent=1, ensure_ascii=False))
    return n


def reprice(day: str) -> int:
    """The price of every claim as it is on sale right now. What a pick was priced at when it was made is kept beside it."""
    path = PICKS / f"{day}.json"
    doc = json.loads(path.read_text()) if path.exists() else {"picks": []}
    now = pd.Timestamp.now(tz="Africa/Lagos")
    open_ = {r["site_id"]: r for r in doc["picks"] if r.get("site_id") and pd.Timestamp(r["kickoff"]) > now}
    seen = K.prices(set(open_)) if open_ else {}
    for i, p in seen.items():
        r = open_[i]
        for c in r.get("claims") or []:
            c["odds"] = p.get(tuple(c["market"]), c["odds"])
        r["odds"], r["site_path"] = p.get(tuple(C.SITE[r["bet"]]), r["odds"]), p.get("path") or r.get("site_path")
    if seen:
        doc["priced"] = now.isoformat(timespec="minutes")
        path.write_text(json.dumps(doc, indent=1, ensure_ascii=False))
    return len(seen)


def keep_offers(day: str, fx: list[dict]) -> None:
    """Every price and every bookmaker's view we saw, for each market we can work out. Nobody keeps these, so we do: the brain
    can be marked against the bookmaker market by market, and learn from it."""
    rows = {r["id"]: {"home": r["home"], "away": r["away"], "m": [[*k, *v] for k, v in r["site"].items()]} for r in fx if r.get("site")}
    if rows:
        p = STORE / "offers" / f"{day}.json.gz"
        p.parent.mkdir(exist_ok=True)
        old = json.loads(gzip.decompress(p.read_bytes())) if p.exists() else {}
        p.write_bytes(gzip.compress(json.dumps(old | rows, separators=(",", ":"), ensure_ascii=False).encode(), mtime=0))


def fill(day: str, m: pd.DataFrame) -> int:
    """Picks already made that have nothing beside them yet (the score, every other market, the players): thought through again, the pick itself untouched"""
    path, now, side = PICKS / f"{day}.json", pd.Timestamp.now(tz="Africa/Lagos"), every.read(day)
    doc = json.loads(path.read_text()) if path.exists() else {"picks": []}
    held = {r["id"]: r for r in doc["picks"] if "b" not in side.get(r["id"], {}) and not r.get("late") and pd.Timestamp(r["kickoff"]) > now + pd.Timedelta(minutes=10)}
    fx = [r for r in collect.fixtures(day) if r["id"] in held] if held else []
    if not fx:
        return 0
    collect.save_prices(fx); MORE.clear(); new = think(fx, m, {i: r["bet"] for i, r in held.items()})
    every.keep(day, {r["id"]: MORE[r["id"]] for r in new})
    for r in (r for r in new if r["id"] not in side):                # what was said first stays
        held[r["id"]] |= {k: r[k] for k in ("score", "half")}
    path.write_text(json.dumps(doc, indent=1, ensure_ascii=False)); return len(new)


def beside(day: str) -> None:
    """Through the day: the players of matches that are over, and fresh prices for those about to start"""
    now, l = pd.Timestamp.now(tz="Africa/Lagos"), everything(day); since = lambda r: (now - pd.Timestamp(r["kickoff"])).total_seconds() / 3600
    print("beside: players marked", every.players_done(day, {r["id"]: (r["sport"], r["slug"], since(r)) for r in l if r.get("final") or since(r) > 30}),
          "| priced", every.reprice(day, [(r["id"], r["site_id"]) for r in sorted(l, key=lambda r: r["kickoff"]) if r.get("site_id") and -12 < since(r) < 0][:60]))


def page(day: str) -> dict:
    p = PICKS / f"{day}.json"
    return json.loads(p.read_text()) if p.exists() else {"day": day, "made": None, "picks": []}


def after(day: str) -> str:
    return (pd.Timestamp(day) + pd.Timedelta(days=1)).date().isoformat()


def everything(day: str) -> list[dict]:
    """Every sport's picks for a day by the calendar, football first"""
    return [{"sport": "football", **r} for r in page(day)["picks"]] + tonight.read(day)["picks"]


def whole(day: str) -> list[dict]:
    """The day as people live it: today, and tonight until dawn"""
    late = [r for r in everything(after(day)) if int(r["kickoff"][11:13]) < tonight.DAWN]
    return sorted(everything(day) + late, key=lambda r: (r["kickoff"], r["id"]))


def features(day: str) -> None:
    """The Six and One Fifty, football first. Not before the night's work has made the day's football: a look in just after midnight
    would find only the other sports, and what is chosen stays."""
    doc = page(day)
    if (doc["made"] or "")[:10] < day:
        return
    set_day(doc, datetime.now(TZ), whole(day))
    (PICKS / f"{day}.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False))


BADGES = STORE / "badges.json"                                       # which clubs have a badge drawn for dark screens: asked once each


def small(url: str | None, dark: dict) -> str | None:
    """A badge the size it is shown, not the size of a poster, and the one drawn for dark screens where there is one"""
    if not url or "espncdn.com" not in url:
        return url
    path = url.split("espncdn.com")[1].split("?")[0]
    at = lambda p: f"https://a.espncdn.com/combiner/i?img={p}&w=80&h=80"
    night = path.replace("/500/", "/500-dark/")
    if night == path or "countries" in path:
        return at(path)
    if path not in dark:
        try:
            urllib.request.urlopen(urllib.request.Request(at(night), method="HEAD"), timeout=20).close(); dark[path] = 1
        except urllib.error.HTTPError as e:
            if e.code != 404:
                return at(path)                                          # not an answer: ask again next time
            dark[path] = 0
        except OSError:
            return at(path)
    return at(night if dark[path] else path)


def shown(r: dict) -> dict:
    """Only what the app puts on the screen. The rest of what the brain thinks of a match stays here: board.json can be read by anyone."""
    r = {k: v for k, v in r.items() if k not in ("about", "changes_if", "site_id", "odds_made", "made", "firm", "watch")}
    r["market"] = {"id": r["market"]["id"]}
    if r.get("clubs"):
        r["clubs"] = {k: c and {"now": c.get("now"), "manager": c.get("manager"), "how_they_fare": {z: (c.get("how_they_fare") or {}).get(z) for z in ("at_home", "away")}} for k, c in r["clubs"].items()}
    if r.get("claims"):
        r["claims"] = [{**{k: v for k, v in c.items() if k != "about"}, "market": c["market"][:1]} for c in r["claims"]]
    return r


def last_night(day: str, picks: list[dict]) -> tuple[dict, list[dict]]:
    """Nothing of a day makes way for the next one before its own matches are over: yesterday's One Fifty and Six, and every match of yesterday that is still
    to start or being played, stay on the card. The app changes them over by itself, each at its own time (public/js/screens.js, daily)"""
    was = (pd.Timestamp(day) - pd.Timedelta(days=1)).date().isoformat()
    f, rows, now = page(was).get("features") or {}, whole(was), datetime.now(TZ)
    left = {r["id"] for r in rows if not r["final"] and r["result"] != "void" and datetime.fromisoformat(r["kickoff"]) > now - timedelta(hours=9)}
    here, six, fifty = {r["id"] for r in picks}, f.get("six") or [], f.get("fifty")
    keep = {"six": six if left & {z["id"] for z in six} else [], "fifty": fifty if fifty and left & {z["id"] for z in fifty["legs"]} else None}
    need = left | {z["id"] for z in keep["six"] + ((keep["fifty"] or {}).get("legs") or [])}
    return {"day": was, **keep}, [r for r in rows if r["id"] in need and r["id"] not in here]


def publish(day: str) -> None:
    """What the app reads. board.json: today and tonight. results.json: every pick ever made, landed or not."""
    PUBLIC.mkdir(exist_ok=True)
    write = lambda name, x: (PUBLIC / name).write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")))
    doc, picks = page(day), whole(day)
    before, still = last_night(day, picks); f = doc.get("features") or {}; chosen = {z["id"] for z in [*(f.get("six") or []), *((f.get("fifty") or {}).get("legs") or [])]}
    picks = sorted((r for r in picks + still if r["sport"] in ("football", *tonight.G.ON) or r["id"] in chosen), key=lambda r: (r["kickoff"], r["id"]))      # a sport that was taken out leaves the card, and is still marked
    dark = json.loads(BADGES.read_text()) if BADGES.exists() else {}
    hide = ("club_h", "club_a", "standing", "usual", "chance", "chances", "learned", "agree", "own_eyes", "side_h", "side_a", "before", "picked_before")
    names = json.loads(K.CATALOGUE.read_text())["markets"]
    used = {c["market"][0] for r in picks if r["sport"] == "football" for c in r.get("claims") or []} | {r["market"]["id"] for r in picks if r["sport"] == "football"}
    said = {(r["sport"], z) for r in picks for z in [r["market"]["id"], *(c["market"][0] for c in r.get("claims") or [])]}
    other = {p.stem.split("_")[0]: json.loads(p.read_text())["markets"] for p in sorted(tonight.G.HOLD.glob("*_markets.json"))}
    write("board.json", {"day": day, "markets": {i: names[i]["name"] for i in sorted(used, key=int) if i in names} | {f"{s}:{i}": other[s][i]["name"] for s, i in sorted(said) if i in other.get(s, {})},
                         "made": doc["made"], "priced": max([x for x in (doc.get("priced"), doc["made"], tonight.read(day).get("priced"), tonight.read(after(day)).get("priced")) if x], default=None), "features": doc.get("features") or {}, "before": before,
                         "picks": [{**shown({k: v for k, v in r.items() if k not in hide}), "logo_h": small(r.get("logo_h"), dark), "logo_a": small(r.get("logo_a"), dark)} for r in picks]})
    write("codes.json", codes.sheet(picks, {i: x for d in sorted({r["kickoff"][:10] for r in picks}) for i, x in every.read(d).items()}))
    boom.write(day, picks, (doc["made"] or "")[:10] >= day)
    now, l = datetime.now(TZ), {d: every.read(d) for d in {r["kickoff"][:10] for r in picks}}
    write("surprise.json", {"day": day, "m": {r["id"]: s for r in picks if datetime.fromisoformat(r["kickoff"]) > now and (s := others.pick(l[r["kickoff"][:10]].get(r["id"], {}), r))}})
    recent = str((datetime.fromisoformat(day) - timedelta(days=10)).date())
    days, brief = [], lambda r: {"id": r["id"], "sport": r["sport"], "kickoff": r["kickoff"], "home": r["home"], "away": r["away"], "logo_h": small(r.get("logo_h"), dark), "logo_a": small(r.get("logo_a"), dark), "league": r["league"], **({"score": r["score"]} if r.get("score") else {}), "bet": r["bet"], "say": r["pick"], "odds": r.get("odds_made") or r["odds"], "final": r["final"], **({"was_at": r["was_at"]} if r.get("was_at") else {}), **({"ht": r["ht"]} if r.get("ht") else {}), "result": r["result"], **({"why": r.get("why") or [], "against": r.get("against") or []} if r["result"] == "lost" and r["kickoff"][:10] > recent else {})}          # why a miss was picked: the Coach in the owner's app is asked
    held = sorted({p.stem for f in (PICKS, tonight.PICKS) for p in f.glob("20*.json")}, reverse=True)
    today = [x for x in held if x <= day]
    for x in today[:120]:
        rows, f = everything(x), page(x).get("features") or {}
        by = {r["id"]: r for r in rows + whole(x)}
        mark = lambda z: next((c.get("result") for c in by.get(z["id"], {}).get("claims") or [] if c["bet"] == z["bet"]), None)
        fifty, six = f.get("fifty"), [z["id"] for z in f.get("six") or []]
        got = [mark(z) for z in fifty["legs"]] if fifty else []
        mine = {r["id"] for r in rows}
        days.append({"day": x, "picks": [brief(r) for r in rows], "six": six, "more": [brief(by[i]) for i in six if i not in mine and i in by],
                     "fifty": {**fifty, "legs": [{**z, **{k: brief(by[z["id"]])[k] for k in ("sport", "kickoff", "home", "away", "logo_h", "logo_a", "final")}} for z in fifty["legs"] if z["id"] in by],
                               "result": "lost" if "lost" in got else None if None in got else "void" if set(got) == {"void"} else "won"} if fifty else None})
    (PUBLIC / "claims").mkdir(exist_ok=True)                          # how every claim turned out, to mark the slips people kept
    for x in today[:30]:
        side = every.read(x)
        write(f"claims/{x}.json", {r["id"]: {"final": r["final"], **({"ht": r["ht"]} if r.get("ht") else {}), "claims": {**{i: q["r"] for i, q in every.everything(side.get(r["id"], {})) if q.get("r")}, **{c["bet"]: c["result"] for c in [{"bet": r["bet"], "result": r["result"]}, *(r.get("before") or []), *(r.get("claims") or [])] if c.get("result")}}} for r in everything(x) if r["final"] or r["result"] == "void"})
    write("results.json", {"days": [d for d in days if d["picks"]]})
    BADGES.write_text(json.dumps(dict(sorted(dark.items())), indent=0))


# ------------------------------------------------------------------ the day
def pick_day(day: str, m: pd.DataFrame, before: int = 24) -> None:
    path = PICKS / f"{day}.json"
    old = json.loads(path.read_text())["picks"] if path.exists() else []
    held, now = {r["id"] for r in old}, pd.Timestamp.now(tz="Africa/Lagos")
    fx = [r for r in collect.fixtures(day) if r["id"] not in held and r["ko"] > now and r["ko"].hour < before and r["status"] == "STATUS_SCHEDULED"]
    collect.save_prices(fx)
    keep_offers(day, fx)
    MORE.clear(); new = think(fx, m) if fx else []
    every.keep(day, {r["id"]: MORE[r["id"]] for r in new if r["id"] in MORE})
    if new or before == 24:
        doc = json.loads(path.read_text()) if path.exists() else {}
        doc |= {"day": day, "made": now.isoformat(timespec="minutes"), "picks": sorted(old + new, key=lambda r: r["kickoff"])}
        path.write_text(json.dumps(doc, indent=1, ensure_ascii=False))
    print(day, len(new), "new picks,", len(old), "kept")


def waiting(day: str, minutes: int = 95) -> bool:
    """Is any match close enough to kickoff for its line-ups to be out?"""
    path, now = PICKS / f"{day}.json", pd.Timestamp.now(tz="Africa/Lagos")
    return path.exists() and any(not r.get("late") and pd.Timedelta(0) < pd.Timestamp(r["kickoff"]) - now < pd.Timedelta(minutes=minutes) for r in json.loads(path.read_text())["picks"])


def final_look(day: str, m: pd.DataFrame, minutes: int = 95) -> int:
    """Line-ups come out about an hour before kickoff. Think again with the real names and the referee, and say whether the pick stands."""
    path = PICKS / f"{day}.json"
    if not path.exists():
        return 0
    doc, now = json.loads(path.read_text()), pd.Timestamp.now(tz="Africa/Lagos")
    due = {r["id"]: r for r in doc["picks"] if not r.get("late") and pd.Timedelta(0) < pd.Timestamp(r["kickoff"]) - now < pd.Timedelta(minutes=minutes)}
    if not due:
        return 0
    fx = []
    for r in collect.fixtures(day):
        if r["id"] in due and (p := people.page(r["slug"], r["id"])) and all(len(p[s]["xi"]) == 11 for s in "ha"):
            r["page"] = p
            fx.append(r)
    for new in think(fx, m) if fx else []:
        r = due[new["id"]]
        holds = r["bet"] in new["standing"] or new["bet"] == r["bet"]
        r["late"] = {"stands": holds, "now_says": r["pick"] if holds else new["pick"], "bet": r["bet"] if holds else new["bet"], "why": new["why"], "against": new["against"], "missing": new["missing"], "at": now.isoformat(timespec="minutes")}
    path.write_text(json.dumps(doc, indent=1, ensure_ascii=False))
    return len(fx)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", default=datetime.now(TZ).date().isoformat())
    ap.add_argument("--no-collect", action="store_true")
    ap.add_argument("--late", action="store_true")
    a = ap.parse_args()
    PICKS.mkdir(parents=True, exist_ok=True)
    if a.late:                                                       # through the day: results, prices, line-ups
        before = (pd.Timestamp(a.day) - pd.Timedelta(days=1)).date().isoformat()
        print("settled", settle(before) + settle(a.day), "| priced", reprice(a.day))
        print("other sports: settled", tonight.settle(before) + tonight.settle(a.day), "| priced", tonight.reprice(a.day) + tonight.reprice(after(a.day)))
        for d in (before, a.day, after(a.day)):
            beside(d)
        publish(a.day)                                               # first, so nothing later can hold results back
        if waiting(a.day):
            print("final look at", final_look(a.day, load()), "matches")
        tonight.pick(a.day, fresh=False)                             # whatever has come on sale since
        print("filled in", sum(fill(d, load()) for d in (a.day, after(a.day)) if any("b" not in every.read(d).get(r["id"], {}) and pd.Timestamp(r["kickoff"]) > pd.Timestamp.now(tz=TZ) + pd.Timedelta(minutes=10) and not r.get("late") for r in page(d)["picks"])) + tonight.fill(a.day))
        features(a.day)                                              # only ever fills empty places
        publish(a.day)
        for t in collect.TROUBLE[:20]:
            print("trouble:", t)
        return
    if not a.no_collect or not (STORE / "matches.csv.gz").exists():
        print("collected", len(collect.build()), "matches")
        print("read", people.fill(say=lambda *z, **k: None), "new match pages")
        towns.refresh(load())
    m = load()
    print("graded", grade(m))
    pick_day(a.day, m)
    pick_day(after(a.day), m, before=6)                              # the Americas play while Lagos sleeps
    before = (pd.Timestamp(a.day) - pd.Timedelta(days=1)).date().isoformat()
    print("other sports: settled", tonight.settle(before) + tonight.settle(a.day), "| picked", tonight.pick(a.day))
    features(a.day)
    print("not said any more:", weak.count({r["id"]: r["sport"] for f in sorted(PICKS.glob("20*.json"))[-32:] for r in everything(f.stem)}))
    publish(a.day)
    H = History(m)
    print("portraits of", len(portrait.write(m, H.house, H.town)), "clubs")
    for t in collect.TROUBLE[:20]:
        print("trouble:", t)


if __name__ == "__main__":
    main()
