"""The arithmetic of THE FINCH, one function per idea in the guide it follows
("How to Use Statistics to Win on Prediction Markets"). Pure functions; numbers in, numbers out.
A price c is a probability (1 / decimal odds); p is THE FINCH's own probability."""
from __future__ import annotations

import math
import random

Z95 = 1.96


# 01-02  price is a probability; take the bookmaker's margin out before comparing
def implied(odds: float) -> float:
    return 1.0 / odds


def fair(prices: list[float]) -> list[float]:
    """c_i / S, where S is the sum of the asks over every outcome of the market (the overround)."""
    s = sum(prices)
    return [c / s for c in prices]


def arbitrage(asks: list[float]) -> bool:
    """Buying every outcome at the ask costs less than the 1 it surely pays."""
    return sum(asks) < 1.0


# 03  edge, after costs; trade only past the bar
def edge(p: float, c: float, fee: float = 0.0) -> float:
    return p - c - fee


def clears(p: float, c: float, fee: float, half_spread: float, model_error: float) -> bool:
    return edge(p, c, fee) > fee + half_spread + model_error


# 04  base rate, Bayes in log odds, shrinkage
def logit(p: float) -> float:
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def unlogit(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def bayes(prior: float, *log_lr: float) -> float:
    """new log odds = old log odds + ln(likelihood ratio), for each piece of evidence."""
    return unlogit(logit(prior) + sum(log_lr))


def shrink(wins: float, n: float, a: float = 2.0, b: float = 2.0) -> float:
    """Posterior mean with a Beta(a, b) prior: 7 wins of 10 with Beta(2,2) -> Beta(9,5) -> 0.643."""
    return (wins + a) / (n + a + b)


# 05  grading forecasts
def brier(ps: list[float], ys: list[int]) -> float:
    return sum((p - y) ** 2 for p, y in zip(ps, ys)) / max(len(ps), 1)


def log_loss(ps: list[float], ys: list[int]) -> float:
    e = 1e-9
    return -sum(y * math.log(max(p, e)) + (1 - y) * math.log(max(1 - p, e)) for p, y in zip(ps, ys)) / max(len(ps), 1)


def brier_skill(ps: list[float], market: list[float], ys: list[int]) -> float | None:
    """1 - Brier(ours) / Brier(the market's own fair price); above 0 beats the market."""
    bm = brier(market, ys)
    return None if not bm else 1.0 - brier(ps, ys) / bm


def calibration(ps: list[float], ys: list[int], width: float = 0.1) -> list[list]:
    """[[bin low, n, mean forecast, how often it happened]]: on the diagonal is calibrated; below it on the
    right is overconfident."""
    bins: dict[int, list] = {}
    for p, y in zip(ps, ys):
        k = min(int(p / width), int(1 / width) - 1)
        bins.setdefault(k, []).append((p, y))
    return [[round(k * width, 2), len(v), round(sum(x for x, _ in v) / len(v), 4), round(sum(y for _, y in v) / len(v), 4)]
            for k, v in sorted(bins.items())]


# 06  favourite-longshot bias: average (outcome - price) by price, with a confidence interval
def bias_table(prices: list[float], ys: list[int], width: float = 0.05) -> list[list]:
    bins: dict[int, list] = {}
    for c, y in zip(prices, ys):
        bins.setdefault(min(int(c / width), int(1 / width) - 1), []).append(y - c)
    out = []
    for k, v in sorted(bins.items()):
        n, m = len(v), sum(v) / len(v)
        sd = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1)) if n > 1 else 0.0
        out.append([round(k * width + width / 2, 3), n, round(m, 4), round(Z95 * sd / math.sqrt(n), 4) if n > 1 else None])
    return out


# 07-08  how many trades it takes; how many things were tried
def t_stat(xs: list[float]) -> float | None:
    n = len(xs)
    if n < 2:
        return None
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return None if sd == 0 else m / (sd / math.sqrt(n))


def trades_needed(edge_: float, sd: float = 0.45, z: float = 2.33) -> int:
    """n = (z * sd / edge)^2: 2 cents -> about 2,750 trades, 10 cents -> about 110."""
    return math.ceil((z * sd / edge_) ** 2) if edge_ > 0 else 10 ** 9


def bonferroni(m: int, alpha: float = 0.05) -> float:
    return alpha / max(m, 1)


def by_event(rows: list[dict], key: str = "event", val: str = "x") -> list[float]:
    """Trades on one event move together; they count as one."""
    g: dict = {}
    for r in rows:
        g.setdefault(r[key], []).append(r[val])
    return [sum(v) / len(v) for v in g.values()]


# 09  closing line value: did the price move our way after we took it?
def clv(entry: float, close: float) -> float:
    """In probability: the closing price minus the price paid (above 0: we bought below where it closed)."""
    return close - entry


# 10  Monte Carlo of past trades: the spread of outcomes and the drawdown
def bootstrap(returns: list[float], n_trades: int, runs: int = 10_000, seed: int = 7) -> dict:
    """returns: each past trade's return on the bankroll at the size used. Resample with replacement."""
    if not returns:
        return {}
    rnd = random.Random(seed)
    finals, dds = [], []
    for _ in range(runs):
        b = peak = 1.0
        worst = 0.0
        for _ in range(n_trades):
            b *= 1.0 + rnd.choice(returns)
            peak = max(peak, b)
            worst = max(worst, 1.0 - b / peak)
        finals.append(b)
        dds.append(worst)
    finals.sort(); dds.sort()
    q = lambda v, x: v[min(int(x * len(v)), len(v) - 1)]
    return {"runs": runs, "trades": n_trades, "median": round(q(finals, 0.5), 4), "p5": round(q(finals, 0.05), 4),
            "p95": round(q(finals, 0.95), 4), "dd_median": round(q(dds, 0.5), 4), "dd_1_in_20": round(q(dds, 0.95), 4)}


# 11-12  Kelly, then a fraction of it, capped per theme
def kelly(p: float, c: float, side: str = "yes") -> float:
    """YES f* = (p - c) / (1 - c); NO f* = (c - p) / c."""
    f = (p - c) / (1 - c) if side == "yes" else (c - p) / c
    return max(f, 0.0)


def cap(sizes: dict, themes: dict, limit: float = 0.15) -> dict:
    """Scale every theme down to `limit` of the bankroll in total."""
    out, tot = dict(sizes), {}
    for k, f in sizes.items():
        tot[themes[k]] = tot.get(themes[k], 0.0) + f
    for k in out:
        t = tot[themes[k]]
        if t > limit:
            out[k] *= limit / t
    return out


# 13  return and return over time
def ret(p: float, c: float) -> float:
    return p / c - 1.0


def annual(r: float, days: float) -> float:
    try:
        return (1.0 + r) ** (365.0 / max(days, 0.05)) - 1.0
    except OverflowError:
        return float("inf")


def per_day(r: float, days: float) -> float:
    """Return per day, (1+R)^(1/d) - 1: ranks exactly as the annual figure does without overflowing for same-day bets."""
    return (1.0 + r) ** (1.0 / max(days, 0.05)) - 1.0


# 17  the four levels of evidence
LEVELS = ["no record yet", "a win rate", "a profit", "an edge with t above 3", "closing line value, out of sample"]


def level(n: int, profit: float, t_edge: float | None, clv_mean: float | None, t_clv: float | None) -> int:
    if n == 0:
        return 0
    lv = 1
    if profit > 0:
        lv = 2
        if t_edge is not None and t_edge > 3:
            lv = 3
            if clv_mean is not None and clv_mean > 0 and t_clv is not None and t_clv > 2:
                lv = 4
    return lv
