"""DECIDE: how the brain gets from a picture of the match to one pick. It argues; it does not hand out percentages.

It can work out some 170 markets, and speaks in plain CLAIMS taken from them, one idea each ("Arsenal to win", "over 2.5
goals", "Leeds to score first"). Then it tries to break each claim:

  the minds     four minds that studied apart, each asked with its own eyes, again after hearing the bookmakers, and once more
                when the line-ups and referee are known. One mind that doesn't believe it, and the claim falls.
  the juries    each mind calls up the past matches that felt most like this one, as a jury. Every jury must say: yes, that is
                how it mostly went. One jury that saw otherwise, and the claim falls.

A claim must also be about THIS match: even its least convinced voice has to find it likelier here than in an ordinary match of
the competition. "Over 0.5 goals" stands nearly every time, and says nothing. Of what is left, on sale at 1.10 or more, the pick
is the claim that was hardest to break: the one whose least convinced voice is the most convinced. Where nothing is priced it falls back on the most telling claim: what sets this match apart most from an ordinary one. Where no claim survives
everything, the match is called open, and it gives the claim that came closest.
"""
from __future__ import annotations

import numpy as np
import torch

from .markets import CELLS, GRID, a1, a2, h1, h2, meaning
from .mind import COUNT, spread

H, A = "{h}", "{a}"


def _statements() -> list[tuple]:
    """(key, market number, line, the site's word for it, how we say it, family)"""
    r = [("home", 1, "", "Home", f"{H} to win"), ("draw", 1, "", "Draw", "Draw"), ("away", 1, "", "Away", f"{A} to win"),
         ("home_draw", 10, "", "Home or Draw", f"{H} or draw"), ("home_away", 10, "", "Home or Away", "No draw"), ("draw_away", 10, "", "Draw or Away", f"{A} or draw"),
         ("both", 29, "", "Yes", "Both teams to score"), ("not_both", 29, "", "No", "Not both teams to score")]
    ou = lambda key, mid, lines, say: [(f"{key}_{w}{str(x).replace('.', '')}", mid, f"total={x}", f"{w.title()} {x}", say.replace("{w}", w).replace("{x}", str(x))) for x in lines for w in ("over", "under")]
    up = lambda rows: [(k, m, l, o, s[0].upper() + s[1:]) for k, m, l, o, s in rows]
    r += up(ou("goals", 18, (1.5, 2.5, 3.5, 4.5), "{w} {x} goals"))
    r += ou("home", 19, (.5, 1.5, 2.5), H + " {w} {x} goals") + ou("away", 20, (.5, 1.5, 2.5), A + " {w} {x} goals")
    r = [(k, m, l, o, "result" if m in (1, 10) else "goals", s) for k, m, l, o, s in r]
    half = []
    for p, x12, dc, t, b, n in (("h1", 60, 63, 68, 75, "first half"), ("h2", 83, 85, 90, 95, "second half")):
        half += [(f"{p}_home", x12, "", "Home", f"{H} to win the {n}"), (f"{p}_draw", x12, "", "Draw", f"Draw in the {n}"), (f"{p}_away", x12, "", "Away", f"{A} to win the {n}"),
                 (f"{p}_home_draw", dc, "", "Home or Draw", f"{H} not to lose the {n}"), (f"{p}_draw_away", dc, "", "Draw or Away", f"{A} not to lose the {n}"),
                 (f"{p}_both", b, "", "Yes", f"Both teams to score in the {n}")]
        half += up(ou(p, t, (.5, 1.5), "{w} {x} goals in the " + n))
    half += [("more_h1", 52, "", "1st half", "More goals in the first half"), ("more_h2", 52, "", "2nd half", "More goals in the second half"), ("goal_each_half", 900984, "", "Yes", "A goal in each half"),
             ("home_either", 50, "", "Yes", f"{H} to win either half"), ("away_either", 51, "", "Yes", f"{A} to win either half"),
             ("home_both_halves", 56, "", "Yes", f"{H} to score in both halves"), ("away_both_halves", 57, "", "Yes", f"{A} to score in both halves")]
    r += [(k, m, l, o, "halves", s) for k, m, l, o, s in half]
    r += [(k, m, l, o, "corners", s) for k, m, l, o, s in up(ou("corners", 166, (7.5, 8.5, 9.5, 10.5, 11.5), "{w} {x} corners")) + ou("home_corners", 900300, (3.5, 4.5, 5.5), H + " {w} {x} corners")
          + ou("away_corners", 900301, (3.5, 4.5, 5.5), A + " {w} {x} corners") + [("corners_home", 162, "", "Home", f"{H} to have more corners"), ("corners_away", 162, "", "Away", f"{A} to have more corners")]]
    r += [(k, m, l, o, "cards", s) for k, m, l, o, s in up(ou("cards", 139, (2.5, 3.5, 4.5, 5.5), "{w} {x} bookings")) + ou("home_cards", 900304, (1.5, 2.5), H + " {w} {x} bookings") + ou("away_cards", 900305, (1.5, 2.5), A + " {w} {x} bookings")]
    r += [(k, m, l, o, "shots", s) for k, m, l, o, s in up(ou("shots", 900394, (22.5, 24.5, 26.5), "{w} {x} shots") + ou("sot", 900393, (7.5, 8.5, 9.5), "{w} {x} shots on target") + ou("fouls", 900342, (21.5, 23.5, 25.5), "{w} {x} fouls"))]
    r += [(k, m, l, o, "timing", s) for k, m, l, o, s in [("first_home", 8, "goalnr=1", "Home", f"{H} to score first"), ("first_away", 8, "goalnr=1", "Away", f"{A} to score first")]
          + up(ou("h1_corners", 177, (3.5, 4.5, 5.5), "{w} {x} corners in the first half")) + up(ou("h1_cards", 152, (.5, 1.5, 2.5), "{w} {x} bookings in the first half"))]
    return r


ROWS = _statements()
NAMES = [r[0] for r in ROWS]
SAY = {r[0]: r[5] for r in ROWS}
FAMILY = np.array([r[4] for r in ROWS])
SITE = {r[0]: (str(r[1]), r[2], r[3]) for r in ROWS}                             # where each one is on SportyBet and Football.com
_read = [meaning(*SITE[k]) for k in NAMES]
PIC = np.array([x[0] for x in _read])
WINS = {p: torch.tensor(np.stack([x[1] for x in _read if x[0] == p], 1), dtype=torch.float32) for p in dict.fromkeys(PIC)}
AT = {p: np.flatnonzero(PIC == p) for p in WINS}
_grid = {k: tuple(torch.tensor(x, dtype=torch.float32) for x in GRID[k]) for k in COUNT}


def picture(q: torch.Tensor, c: torch.Tensor) -> dict:
    """What a mind says -> a chance for every cell of every picture."""
    out = {"goals": q.exp()}
    for i, k in enumerate(COUNT):
        g = spread(c[:, None, i], _grid[k][0][None], _grid[k][1][None]).exp()
        out[k] = g / g.sum(1, keepdim=True)
    return out


def chances(q: torch.Tensor, c: torch.Tensor) -> np.ndarray:
    """What a mind says -> the chance of every statement [matches, statements]"""
    p, out = picture(q, c), np.zeros((len(q), len(NAMES)))
    for k, at in AT.items():
        out[:, at] = (p[k] @ WINS[k]).numpy()
    return np.clip(out, 1e-6, 1 - 1e-6)


def won(x: dict) -> np.ndarray:
    """What happened (mind.look) -> which statements came true: 1, 0, or nan where it was never recorded."""
    n = len(x["y"])
    out = np.full((n, len(NAMES)), np.nan)
    w = WINS["goals"].numpy()
    out[:, AT["goals"]] = w[x["y"]]
    full = np.array([len({w[z, j] for z in range(CELLS) if (h1 + h2)[z] == a and (a1 + a2)[z] == b}) == 1 for j in range(w.shape[1]) for a, b in ((2, 1), (1, 1), (0, 2), (3, 0), (1, 3))]).reshape(w.shape[1], -1).all(1)
    rough = ~x["known"]                                                          # no half-time score: only what the final score settles
    hg, ag = x["final"] // 8, x["final"] % 8
    place = {(a, b): next(z for z in range(CELLS) if min((h1 + h2)[z], 7) == a and min((a1 + a2)[z], 7) == b) for a in range(8) for b in range(8)}
    if rough.any():
        z = np.array([place[a, b] for a, b in zip(hg[rough], ag[rough])])
        out[np.ix_(rough, AT["goals"])] = np.where(full, w[z], np.nan)
    for k, side in (("first_home", 1), ("first_away", 2)):                       # who scored first is a fact of its own
        out[:, NAMES.index(k)] = np.where(np.isnan(x["first"]), np.nan, x["first"] == side)
    for i, k in enumerate(COUNT):
        c = x["count"][:, i]
        ok = ~np.isnan(c[:, 0])
        cap = int(np.sqrt(len(GRID[k][0])))
        cell = (np.minimum(c[ok, 0], cap - 1) * cap + np.minimum(c[ok, 1], cap - 1)).astype(int)
        out[np.ix_(ok, AT[k])] = WINS[k].numpy()[cell]
    return out


def learned(p: np.ndarray, usual: np.ndarray) -> np.ndarray:
    """How much the brain has learned towards each statement (bits). Less likely than usual: nothing to say."""
    u = np.clip(usual, 1e-6, 1 - 1e-6)
    k = p * np.log2(p / u) + (1 - p) * np.log2((1 - p) / (1 - u))
    return np.where(p > u, k, 0.0)


ALIKE, JURIES = 64, 1                             # how many past matches each mind calls up, and into how many juries


def recall(now: np.ndarray, then: np.ndarray, came: np.ndarray) -> np.ndarray:
    """The past matches that felt most like this one to a mind, as juries: how did each claim turn out for them?
    now [matches, impression], then [past, impression], came [past, claims] -> [juries, matches, claims]"""
    mu, sd = then.mean(0), then.std(0) + 1e-6
    a, b = (torch.tensor((z - mu) / sd, dtype=torch.float32) for z in (now, then))
    yes, ok, size, out = torch.tensor(np.nan_to_num(came), dtype=torch.float32), torch.tensor(~np.isnan(came), dtype=torch.float32), (b ** 2).sum(1), []
    for i in range(0, len(a), 1000):
        k = (size[None] - 2 * a[i:i + 1000] @ b.T).topk(min(ALIKE, len(b)), largest=False).indices
        out.append(torch.stack([yes[k[:, j::JURIES]].sum(1) / ok[k[:, j::JURIES]].sum(1).clamp(min=1) for j in range(JURIES)]))
    return torch.cat(out, 1).numpy()


def decide(minds: np.ndarray, juries: np.ndarray, usual: np.ndarray, may: np.ndarray | None = None, priced: np.ndarray | None = None) -> tuple:
    """`priced` [matches]: the claims allowed are all on sale at a fair price, so the hardest to break is chosen.
    minds [readings, matches, claims], juries [juries, matches, claims] -> (the claim chosen, did it survive everything,
    which claims are still standing). `usual` is nan where a competition has no record of a claim: then it keeps quiet."""
    ok = ~np.isnan(usual) & (True if may is None else may)
    voices = np.concatenate([minds > .5, juries > .5])
    telling = learned(minds.mean(0), np.nan_to_num(usual, nan=.5))
    stands = voices.all(0)
    score = np.where(ok, voices.mean(0), -1.0)                                # nothing survived: the one with the most voices behind it
    if priced is not None:
        least = np.concatenate([minds, juries]).min(0)
        about = least > np.nan_to_num(usual, nan=9.)                          # likelier here than usual, whoever you ask
        telling = np.where(priced[:, None], np.where(about, 1 + least, telling / 10), telling)
    best = np.where(ok & stands, 10 + telling, np.where(score >= score.max(1, keepdims=True) - 1e-9, telling, -1.0))
    best = np.where(ok, best, -2.0)
    j = best.argmax(1)
    return j, stands[np.arange(len(j)), j], stands
