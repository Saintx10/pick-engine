"""EVERY MARKET: once the brain has its picture of a match, it can answer every question the sites ask about it, not only the one it picked.

  the score     the one the picture holds most likely among those in which the pick lands: a pick and a score never say two different things.
  the markets   for each market on sale, the answer that agrees with that score and is likeliest, at a price worth having.
  the players   for each player on sale, the line he will most likely reach (brain/players.py).

These are answers, not picks: no market here has had to earn its place in an exam, and the app says so by keeping them apart. They are kept beside the day's picks in
public/more/<day>.json, each under a short name (x0, x1...; p0, p1... for players; "s", the exact score), so a slip can carry them and they are marked like everything else.
"""
from __future__ import annotations

import itertools
import json
import re
from functools import lru_cache

import numpy as np

from . import markets as K
from .collect import ROOT

MORE, FLOOR = ROOT / "public" / "more", 1.10


# ------------------------------------------------------------------ the pictures, as lists of scores with a chance each
def sheets(sport: str, pic: dict, i: int) -> dict:
    """The picture of game i -> {part: (home, away, chance)}, averaged over the minds"""
    from .sense import PARTS
    out = {}
    for p, (kind, top, _) in PARTS[sport].items():
        if kind == "sum":
            M, T = top; H, A, at = _whole(M, T); pm, pt = pic[p][0][:, i].exp().mean(0).numpy(), pic[p][1][:, i].exp().mean(0).numpy(); P = pm[at[0]] * pt[at[1]]
        else:
            H, A = (x.ravel() for x in np.meshgrid(range(top), range(top), indexing="ij")); P = pic[p][:, i].exp().mean(0).numpy().ravel()
        out[p] = (H, A, P / P.sum())
    if "h1" in out and "h2" in out:                                            # both halves side by side, as many times as it takes to see how they go together
        g = np.random.default_rng(7); a, b = (g.choice(len(out[k][2]), 20000, p=out[k][2]) for k in ("h1", "h2"))
        x = [out["h1"][0][a], out["h1"][1][a], out["h2"][0][b], out["h2"][1][b]]
        out["both"] = (*x, np.full(20000, 1 / 20000)); out["reg"] = (x[0] + x[2], x[1] + x[3], out["both"][4])
    return out


@lru_cache(maxsize=None)
def _whole(M: int, T: int):
    m, t = (x.ravel() for x in np.meshgrid(np.arange(-M, M + 1), np.arange(T + 1), indexing="ij"))
    ok = ((m + t) % 2 == 0) & (np.abs(m) <= t); m, t = m[ok], t[ok]
    return (t + m) // 2, (t - m) // 2, (m + M, t)


# ------------------------------------------------------------------ the other sports' rules, by the sites' own numbers
def _margin(t: str, H, A):
    if " by " not in t:                                                        # "other", a draw or a win by less
        return H == A if t.lower() == "draw" else None
    return K.amount(t.split(" by ")[1], np.where(K.result(t.split(" by ")[0], H, A), np.abs(H - A), -1))


def _two(t: str, H, A):
    x, y = K.two(t); side = K.handicap(x, H, A)[0] == 1 if "(" in x else K.result(x, H, A)
    return side & K.amount(y, H + A)


R = {"x": lambda t, s, H, A: K.result(t, H, A), "dnb": lambda t, s, H, A: (K.result(t, H, A), H == A), "ah": lambda t, s, H, A: K.handicap(t, H, A), "ou": lambda t, s, H, A: K.total(t, H + A), "h": lambda t, s, H, A: K.total(t, H), "a": lambda t, s, H, A: K.total(t, A),
     "oe": lambda t, s, H, A: K.odd(t, H + A), "oh": lambda t, s, H, A: K.odd(t, H), "oa": lambda t, s, H, A: K.odd(t, A), "mg": lambda t, s, H, A: _margin(t, H, A), "any": lambda t, s, H, A: K.amount(t, np.abs(H - A)), "two": lambda t, s, H, A: _two(t, H, A),
     "rng": lambda t, s, H, A: K.amount(t, H + A), "cs": lambda t, s, H, A: K.scores(t, H, A, 6), "btts": lambda t, s, H, A: K.yes(t, K.both(H, A)), "first": lambda t, s, H, A: K.turn(t, H, A),
     "w1": lambda t, s, H, A: K.yes(t, H > 0), "w2": lambda t, s, H, A: K.yes(t, A > 0), "h1x": lambda t, s, H, A: K.yes(t, H == 1), "a1x": lambda t, s, H, A: K.yes(t, A == 1), "is": lambda t, s, H, A: K.yes(t, K.score(s["score"], H, A)),
     "set": lambda t, s, H, A: K.result(t, H, A) & K.scores(t.replace("-", ":"), np.maximum(H, A), np.minimum(H, A), 9)}
B = {47: lambda t, s, h, a, x, y: K.result(t.split("/")[0], h, a) & K.result(t.split("/")[1], h + x, a + y), 48: lambda t, s, h, a, x, y: K.yes(t, (h > a) & (x > y)), 49: lambda t, s, h, a, x, y: K.yes(t, (h < a) & (x < y)),
     52: lambda t, s, h, a, x, y: K.more(t, h + a, x + y), 1197: lambda t, s, h, a, x, y: K.yes(t, ((h > a) & (x > y)) | ((h < a) & (x < y))),
     1201: lambda t, s, h, a, x, y: {"home": (h > a) & (x > y), "away": (h < a) & (x < y)}.get(t.lower(), ~(((h > a) & (x > y)) | ((h < a) & (x < y))))}
_ball = {219: ("full", "x"), 223: ("full", "ah"), 225: ("full", "ou"), 227: ("full", "h"), 228: ("full", "a"), 229: ("full", "oe"), 290: ("full", "mg"), 849: ("full", "any"), 292: ("full", "two"), 1173: ("full", "two"), 1174: ("full", "two"), 298: ("full", "rng"), 616: ("full", "oh"), 617: ("full", "oa"),
         1: ("reg", "x"), 11: ("reg", "dnb"), 18: ("reg", "ou"), 14: ("reg", "ah"), 37: ("reg", "two"),
         60: ("h1", "x"), 64: ("h1", "dnb"), 66: ("h1", "ah"), 68: ("h1", "ou"), 69: ("h1", "h"), 70: ("h1", "a"), 74: ("h1", "oe"), 1177: ("h1", "two"), 1178: ("h1", "two"), 618: ("h1", "oh"), 619: ("h1", "oa"),
         83: ("h2", "x"), 86: ("h2", "dnb"), 88: ("h2", "ah"), 90: ("h2", "ou"), 94: ("h2", "oe"),
         235: ("q1", "x"), 236: ("q1", "ou"), 303: ("q1", "ah"), 302: ("q1", "dnb"), 304: ("q1", "oe"), 301: ("q1", "mg"), 756: ("q1", "h"), 757: ("q1", "a"), 1175: ("q1", "two"), 1176: ("q1", "two"), **{i: ("both", i) for i in B}}
RULES = {"basketball": _ball, "gridiron": _ball,
         "hockey": {406: ("full", "x"), 410: ("full", "ah"), 412: ("full", "ou"), 1: ("reg", "x"), 10: ("reg", "x"), 11: ("reg", "dnb"), 14: ("reg", "ah"), 16: ("reg", "ah"), 18: ("reg", "ou"), 19: ("reg", "h"), 20: ("reg", "a"), 26: ("reg", "oe"), 29: ("reg", "btts"), 37: ("reg", "two"), 199: ("reg", "cs"), 8: ("reg", "first"),
                    443: ("p1", "x"), 446: ("p1", "ou"), 462: ("p1", "oe"), 444: ("p1", "first")},
         "tennis": {186: ("sets", "x"), 188: ("sets", "ah"), 314: ("sets", "ou"), 192: ("sets", "w1"), 193: ("sets", "w2"), 196: ("sets", "rng"), 199: ("sets", "cs"), 850: ("sets", "h1x"), 851: ("sets", "a1x"), 1211: ("sets", "is"),
                    187: ("games", "ah"), 189: ("games", "ou"), 190: ("games", "h"), 191: ("games", "a"), 198: ("games", "oe"), 202: ("set1", "x"), 203: ("set1", "ah"), 204: ("set1", "ou"), 207: ("set1", "cs"), 1056: ("set1", "two"), 1209: ("set1", "set")},
         "rugby": {1: ("full", "x"), 10: ("full", "x"), 11: ("full", "dnb"), 14: ("full", "ah"), 16: ("full", "ah"), 18: ("full", "ou"), 19: ("full", "h"), 20: ("full", "a"), 26: ("full", "oe")}}


def meaning(sport: str, key: tuple):
    """-> (part, how to read it off that part's scores: (share won, share returned)), or None: not understood"""
    try:
        s = K.spec(key[1]); part, f = RULES[sport][int(key[0])]
        if any(s.get(q, "1") != "1" for q in ("quarternr", "periodnr", "setnr", "goalnr")):
            return None
        def read(*x):
            w = (B[f] if part == "both" else R[f])(key[2], s, *x)
            f_ = lambda z: np.broadcast_to(np.asarray(z, float), len(x[0])); return (f_(w[0]), f_(w[1])) if isinstance(w, tuple) else (f_(w), np.zeros(len(x[0])))
        read(*[np.array([1.])] * (4 if part == "both" else 2)); return part, read            # tried once: a word it can't read is a market it leaves alone
    except (KeyError, ValueError, AttributeError, IndexError):
        return None


# ------------------------------------------------------------------ the score
def nearest(sheet: tuple, mask: np.ndarray | None) -> tuple:
    """Big scores: the middle of what it sees, among the scores in which the pick lands"""
    H, A, P = sheet; q = P if mask is None or not (P * (mask > .5)).sum() else P * (mask > .5)
    q = q / q.sum(); m, t = float(q @ (H - A)), float(q @ (H + A)); d = np.where(q > 0, np.abs(H - A - m) + .5 * np.abs(H + A - t) + 9 * (H == A), 1e9)
    k = int(d.argmin()); return int(H[k]), int(A[k])


def one_way(q: np.ndarray, H, A) -> np.ndarray:
    """First who wins, or nobody; the score comes after. Otherwise a favourite would be told to draw, only because a win can come in so many scores"""
    return q * max((H > A, H < A, H == A), key=lambda w: float(q @ w))


def likeliest(sheet: tuple, mask: np.ndarray | None) -> tuple:
    H, A, P = sheet; q = one_way(P if mask is None or not (P * (mask > .5)).sum() else P * (mask > .5), H, A)
    k = int(q.argmax()); return int(H[k]), int(A[k])


@lru_cache(maxsize=None)
def _tennis(best: int):
    """Every way a match can go, set by set: (sets of each, games of each, the first set, the sets themselves)"""
    one = [(6, x) for x in range(5)] + [(7, 5), (7, 6)]; ends = one + [(b, a) for a, b in one]; need, out = best // 2 + 1, []
    for n in range(need, best + 1):
        for w in itertools.product((0, 1), repeat=n - 1):
            for last in (0, 1):
                z = (*w, last)
                if z.count(last) == need and z.count(1 - last) < need:
                    out += [tuple(c) for c in itertools.product(*[(one if q == 0 else ends[7:]) for q in z])] if n < 5 else [tuple(c) for c in itertools.product(*[([(6, 3), (6, 4), (7, 5), (7, 6)] if q == 0 else [(3, 6), (4, 6), (5, 7), (6, 7)]) for q in z])]
    arr = lambda f: np.array([f(c) for c in out])
    return arr(lambda c: sum(a > b for a, b in c)), arr(lambda c: sum(a < b for a, b in c)), arr(lambda c: sum(a for a, _ in c)), arr(lambda c: sum(b for _, b in c)), arr(lambda c: c[0][0]), arr(lambda c: c[0][1]), out


def score(sport: str, sh: dict, pick: tuple, bo: int = 3) -> dict:
    """{"full": [home, away], and what else belongs to it}. `pick`: the market, line and word of the pick"""
    m = meaning(sport, pick); part, land = (m[0], m[1](*sh[m[0]][:-1])[0]) if m and m[0] in sh else (None, None); on = lambda p: land if part == p else None
    if sport == "tennis":
        X = _tennis(bo or 3); at = lambda p, h, a: sh[p][2].reshape(int(np.sqrt(len(sh[p][2]))), -1)[h, a]
        q = at("sets", X[0], X[1]) * at("games", X[2], X[3]) * at("set1", X[4], X[5])
        if m:
            w = m[1](*{"sets": X[:2], "games": X[2:4], "set1": X[4:6]}[part])[0] > .5; q = q * w if (q * w).sum() else q
        w = q @ (X[0] > X[1]) > q @ (X[0] < X[1]); q = q * ((X[0] > X[1]) == w); k = int(q.argmax())
        return {"full": [int(X[0][k]), int(X[1][k])], "sets": [list(z) for z in X[6][k]]}
    if sport == "hockey":
        r = likeliest(sh["reg"], on("reg")); f = r
        if part == "full" or r[0] == r[1]:
            f = likeliest(sh["full"], on("full")) if part == "full" else r
            if f[0] == f[1]:
                H, A, P = sh["full"]; f = (f[0] + 1, f[1]) if P[H > A].sum() > P[H < A].sum() else (f[0], f[1] + 1)
        p = likeliest(sh["p1"], on("p1")) if part == "p1" else None
        if p and (p[0] > f[0] or p[1] > f[1]):
            f = (max(f[0], p[0]) + (1 if max(f[0], p[0]) == max(f[1], p[1]) else 0), max(f[1], p[1]))
        return {"full": list(f), **({"part": ["first period", *p]} if p else {}), **({"ot": 1} if part != "full" and r[0] == r[1] else {})}
    near = nearest(sh["full"], on("full") if part != "reg" else None)
    if part in ("h1", "q1"):
        p = nearest(sh[part], land); return {"full": list(near), "part": ["half-time" if part == "h1" else "first quarter", *p]}
    if part == "h2":                                                           # the second half is what is left of the match
        p = nearest(sh["h2"], land); a = nearest(sh["h1"], None); return {"full": [p[0] + a[0], p[1] + a[1]], "part": ["half-time", *a]}
    return {"full": list(near)}


def football_score(P: np.ndarray, pick: tuple) -> dict:
    x = K.meaning(*pick); q = P * (x[1] > .5) if x and x[0] == "goals" and (P * (x[1] > .5)).sum() else P
    q = one_way(q, K.h1 + K.h2, K.a1 + K.a2); fs = np.bincount((K.h1 + K.h2) * 20 + K.a1 + K.a2, q, 400); t = int(fs.argmax()); H, A = t // 20, t % 20; k = int(np.where((K.h1 + K.h2 == H) & (K.a1 + K.a2 == A), q, -1).argmax())
    return {"full": [H, A], "part": ["half-time", int(K.h1[k]), int(K.a1[k])], "cell": k}


# ------------------------------------------------------------------ the answers
SHY = {"820001", "820002", "900053", "60100", "60101", "60110", "60180", "60181", "60182", "60200", "60210", "80225", "80068"}      # the same questions again under another name


def tidy(name: str, h: str, a: str) -> str:
    name = re.sub(r"^HT/FT\b", "Half-time and full time", name or "", flags=re.I); name = re.sub(r"\b1x2\b|(?<!Handicap )\b3 Way\b|\bDNB\b|Over/Under|\bO/U\b| ?& ?|\bGG/NG\b|\bDC\b|^HT\b|tot max cons|win marg\b|Half ?time/full ?time", lambda m: {"1x2": "Result", "3 way": "Result", "dnb": "Draw no bet", "over/under": "Total", "o/u": "total", "tot max cons": "most in a row,", "gg/ng": "Both teams to score", "dc": "Double chance", "ht": "1st half -", "win marg": "winning margin"}.get(m[0].lower(), " and " if "&" in m[0] else "Half-time and full time"), name or "", flags=re.I)
    n = re.sub(r"competitor ?1('s)?|\bHome Team\b|\bHome\b", h, re.sub(r"competitor ?2('s)?|\bAway Team\b|\bAway\b", a, name or "", flags=re.I), flags=re.I)
    n = re.sub(r"\s*\((incl|including)\.? ?(OT|overtime)[^)]*\)|\s*\(OT and P\)|\s*\(?[23] ?-?way\)?$", "", n, flags=re.I); n = re.sub(r"(?<=Handicap) 2$", "", n, flags=re.I)
    return re.sub(r"\bx?th (goal|quarter|period|set|corner|booking)\b", r"1st \1", n, flags=re.I).strip()


def worded(pick: str, h: str, a: str) -> str:
    return re.sub(r"\bAway\b", a, re.sub(r"\bHome\b", h, pick)).replace(" & ", " and ")


def answers(sale: dict, chance, fits, cat: dict, names: tuple) -> list[dict]:
    """`sale`: (market, line, word) -> price. `chance`: how likely the brain finds it, or None. `fits`: does it agree with the score?"""
    by, all_, top = {}, {}, {}
    for k in sale:
        if k[0] not in SHY and (c := chance(k)) is not None:
            all_[k] = (bool(fits(k)), c); top[k[:2]] = max(top.get(k[:2], (False, 0)), all_[k])
    for k, v in all_.items():                                                # what it answers to each question, and only if that pays: never the other side of it because the price is nicer
        price = sale[k]; best = by.get(k[0])
        if price < FLOOR or v < top[k[:2]]:
            continue
        if best is None or v > best[0]:
            by[k[0]] = (v, k, price)
    out = []
    for i, ((ok, c), k, price) in by.items():
        if ok and c > .05:
            m = cat.get(i) or {}
            out.append({"key": list(k), "g": m.get("group") or "Main", "n": tidy(m.get("name") or "", *names), "say": worded(k[2], *names), "odds": round(price, 2), "c": round(float(c), 3)})
    return sorted(out, key=lambda x: -x["c"])


def brave(l: list[dict], most: int = 3) -> list[int]:
    """The boldest answers that still belong to the same story: long prices, likeliest first, one of a kind"""
    out = [i for i, x in enumerate(l) if 2.2 <= x["odds"] <= 15 and not re.fullmatch(r"[\d+\-]+", x["say"]) and (" and " in x["say"] or "/" in x["say"] or " by " in x["say"] or re.search("half|margin|combo|&", x["n"], re.I))]
    return out[:most]


def safely(make, trouble: list) -> dict:
    """The extras are never worth losing a pick for"""
    try:
        return make()
    except Exception as e:
        trouble.append(f"beside the picks: {type(e).__name__} {e}"); return {"score": {"full": []}, "m": [], "brave": []}


# ------------------------------------------------------------------ kept, marked
def read(day: str) -> dict:
    p = MORE / f"{day}.json"
    return json.loads(p.read_text()) if p.exists() else {}


def write(day: str, d: dict) -> None:
    MORE.mkdir(parents=True, exist_ok=True); (MORE / f"{day}.json").write_text(json.dumps(d, separators=(",", ":"), ensure_ascii=False))
    for p in sorted(MORE.glob("20*.json"))[:-32]:                              # a month is enough: every result is in the claims by then
        p.unlink()


def numbered(x: dict) -> dict:
    """The answer's own number on the site, for a booking code (codes.py)"""
    for _, q in everything(x):
        if o := K.SEEN.get(tuple(q["key"])):
            q["o"] = o
    return x


def keep(day: str, new: dict) -> None:
    if new:
        new, was = {i: numbered(x) for i, x in new.items()}, read(day)
        lean = lambda l: [{k: v for k, v in x.items() if k != "c"} for x in l]
        write(day, {**was, **{i: {**x, "m": lean(x["m"]), **({"p": lean(x["p"])} if x.get("p") else {})} | was.get(i, {}) for i, x in new.items()}})      # what was said first stays


def everything(x: dict):
    """Each answer with its short name"""
    if x.get("s"):
        yield "s", x["s"]
    yield from ((f"x{i}", q) for i, q in enumerate(x.get("m") or []))
    yield from ((f"p{i}", q) for i, q in enumerate(x.get("p") or []))
    yield from ((f"b{i}", q) for i, q in enumerate(x.get("b") or []))                # brain/boom.py


def mark(sport: str, x: dict, sheet: dict) -> int:
    """What came true. `sheet`: part -> the real score, as lists of one (football: picture -> which of its cells it was)"""
    n, tell = 0, lambda w, v: "void" if v == 1 else "won" if w > .5 else "lost"
    for i, q in everything(x):
        if q.get("r") or i[0] == "p":
            continue
        if sport == "football":
            z = K.meaning(*q["key"]); k = sheet.get(z[0]) if z else None
            if k is not None and z[1][k] in (0, 1) or k is not None and z[2][k] == 1:
                q["r"] = tell(z[1][k], z[2][k])
        elif (z := meaning(sport, tuple(q["key"]))) and z[0] in sheet and not np.isnan(np.array(sheet[z[0]], float)).any():
            w, v = z[1](*sheet[z[0]]); q["r"] = tell(w[0], v[0])
        n += bool(q.get("r"))
    return n


def parts(sport: str, s: dict) -> dict:
    """The real score of every part (sense.scores, one game) as `mark` wants it"""
    out = {k: (v[:, 0], v[:, 1]) for k, v in s.items()}
    if "h1" in out and "h2" in out:
        out["both"] = (*out["h1"], *out["h2"]); out["reg"] = tuple(a + b for a, b in zip(out["h1"], out["h2"]))
    return out


def players_done(day: str, over: dict) -> int:
    """The players' lines of matches that are over. over: match -> (sport, slug, hours since it began)"""
    from .players import got
    d, n = read(day), 0
    for i, (sport, slug, hours) in over.items():
        for _, q in everything(d.get(i) or {}):                                # never counted by anyone: the stake comes back
            if hours > 30 and not q.get("r") and "who" not in q:
                q["r"] = "void"; n += 1
        l = [q for q in (d.get(i) or {}).get("p") or [] if not q.get("r")]
        if l and ((r := got(sport, slug, i)) or hours > 30):
            for q in l:
                v = (r or {}).get(q["who"]); q["r"] = "void" if v is None else "won" if (v.get(q["k"], 0) >= q["line"]) == q["up"] else "lost"; n += 1
    if n:
        write(day, d)
    return n


def reprice(day: str, near: list[tuple]) -> int:
    """near: (match, its number on the site), the next to start first"""
    from . import boom
    d, n = read(day), 0
    for i, site in near:
        if i not in d or not (rows := K.event(site)):
            continue
        now = boom.prices(rows); boom.again(d[i].get("b") or [], now); boom.fair(d[i], now)
        for _, q in everything(d[i]):
            q["odds"] = round(now.get(tuple(q["key"]), (q["odds"],))[0], 2)
        numbered(d[i]); n += 1
    if n:
        write(day, d)
    return n
