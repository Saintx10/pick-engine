"""THE MARKETS: what every bet on SportyBet and Football.com means.

The brain imagines a match as a picture: goals for each side in each half, and corners, bookings, shots, shots on target
and fouls for each side. `meaning` turns any selection into the part of that picture in which it wins (and in which the
stake comes back). So the brain does not memorise 300 markets: it understands one match, and reads every market off it.

Markets it can't work out yet (player bets, the minute of a goal, throw-ins...) are kept
in the catalogue with their rules and marked "not yet".

    python -m brain.markets catalogue     read every market both sites offer now -> store/markets.json
"""
from __future__ import annotations

import json
import re
import sys
import time
from functools import lru_cache

import numpy as np

from .collect import STORE, TROUBLE, get

A1, A2 = 5, 6                                    # goals a side: 0-4 in the first half, 0-5 in the second
h1, a1, h2, a2 = (x.ravel() for x in np.meshgrid(range(A1), range(A1), range(A2), range(A2), indexing="ij"))
CELLS = len(h1)
CAP = {"corners": 19, "cards": 13, "shots": 41, "sot": 19, "fouls": 36, "corners1": 12, "cards1": 8}          # one more than the most a side is given
GRID = {k: tuple(x.ravel() for x in np.meshgrid(range(n), range(n), indexing="ij")) for k, n in CAP.items()}
HALF = {"m": (h1 + h2, a1 + a2), "1": (h1, a1), "2": (h2, a2)}                   # the match, first half, second half
CATALOGUE = STORE / "markets.json"
SITES = {"SportyBet": "https://www.sportybet.com/api/ng/factsCenter", "Football.com": "https://www.football.com/api/ng/factsCenter"}


# ------------------------------------------------------------------ small words
def result(t: str, H, A):
    """'Home', 'draw', 'Home/Draw', 'Home or Away'..."""
    out = np.zeros(len(H), bool)
    for w in re.findall(r"home|draw|away", t.lower()):
        out |= {"home": H > A, "draw": H == A, "away": H < A}[w]
    return out


def amount(t: str, N):
    """'Over 2.5', 'under 1.5', '3', '2-4', '5+' -> which counts N fit"""
    t = t.strip().lower()
    if m := re.fullmatch(r"(over|under)\s*([\d.]+)", t):
        v = float(m[2])
        return N > v if m[1] == "over" else N < v
    if m := re.fullmatch(r"(\d+)\+", t):
        return N >= int(m[1])
    if m := re.fullmatch(r"(\d+)-(\d+)", t):
        return (N >= int(m[1])) & (N <= int(m[2]))
    if m := re.fullmatch(r"(\d+)-(\d+)\+", t):                    # "2-5+": two or more
        return N >= int(m[1])
    if t.isdigit():
        return N == int(t)
    raise ValueError(t)


def asian(margin, line: float):
    """A handicap or total that can push or split -> (share won, share of stake returned)"""
    w, v = np.zeros(len(margin)), np.zeros(len(margin))
    parts = [line] if (line * 2) % 1 == 0 else [line - .25, line + .25]
    for p in parts:
        w += (margin + p > 0) / len(parts)
        v += (margin + p == 0) / len(parts)
    return w, v


def total(t: str, N):
    side, v = re.fullmatch(r"(over|under)\s*([\d.]+)", t.strip().lower()).groups()
    return asian(N, -float(v)) if side == "over" else asian(-N, float(v))


def handicap(t: str, H, A):
    """'Home (-0.5)', 'Away +0.75', 'Draw (0:1)'"""
    if m := re.search(r"\((\d+):(\d+)\)", t):
        return result(t.split("(")[0], H + int(m[1]), A + int(m[2]))
    side, v = re.search(r"(home|away)\W*?([+-]?[\d.]+)\)?$", t.strip().lower().replace("(", " ")).groups()
    return asian((H - A) if side == "home" else (A - H), float(v))


def htft(t: str, H, A):
    """'1:0 2:1', '1:0 4+' (that at half-time, then four goals or more in all), '4+ 4+'"""
    x, y = t.split()
    return (h1 + a1 >= 4 if x == "4+" else score(x, h1, a1)) & (H + A >= 4 if y == "4+" else score(y, H, A))


def turn(t: str, x, y, x2=None, y2=None):
    """Who scores first (or last): goals in a half fall in any order, so each side's share of them is its share of the chance"""
    n, k = x + y, t.strip().lower()
    n2 = 0 * n if x2 is None else x2 + y2
    if k == "none":
        return (n + n2 == 0).astype(float)
    me, him = (x, x2) if k == "home" else (y, y2)
    late = 0 if him is None else him / np.maximum(n2, 1)
    return np.where(n > 0, me / np.maximum(n, 1), late).astype(float)


def nth(t: str, s: dict, H, A):
    if s.get("goalnr") != "1":
        raise ValueError(t)                                      # second goal and later: not yet
    return turn(t, h1, a1, h2, a2)


yes = lambda t, x: x if t.strip().lower() == "yes" else ~x
odd = lambda t, N: (N % 2 == 1) if t.strip().lower() == "odd" else (N % 2 == 0)
score = lambda t, H, A: (H == int(t.split(":")[0])) & (A == int(t.split(":")[1]))
both = lambda H, A: (H > 0) & (A > 0)


MULTI = ["1:0", "2:0", "3:0", "4:0", "5:0", "6:0", "2:1", "3:1", "4:1", "3:2", "4:2", "4:3", "5:1"]


def scores(t: str, H, A, top: int = 4):
    k = t.lower().strip()
    if k == "other":                                             # any score past the list, which runs to 4:4 (2:2 in a half)
        return (H > top) | (A > top)
    if k.startswith("other"):                                    # "Other Homewin": a win by a score no other line names
        x, y = (H, A) if "home" in k else (A, H)
        listed = np.zeros(len(H), bool)
        for z in MULTI:
            listed |= score(z, x, y)
        return (x > y) & ~listed
    out = np.zeros(len(H), bool)
    for s in re.findall(r"\d+:\d+", t):
        out |= score(s, H, A)
    return out


def more(t: str, x, y):
    k = t.strip().lower()
    return x > y if k.startswith("1st") else x < y if k.startswith("2nd") else x == y


def two(t: str):
    return [x.strip() for x in t.split("&")]


def spec(s: str | None) -> dict:
    return dict(x.split("=", 1) for x in (s or "").split("|") if "=" in x)


# ------------------------------------------------------------------ the rules, by the sites' own market number
def _goals() -> dict:
    H, A = HALF["m"]
    T, T1, T2 = H + A, h1 + a1, h2 + a2
    L = lambda s: float(s["total"])
    r: dict = {}
    # the same idea asked of the match, the first half and the second half
    for part, ids in {"m": dict(x12=1, dc=10, dnb=11, ou=18, ah=16, eh=14, cs=45, oe=26, bt=29, hcs=31, acs=32, hou=19, aou=20, hoe=27, aoe=28, ex=21, mg=548, xb=35, xt=37, db=546, dt=547),
                      "1": dict(x12=60, dc=63, dnb=64, ou=68, ah=66, eh=65, cs=81, oe=74, bt=75, hcs=76, acs=77, hou=69, aou=70, hoe=900032, aoe=900031, ex=71, mg=552, xb=78, xt=79, db=542, dt=900042),
                      "2": dict(x12=83, dc=85, dnb=86, ou=90, ah=88, eh=87, cs=98, oe=94, bt=95, hcs=96, acs=97, hou=91, aou=92, hoe=900029, aoe=900030, ex=93, mg=553, xb=543, xt=544, db=545, dt=900043)}.items():
        h, a = HALF[part]
        n = h + a
        f = dict(x12=lambda t, s, h=h, a=a: result(t, h, a), dc=lambda t, s, h=h, a=a: result(t, h, a),
                 dnb=lambda t, s, h=h, a=a: (result(t, h, a), h == a), ou=lambda t, s, n=n: total(t, n),
                 ah=lambda t, s, h=h, a=a: handicap(t, h, a), eh=lambda t, s, h=h, a=a: handicap(t, h, a), cs=lambda t, s, h=h, a=a, top=4 if part == "m" else 2: scores(t, h, a, top),
                 oe=lambda t, s, n=n: odd(t, n), bt=lambda t, s, h=h, a=a: yes(t, both(h, a)), hcs=lambda t, s, a=a: yes(t, a == 0), acs=lambda t, s, h=h: yes(t, h == 0),
                 hou=lambda t, s, h=h: total(t, h), aou=lambda t, s, a=a: total(t, a), hoe=lambda t, s, h=h: odd(t, h), aoe=lambda t, s, a=a: odd(t, a),
                 ex=lambda t, s, n=n: amount(t, n), mg=lambda t, s, n=n: n == 0 if "no" in t.lower() else amount(t, n),
                 xb=lambda t, s, h=h, a=a: result(two(t)[0], h, a) & yes(two(t)[1], both(h, a)),
                 xt=lambda t, s, h=h, a=a, n=n: result(two(t)[0], h, a) & amount(two(t)[1], n))
        f["db"], f["dt"] = f["xb"], f["xt"]
        r |= {i: f[k] for k, i in ids.items()}
    ht = lambda t: result(t.split("/")[0], h1, a1) & result(t.split("/")[1], H, A)
    r |= {
        12: lambda t, s: (result(t, H, A), H > A), 13: lambda t, s: (result(t, H, A), H < A), 41: lambda t, s: scores(t, H, A), 551: lambda t, s: result(t, H, A) if "draw" in t.lower() else scores(t, H, A),
        15: lambda t, s: H == A if t.lower() == "draw" else amount(t.split(" by ")[1], np.where(result(t, H, A), abs(H - A), -1)),
        23: lambda t, s: amount(t, H), 24: lambda t, s: amount(t, A), 25: lambda t, s: amount(t, T), 549: lambda t, s: H == 0 if "no" in t.lower() else amount(t, H), 550: lambda t, s: A == 0 if "no" in t.lower() else amount(t, A),
        450001: lambda t, s: amount(t, T), 450002: lambda t, s: amount(t, H), 450003: lambda t, s: amount(t, A), 810001: lambda t, s: amount(t, T1),
        450004: lambda t, s: ~amount(t, T), 450005: lambda t, s: ~amount(t, H), 450006: lambda t, s: ~amount(t, A), 810002: lambda t, s: ~amount(t, T1),
        30: lambda t, s: {"none": T == 0, "only home": (H > 0) & (A == 0), "only away": (A > 0) & (H == 0), "both teams": both(H, A)}[t.lower()],
        33: lambda t, s: yes(t, (H > A) & (A == 0)), 34: lambda t, s: yes(t, (A > H) & (H == 0)), 36: lambda t, s: amount(two(t)[0], T) & yes(two(t)[1], both(H, A)),
        900036: lambda t, s: yes(t, (h1 > a1) & (a1 == 0)), 900037: lambda t, s: yes(t, (a1 > h1) & (h1 == 0)), 900038: lambda t, s: yes(t, (h2 > a2) & (a2 == 0)), 900052: lambda t, s: yes(t, (a2 > h2) & (h2 == 0)),
        46: lambda t, s: htft(t, H, A), 47: lambda t, s: ht(t), 818: lambda t, s: ht(two(t)[0]) & amount(two(t)[1], T), 819: lambda t, s: ht(two(t)[0]) & amount(two(t)[1], T1),
        820: lambda t, s: ht(two(t)[0]) & amount(two(t)[1], T), 1179: lambda t, s: result(t, h1, a1) | result(t, H, A),
        48: lambda t, s: yes(t, (h1 > a1) & (h2 > a2)), 49: lambda t, s: yes(t, (h1 < a1) & (h2 < a2)), 50: lambda t, s: yes(t, (h1 > a1) | (h2 > a2)), 51: lambda t, s: yes(t, (h1 < a1) | (h2 < a2)),
        52: lambda t, s: more(t, T1, T2), 53: lambda t, s: more(t, h1, h2), 54: lambda t, s: more(t, a1, a2), 55: lambda t, s: yes(t.split("/")[0], both(h1, a1)) & yes(t.split("/")[1], both(h2, a2)),
        56: lambda t, s: yes(t, (h1 > 0) & (h2 > 0)), 57: lambda t, s: yes(t, (a1 > 0) & (a2 > 0)), 58: lambda t, s: yes(t, (T1 > L(s)) & (T2 > L(s))), 59: lambda t, s: yes(t, (T1 < L(s)) & (T2 < L(s))),
        540: lambda t, s: result(two(t)[0], H, A) & yes(two(t)[1], both(h1, a1)), 541: lambda t, s: result(two(t)[0], H, A) & yes(two(t)[1], both(h2, a2)),
        854: lambda t, s: yes(t, (H > A) | (T > L(s))), 855: lambda t, s: yes(t, (H > A) | (T < L(s))), 856: lambda t, s: yes(t, (H == A) | (T > L(s))), 857: lambda t, s: yes(t, (H == A) | (T < L(s))),
        858: lambda t, s: yes(t, (H < A) | (T > L(s))), 859: lambda t, s: yes(t, (H < A) | (T < L(s))), 860: lambda t, s: yes(t, (H > A) | both(H, A)), 861: lambda t, s: yes(t, (H == A) | both(H, A)),
        862: lambda t, s: yes(t, (H < A) | both(H, A)), 863: lambda t, s: yes(t, (H > A) | ~both(H, A)), 864: lambda t, s: yes(t, (H == A) | ~both(H, A)), 865: lambda t, s: yes(t, (H < A) | ~both(H, A)),
        900041: lambda t, s: yes(t, both(H, A) & (H != A)), 900027: lambda t, s: yes(t, both(h1, a1) & both(h2, a2)), 900984: lambda t, s: yes(t, (T1 > 0) & (T2 > 0)), 60000: lambda t, s: yes(t, (H > 1) & (A > 1)),
        8: lambda t, s: nth(t, s, H, A), 9: lambda t, s: turn(t, h2, a2, h1, a1), 62: lambda t, s: turn(t, h1, a1) if s["goalnr"] == "1" else nth(t, {}, h1, a1),
        60045: lambda t, s: yes(t, np.maximum(H, A) > L(s)), 800833: lambda t, s: yes(t, both(H, A) | (T > 2.5)),
    }
    return r


def _counts() -> dict:
    r: dict = {}
    for k, ids in {"corners": dict(x=162, ou=166, h=900300, a=900301, hc=165, rng=169, hr=170, ar=171, oe=172), "cards": dict(x=136, ou=139, h=900304, a=900305, hc=900312, rng=142, hr=143, ar=144, plus=800063),
                   "shots": dict(x=900320, ou=900394, h=900552, a=900553), "sot": dict(x=900318, ou=900393, h=900546, a=900547), "fouls": dict(x=900539, ou=900342, h=900544, a=900545),
                   "corners1": dict(x=173, ou=177, h=900302, a=900303, hc=176, rng=182, hr=180, ar=181, oe=183), "cards1": dict(x=149, ou=152, h=900306, a=900307, rng=155, hr=156, ar=157, plus=800064)}.items():
        h, a = GRID[k]
        f = dict(x=lambda t, s, h=h, a=a: result(t, h, a), ou=lambda t, s, h=h, a=a: total(t, h + a), h=lambda t, s, h=h: total(t, h), a=lambda t, s, a=a: total(t, a),
                 hc=lambda t, s, h=h, a=a: handicap(t, h, a), rng=lambda t, s, h=h, a=a: amount(t, h + a), hr=lambda t, s, h=h: amount(t, h), ar=lambda t, s, a=a: amount(t, a),
                 oe=lambda t, s, h=h, a=a: odd(t, h + a), plus=lambda t, s, h=h, a=a: amount(t, h + a))
        r |= {i: (k, f[n]) for n, i in ids.items()}
    return r


GOALS, COUNTS = _goals(), _counts()


@lru_cache(maxsize=None)
def meaning(market: str, specifier: str, outcome: str):
    """-> (picture, share won in each cell, share of the stake returned in each cell), or None: not understood yet."""
    try:
        i = int(market)
        pic, f = ("goals", GOALS[i]) if i in GOALS else COUNTS[i]
        x = f(outcome, spec(specifier))
        w, v = x if isinstance(x, tuple) else (x, np.zeros(len(x)))
        return pic, np.asarray(w, "float64"), np.asarray(v, "float64")
    except (KeyError, ValueError, AttributeError, IndexError):
        return None


# ------------------------------------------------------------------ reading the sites
def events(site: str = "Football.com", pages: int = 12) -> list[dict]:
    out = []
    for p in range(1, pages + 1):
        b = get(f"{SITES[site]}/pcUpcomingEvents?sportId=sr%3Asport%3A1&marketId=1&pageSize=100&pageNum={p}")
        t = ((json.loads(b) if b else {}).get("data") or {}).get("tournaments") or []
        if not t:
            break
        out += [{"id": e["eventId"], "home": e["homeTeamName"], "away": e["awayTeamName"], "ms": e["estimateStartTime"], "n": e.get("totalMarketSize") or 0,
                 "league": f"{x['categoryName']} / {x['name']}", "path": address(x["categoryName"], x["name"], e["homeTeamName"], e["awayTeamName"], e["eventId"])} for x in t for e in x["events"]]
        time.sleep(.5)
    return out


def address(country: str, league: str, home: str, away: str, i: str) -> str:
    """Where the match lives on the site, so a phone can open it."""
    return "/".join(re.sub(r"[\s/]+", "_", z.strip()) for z in (country, league, f"{home} vs {away}")) + "/" + i


def prices(ids: set, site: str = "Football.com", pages: int = 14) -> dict:
    """What our statements cost right now in these matches, a hundred matches to a request -> {match: {(market, line, pick): price, path: where it is}}"""
    from .choose import SITE
    out, want = {}, set(SITE.values())
    markets = "%2C".join(sorted({k[0] for k in want}, key=int))
    for p in range(1, pages + 1):
        b = get(f"{SITES[site]}/pcUpcomingEvents?sportId=sr%3Asport%3A1&marketId={markets}&pageSize=100&pageNum={p}")
        t = ((json.loads(b) if b else {}).get("data") or {}).get("tournaments") or []
        for x, e in ((x, e) for x in t for e in x["events"] if e["eventId"] in ids):
            out[e["eventId"]] = {k: float(o["odds"]) for m in e.get("markets") or [] for o in m.get("outcomes") or [] if str(o.get("isActive")) == "1"
                                 and (k := (str(m["id"]), m.get("specifier") or "", o["desc"].replace(e["homeTeamName"], "Home").replace(e["awayTeamName"], "Away"))) in want}
            out[e["eventId"]]["path"] = address(x["categoryName"], x["name"], e["homeTeamName"], e["awayTeamName"], e["eventId"])
        if not t or len(out) == len(ids):
            break
        time.sleep(.5)
    return out


SEEN: dict = {}                                                # every answer read today, and its number on the site: a booking code needs it (codes.py)


def event(eid: str, site: str = "Football.com") -> list[dict]:
    """Every market of one match."""
    b = get(f"{SITES[site]}/event?eventId={eid.replace(':', '%3A')}&productId=3")
    d = (json.loads(b) if b else {}).get("data") or {}
    time.sleep(.5)                                              # a slow, polite reader
    for m in d.get("markets") or []:
        for o in m.get("outcomes") or []:
            o["desc"] = o["desc"].replace(d["homeTeamName"], "Home").replace(d["awayTeamName"], "Away")
            SEEN[str(m["id"]), m.get("specifier") or "", o["desc"]] = str(o.get("id") or "")
    return d.get("markets") or []


def plain(name: str) -> set:
    import unicodedata
    t = unicodedata.normalize("NFKD", name.replace("ø", "o").replace("Ø", "O")).encode("ascii", "ignore").decode().lower()
    return {w for w in re.split(r"[^a-z0-9]+", t) if len(w) > 1} - {"fc", "sc", "cf", "ac", "afc", "fk", "sv", "club", "de", "the", "united", "city"}


def alike(a: str, b: str) -> float:
    x, y = plain(a) or {a.lower()}, plain(b) or {b.lower()}
    hit = sum(any(p == q or (min(len(p), len(q)) >= 3 and (p.startswith(q) or q.startswith(p))) for q in y) for p in x)
    return hit / min(len(x), len(y))


def offers(fx: list[dict]) -> None:
    """Find each fixture on the site by kickoff time and names, and note every market it offers that we can work out:
    r["site"] = {(market, line, pick): (price, the bookmaker's own chance before its cut)}. Its chances also replace the
    price we'd otherwise judge by, because they carry no margin to guess away."""
    if not fx:
        return
    ev, cat = events(), json.loads(CATALOGUE.read_text())["markets"] if CATALOGUE.exists() else {}
    for r in fx:
        ko = r["ko"].timestamp() * 1000
        near = [(alike(r["show_h"], e["home"]) + alike(r["show_a"], e["away"]), min(alike(r["show_h"], e["home"]), alike(r["show_a"], e["away"])), e) for e in ev if abs(e["ms"] - ko) <= 20 * 60e3]
        sure = sorted((z for z in near if z[1] >= .5), key=lambda z: -z[0])
        # "Wolves" for Wolverhampton Wanderers: a club plays once at a time, so one side by its full name at the same minute is enough
        half = [z for z in near if max(plain(r["show_h"]) == plain(z[2]["home"]), plain(r["show_a"]) == plain(z[2]["away"]))]
        near = sure or (half if len(half) == 1 else [])
        if not near or (len(near) > 1 and near[0][0] == near[1][0]):
            continue
        r["site_id"], r["site"], r["site_path"] = near[0][2]["id"], {}, near[0][2]["path"]
        ms = event(near[0][2]["id"])
        r["rows"] = ms
        learn_names(cat, ms, "Football.com")                    # a market we have never seen joins the catalogue
        for m in ms:
            for o in m.get("outcomes") or []:
                k, c = (str(m["id"]), m.get("specifier") or "", o["desc"]), float(o.get("probability") or 0)
                if 0 < c < 1 and str(o.get("isActive")) == "1" and meaning(*k):
                    r["site"][k] = (float(o["odds"]), round(c, 4))
        q = lambda *k: (r["site"].get(k) or (0, 0))[1]
        w = [q("1", "", x) for x in ("Home", "Draw", "Away")]
        if all(w) and abs(sum(w) - 1) < .02:
            r["o1"], r["ox"], r["o2"] = (round(1 / x, 4) for x in w)
            u = [q("18", "total=2.5", x) for x in ("Over 2.5", "Under 2.5")]
            if all(u):
                r["oo"], r["ou"] = (round(1 / x, 4) for x in u)
    save(cat)


def catalogue(matches: int = 90) -> dict:
    """Every market seen on both sites, added to what we already hold: its name, its rule in the site's words, its picks."""
    cat = json.loads(CATALOGUE.read_text())["markets"] if CATALOGUE.exists() else {}
    for site in SITES:
        ev, seen, take = sorted(events(site), key=lambda e: -e["n"]), {}, []
        for e in ev:                                            # the fullest matches, and every league at least once
            if len(take) < matches // 2 or not seen.get(e["league"]):
                take.append(e); seen[e["league"]] = 1
        for e in take[:matches]:
            learn_names(cat, event(e["id"], site), site)
        print(site, len(ev), "matches listed,", min(len(take), matches), "read")
    return save(cat)


def learn_names(cat: dict, markets: list[dict], site: str) -> None:
    for m in markets:
        c = cat.setdefault(str(m["id"]), {"name": m.get("name") or m.get("desc"), "group": m.get("group"), "rule": "", "sites": [], "lines": [], "picks": []})
        c["rule"] = c["rule"] or (m.get("marketGuide") or "").strip()
        c["sites"] = sorted({*c["sites"], site})
        if (m.get("specifier") or "") and len(c["lines"]) < 40 and m["specifier"] not in c["lines"] and c["group"] != "Players":
            c["lines"].append(m["specifier"])
        for o in m.get("outcomes") or []:
            if len(c["picks"]) < 12 and o["desc"] not in c["picks"] and c["group"] != "Players" and str(m["id"]) not in ("820001", "820002", "800262", "800287"):
                c["picks"].append(o["desc"])


def save(cat: dict) -> dict:
    for i, c in cat.items():
        c["worked_out"] = int(i) in GOALS or int(i) in COUNTS
    CATALOGUE.write_text(json.dumps({"count": len(cat), "worked_out": sum(c["worked_out"] for c in cat.values()), "markets": dict(sorted(cat.items(), key=lambda z: int(z[0])))}, indent=0, ensure_ascii=False))
    return cat


if __name__ == "__main__":
    catalogue()
    d = json.loads(CATALOGUE.read_text())
    print(d["count"], "markets,", d["worked_out"], "worked out")
    print(*TROUBLE[:10], sep="\n", file=sys.stderr)
