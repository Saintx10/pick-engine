"""THE LEDGER: what each side produces and allows, from match events only (goals, shots, corners, fouls, cards).

No Elo and no carried-over ratings: every night it is worked out again from the matches themselves. For each stat,
a home side's expected count is  base_home x attack[home] x defence[away]  (and the same for the away side), fitted
over the last three years with recent matches counting more (a match half as much every HALF days). Leagues are
joined through cups and Europe, so a club's numbers mean the same across competitions; a club with few matches
leans towards an ordinary side until it has played enough (PRIOR matches' worth).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

STATS = {"g": ("hg", "ag"), "g1": ("hg1", "ag1"), "s": ("hs", "as_"), "t": ("hst", "ast"), "c": ("hc", "ac"),
         "f": ("hf", "af"), "y": ("hy", "ay"), "r": ("hr", "ar")}
HALF, YEARS, PRIOR, ROUNDS = 240, 3, 4.0, 30


class Ledger:
    def __init__(self, frame: pd.DataFrame, today: pd.Timestamp):
        m = frame[(frame.date < today) & (frame.date >= today - pd.Timedelta(days=365 * YEARS))].dropna(subset=["hg", "ag"])
        self.teams = sorted(set(m.home) | set(m.away))
        ix = {t: i for i, t in enumerate(self.teams)}
        self.ix = ix
        w = 0.5 ** ((today - m.date).dt.days.to_numpy() / HALF)
        h, a = m.home.map(ix).to_numpy(), m.away.map(ix).to_numpy()
        self.fit = {k: self._fit(m, h, a, w, *cols) for k, cols in STATS.items() if cols[0] in m}
        self.n = np.bincount(np.r_[h, a], np.r_[w, w], len(self.teams))       # how much each club has played lately
        self.last = pd.concat([m[["date", "home"]].rename(columns={"home": "t"}), m[["date", "away"]].rename(columns={"away": "t"})]).groupby("t").date.max()

    def _fit(self, m, h, a, w, ch, ca):
        xh, xa = pd.to_numeric(m[ch], errors="coerce").to_numpy(float), pd.to_numeric(m[ca], errors="coerce").to_numpy(float)
        ok = ~(np.isnan(xh) | np.isnan(xa))
        h, a, w, xh, xa = h[ok], a[ok], w[ok], xh[ok], xa[ok]
        if len(w) < 50:
            return None
        n = len(self.teams)
        bh, ba = np.average(xh, weights=w), np.average(xa, weights=w)
        att, dfn = np.ones(n), np.ones(n)
        for _ in range(ROUNDS):
            num = np.bincount(h, w * xh, n) + np.bincount(a, w * xa, n) + PRIOR
            den = np.bincount(h, w * bh * dfn[a], n) + np.bincount(a, w * ba * dfn[h], n) + PRIOR
            att = num / den
            num = np.bincount(a, w * xh, n) + np.bincount(h, w * xa, n) + PRIOR
            den = np.bincount(a, w * bh * att[h], n) + np.bincount(h, w * ba * att[a], n) + PRIOR
            dfn = num / den
            g = np.exp(np.average(np.log(att), weights=np.bincount(np.r_[h, a], np.r_[w, w], n) + 1e-9))
            att, bh, ba = att / g, bh * g, ba * g
        return {"att": att, "dfn": dfn, "bh": bh, "ba": ba}

    def knows(self, team: str) -> bool:
        return bool(team in self.ix and self.n[self.ix[team]] >= 3)       # a plain bool: the board tests `is False`

    def expect(self, home: str, away: str, neutral: bool = False) -> dict:
        """{stat: (home, away)} expected per match: g goals, g1 first-half goals, s shots, t on target, c corners,
        f fouls, y yellows, r reds."""
        i, j = self.ix.get(home), self.ix.get(away)
        out = {}
        for k, f in self.fit.items():
            if f is None:
                continue
            bh, ba = (f["bh"] + f["ba"]) / 2 if neutral else f["bh"], (f["bh"] + f["ba"]) / 2 if neutral else f["ba"]
            ah, dh = (f["att"][i], f["dfn"][i]) if i is not None else (1.0, 1.0)
            aa, da = (f["att"][j], f["dfn"][j]) if j is not None else (1.0, 1.0)
            out[k] = (float(bh * ah * da), float(ba * aa * dh))
        return out

    def rest(self, team: str, day: pd.Timestamp) -> int | None:
        """Days since the club last played (in the frame)."""
        d = self.last.get(team)
        return int((day - d).days) if d is not None else None
