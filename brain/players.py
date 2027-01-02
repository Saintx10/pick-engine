"""THE PLAYERS: how many points, shots, yards or goals each one is about to have.

For every player it holds his games, in order. A small mind per sport looks at how he has been doing lately, over a season and over all it knows, how long he is
on the field, whom he plays against and where, and learned by itself what of that matters: it gives each number a whole range of what may happen. From it every
line the sites sell on him can be read. A line it says will land more often than not is an answer; how often such answers really landed is counted in an exam
it never saw (store/players/exam.json).

    python -m brain.players base     every game of today's players since 2023, from their own pages -> store/players/<sport>.csv.gz
    python -m brain.players exam     learn up to last summer, then answer everything since as if it were that morning
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import torch
import torch.nn as nn

from . import weak
from .collect import ROOT, STORE, TROUBLE, get

HOLD = STORE / "players"
WEB, SITE = "https://site.web.api.espn.com/apis/common/v3/sports", "https://site.api.espn.com/apis/site/v2/sports"
FIRST = 2024                                                              # seasons are named after the year they end in (American football: begin in)
# what is counted: our name -> the page's. "@": the time he was on. A number written "4-9" is made and tried: the first counts
SPORTS = {
    "basketball": ("basketball/nba", {"min": "minutes", "pts": "points", "reb": "totalRebounds", "ast": "assists", "tpm": "threePointFieldGoalsMade-threePointFieldGoalsAttempted"}),
    "hockey": ("hockey/nhl", {"min": "timeOnIcePerGame", "g": "goals", "a": "assists", "p": "points", "sog": "shotsTotal", "sv": "saves"}),
    "gridiron": ("football/nfl", {"cmp": "completions", "pyd": "passingYards", "ptd": "passingTouchdowns", "car": "rushingAttempts", "ryd": "rushingYards", "rec": "receptions", "wyd": "receivingYards", "rtd": "rushingTouchdowns", "wtd": "receivingTouchdowns"}),
    "football": (None, {}),
}
# market on the site -> what it counts. "+": "20+", its own line in the pick; else a line in the specifier. Then how we say it
MARKETS = {
    "basketball": {"768": ("pts", "points"), "772": ("reb", "rebounds"), "770": ("ast", "assists"), "774": ("tpm", "threes"), "921": ("pts", "points"), "923": ("reb", "rebounds"), "922": ("ast", "assists"), "924": ("tpm", "threes")},
    "hockey": {"775": ("g", "goals"), "770": ("a", "assists"), "768": ("p", "points"), "777": ("sog", "shots on goal"), "719": ("sv", "saves")},
    "gridiron": {"914": ("pyd", "passing yards"), "915": ("cmp", "completions"), "916": ("ptd", "touchdown passes"), "917": ("car", "carries"), "918": ("ryd", "rushing yards"), "919": ("wyd", "receiving yards"), "920": ("rec", "catches"), "1235": ("td", "touchdowns")},
    "football": {"775": ("g", "goals"), "776": ("sh", "shots"), "777": ("st", "shots on target"), "770": ("as", "assists"), "800291": ("f", "fouls"), "1191": ("y", "bookings")},
}
COUNTS = {"basketball": ["pts", "reb", "ast", "tpm"], "hockey": ["g", "a", "p", "sog", "sv"], "gridiron": ["pyd", "cmp", "ptd", "car", "ryd", "wyd", "rec", "td"], "football": ["g", "sh", "st", "as", "f", "y"]}
HALF = (3., 10., 40.)                                                     # three memories, from quick to slow, in games; the mind decides how far to trust each


# ------------------------------------------------------------------ his games
def _num(x) -> float:
    x = re.split("[-/]", str(x))[0] if re.fullmatch(r"\d+[-/]\d+", str(x)) else str(x)
    if m := re.fullmatch(r"(\d+):(\d+)", x):
        return int(m[1]) + int(m[2]) / 60
    try:
        return float(x)
    except ValueError:
        return np.nan


def log(sport: str, who: tuple, season: int | None = None) -> list[dict]:
    """One player's season: every game that counted"""
    slug, want = SPORTS[sport]
    b = get(f"{WEB}/{slug}/athletes/{who[0]}/gamelog" + (f"?season={season}" if season else ""))
    if not b:                                                                # new to the league: no games, no page
        return []
    try:
        d, out = json.loads(b), []
        names = {n: i for i, n in enumerate(d.get("names") or [])}
        for t in d.get("seasonTypes") or []:
            if "Preseason" in t["displayName"] or "All-Star" in t["displayName"]:
                continue
            for c in t["categories"]:
                for e in c.get("events") or []:
                    g = d["events"].get(e["eventId"])
                    if g and (g.get("opponent") or {}).get("id"):
                        out.append({"who": who[0], "game": e["eventId"], "ko": g["gameDate"], "home": int(g.get("atVs") != "@"), "team": (g.get("team") or {}).get("abbreviation"), "opp": g["opponent"].get("abbreviation"),
                                    **{k: _num(e["stats"][names[n]]) if n in names else np.nan for k, n in want.items()}})
        return out
    except Exception as e:
        TROUBLE.append(f"player {sport} {who}: {e!r}")
        return []


def rosters(sport: str, teams: set | None = None) -> list[tuple]:
    """(id, name, team's name, its letters) of everybody in the league now, or only of these teams (by the name the scoreboard gives them)"""
    slug = SPORTS[sport][0]
    t = [x["team"] for x in json.loads(get(f"{SITE}/{slug}/teams?limit=60"))["sports"][0]["leagues"][0]["teams"]]
    def one(x):
        a = json.loads(get(f"{SITE}/{slug}/teams/{x['id']}/roster") or "{}").get("athletes") or []
        return [(p["id"], p["displayName"], x["displayName"], x.get("abbreviation")) for z in a for p in (z["items"] if "items" in z else [z])]
    with ThreadPoolExecutor(6) as ex:
        return [p for z in ex.map(one, [x for x in t if not teams or x["displayName"] in teams]) for p in z]


def base(sport: str) -> None:
    who = rosters(sport)
    jobs = [(sport, w, s) for w in who for s in range(FIRST, pd.Timestamp.now().year + (2 if sport != "gridiron" and pd.Timestamp.now().month > 8 else 1))]
    with ThreadPoolExecutor(10) as ex:
        rows = [r for z in ex.map(lambda j: log(*j), jobs) for r in z]
    HOLD.mkdir(exist_ok=True)
    pd.DataFrame(rows).drop_duplicates(["who", "game"]).sort_values(["ko", "who"]).to_csv(HOLD / f"{sport}.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    (HOLD / f"{sport}_names.json").write_text(json.dumps({w[0]: w[1] for w in who}, ensure_ascii=False, indent=0))
    print(sport, len(who), "players,", len(rows), "games")


def football(since: str = "2024-07") -> tuple[pd.DataFrame, dict]:
    """The same, from the match pages the football brain already holds"""
    import gzip
    from .people import PEOPLE, STAT
    rows, names = [], {}
    for p in sorted(PEOPLE.glob("20*.json.gz")):
        if p.name[:7] < since:
            continue
        d = json.loads(gzip.decompress(p.read_bytes())); names |= d["names"]
        for r in d["matches"]:
            for s, o in (("h", "a"), ("a", "h")):
                for part, start in (("xi", 1), ("bench", 0)):
                    for z in r[s][part]:
                        if start or z[2]:
                            rows.append({"who": str(z[0]), "game": r["id"], "ko": r["date"], "home": int(s == "h"), "team": r[s]["team"], "opp": r[o]["team"], "min": 80. if start else 25., **dict(zip(STAT.values(), z[3:]))})
    return pd.DataFrame(rows), {str(k): v for k, v in names.items()}


def load(sport: str, fresh: list[dict] = ()) -> tuple[pd.DataFrame, dict]:
    if sport == "football":
        d, names = football()
    else:
        d, names = pd.read_csv(HOLD / f"{sport}.csv.gz", dtype={"who": str, "game": str}), json.loads((HOLD / f"{sport}_names.json").read_text())
        if len(fresh):
            n = pd.DataFrame(fresh); d = pd.concat([d[~(d.who + d.game.astype(str)).isin(set(n.who + n.game.astype(str)))], n])
    if sport == "gridiron":
        d["td"] = d[["rtd", "wtd"]].sum(axis=1)
        d["min"] = d[["cmp", "car", "rec"]].sum(axis=1)
    d["ko"] = pd.to_datetime(d.ko, utc=True)
    return d[d["min"].fillna(0) > 0].sort_values(["ko", "game", "who"]).reset_index(drop=True), names


# ------------------------------------------------------------------ what is known about him that morning
class Known:
    """Walks through the games in order. Before each: three memories of every count and of the time he plays, how much his opponents let through"""
    def __init__(self, d: pd.DataFrame, sport: str):
        self.k, self.w = COUNTS[sport], [.5 ** (1 / h) for h in HALF]
        self.who, self.opp, self.norm = {}, {}, None
        self.X, y = [], d[self.k].fillna(0).to_numpy(float)
        ko, whos, opp, home, mins = d.ko.dt.tz_localize(None).to_numpy().astype("datetime64[ms]").astype("int64") / 864e5, d.who.to_numpy(), d.opp.to_numpy(), d.home.to_numpy(float), d["min"].to_numpy(float)
        self.norm = np.r_[y.mean(0), mins.mean()] + 1e-3
        day = np.floor(ko - .4).astype(int)
        for t in np.split(np.arange(len(d)), np.flatnonzero(np.diff(day)) + 1):         # a whole day is asked before any of it is told
            for i in t:
                self.X.append(self.ask(whos[i], opp[i], home[i], ko[i]))
            for i in t:
                self.tell(whos[i], opp[i], ko[i], np.r_[y[i], mins[i]])
        self.X, self.y = np.array(self.X, "float32"), y

    def ask(self, who, opp, home, ko) -> np.ndarray:
        m, n, last = self.who.get(who, (np.zeros((3, len(self.norm))), np.zeros(3), None)); o, on = self.opp.get(opp, (np.zeros(len(self.norm)), 0.))
        r = (m + self.norm) / (n[:, None] + 1)                           # with one ordinary game thrown in, so that nobody starts from nothing
        q = (o + 30 * self.norm) / (on + 30)
        return np.r_[np.log(r + .05).ravel(), np.log1p(n), np.log(q / self.norm), home, 0. if last is None else np.log1p(min(ko - last, 60)) / 4]

    def tell(self, who, opp, ko, v) -> None:
        m, n, _ = self.who.get(who, (np.zeros((3, len(self.norm))), np.zeros(3), None)); w = np.array(self.w)
        self.who[who] = (m * w[:, None] + v, n * w + 1, ko)
        o, on = self.opp.get(opp, (np.zeros(len(self.norm)), 0.)); self.opp[opp] = (o * .995 + v, on * .995 + 1)


class Mind(nn.Module):
    """What is known -> for every count, its middle and how far it can stray (a negative binomial, with room for a blank evening)"""
    def __init__(self, n: int, k: int):
        super().__init__()
        self.mu, self.sd = nn.Parameter(torch.zeros(n), False), nn.Parameter(torch.ones(n), False)
        self.net = nn.Sequential(nn.Linear(n, 64), nn.GELU(), nn.Linear(64, 64), nn.GELU(), nn.Linear(64, 3 * k))
        self.net[-1].weight.data *= .01; self.net[-1].bias.data.zero_(); self.k = k

    def forward(self, x):
        m, r, z = self.net((x - self.mu) / self.sd).chunk(3, 1); own = x[:, self.k + 1:2 * self.k + 1]      # it starts from his last ten games or so, and learns what to add
        return own + 3 * torch.tanh(m / 3), 1 + 4 * torch.tanh(r / 4), z - 3

    def surprise(self, x, y):
        m, r, z = self(x); q = torch.exp(r); mu = torch.exp(m)
        nb = torch.lgamma(y + q) - torch.lgamma(q) - torch.lgamma(y + 1) + q * (r - torch.log(q + mu)) + y * (m - torch.log(q + mu))
        blank, on = nn.functional.logsigmoid(z), nn.functional.logsigmoid(-z)
        return -torch.where(y == 0, torch.logaddexp(blank, on + nb), on + nb).mean(0).sum()


def learn(X: np.ndarray, y: np.ndarray, seed: int = 0) -> Mind:
    torch.manual_seed(seed); x, y = torch.from_numpy(X), torch.from_numpy(y.astype("float32")).clamp(min=0); net = Mind(x.shape[1], y.shape[1])
    net.mu.data, net.sd.data = x.mean(0), x.std(0) + 1e-3
    size, rounds = 1024, 6; steps = rounds * (len(x) // size + 1); opt = torch.optim.AdamW(net.parameters(), 3e-3, weight_decay=1e-2); sch = torch.optim.lr_scheduler.OneCycleLR(opt, 3e-3, total_steps=steps)
    for _ in range(rounds):
        for i in torch.randperm(len(x)).split(size):
            opt.zero_grad(); net.surprise(x[i], y[i]).backward(); nn.utils.clip_grad_norm_(net.parameters(), 1.); opt.step(); sch.step()
    return net.eval()


def reach(line: np.ndarray, n: np.ndarray, p: np.ndarray) -> np.ndarray:
    """The share of a negative binomial at `line` or above: one minus everything under it"""
    line = np.asarray(line, int); out = np.ones(len(line)); g = torch.lgamma
    for a in range(0, len(line), 20000):
        l, r, q = (torch.from_numpy(np.asarray(z[a:a + 20000], float))[:, None] for z in (line, n, p)); k = torch.arange(max(1, int(l.max())), dtype=torch.float64)[None]
        under = (torch.exp(g(k + r) - g(k + 1) - g(r) + r * torch.log(q) + k * torch.log1p(-q)) * (k < l)).sum(1); out[a:a + 20000] = (1 - under).clamp(0, 1).numpy()
    return out


def least(net: Mind, X: np.ndarray, col: np.ndarray, line: np.ndarray) -> np.ndarray:
    """The chance that he gets `line` or more of count `col`"""
    with torch.no_grad():
        m, r, z = (v.numpy().astype(float)[np.arange(len(X)), col] for v in net(torch.from_numpy(X)))
    q, mu = np.exp(r), np.exp(m)
    return np.where(line <= 0, 1., (1 - 1 / (1 + np.exp(-z))) * reach(line, q, q / (q + mu)))


def middle(net: Mind, X: np.ndarray) -> np.ndarray:
    with torch.no_grad():
        m, _, z = net(torch.from_numpy(X))
    return (torch.exp(m) * torch.sigmoid(-z)).numpy()


# ------------------------------------------------------------------ the exam
def exam(sport: str) -> dict:
    """Learns up to a summer, then stands in front of every game since. The lines asked are those a site would sell: the ones near what he usually has."""
    d, _ = load(sport); K = Known(d, sport); cut = (d.ko < pd.Timestamp("2026-07-15" if sport == "gridiron" else "2025-08-01", tz="UTC")).to_numpy(); seen = K.X[:, len(HALF) * len(K.norm) + 1] > np.log(8)
    net = learn(K.X[cut], K.y[cut]); at = np.flatnonzero(~cut & seen); mid, out = middle(net, K.X[at]), {}
    for j, k in enumerate(K.k):
        said, came = [], []
        for f in (.6, .8, 1., 1.25):
            line = np.maximum(1, np.round(mid[:, j] * f)); keep = mid[:, j] > (.35 if K.norm[j] < 5 else 5)
            p, w = least(net, K.X[at][keep], np.full(keep.sum(), j), line[keep]), K.y[at][keep, j] >= line[keep]
            for q, z in ((p, w), (1 - p, ~w)):
                ok = (q > .5) & (q < .8); said.append(q[ok]); came.append(z[ok])
        q, z = np.concatenate(said), np.concatenate(came)
        out[k] = {"asked": len(q), "expected": int(round(q.sum())), "landed": int(z.sum())}
    return out


# ------------------------------------------------------------------ today
def plain(t: str) -> set:
    t = unicodedata.normalize("NFKD", t.replace("ø", "o").replace("ı", "i").replace("đ", "d").replace("ł", "l")).encode("ascii", "ignore").decode().lower()
    return {w for w in re.split(r"[^a-z]+", t) if len(w) > 1 and w not in ("jr", "sr", "ii", "iii")}


def match(name: str, known: dict) -> str | None:
    """"Alexander-Walker, Nickeil" -> his number. `known`: number -> name, only of the two teams"""
    x = plain(name); best = sorted(((len(x & (y := plain(v))) / max(1, min(len(x), len(y))), len(x & y), i) for i, v in known.items()), reverse=True)
    return best[0][2] if best and best[0][0] == 1 and best[0][1] >= min(2, len(x)) and (len(best) < 2 or best[1][:2] < best[0][:2]) else None


def bets(sport: str, rows: list[dict]) -> list[tuple]:
    """What a match's page sells on players: (his name there, what is counted, so many or more, over or under, the site's own words, price)"""
    out = []
    for m in rows:
        if (z := MARKETS[sport].get(str(m["id"]))) is None:
            continue
        for o in m.get("outcomes") or []:
            if str(o.get("isActive")) != "1":
                continue
            if g := re.fullmatch(r"(.+?)(?: \((?:Home|Away)\))? (\d+)\+", o["desc"]):
                who, line, up = g[1], int(g[2]), True
            elif (g := re.fullmatch(r"(Over|Under) ([\d.]+)", o["desc"])) and " total " in (m.get("desc") or ""):
                who, line, up = m["desc"].split(" total ")[0], int(float(g[2]) + 1), g[1] == "Over"
            else:
                continue
            out.append((who, z[0], line, up, [str(m["id"]), m.get("specifier") or "", o["desc"]], float(o["odds"])))
    return out


UNIT = {k: u for m in MARKETS.values() for k, u in m.values()}
FLOOR, EACH, KIND, MOST = 1.30, 2, 5, 16                                   # no more than two lines on one player, five of one kind


def worded(name: str, k: str, line: int, up: bool) -> str:
    one = {"goals": "goal", "assists": "assist", "points": "point", "touchdowns": "touchdown", "shots": "shot", "shots on target": "shot on target", "shots on goal": "shot on goal", "fouls": "foul", "threes": "three", "rebounds": "rebound", "catches": "catch", "carries": "carry", "completions": "completion", "saves": "save"}
    if line == 1 and up:
        return {"g": f"{name} to score", "td": f"{name} to score a touchdown", "y": f"{name} to be booked"}.get(k) or f"{name} {'an' if UNIT[k][0] in 'aeiou' else 'a'} {one.get(UNIT[k], UNIT[k])} or more"
    return f"{name} {line}+ {UNIT[k]}" if up else f"{name} under {line - .5:g} {UNIT[k]}"


def today(sport: str, games: list[dict]) -> dict:
    """games: {id, ko, home, away (their names on the match page), rows (everything the site sells on it)} -> {id: the players' likeliest lines}"""
    sold = {g["id"]: b for g in games if (b := bets(sport, g["rows"]))}
    if not sold:
        return {}
    games = [g for g in games if g["id"] in sold]; teams = {g[s] for g in games for s in ("home", "away")}
    if sport == "football":
        d, names = load(sport); last = d[d.team.isin(teams)].groupby("team").tail(110); squad = {t: {w: names[w] for w in set(x.who) if w in names} for t, x in last.groupby("team")}; short = {t: t for t in teams}
    else:
        who = rosters(sport, teams)
        with ThreadPoolExecutor(10) as ex:
            fresh = [r for z in ex.map(lambda w: log(sport, w), who) for r in z]
        d, _ = load(sport, fresh); squad, short = {}, {}
        for i, n, t, a in who:
            squad.setdefault(t, {})[str(i)] = n; short[t] = a
    K = Known(d, sport); net, out = learn(K.X, K.y), {}
    for g in games:
        ask, ko = [], pd.Timestamp(g["ko"]).tz_convert("UTC").tz_localize(None).timestamp() / 86400
        both = {**squad.get(g["home"], {}), **squad.get(g["away"], {})}; side = {i: s for s in ("home", "away") for i in squad.get(g[s], {})}; found = {n: match(n, both) for n in {b[0] for b in sold[g["id"]]}}
        for name, k, line, up, key, price in sold[g["id"]]:
            i = found[name]
            if i and i in K.who and price >= FLOOR and f"p{k}{'+' if up else '-'}" not in weak.said(sport):
                ask.append((K.ask(i, short.get(g["away" if side[i] == "home" else "home"]), float(side[i] == "home"), ko), K.k.index(k), line, up, i, k, key, price))
        if not ask:
            continue
        X = np.array([a[0] for a in ask], "float32"); p = least(net, X, np.array([a[1] for a in ask]), np.array([a[2] for a in ask])); mid = middle(net, X); best = {}
        for (x, j, line, up, i, k, key, price), q, m in zip(ask, p, mid):
            c = q if up else 1 - q
            if c > .5 and (best.get((i, k)) or {"c": 0})["c"] < c:
                best[i, k] = {"key": key, "who": i, "name": both[i], "side": side[i][0], "k": k, "line": line, "up": up, "say": worded(both[i], k, line, up), "about": round(float(m[j]), 1), "unit": UNIT[k], "odds": round(price, 2), "c": round(float(c), 3)}
        l, n = [], {}
        for x in sorted(best.values(), key=lambda x: -x["c"]):
            if n.get(x["who"], 0) < EACH and n.get(x["k"], 0) < KIND and len(l) < MOST:
                l.append(x); n[x["who"]] = n.get(x["who"], 0) + 1; n[x["k"]] = n.get(x["k"], 0) + 1
        if l:
            out[g["id"]] = l
    return out


def got(sport: str, slug: str, game: str) -> dict | None:
    """What everybody did in a finished match: number -> his counts. None: the page isn't ready"""
    if sport == "football":
        from .people import STAT, page
        r = page(slug, game); return r and {str(z[0]): dict(zip(STAT.values(), z[3:])) for s in "ha" for part, start in (("xi", 1), ("bench", 0)) for z in r[s][part] if start or z[2]}
    b = get(f"{SITE}/{slug}/summary?event={game}")
    try:
        out = {}
        for t in (json.loads(b).get("boxscore") or {}).get("players") or []:
            for c in t["statistics"]:
                keys = c.get("keys") or c.get("names")
                for a in c["athletes"]:
                    if a.get("didNotPlay") or not a.get("stats"):
                        continue
                    v, me = dict(zip(keys, a["stats"])), out.setdefault(str(a["athlete"]["id"]), {})
                    for k, n in SPORTS[sport][1].items():
                        n = {"totalRebounds": "rebounds", "completions": "completions/passingAttempts"}.get(n, n)
                        if k != "min" and n in v and (x := _num(v[n])) == x:
                            me[k] = x
                    if sport == "hockey":
                        me["p"] = me.get("g", 0) + me.get("a", 0)
                    if sport == "gridiron":
                        me["td"] = me.get("rtd", 0) + me.get("wtd", 0)
        return out or None
    except Exception as e:
        TROUBLE.append(f"box {sport} {game}: {e!r}")
        return None


if __name__ == "__main__":
    for s in [a for a in sys.argv[2:] if a in SPORTS] or SPORTS:
        if sys.argv[1] == "base" and s != "football":
            base(s)
        elif sys.argv[1] == "exam":
            p = HOLD / "exam.json"; x = json.loads(p.read_text()) if p.exists() else {}
            x[s] = exam(s); HOLD.mkdir(exist_ok=True); p.write_text(json.dumps(x, indent=1)); print(s, x[s])
