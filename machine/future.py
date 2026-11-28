"""The one future: the correct score and its goalscorers, as one story.

Finch's machine never gave a list of possibilities; it gave the one thing
it believed. Here every one of the 100,000 simulated matches is a complete
future: a score, and for every goal a minute and a scorer. So:

1. Scoreline. Every scoreline that happens in at least 2% of the futures
   is a candidate. It must agree with the day's market pick for the match
   (in most of the futures with that score, the pick wins): the Machine
   never tells two different stories about one match. Each candidate then
   faces the adversary: its probability is recomputed in every hostile
   branch (key scorer out, favourite stronger/weaker, finishing hot/cold,
   own brain half-trusted...). The score published is the one whose WORST
   case is highest.

2. Goalscorers. Only the futures that ended with exactly that score are
   kept. In them, who scored each goal is read directly, and the most
   common assignment wins (so 1-0 gives one name, 2-1 gives two for the
   home side and one for the away side; a player can be named twice).

3. Seriousness. A goal gets a name only if that player is in the XI the
   Machine believes in and, among the futures with that exact score, he
   scores in at least 25% of them. Otherwise the goal is published
   without a name: the Machine says nothing rather than guess. 0-0 has no
   names.
"""
from __future__ import annotations

from collections import Counter

import numpy as np

from .simulate import dixon_coles_matrix

MIN_SHARE = 0.02      # a scoreline must happen in at least 2% of the futures
NAME_BAR = 0.25       # a named scorer must score in 25% of the futures with that exact score


def _pick_mask(F: dict, pick: dict | None, rule: dict | None) -> np.ndarray | None:
    if not pick or not rule or "win" not in rule:
        return None
    env = {"__builtins__": {}}
    _, _, who = pick["id"].partition("@")
    scope = dict(F)
    if who:
        P = F.get("_players") or {}
        arr = next((v for k, v in P.items() if k.split(":", 1)[1] == who), None)
        if arr is None:
            return None
        scope.update(arr)
    try:
        win = np.asarray(eval(rule["win"], env, scope), bool)
        if "push" in rule:
            win &= ~np.asarray(eval(rule["push"], env, scope), bool)
        return win
    except Exception:
        return None


def one_future(F: dict, branch_lams: list, rho: float, pick: dict | None = None, rule: dict | None = None,
               known: dict | None = None, doubt_scores: list | None = None, chance: dict | None = None,
               name_p: float = 0.0, tail: dict | None = None) -> dict:
    """-> {"score", "scorers": {"home": [...], "away": [...]}, "unnamed": {...}, "p_score", "p_score_worst"}."""
    hg, ag = np.asarray(F["hg"]), np.asarray(F["ag"])
    n = len(hg)
    key = hg * 100 + ag
    vals, counts = np.unique(key, return_counts=True)
    mask = _pick_mask(F, pick, rule)
    if mask is not None:
        # does the final score settle the pick (1X2, totals, handicaps...)? Only then must the
        # published score agree with it; half-time, corner or card picks leave the score free
        pure = sum(c_ * max(mask[key == v_].mean(), 1 - mask[key == v_].mean()) for v_, c_ in zip(vals, counts)) / n
        if pure < 0.98:
            mask = None
    if doubt_scores is not None:   # V1: the learned scoreline chances of every doubting mind
        mats = [np.asarray(s, float).reshape(5, 5) for s in doubt_scores]
    else:
        mats = [dixon_coles_matrix(lh, la, rho) for lh, la in branch_lams] or [None]
    best = None
    for v, c in zip(vals, counts):
        if c / n < MIN_SHARE:
            continue
        m = key == v
        if mask is not None and mask[m].mean() < 0.5:
            continue                      # this score would contradict the market pick
        h, a = int(v // 100), int(v % 100)
        scale = 1.0
        if doubt_scores is not None:   # "4+" is a class: an exact 4, 5... gets its share of it
            for g in (h, a):
                if g >= 4:
                    scale *= float((tail or {}).get(g, (tail or {}).get(str(g), 0.5)))
            h, a = min(h, 4), min(a, 4)
        worst = min(scale * float(M[h, a]) if M is not None and h < M.shape[0] and a < M.shape[1] else c / n for M in mats)
        cand = (worst, c / n, v)
        if best is None or cand > best:
            best = cand
    if best is None:                      # nothing agrees with the pick at 2%+: the most common future
        i = int(np.argmax(counts))
        best = (None, counts[i] / n, vals[i])
    worst, share, v = best
    h, a = int(v // 100), int(v % 100)
    m = key == v
    scorers, unnamed, conf = {"home": [], "away": []}, {"home": 0, "away": 0}, {}
    P = F.get("_players") or {}
    for side, goals in (("home", h), ("away", a)):
        if goals == 0:
            continue
        names = [k.split(":", 1)[1] for k in P if k.startswith(side + ":")]
        if not names:
            unnamed[side] = goals
            continue
        pg = np.stack([np.asarray(P[f"{side}:{nm}"]["pg"])[m] for nm in names], axis=1)   # futures x players
        rows = Counter()
        for r in pg:
            rows[tuple(int(x) for x in r)] += 1
        top = max(rows.items(), key=lambda kv: kv[1])[0]   # the most common way this score happened
        for j, cnt in enumerate(top):
            nm = names[j]
            p_scores = float((pg[:, j] > 0).mean())
            serious = p_scores >= NAME_BAR and (known is None or known.get(side, True)) and \
                (chance is None or chance.get(nm, 0.0) >= name_p)
            if cnt and serious:
                scorers[side] += [nm] * cnt
                conf[nm] = round(p_scores, 3)
        unnamed[side] = goals - len(scorers[side])
    return {"score": f"{h}-{a}", "scorers": scorers, "unnamed": unnamed, "p_score": round(float(share), 4),
            "p_score_worst": None if worst is None else round(worst, 4), "p_scorer": conf}
