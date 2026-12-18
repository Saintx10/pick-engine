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
   own brain half-trusted...).
   16 Dec (Michael: "unique for each fixture"): the highest worst case on
   its own put 1-1 and 1-0 on nearly every match. Now the candidates are
   the scores of the result the futures play most often whose worst case
   is at least 55 out of every 100 of the best, and the one published is
   the one this match makes most unusual against an ordinary match
   (worst case times how much likelier it is here than under 1.45 home
   and 1.15 away goals). The app does the same from lam (scoreFor).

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


def reads(F: dict) -> dict:
    """What the futures mostly say about a match: each result, over 2.5 goals, both teams scoring (shares of
    all futures). Published with each board match so the app's lines come from the same futures as its score."""
    hg, ag = np.asarray(F["hg"]), np.asarray(F["ag"])
    return {"o": [round(float((hg > ag).mean()), 3), round(float((hg == ag).mean()), 3), round(float((hg < ag).mean()), 3)],
            "over": round(float((hg + ag >= 3).mean()), 3), "btts": round(float(((hg > 0) & (ag > 0)).mean()), 3)}


def grid_reads(grid) -> dict | None:
    """The same lines as reads(), from the brain's own score grid (the brain that made the pick)."""
    if grid is None:
        return None
    g = np.asarray(grid, float)
    if g.ndim != 2 or g.sum() <= 0:
        return None
    g = g / g.sum()
    i, j = np.indices(g.shape)
    return {"o": [round(float(g[i > j].sum()), 3), round(float(g[i == j].sum()), 3), round(float(g[i < j].sum()), 3)],
            "over": round(float(g[i + j >= 3].sum()), 3), "btts": round(float(g[(i > 0) & (j > 0)].sum()), 3)}


def majority_rule(F: dict):
    """-> agree(v, btts=True): does score v (home*100+away) side with the futures' majority on goals and BTTS?"""
    r = reads(F)
    over, both, side = r["over"] >= 0.5, r["btts"] >= 0.5, [1, 0, -1][int(np.argmax(r["o"]))]

    def agree(v, btts=True, goals=True):
        h, a = int(v // 100), int(v % 100)
        return int(np.sign(h - a)) == side and (not goals or (h + a >= 3) == over) and (not btts or ((h > 0 and a > 0) == both))
    return agree


def _own_score(cands: list, key, vals, counts, n: int) -> tuple:
    """Of the candidate scores, the one this match makes its own (see 1. above)."""
    from scipy.stats import poisson
    sign = lambda v: int(np.sign(v // 100 - v % 100))
    share = {r: sum(c for v, c in zip(vals, counts) if sign(v) == r) for r in (-1, 0, 1)}
    side = max(share, key=share.get)
    pool = [c for c in cands if sign(c[2]) == side] or cands
    top = max(c[0] for c in pool)
    pool = [c for c in pool if c[0] >= 0.55 * top]
    lift = lambda c: c[0] * c[1] / (poisson.pmf(c[2] // 100, 1.45) * poisson.pmf(c[2] % 100, 1.15) + 1e-12)
    return max(pool, key=lift)


def grid_score(grid, pick: dict | None = None, rule: dict | None = None) -> int | None:
    """The correct score from the brain that made the pick (18 Dec 2026 audit: the published score came from the
    old models' futures while the pick came from the new brain, so Bayern 'read' 3-1 was published 4-1).
    The same rule as before, on the new brain's own score grid: a score that agrees with the pick when the final
    score settles it, on the side the grid favours, near the likeliest (55% of it or more), and of those the one
    this match makes most its own against an ordinary match (1.45 v 1.15 goals). -> home * 100 + away."""
    if grid is None:
        return None
    from scipy.stats import poisson
    g = np.asarray(grid, float)
    if g.ndim != 2 or g.sum() <= 0:
        return None
    g = g / g.sum()
    n = g.shape[0]
    cells = [(float(g[i, j]), i, j) for i in range(n) for j in range(n) if g[i, j] >= MIN_SHARE]
    if pick and rule and "win" in rule and "@" not in pick.get("id", ""):
        def lands(i, j):
            scope = {"hg": i, "ag": j, "tg": i + j}
            try:
                w = bool(eval(rule["win"], {"__builtins__": {}}, scope))
                return w and not ("push" in rule and bool(eval(rule["push"], {"__builtins__": {}}, scope)))
            except Exception:
                return None              # not settled by the final score alone (halves, corners, cards): score free
        verdicts = [lands(i, j) for _, i, j in cells]
        if verdicts and None not in verdicts:
            cells = [c for c, v in zip(cells, verdicts) if v] or cells
    if not cells:
        return None
    side_p = {r: sum(p for p, i, j in cells if np.sign(i - j) == r) for r in (-1, 0, 1)}
    side = max(side_p, key=side_p.get)
    pool = [c for c in cells if np.sign(c[1] - c[2]) == side] or cells
    top = max(c[0] for c in pool)
    pool = [c for c in pool if c[0] >= 0.55 * top]
    best = max(pool, key=lambda c: c[0] * c[0] / (poisson.pmf(c[1], 1.45) * poisson.pmf(c[2], 1.15) + 1e-12))
    return best[1] * 100 + best[2]


def one_future(F: dict, branch_lams: list, rho: float, pick: dict | None = None, rule: dict | None = None,
               known: dict | None = None, doubt_scores: list | None = None, chance: dict | None = None,
               name_p: float = 0.0, tail: dict | None = None, want: int | None = None) -> dict:
    """-> {"score", "scorers": {"home": [...], "away": [...]}, "unnamed": {...}, "p_score", "p_score_worst"}.
    want: the score already chosen by the brain that made the pick (grid_score); the futures then only name
    its scorers."""
    hg, ag = np.asarray(F["hg"]), np.asarray(F["ag"])
    n = len(hg)
    key = hg * 100 + ag
    vals, counts = np.unique(key, return_counts=True)
    if want is not None and want in set(vals.tolist()):
        return _with_score(F, key, vals, counts, n, (None, float(counts[vals.tolist().index(want)]) / n, want), known,
                           chance, name_p)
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
        mats = [None]                  # no learned scorelines: no Dixon-Coles stand-in (removed 7 Dec 2026)
    best, cands = None, []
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
        cands.append((worst, c / n, v))
    if cands:
        # the score must also agree with what this match's own futures mostly say about goals (over or under
        # 2.5) and both teams scoring, the lines the app shows beside it (17 Dec 2026); a score-settled pick
        # already narrowed the candidates above and keeps priority, so a line only narrows further if it can
        # when all three can't hold at once (a home win, under 2.5 and both scoring), the line nearer a coin flip gives way
        agree, r = majority_rule(F), reads(F)
        weak_btts = abs(r["btts"] - 0.5) <= abs(r["over"] - 0.5)
        for keep in (agree, (lambda v: agree(v, btts=False)) if weak_btts else (lambda v: agree(v, goals=False)),
                     lambda v: agree(v, btts=False, goals=False)):
            fit = [c for c in cands if keep(c[2])]
            if fit:
                cands = fit
                break
        best = _own_score(cands, key, vals, counts, n)
    if best is None:                      # nothing agrees with the pick at 2%+: the most common future
        i = int(np.argmax(counts))
        best = (None, counts[i] / n, vals[i])
    return _with_score(F, key, vals, counts, n, best, known, chance, name_p)


def _with_score(F, key, vals, counts, n, best, known, chance, name_p) -> dict:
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
