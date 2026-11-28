"""Settling markets on simulated futures.

V1 keeps only the counting: given the futures drawn from the learned
models, the share of them in which each market wins (player markets expand
per player). Every judgement lives in machine/v1/engine.py.
"""
from __future__ import annotations

import numpy as np

N = 100_000
_CODE: dict[str, object] = {}


def _code(expr: str):
    c = _CODE.get(expr)
    if c is None:
        c = _CODE[expr] = compile(expr, "<rule>", "eval")
    return c


def price(F: dict, entries: list[dict]) -> dict:
    """{key: probability} for every entry; player rules expand per player."""
    env = {"__builtins__": {}}
    out = {}
    P = F.get("_players") or {}
    for e in entries:
        r = e["rule"]
        if r.get("player_slot"):
            for key, arr in P.items():
                side, name = key.split(":", 1)
                if side != r["player_slot"]:
                    continue
                w = np.asarray(eval(_code(r["win"]), env, {**F, **arr}), bool)
                out[f"{e['id']}@{name}"] = float(w.mean())
            continue
        w = np.asarray(eval(_code(r["win"]), env, F), bool)
        if "push" in r:
            pu = np.asarray(eval(_code(r["push"]), env, F), bool)
            out[e["id"]] = float((w & ~pu).mean() / max(1 - pu.mean(), 1e-9))
        else:
            out[e["id"]] = float(w.mean())
    return out


