"""The Machine's own picture of every team, rebuilt by replaying history one
day at a time.

Point-in-time by construction: for every match day, the features of all of
that day's matches are read from the state BEFORE any of that day's results
are added. The same class produces today's features for live fixtures, so
what the brain learns on and what it sees live are made the same way.

Per team and per stat (goals, shots, shots on target, corners, cards):
an attack and a defence rating on the log scale, nudged after every match by
how far the result beat or missed the expectation, plus per league a base
rate and a home advantage. Also: Elo, form, rest and congestion, promotion
and relegation, the league table and what is at stake.
"""
from __future__ import annotations

import math
import pickle
from collections import defaultdict, deque
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "data" / "brain" / "state.pkl"

# stat -> (home column, away column, learning rate)
STATS = {"goals": ("hg", "ag", 0.05), "shots": ("hs", "as_", 0.05), "sot": ("hst", "ast", 0.05),
         "corners": ("hc", "ac", 0.05), "cards": ("hcards", "acards", 0.04)}
TIER = {"E0": 1, "E1": 2, "E2": 3, "E3": 4, "EC": 5, "SC0": 1, "SC1": 2, "D1": 1, "D2": 2, "I1": 1, "I2": 2,
        "SP1": 1, "SP2": 2, "F1": 1, "F2": 2}
COUNTRY = {"E0": "ENG", "E1": "ENG", "E2": "ENG", "E3": "ENG", "EC": "ENG", "SC0": "SCO", "SC1": "SCO",
           "D1": "GER", "D2": "GER", "I1": "ITA", "I2": "ITA", "SP1": "ESP", "SP2": "ESP", "F1": "FRA", "F2": "FRA"}
RELEGATED_SPOTS = 3


def _elo0():
    return 1500.0


def _deque6():
    return deque(maxlen=6)


def _deque8():
    return deque(maxlen=8)


def _row3():
    return [0, 0, 0]


def _tb():
    return defaultdict(_row3)


def _cards(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["hcards"] = df["hy"] + df["hr"].fillna(0)
    df["acards"] = df["ay"] + df["ar"].fillna(0)
    return df


class Ratings:
    def __init__(self):
        self.att = {s: defaultdict(float) for s in STATS}
        self.dfn = {s: defaultdict(float) for s in STATS}
        self.seen = {s: defaultdict(int) for s in STATS}
        self.mu = {s: {} for s in STATS}          # league -> log mean per team per match
        self.hadv = {s: defaultdict(float) for s in STATS}
        self.elo = defaultdict(_elo0)
        self.form = defaultdict(_deque6)   # (points, goal difference)
        self.dates = defaultdict(_deque8)
        self.league_of = {}
        self.season_of = {}
        self.table = defaultdict(_tb)  # (lg, season) -> team -> [pts, played, gd]
        self.size = {}                            # (lg, season) -> number of teams seen
        self.moved = {}                           # team -> +1 promoted / -1 relegated this season
        self.cur_season = {}                      # league -> latest season seen

    # ------------------------------------------------------------ reading
    def _rate(self, s, lg, att_team, def_team, home: bool) -> float | None:
        if self.seen[s][att_team] < 3 or self.seen[s][def_team] < 3 or lg not in self.mu[s]:
            return None
        return math.exp(self.mu[s][lg] + (self.hadv[s][lg] if home else 0.0)
                        + self.att[s][att_team] - self.dfn[s][def_team])

    def _table(self, lg, season, team) -> dict:
        tb = self.table[(lg, season)]
        n = max(self.size.get((lg, season), len(tb)), 2)
        games = 2 * (n - 1)
        pts, played, gd = tb[team] if team in tb else (0, 0, 0)
        if not tb:
            return {"played_frac": 0.0}
        order = sorted(tb.items(), key=lambda kv: (-kv[1][0], -kv[1][2]))
        rank = next((i for i, (t, _) in enumerate(order) if t == team), len(order))
        top = order[0][1][0]
        safe_idx = max(0, n - RELEGATED_SPOTS - 1)
        safe = order[min(safe_idx, len(order) - 1)][1][0]
        left = max(games - played, 0)
        span = max(left * 3, 3)
        return {"played_frac": played / games, "ppg": pts / played if played else np.nan,
                "rank_frac": rank / max(n - 1, 1), "gap_top": (top - pts) / span,
                "gap_safe": (pts - safe) / span, "games_left": left}

    def features(self, home: str, away: str, lg: str, season, day: pd.Timestamp) -> dict:
        f = {}
        for s in STATS:
            f[f"r_{s}_h"] = self._rate(s, lg, home, away, True)
            f[f"r_{s}_a"] = self._rate(s, lg, away, home, False)
            f[f"lg_{s}"] = math.exp(self.mu[s][lg]) if lg in self.mu[s] else None
        f["lg_hadv"] = self.hadv["goals"][lg]
        eh, ea = self.elo[home], self.elo[away]
        f["elo_h"], f["elo_a"], f["elo_diff"] = eh, ea, eh - ea
        for side, t in (("h", home), ("a", away)):
            fm = self.form[t]
            f[f"form_pts_{side}"] = np.mean([x[0] for x in fm]) if len(fm) >= 3 else None
            f[f"form_gd_{side}"] = np.mean([x[1] for x in fm]) if len(fm) >= 3 else None
            ds = self.dates[t]
            f[f"rest_{side}"] = min((day - ds[-1]).days, 21) if ds else None
            f[f"cong_{side}"] = sum(1 for x in ds if 0 < (day - x).days <= 14) if ds else None
            f[f"moved_{side}"] = self._move(t, lg) if self.season_of.get(t) != season else self.moved.get(t, 0)
            for k, v in self._table(lg, season, t).items():
                f[f"{k}_{side}"] = v
        return f

    def _move(self, t, lg) -> int:
        prev = self.league_of.get(t)
        if prev and prev != lg and COUNTRY.get(prev) and COUNTRY.get(prev) == COUNTRY.get(lg):
            return TIER.get(prev, 1) - TIER.get(lg, 1)   # +1 promoted, -1 relegated
        return 0

    # ------------------------------------------------------------ learning
    def update(self, r) -> None:
        h, a, lg, season, day = r.home, r.away, r.league, r.season, r.date
        for t in (h, a):
            prev, prev_s = self.league_of.get(t), self.season_of.get(t)
            if prev_s != season:  # a new season: last year's form counts for less
                for s in STATS:
                    self.att[s][t] *= 0.8
                    self.dfn[s][t] *= 0.8
                move = self._move(t, lg)
                if move:
                    for s in STATS:  # a promoted side is weaker in its new company (and vice versa)
                        self.att[s][t] -= 0.12 * move
                        self.dfn[s][t] -= 0.12 * move
                self.moved[t] = move
            self.league_of[t], self.season_of[t] = lg, season
        self.cur_season[lg] = season
        key = (lg, season)
        tb = self.table[key]
        for s, (ch, ca, eta) in STATS.items():
            yh, ya = getattr(r, ch), getattr(r, ca)
            if yh is None or ya is None or (isinstance(yh, float) and math.isnan(yh)) or \
                    (isinstance(ya, float) and math.isnan(ya)):
                continue
            if lg not in self.mu[s]:
                self.mu[s][lg] = math.log(max((yh + ya) / 2, 0.3))
            base = math.exp(self.mu[s][lg])
            ph = math.exp(self.mu[s][lg] + self.hadv[s][lg] + self.att[s][h] - self.dfn[s][a])
            pa = math.exp(self.mu[s][lg] + self.att[s][a] - self.dfn[s][h])
            eh, ea = (yh - ph) / base, (ya - pa) / base
            self.att[s][h] += eta * eh; self.dfn[s][a] -= eta * eh
            self.att[s][a] += eta * ea; self.dfn[s][h] -= eta * ea
            self.mu[s][lg] += 0.004 * ((yh + ya) / 2 - (ph + pa) / 2) / base
            self.hadv[s][lg] += 0.003 * ((yh - ph) - (ya - pa)) / base
            self.seen[s][h] += 1; self.seen[s][a] += 1
        hg, ag = int(r.hg), int(r.ag)
        exp_h = 1 / (1 + 10 ** ((self.elo[a] - self.elo[h] - 60) / 400))
        res = 1.0 if hg > ag else 0.5 if hg == ag else 0.0
        k = 20 * (1 + math.log1p(abs(hg - ag)))
        self.elo[h] += k * (res - exp_h); self.elo[a] -= k * (res - exp_h)
        ph_, pa_ = (3, 0) if hg > ag else (1, 1) if hg == ag else (0, 3)
        self.form[h].append((ph_, hg - ag)); self.form[a].append((pa_, ag - hg))
        self.dates[h].append(day); self.dates[a].append(day)
        for t, p, gd in ((h, ph_, hg - ag), (a, pa_, ag - hg)):
            row = tb[t]; row[0] += p; row[1] += 1; row[2] += gd
        self.size[key] = max(self.size.get(key, 0), len(tb))


def replay(df: pd.DataFrame) -> tuple[pd.DataFrame, Ratings]:
    """Walk through history day by day. Returns one row of pre-kickoff
    features per match (same index as df) and the state as of the end."""
    df = _cards(df).sort_values("date", kind="stable")
    R = Ratings()
    feats = [None] * len(df)
    pos = {ix: i for i, ix in enumerate(df.index)}
    from ..v1 import cups as CU
    ko = df["knockout"] if "knockout" in df else pd.Series(0, index=df.index)
    for day, g in df.groupby("date", sort=True):
        rows = list(g.itertuples())
        for r in rows:  # everyone's features first...
            if r.league in CU.CODES:     # a cup tie or a European night: each club read in its own league
                feats[pos[r.Index]] = CU.features(R, r.home, r.away, r.league, r.season, day, int(ko[r.Index] or 0))
            else:
                feats[pos[r.Index]] = R.features(r.home, r.away, r.league, r.season, day)
        for r in rows:  # ...then the day's results
            if r.league in CU.CODES:
                CU.update(R, r)
            else:
                R.update(r)
    F = pd.DataFrame(feats, index=df.index)
    return F, R


def save_state(R: Ratings) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    with open(STATE, "wb") as fh:
        pickle.dump(R, fh)


def load_state() -> Ratings | None:
    if not STATE.exists():
        return None
    with open(STATE, "rb") as fh:
        return pickle.load(fh)
