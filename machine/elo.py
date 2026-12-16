"""Vigil Elo: one strength scale for every club and every national team.

Clubs: two levels. Each club's rating = its league's strength + the club's
own rating within it. Domestic results move club ratings; European cup
matches (including qualifiers) also move the strength of the two leagues,
which is what lets the Machine compare, say, Bodo/Glimt with Arsenal.
National teams: the same idea without leagues, from ESPN's international
results (qualifiers, Nations League, tournaments, friendlies).

Ratings become expected goals through a mapping fitted on real results:
    log(home goals) = a_h + b * x,   log(away goals) = a_a - b * x,
    x = (home rating + home advantage - away rating) / 400

Sources (all free): football-data.co.uk results, ESPN public scoreboards.
    python -m machine.elo          # build, validate, save data/state/elo.json
"""
from __future__ import annotations

import difflib
import json
import math
import re
import urllib.request
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from .history import CACHE as HCACHE, fetch, fetch_extra, season_codes
from .teams import ALIASES, match, norm

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "data" / "state" / "elo.json"
ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer"

DOMESTIC = ["E0", "E1", "SP1", "SP2", "I1", "I2", "D1", "D2", "F1", "F2", "N1", "P1",
            "B1", "T1", "SC0", "G1"]
EXTRA_LEAGUES = ["NOR", "AUT", "SWZ", "DNK", "SWE", "POL", "ROU", "USA"]
UEFA = ["uefa.champions", "uefa.europa", "uefa.europa.conf",
        "uefa.champions_qual", "uefa.europa_qual", "uefa.europa.conf_qual"]
NATIONS = {"fifa.friendly": 20, "fifa.worldq.uefa": 40, "fifa.worldq.conmebol": 40, "fifa.worldq.caf": 40,
           "fifa.worldq.afc": 40, "fifa.worldq.concacaf": 40, "uefa.nations": 35, "uefa.euroq": 40,
           "caf.nations_qual": 40, "concacaf.nations.league": 30, "uefa.euro": 50, "conmebol.america": 50,
           "caf.nations": 50, "fifa.world": 60, "concacaf.gold": 45, "afc.asian.cup": 45}
# second tiers start below their top flight
LEAGUE_PRIOR = {"E1": -160, "SP2": -170, "I2": -170, "D2": -160, "F2": -170}
K_CLUB, K_LEAGUE, HOME = 20.0, 3.0, 55.0
FIRST_YEAR = 2019


# ----------------------------------------------------------------- sources
def espn_year(slug: str, year: int) -> list[dict]:
    """Finished matches of one ESPN competition in one calendar year."""
    path = HCACHE / f"espn_{slug}_{year}.json"
    current = year >= date.today().year
    if path.exists() and not (current and (datetime.now().timestamp() - path.stat().st_mtime) > 20 * 3600):
        return json.loads(path.read_text())
    try:
        req = urllib.request.Request(f"{ESPN}/{slug}/scoreboard?dates={year}&limit=1000",
                                     headers={"User-Agent": "Mozilla/5.0 (Vigil)"})
        with urllib.request.urlopen(req, timeout=40) as r:
            events = json.loads(r.read()).get("events", [])
    except Exception as exc:
        print("espn", slug, year, exc)
        return json.loads(path.read_text()) if path.exists() else []
    out = []
    for e in events:
        c = e.get("competitions", [{}])[0]
        if not c.get("status", {}).get("type", {}).get("completed"):
            continue
        side = {x.get("homeAway"): x for x in c.get("competitors", [])}
        try:
            out.append({"date": e["date"][:10], "home": side["home"]["team"]["displayName"],
                        "away": side["away"]["team"]["displayName"],
                        "hg": int(side["home"]["score"]), "ag": int(side["away"]["score"]),
                        "neutral": bool(c.get("neutralSite")), "comp": slug})
        except Exception:
            continue
    HCACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out))
    return out


def domestic_matches() -> pd.DataFrame:
    frames = []
    y0 = date.today().year if date.today().month >= 7 else date.today().year - 1
    current = season_codes(y0, y0)[0]
    for code in DOMESTIC:
        for s in season_codes(FIRST_YEAR, y0):
            try:
                d = fetch(code, s, refresh=(s == current))
                frames.append(d[["date", "home", "away", "hg", "ag"]].assign(league=code))
            except Exception:
                pass
    for code in EXTRA_LEAGUES:
        try:
            d = fetch_extra(code, refresh=True, first=FIRST_YEAR)
            frames.append(d[["date", "home", "away", "hg", "ag"]].assign(league=code))
        except Exception as exc:
            print("extra", code, exc)
    df = pd.concat(frames, ignore_index=True).dropna(subset=["hg", "ag", "date"])
    df["date"] = pd.to_datetime(df["date"])
    return df


# --------------------------------------------------------------- the model
def _gd_mult(gd: int) -> float:
    gd = abs(gd)
    return 1.0 if gd <= 1 else 1.5 if gd == 2 else (11 + gd) / 8


class Elo:
    def __init__(self):
        self.dev: dict[str, float] = {}
        self.off: dict[str, float] = {}
        self.league_of: dict[str, str | None] = {}
        self.games: dict[str, int] = {}

    def rating(self, team: str) -> float:
        lg = self.league_of.get(team)
        if lg:
            return 1500.0 + self.off.get(lg, 0.0) + self.dev.get(team, 0.0)
        return 1500.0 + self.dev.get(team, -100.0)

    def place(self, team: str, league: str | None):
        """Move a club to a (new) league keeping its overall rating."""
        old = self.league_of.get(team, "__none__")
        if league is None or old == league:
            if team not in self.league_of:
                self.league_of[team] = league
            return
        if league not in self.off:
            self.off[league] = float(LEAGUE_PRIOR.get(league, 0.0))
        if old == "__none__":
            self.league_of[team] = league
            self.dev.setdefault(team, 0.0)
            return
        r = self.rating(team)
        self.league_of[team] = league
        self.dev[team] = r - 1500.0 - self.off[league]

    def update(self, h: str, a: str, hg: int, ag: int, k: float = K_CLUB, home: float = HOME,
               neutral: bool = False) -> float:
        x = (self.rating(h) + (0 if neutral else home) - self.rating(a)) / 400
        exp = 1 / (1 + 10 ** (-x))
        s = 1.0 if hg > ag else 0.5 if hg == ag else 0.0
        delta = k * _gd_mult(hg - ag) * (s - exp)
        self.dev[h] = self.dev.get(h, 0.0 if self.league_of.get(h) else -100.0) + delta
        self.dev[a] = self.dev.get(a, 0.0 if self.league_of.get(a) else -100.0) - delta
        lh, la = self.league_of.get(h), self.league_of.get(a)
        if lh and la and lh != la:  # cross-league: move league strengths too
            self.off[lh] = self.off.get(lh, 0.0) + K_LEAGUE * _gd_mult(hg - ag) * (s - exp)
            self.off[la] = self.off.get(la, 0.0) - K_LEAGUE * _gd_mult(hg - ag) * (s - exp)
        self.games[h] = self.games.get(h, 0) + 1
        self.games[a] = self.games.get(a, 0) + 1
        return x


ESPN_ALIAS = {"internazionale": "Inter", "sporting cp": "Sp Lisbon", "stade rennais": "Rennes",
              "istanbul basaksehir": "Buyuksehyr", "paris saint-germain": "Paris SG", "bayer leverkusen": "Leverkusen",
              "atletico madrid": "Ath Madrid", "athletic club": "Ath Bilbao", "borussia monchengladbach": "M'gladbach",
              "eintracht frankfurt": "Ein Frankfurt", "fc kobenhavn": "FC Copenhagen", "f.c. kobenhavn": "FC Copenhagen", "fc cologne": "FC Koln", "1. fc koln": "FC Koln",
              "sporting braga": "Sp Braga", "braga": "Sp Braga", "rapid vienna": "SK Rapid", "lask linz": "LASK",
              "raków czestochowa": "Rakow", "rakow czestochowa": "Rakow", "cfr cluj-napoca": "CFR Cluj",
              "union st.-gilloise": "St. Gilloise", "union saint-gilloise": "St. Gilloise", "olympiacos": "Olympiakos",
              "red bull salzburg": "Salzburg", "rb salzburg": "Salzburg", "fcsb": "FCSB", "psv": "PSV Eindhoven",
              "az alkmaar": "AZ Alkmaar", "olympique lyonnais": "Lyon", "olympique de marseille": "Marseille",
              "as monaco": "Monaco", "lille osc": "Lille", "ogc nice": "Nice", "rc lens": "Lens", "rb leipzig": "RB Leipzig",
              "tsg hoffenheim": "Hoffenheim", "vfb stuttgart": "Stuttgart", "sc freiburg": "Freiburg",
              "real sociedad": "Sociedad", "real betis": "Betis", "celta vigo": "Celta", "rayo vallecano": "Vallecano",
              "manchester united": "Man United", "manchester city": "Man City", "tottenham hotspur": "Tottenham",
              "west ham united": "West Ham", "newcastle united": "Newcastle", "brighton & hove albion": "Brighton",
              "nottingham forest": "Nott'm Forest", "wolverhampton wanderers": "Wolves", "as roma": "Roma",
              "ac milan": "Milan", "ss lazio": "Lazio", "ssc napoli": "Napoli", "bologna": "Bologna",
              "young boys": "Young Boys", "bsc young boys": "Young Boys", "bodo/glimt": "Bodo/Glimt",
              "fk bodo/glimt": "Bodo/Glimt", "malmo ff": "Malmo FF", "fc midtjylland": "Midtjylland"}
NATION_ALIAS = {"korea republic": "South Korea", "south korea": "South Korea", "korea dpr": "North Korea",
                "usa": "United States", "united states": "United States", "cote d'ivoire": "Ivory Coast",
                "cote divoire": "Ivory Coast", "dr congo": "Congo DR", "congo dr": "Congo DR", "ir iran": "Iran",
                "turkey": "Türkiye", "turkiye": "Türkiye", "czech republic": "Czechia", "china pr": "China",
                "bosnia and herzegovina": "Bosnia-Herzegovina", "bosnia & herzegovina": "Bosnia-Herzegovina",
                "ireland": "Republic of Ireland", "cape verde islands": "Cape Verde", "uae": "United Arab Emirates",
                "kyrgyzstan": "Kyrgyz Republic", "fyr macedonia": "North Macedonia", "guinea-bissau": "Guinea-Bissau"}
STOP = {"fc", "fk", "sk", "cf", "club", "kaa", "krc", "racing", "royal", "sc", "ac", "as", "afc", "if", "bk", "ff",
        "nk", "hnk", "gnk", "cd", "ud", "sd", "rcd", "ca", "1.", "vfl", "vfb", "tsg", "sv", "fsv", "kv", "kvc", "rsc"}


def _tokens(n: str) -> set[str]:
    return {t for t in re.split(r"[\s.\-/']+", norm(n)) if t and t not in STOP}


DENY = {"aek larnaca", "ael", "cosmos", "dinamo zagreb", "dinamo brest", "dynamo kyiv", "fc arsenal tula", "fc haka",
        "fc inter turku", "fc olexandriya", "gzira united", "lincoln red imps", "moadon sport ashdod", "mornar",
        "petrocub", "renova", "santa coloma", "sparta prague", "struga", "torreense", "trakai", "valmiera", "vestri",
        "vikingur reykjavik", "vikingur", "wisla krakow", "hibernians", "cardiff mu", "ac virtus", "rangers fc"}


def resolve_all(espn_names: dict[str, int], names: list[str]) -> dict[str, str]:
    """Map ESPN European names to football-data names, or keep them as their own club.
    Conservative on purpose: a wrong merge corrupts two ratings, a missed one only delays one."""
    alias = {norm(k): v for k, v in ESPN_ALIAS.items()}
    by_norm = {norm(n): n for n in names}
    tok = {n: _tokens(n) for n in names}
    out, claims = {}, set()
    for en, _ in sorted(espn_names.items(), key=lambda kv: -kv[1]):
        k = norm(en)
        hit = None if k in DENY else alias.get(k) or by_norm.get(k)
        if hit in tok:
            out[en] = hit
            claims.add(hit)
            continue
        if k not in DENY:
            te = _tokens(en)
            cands = [n for n in names if tok[n] and te and (tok[n] <= te or te <= tok[n])]
            if len(cands) == 1:
                hit = cands[0]
        if hit and hit in tok and hit not in claims:
            claims.add(hit)
            out[en] = hit
        else:
            out[en] = en
    return out


def _close(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()


def build_clubs():
    dom = domestic_matches()
    names = sorted(set(dom["home"]) | set(dom["away"]))
    rows = [dict(date=r.date, home=r.home, away=r.away, hg=int(r.hg), ag=int(r.ag), league=r.league,
                 neutral=False, kind="dom") for r in dom.itertuples()]
    euro = [m for slug in UEFA for y in range(FIRST_YEAR, date.today().year + 1) for m in espn_year(slug, y)]
    counts: dict[str, int] = {}
    for m in euro:
        for side in ("home", "away"):
            counts[m[side]] = counts.get(m[side], 0) + 1
    euro_names = sorted(set(dom.loc[dom["league"] != "USA", "home"]) | set(dom.loc[dom["league"] != "USA", "away"]))
    alias = resolve_all(counts, euro_names)
    for m in euro:
        if True:
                rows.append(dict(date=pd.Timestamp(m["date"]), home=alias[m["home"]], away=alias[m["away"]],
                                 hg=m["hg"], ag=m["ag"], league=None, neutral=m["neutral"], kind="uefa"))
    rows.sort(key=lambda r: r["date"])
    elo, log = Elo(), []
    for r in rows:
        if r["kind"] == "dom":
            elo.place(r["home"], r["league"]); elo.place(r["away"], r["league"])
        else:
            for t in (r["home"], r["away"]):
                if t not in elo.league_of:
                    elo.league_of[t] = None
        x = elo.update(r["home"], r["away"], r["hg"], r["ag"], neutral=r["neutral"])
        log.append((r["date"], r["kind"], r["league"], x, r["hg"], r["ag"], r["neutral"], r["home"], r["away"]))
    return elo, pd.DataFrame(log, columns=["date", "kind", "league", "x", "hg", "ag", "neutral", "home", "away"]), alias


def build_nations():
    rows = []
    for slug, k in NATIONS.items():
        for y in range(2016, date.today().year + 1):
            for m in espn_year(slug, y):
                rows.append({**m, "k": k, "date": pd.Timestamp(m["date"])})
    rows.sort(key=lambda r: r["date"])
    elo, log = Elo(), []
    for r in rows:
        for t in (r["home"], r["away"]):
            elo.league_of.setdefault(t, None)
            elo.dev.setdefault(t, 0.0)
        x = elo.update(r["home"], r["away"], r["hg"], r["ag"], k=r["k"], home=100.0, neutral=r["neutral"])
        log.append((r["date"], "nat", r["comp"], x, r["hg"], r["ag"], r["neutral"]))
    return elo, pd.DataFrame(log, columns=["date", "kind", "league", "x", "hg", "ag", "neutral"])


def fit_goals(log: pd.DataFrame, since: str) -> dict:
    """Map rating gap to expected goals on matches after a burn-in."""
    d = log[log["date"] >= pd.Timestamp(since)]
    x, hg, ag = d["x"].to_numpy(), d["hg"].to_numpy(float), d["ag"].to_numpy(float)

    def nll(p):
        lh, la = np.exp(p[0] + p[2] * x), np.exp(p[1] - p[2] * x)
        return np.sum(lh - hg * np.log(lh)) + np.sum(la - ag * np.log(la))

    p = minimize(nll, [0.3, 0.1, 0.8], method="Nelder-Mead").x
    return {"a_h": float(p[0]), "a_a": float(p[1]), "b": float(p[2])}


def probs_1x2(lh: float, la: float) -> tuple[float, float, float]:
    from scipy.stats import poisson
    g = np.arange(11)
    m = np.outer(poisson.pmf(g, lh), poisson.pmf(g, la))
    m = m / m.sum()
    return float(np.tril(m, -1).sum()), float(np.trace(m)), float(np.triu(m, 1).sum())


def validate(log: pd.DataFrame, gm: dict, since: str, kinds: tuple) -> dict:
    d = log[(log["date"] >= pd.Timestamp(since)) & log["kind"].isin(kinds)]
    ll, base = [], []
    hw = ((d.hg > d.ag).mean(), (d.hg == d.ag).mean(), (d.hg < d.ag).mean())
    for r in d.itertuples():
        lh, la = math.exp(gm["a_h"] + gm["b"] * r.x), math.exp(gm["a_a"] - gm["b"] * r.x)
        p = probs_1x2(lh, la)
        k = 0 if r.hg > r.ag else 1 if r.hg == r.ag else 2
        ll.append(-math.log(max(p[k], 1e-9))); base.append(-math.log(hw[k]))
    return {"matches": int(len(d)), "logloss_elo": round(float(np.mean(ll)), 4),
            "logloss_naive": round(float(np.mean(base)), 4)}


def build_and_save():
    clubs, clog, alias = build_clubs()
    nations, nlog = build_nations()
    gm_c = fit_goals(clog, "2022-07-01")
    gm_n = fit_goals(nlog, "2020-01-01")
    # pre-match rating gaps for every domestic match: point-in-time training data
    dom = clog[clog["kind"] == "dom"][["date", "home", "away", "x"]]
    dom.assign(date=dom["date"].dt.strftime("%Y-%m-%d")).to_csv(STATE.parent / "elo_matchlog.csv.gz", index=False)
    report = {"clubs_domestic_2025": validate(clog, gm_c, "2025-08-01", ("dom",)),
              "clubs_european_2025": validate(clog, gm_c, "2025-07-01", ("uefa",)),
              "nations_2024": validate(nlog, gm_n, "2024-01-01", ("nat",))}
    leagues = {k: round(1500 + v, 1) for k, v in sorted(clubs.off.items(), key=lambda kv: -kv[1])}
    state = {"updated": date.today().isoformat(), "home_adv": {"clubs": HOME, "nations": 100.0},
             "goals": {"clubs": gm_c, "nations": gm_n}, "leagues": leagues, "report": report,
             "clubs": {t: {"r": round(clubs.rating(t), 1), "league": clubs.league_of.get(t), "games": clubs.games.get(t, 0)}
                       for t in clubs.games},
             "nations": {t: {"r": round(nations.rating(t), 1), "games": nations.games.get(t, 0)} for t in nations.games}}
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state))
    export_app(state)
    return state


def export_app(state: dict | None = None) -> None:
    """app/ratings.json for the app's TODAY'S FIXTURES (16 Dec, Michael): every club and nation by its plain
    name, with its rating and games played, the goals model, and the ESPN spellings that differ. The worker
    matches ESPN names to these the way lookup() does (alias, exact, then a unique word match)."""
    st = state or load_state()
    if not st:
        return
    pack = lambda pool: {norm(n): [round(v["r"]), v["games"]] for n, v in pool.items()}
    out = {"updated": st["updated"], "home_adv": st["home_adv"], "goals": st["goals"],
           "clubs": pack(st["clubs"]), "nations": pack(st["nations"]),
           "alias": {**{norm(k): norm(v) for k, v in ALIASES.items()}, **{norm(k): norm(v) for k, v in ESPN_ALIAS.items()}},
           "nation_alias": {norm(k): norm(v) for k, v in NATION_ALIAS.items()},
           "stop": sorted(STOP), "deny": sorted(DENY)}
    (ROOT / "app" / "ratings.json").write_text(json.dumps(out, separators=(",", ":")))


# ------------------------------------------------- European league phase
PHASE = {2: ("uefa.champions", 8), 3: ("uefa.europa", 8), 848: ("uefa.europa.conf", 6)}


def league_phase(comp_id: int, day: str) -> list[dict] | None:
    """Current league-phase table (ESPN results), for the Context parameter."""
    if comp_id not in PHASE:
        return None
    slug, games = PHASE[comp_id]
    y = int(day[:4])
    start = f"{y if int(day[5:7]) >= 7 else y - 1}-08-25"
    ms = [m for yy in (y - 1, y) for m in espn_year(slug, yy) if start <= m["date"] < day]
    if not ms:
        return None
    pts, gp, gd = {}, {}, {}
    for m in ms:
        for t, f, a in ((m["home"], m["hg"], m["ag"]), (m["away"], m["ag"], m["hg"])):
            pts[t] = pts.get(t, 0) + (3 if f > a else 1 if f == a else 0)
            gp[t] = gp.get(t, 0) + 1
            gd[t] = gd.get(t, 0) + f - a
    order = sorted(pts, key=lambda t: (-pts[t], -gd[t]))
    return [{"rank": i + 1, "team": t, "points": pts[t], "played": gp[t], "gd": gd[t], "games": games}
            for i, t in enumerate(order)]


def phase_pressure(table: list[dict], row: dict) -> str | None:
    """Top 8 go straight through, 9-24 to the play-offs, the rest are out."""
    n = len(table)
    if n < 30:
        return None
    pts = {r["rank"]: r["points"] for r in table}
    left = (row["games"] - row["played"]) * 3
    p, r = row["points"], row["rank"]
    if left == 0:
        return None
    if abs(p - pts.get(8, p)) <= max(3, left - 3) and r <= 14:
        return "top-eight"
    if abs(p - pts.get(24, p)) <= max(3, left - 3) and r >= 18:
        return "knockout play-off"
    return None


def find(name: str, rows: list[dict]) -> dict | None:
    names = [r["team"] for r in rows]
    k = norm(name)
    for r in rows:
        if norm(r["team"]) == k:
            return r
    te = _tokens(name)
    hits = [r for r in rows if te and _tokens(r["team"]) and (_tokens(r["team"]) <= te or te <= _tokens(r["team"]))]
    if len(hits) == 1:
        return hits[0]
    m = match(name, names)
    return next((r for r in rows if r["team"] == m), None) if m and _close(m, name) >= 0.6 else None


# ------------------------------------------------------------------- use
_STATE = None


def load_state() -> dict | None:
    global _STATE
    if _STATE is None and STATE.exists():
        _STATE = json.loads(STATE.read_text())
    return _STATE


def lookup(name: str, national: bool = False) -> tuple[str, dict] | None:
    st = load_state()
    if not st:
        return None
    pool = st["nations" if national else "clubs"]
    k = norm(name)
    hit = {norm(a): b for a, b in (NATION_ALIAS if national else ESPN_ALIAS).items()}.get(k)
    if hit in pool:
        return hit, pool[hit]
    exact = {norm(n): n for n in pool}.get(k)
    if exact:
        return exact, pool[exact]
    if national:  # countries: no fuzzy guessing (Korea Republic is not Kyrgyz Republic)
        return None
    hit = match(name, list(pool))
    if hit and _close(hit, name) >= 0.5:
        return hit, pool[hit]
    te = _tokens(name)
    cands = [n for n in pool if te and (_tokens(n) and (_tokens(n) <= te or te <= _tokens(n)))]
    if len(cands) > 1:  # prefer the most-played candidate if it dominates
        cands.sort(key=lambda n: -pool[n]["games"])
        if pool[cands[0]]["games"] < 3 * pool[cands[1]]["games"]:
            return None
    return (cands[0], pool[cands[0]]) if cands else None


def expectation(home: str, away: str, national: bool = False, neutral: bool = False):
    """Expected goals from ratings, plus how well-known both teams are."""
    st = load_state()
    h, a = lookup(home, national), lookup(away, national)
    if not st or not h or not a:
        return None
    kind = "nations" if national else "clubs"
    gm, adv = st["goals"][kind], 0.0 if neutral else st["home_adv"][kind]
    x = (h[1]["r"] + adv - a[1]["r"]) / 400
    return {"lam_h": math.exp(gm["a_h"] + gm["b"] * x), "lam_a": math.exp(gm["a_a"] - gm["b"] * x),
            "home": h, "away": a, "coverage": min(1.0, min(h[1]["games"], a[1]["games"]) / 60)}


if __name__ == "__main__":
    s = build_and_save()
    print(json.dumps(s["report"], indent=1))
    print("leagues:", list(s["leagues"].items())[:24])
    top = sorted(s["clubs"].items(), key=lambda kv: -kv[1]["r"])[:15]
    print("top clubs:", [(k, v["r"]) for k, v in top])
    topn = sorted(s["nations"].items(), key=lambda kv: -kv[1]["r"])[:12]
    print("top nations:", [(k, v["r"]) for k, v in topn])
