"""Two outsiders to measure the Machine against.

Dixon-Coles (1997): the classic, simple score model. Each league's clubs get an
attack and a defence strength and the league a home advantage, fitted to the
last two seasons with older matches counting less (half-life about a year),
plus the Dixon-Coles correction for 0-0, 1-0, 0-1 and 1-1. If the learned
models can't beat this, their complexity buys nothing.

The market at kickoff: Pinnacle's closing prices (else the closing average)
from football-data.co.uk, margin removed. The closing line is the sharpest
public estimate there is; it is the referee, never an input to the picks.
A score distribution is fitted to the closing 1X2 (and over/under 2.5 when
there is one) so the same yardstick applies to every call the score settles
(Draw No Bet, handicaps, both teams to score, totals...).

Calls the score does not settle (cards, corners, halves, players) have no
outside yardstick here; they are judged on calibration alone, and the
scorecard says so.
"""
from __future__ import annotations

import ast
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from scipy.stats import poisson

ROOT = Path(__file__).resolve().parents[2]
G = 11                              # goals 0..10 on the grid
HALF_LIFE_DAYS = 365
XI = np.log(2) / HALF_LIFE_DAYS
SCORE_VARS = {"hg", "ag", "tg"}
_CAT = None


def catalog() -> dict:
    global _CAT
    if _CAT is None:
        _CAT = {e["id"]: e for e in json.loads((ROOT / "machine" / "catalog" / "markets.json").read_text()) if "rule" in e}
    return _CAT


def _names(expr: str) -> set:
    return {n.id for n in ast.walk(ast.parse(expr, mode="eval")) if isinstance(n, ast.Name)}


def score_settled(cid: str | None) -> bool:
    """Is this call decided by the full-time score alone?"""
    if not cid or "@" in cid:
        return False
    rule = catalog().get(cid, {}).get("rule") or {}
    if "win" not in rule:
        return False
    used = _names(rule["win"]) | (_names(rule["push"]) if rule.get("push") else set())
    return used <= SCORE_VARS | {"abs", "min", "max"}


_GRID = None


def _grid():
    global _GRID
    if _GRID is None:
        hg, ag = np.meshgrid(np.arange(G), np.arange(G), indexing="ij")
        _GRID = {"hg": hg, "ag": ag, "tg": hg + ag}
    return _GRID


def chance(cid: str, M: np.ndarray) -> float | None:
    """P(call wins | not void) under score matrix M (G x G, home goals x away goals)."""
    rule = catalog().get(cid, {}).get("rule") or {}
    env = {"__builtins__": {}, "abs": np.abs, "min": np.minimum, "max": np.maximum}
    try:
        win = np.asarray(eval(rule["win"], env, dict(_grid())), bool)
        push = np.asarray(eval(rule["push"], env, dict(_grid())), bool) if rule.get("push") else np.zeros_like(win)
    except Exception:
        return None
    pw, pp = float(M[win & ~push].sum()), float(M[push].sum())
    return pw / (1 - pp) if pp < 1 else None


def matrix(lh: float, la: float, rho: float = 0.0) -> np.ndarray:
    M = np.outer(poisson.pmf(np.arange(G), lh), poisson.pmf(np.arange(G), la))
    if rho:
        M[0, 0] *= 1 - lh * la * rho
        M[0, 1] *= 1 + lh * rho
        M[1, 0] *= 1 + la * rho
        M[1, 1] *= 1 - rho
    return M / M.sum()


# ------------------------------------------------------------------ the market at kickoff
def closing(row) -> dict | None:
    """No-margin closing chances from a football-data row (closing prices only)."""
    if not str(row.get("odds_src") or "").startswith("close"):
        return None
    o = np.array([row["o_h"], row["o_d"], row["o_a"]], float)
    if not np.all(o > 1):
        return None
    p = (1 / o) / (1 / o).sum()
    out = {"h": p[0], "d": p[1], "a": p[2], "src": row["odds_src"]}
    if str(row.get("ou_src") or "").startswith("close") and row.get("o_o25", 0) > 1 and row.get("o_u25", 0) > 1:
        q = np.array([1 / row["o_o25"], 1 / row["o_u25"]])
        out["o25"] = q[0] / q.sum()
    return out


def implied_matrix(c: dict) -> np.ndarray | None:
    """The score distribution the closing prices imply (Poisson, fitted to them)."""
    if not c:
        return None

    def err(v):
        M = matrix(np.exp(v[0]), np.exp(v[1]))
        hg, ag = _grid()["hg"], _grid()["ag"]
        e = (M[hg > ag].sum() - c["h"]) ** 2 + (M[hg == ag].sum() - c["d"]) ** 2 + (M[hg < ag].sum() - c["a"]) ** 2
        if "o25" in c:
            e += (M[hg + ag > 2].sum() - c["o25"]) ** 2
        return e

    r = minimize(err, [np.log(1.4), np.log(1.1)], method="Nelder-Mead", options={"xatol": 1e-4, "fatol": 1e-10})
    return matrix(np.exp(r.x[0]), np.exp(r.x[1]))


# ------------------------------------------------------------------ per call
def for_calls(rows: list[dict], hist: pd.DataFrame) -> list[dict]:
    """Add p_close (the closing line) to every score-settled league call we can find in football-data.
    (Dixon-Coles was removed as a yardstick on Admin's word, 7 Dec 2026.)"""
    hist = hist.copy()
    hist["day"] = hist["date"].dt.strftime("%Y-%m-%d")
    by_key = {(r.league, r.day, r.home, r.away): r._asdict() for r in hist.itertuples(index=False)}
    for x in rows:
        x["p_close"] = x["p_morning"] = x["clv"] = None
        x["score_settled"] = score_settled(x.get("id"))
        fd = x.get("fd") or (None, None, None)
        if not x["score_settled"] or not fd[0] or not fd[1] or not fd[2]:
            continue
        day = x["kickoff"][:10]
        row = by_key.get((fd[0], day, fd[1], fd[2]))
        if row:
            M2 = implied_matrix(closing(row))
            if M2 is not None:
                x["p_close"] = chance(x["id"], M2)
        if x.get("morning"):
            M3 = implied_matrix(x["morning"])
            if M3 is not None:
                x["p_morning"] = chance(x["id"], M3)
        if x["p_close"] is not None and x["p_morning"] is not None:
            # closing line value: did the market move toward the call after the Machine spoke?
            x["clv"] = x["p_close"] - x["p_morning"]
    return rows


# ------------------------------------------------------------------ the learned score model, blind seasons
def history(blind: pd.DataFrame, hist: pd.DataFrame, seasons: int = 2) -> dict:
    """On the last `seasons` blind seasons (league matches): the learned score model vs
    the closing line,
    on match result (1X2) and over/under 2.5. Log loss: lower is better."""
    from .scoring import boot_diff
    b = blind[blind["block"] >= blind["block"].max() - seasons + 1].copy()
    b = b.merge(hist[["league", "date", "home", "away", "o_h", "o_d", "o_a", "odds_src", "o_o25", "o_u25"]
                     + (["ou_src"] if "ou_src" in hist else [])],
                on=["league", "date", "home", "away"], how="inner")
    S = b[[f"s{k}" for k in range(25)]].to_numpy()
    i = np.arange(25)
    hh, aa = i // 5, i % 5
    mod = np.stack([S[:, hh > aa].sum(1), S[:, hh == aa].sum(1), S[:, hh < aa].sum(1)], 1)
    mod_o = S[:, hh + aa > 2].sum(1)
    cl, clo = np.full((len(b), 3), np.nan), np.full(len(b), np.nan)
    b["month"] = b["date"].dt.to_period("M")
    g = _grid()
    for (lg, mo), grp in b.groupby(["league", "month"]):
        for k, r in zip(grp.index, grp.itertuples()):
            pos = b.index.get_loc(k)
            c = closing(r._asdict())
            if c:
                cl[pos] = [c["h"], c["d"], c["a"]]
                if "o25" in c:
                    clo[pos] = c["o25"]
    y = np.where(b["hg"] > b["ag"], 0, np.where(b["hg"] == b["ag"], 1, 2))
    yo = (b["hg"] + b["ag"] > 2).to_numpy()
    ll3 = lambda P: -np.log(np.clip(P[np.arange(len(P)), y], 1e-9, 1))
    ll2 = lambda p: -np.log(np.clip(np.where(yo, p, 1 - p), 1e-9, 1))
    out = {"seasons": sorted(int(s) for s in b["block"].unique()), "matches": int(len(b))}
    for name, M_, C_ in (("1x2", ll3(mod), ll3(cl)), ("over_under_2_5", ll2(mod_o), ll2(clo))):
        ok_cl = ~np.isnan(C_)
        out[name] = {
            "vs_closing_line": {"n": int(ok_cl.sum()), "machine": round(float(M_[ok_cl].mean()), 4),
                                "closing": round(float(C_[ok_cl].mean()), 4),
                                "machine_minus_closing": boot_diff(M_[ok_cl], C_[ok_cl])}}
    return out
