"""A hand-built set of simulations for testing the new Machine's choice without playing matches."""
import numpy as np

from machine import sim as S


def sims(shares: dict, story: int = 0, n: int = 1000, scenarios: int = 12) -> dict:
    """shares: {market id: share it wins, the same in every scenario, or a list of 12}. Every simulated match
    follows one story."""
    ids = S.market_ids()
    out = {}
    for k in range(scenarios):
        win = np.zeros((S.N_STORIES, len(ids)), np.int32)
        for mid, sh in shares.items():
            win[story, ids.index(mid)] = int(round(n * (sh[k] if isinstance(sh, list) else sh)))
        sn = np.zeros(S.N_STORIES, np.int64)
        sn[story] = n
        out[(list(S.READS)[k // 3], list(S.TEMPOS)[k % 3])] = {"n": n, "story_n": sn, "win": win, "push": np.zeros_like(win), "goals": (1.5, 1.0)}
    return out
