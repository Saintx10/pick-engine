"""ECHO: matches the bookmakers priced like this one, and how they actually ended.

Every past match with a closing price (football-data.co.uk, 25+ leagues) is a point: its fair home and away
chances, and its fair chance of three goals or more when the price exists. Tonight's match is placed by its own
price (a Nigerian bookmaker's first), or by the Ledger when no bookmaker prices it, and the K nearest past matches
speak: how often each market landed in them. It knows goals, half-times, corners, shots, fouls and cards; on
anything else it stays silent.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import sim

K = 400


def _fair(df: pd.DataFrame, cols: list[str]) -> np.ndarray:
    inv = 1 / df[cols].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    return inv / inv.sum(axis=1, keepdims=True)


class Echo:
    def __init__(self, frame: pd.DataFrame):
        f = frame.copy()
        p = _fair(f, ["avg_h", "avg_d", "avg_a"]) if "avg_h" in f else np.full((len(f), 3), np.nan)
        if "ps_h" in f:
            q = _fair(f, ["ps_h", "ps_d", "ps_a"])
            p = np.where(np.isnan(p), q, p)
        o = _fair(f, ["avg_o25", "avg_u25"])[:, 0] if "avg_o25" in f else np.full(len(f), np.nan)
        ok = ~np.isnan(p).any(axis=1) & f.hg.notna().to_numpy() & f.ag.notna().to_numpy()
        self.x, self.o, f = p[ok][:, [0, 2]], o[ok], f[ok]
        num = lambda c: pd.to_numeric(f[c], errors="coerce").to_numpy(float) if c in f else np.full(len(f), np.nan)
        F = {k: num(k) for k in ("hg", "ag", "hg1", "ag1", "hc", "ac", "hs", "as_", "hst", "ast", "hf", "af", "hy", "ay", "hr", "ar")}
        F.update(tg=F["hg"] + F["ag"], tg1=F["hg1"] + F["ag1"], hg2=F["hg"] - F["hg1"], ag2=F["ag"] - F["ag1"])
        F["tg2"] = F["tg"] - F["tg1"]
        for t, (h, a) in {"tc": ("hc", "ac"), "ts": ("hs", "as_"), "tst": ("hst", "ast"), "tf": ("hf", "af")}.items():
            F[t] = F[h] + F[a]
        F["hbk"], F["abk"] = F["hy"] + 2 * F["hr"], F["ay"] + 2 * F["ar"]
        F["bk"], F["rd"] = F["hbk"] + F["abk"], F["hr"] + F["ar"]
        F["hbp"], F["abp"] = 10 * F["hy"] + 25 * F["hr"], 10 * F["ay"] + 25 * F["ar"]
        F["bp"], F["cd"] = F["hbp"] + F["abp"], F["hy"] + F["ay"] + F["rd"]
        self.F = F

    def __len__(self):
        return len(self.x)

    def near(self, home: float, away: float, over: float | None = None, k: int = K) -> np.ndarray:
        d = (self.x[:, 0] - home) ** 2 + (self.x[:, 1] - away) ** 2
        if over is not None:
            d = d + np.where(np.isnan(self.o), 0.01, (self.o - over) ** 2)     # no price for goals: a small doubt
        return np.argsort(d)[:k]

    def read(self, idx: np.ndarray) -> dict:
        """{catalog id: (landed share, void share)} over the analogs, for markets their facts can settle."""
        out = {}
        for e in sim.CATALOG:
            need = sim.names(e["rule"])
            if not need <= self.F.keys():
                continue
            sub = {k: self.F[k][idx] for k in need}
            keep = ~np.any([np.isnan(v) for v in sub.values()], axis=0)
            if keep.sum() < 60:
                continue
            got = sim.read({k: v[keep] for k, v in sub.items()}, [e])
            if got:
                out[e["id"]] = got[e["id"]]
        return out
