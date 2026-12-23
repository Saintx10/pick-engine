"""ANCHOR: the price sets the goals; the brain works out everything else from there.

Measured on 26,204 real matches in 11 leagues, 2019 to 2026 (data/cortex/backtest.json): the bookmakers' fair
chances call results and goals better than the Ledger, and better than any mix of the two. So a priced match is
played with the goals its own price implies (goals), and the played matches are then drawn again so that home, draw,
away and over 2.5 come out exactly as the fair price says (settle). Every other market is read from those matches,
so no two answers on a match can disagree. With no price, the Ledger and the story stand on their own.
"""
from __future__ import annotations

from math import lgamma

import numpy as np

KEYS = ("1x2-home", "1x2-draw", "1x2-away", "over-under-over-2-5")
_K = np.arange(13)
_LF = np.array([lgamma(k + 1) for k in _K])
_I, _J = np.meshgrid(_K, _K, indexing="ij")


def fair(quotes: dict | None) -> list | None:
    """[home, draw, away, over 2.5 or None] with the margin out, or None when the result isn't priced."""
    p = [((quotes or {}).get(k) or {}).get("novig") for k in KEYS]
    if not all(p[:3]):
        return None
    t = sum(p[:3])
    return [x / t for x in p[:3]] + [p[3]]


def goals(f: list, total: float = 2.7) -> list[float]:
    """The two sides' expected goals that give these fair chances (`total` when over 2.5 isn't priced)."""
    T, S = total, 0.0
    for _ in range(40):
        lh, la = max((T + S) / 2, 0.08), max((T - S) / 2, 0.08)
        g = np.exp(-lh + _K * np.log(lh) - _LF)[:, None] * np.exp(-la + _K * np.log(la) - _LF)[None]
        if f[3]:
            T = float(np.clip(T + 2.2 * (f[3] - g[_I + _J > 2.5].sum()), 0.6, 6))
        S = float(np.clip(S + 1.6 * ((f[0] - f[2]) - (g[_I > _J].sum() - g[_I < _J].sum())), -4, 4))
    return [max((T + S) / 2, 0.08), max((T - S) / 2, 0.08)]


def settle(F: dict, f: list, seed: int = 7) -> dict:
    """The played matches, drawn again so their results and over 2.5 match the fair price exactly."""
    res = np.where(F["hg"] > F["ag"], 0, np.where(F["hg"] == F["ag"], 1, 2))
    over = (F["tg"] > 2.5).astype(int)
    w = np.ones(len(res))
    for _ in range(25):
        w *= (np.asarray(f[:3]) / np.maximum(np.bincount(res, w, 3) / w.sum(), 1e-6))[res]
        if f[3]:
            w *= (np.array([1 - f[3], f[3]]) / np.maximum(np.bincount(over, w, 2) / w.sum(), 1e-6))[over]
    at = (np.random.default_rng(seed).random() + np.arange(len(w))) / len(w)       # an even draw: little added noise
    i = np.minimum(np.searchsorted(np.cumsum(w) / w.sum(), at), len(w) - 1)
    return {k: v[i] for k, v in F.items()}
