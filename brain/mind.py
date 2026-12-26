"""UNDERSTAND: the brain itself.

Every club has a living memory: a list of numbers whose meaning nobody chose. After each match the brain rewrites the
memories of both clubs, from what happened, what the bookmakers expected, how their price moved before kickoff, and the
memory of the opponent it happened against. So a win over a strong side is remembered differently from a win over a weak
one, and strength travels from club to club across leagues and cups without any rating, table or formula being given.

Before a match it looks at the two memories, the rest each side has had, the ground and the competition, and answers with
one picture of the match: how likely each way the goals can fall is (each side, each half), and how many corners, bookings,
shots, shots on target and fouls each side will have. Every bet is read off that one picture (brain/markets.py), so no two
answers about a match can disagree. It answers twice: with its own eyes only, and again after hearing the bookmakers' price.

It was shown what happened, in the order it happened, and nothing else. What matters, it had to find.
"""
from __future__ import annotations


import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F

from .collect import STATS, STORE
from . import clubs as towns, people
from .markets import A1, A2, CELLS, GRID, a1, a2, h1, h2

EXTRA = {"k1": 2.5, "b1": 1., "late": .7}                               # first-half corners and bookings, goals after the 75th minute
G = 8                       # final scores 0..7 a side, where the half-time score was never recorded
COUNT = ["corners", "cards", "shots", "sot", "fouls", "corners1", "cards1"]     # the last two: in the first half
SIZE = 64                   # numbers in a memory
SLOW = 32                   # of those, how many hold a club's character, which changes over years; the rest hold its form
LOOKS = (1 / 3, 1 / 3, 1 / 3)     # how much each lesson counts: its own eyes, told the price, told the line-ups
DECAY = 1e-2
SIDE = .1                   # how much the counts (corners, bookings, shots...) count beside the goals
LEAN, ROLL, HUSH, VEIL = False, False, 0., 0.
WINDOW = 10                 # days lived between one lesson and the next
SCALE = {"g": 1.5, "ht": .8, "s": 12, "st": 4.5, "c": 5, "f": 12, "y": 2, "r": 1, "xg": 1.5}
PLAY = {"ball": 50, "passes": 420, "passes_ok": 340, "long": 60, "crosses": 18, "tackles": 17, "steals": 9, "clear": 24, "offside": 2, "saves": 3, "blocked": 3}     # how they played
SEEN = ["g"] + STATS + list(EXTRA) + list(PLAY)
SCALE |= EXTRA | PLAY
torch.set_num_threads(2)


def fair(*odds) -> np.ndarray:
    """Prices -> chances, with the bookmaker's cut taken out."""
    p = 1 / np.stack([np.asarray(o, float) for o in odds], 1)
    return p / p.sum(1, keepdims=True)


def logs(p: np.ndarray) -> np.ndarray:
    return np.nan_to_num(np.log(np.clip(p, .005, 1)) + 1, nan=0.0)


def look(m: pd.DataFrame) -> dict:
    """The match table as arrays. `price` is what can be known when picking; `after` is only seen once the match is over."""
    m = m.reindex(columns=[*m.columns, *[c for c in ("hg", "ag") if c not in m]])
    n, col = len(m), lambda c: pd.to_numeric(m[c], errors="coerce").to_numpy(float) if c in m else np.full(len(m), np.nan)
    o, ou = fair(col("o1"), col("ox"), col("o2")), fair(col("oo"), col("ou"))
    c, cu = fair(col("c1"), col("cx"), col("c2")), fair(col("co"), col("cu"))
    has, hasou, moved = ~np.isnan(o[:, 0]), ~np.isnan(ou[:, 0]), np.nan_to_num(c - o)
    price = np.concatenate([logs(o), logs(ou[:, :1]), has[:, None], hasou[:, None]], 1)
    f = {"g": (col("hg"), col("ag"))} | {k: (col(k + "h"), col(k + "a")) for k in SEEN[1:]}
    views = []
    for me, him in ((0, 1), (1, 0)):
        v = []
        for k in SEEN:
            x = np.stack([f[k][me], f[k][him]], 1) / SCALE[k]
            v += [np.nan_to_num(x), ~np.isnan(x[:, :1])]
        flip = [0, 1, 2] if me == 0 else [2, 1, 0]
        v += [price[:, flip], price[:, 3:], moved[:, flip] * 10, np.nan_to_num(cu[:, :1] - ou[:, :1]) * 10, np.full((n, 1), me == 0), (col("first") == me + 1)[:, None], (col("first") == him + 1)[:, None]]
        views.append(np.concatenate(v, 1).astype("float32"))
    hg, ag, hh, ha = (np.nan_to_num(x) for x in (col("hg"), col("ag"), col("hth"), col("hta")))
    known = ~np.isnan(col("hth")) & (hh <= hg) & (ha <= ag)
    y = ((np.minimum(hh, A1 - 1) * A1 + np.minimum(ha, A1 - 1)) * A2 + np.minimum(hg - hh, A2 - 1).clip(0)) * A2 + np.minimum(ag - ha, A2 - 1).clip(0)
    final = np.minimum(hg, G - 1) * G + np.minimum(ag, G - 1)
    many = {"corners": f["c"], "cards": tuple(f["y"][s] + 2 * f["r"][s] for s in (0, 1)), "shots": f["s"], "sot": f["st"], "fouls": f["f"], "corners1": f["k1"], "cards1": f["b1"]}
    count = np.stack([many[k][s] for k in COUNT for s in (0, 1)], 1).reshape(n, len(COUNT), 2)
    count[np.isnan(count).any(2) | (count[:, :, :].sum(2) == 0) & np.isin(COUNT, ["corners", "shots", "sot", "fouls"])] = np.nan     # none at all: never counted
    return {"price": price.astype("float32"), "after": views, "y": y.astype("int64"), "known": known, "final": final.astype("int64"),
            "count": count.astype("float32"), "neutral": np.nan_to_num(col("neutral")).astype("float32"), "first": col("first").astype("float32")}


USUAL = np.array([10, 4, 25, 9, 24, 4.7, 1.4], "float32")        # as in COUNT: until a competition shows its own


def lately(day: np.ndarray, comp: np.ndarray, count: np.ndarray, ncomp: int) -> tuple[np.ndarray, np.ndarray]:
    """Football changes: what is normal in each competition these days (its last 200 matches or so), as it stood before each
    match. -> (per match, and now)"""
    now, seen, out = np.tile(USUAL, (ncomp, 1)), np.zeros((ncomp, len(USUAL))), np.zeros((len(day), len(USUAL)), "float32")
    tot = count.sum(2)
    for idx in np.split(np.arange(len(day)), np.flatnonzero(np.diff(day)) + 1):
        out[idx] = now[comp[idx]]
        for i in idx:
            c, ok = comp[i], ~np.isnan(tot[i])
            seen[c, ok] += 1
            now[c, ok] += (tot[i, ok] - now[c, ok]) * np.maximum(1 / 200, 1 / (seen[c, ok] + 5))
    return out, now


class Mind(nn.Module):
    def __init__(self, seen: int, comps: int, size: int | None = None, slow: int | None = None):
        super().__init__()
        size, slow = size or SIZE, SLOW if slow is None else slow
        self.size, self.slow = size, slow
        self.born = nn.Embedding(comps, size)                          # what it assumes of a club it has never met, by competition
        self.place = nn.Embedding(comps, 12)
        self.notice = nn.Sequential(nn.Linear(seen + size + 12, size), nn.GELU())
        self.form = nn.GRUCell(size, size - slow)
        self.character = nn.GRUCell(size, slow) if slow else None
        if slow:                                                       # starts out reluctant to change its mind about who a club is
            with torch.no_grad():
                self.character.bias_ih[slow:2 * slow] += 3.
        self.view = nn.Sequential(nn.Linear(size * 2 + 12 + 5 + 2 * people.FULL + 4 + towns.SIZE + 4 * len(MANNER), 128), nn.GELU(), nn.Dropout(.1), nn.Linear(128, 64), nn.GELU())
        self.hear = nn.Sequential(nn.Linear(6 + 64, 64), nn.GELU())
        self.goals = nn.Linear(64 + 64 + 6, 4)
        self.shape = nn.Linear(64 + 64 + 6, A1 * A1 + A2 * A2 + G * G)
        self.tie = nn.Parameter(torch.zeros(CELLS))                    # how the two halves hang together, in every match
        self.count = nn.Linear(64 + 64 + 6, len(COUNT) * 4)
        nn.init.normal_(self.born.weight, 0, .05)
        nn.init.zeros_(self.shape.weight); nn.init.zeros_(self.shape.bias)
        nn.init.zeros_(self.count.weight)
        with torch.no_grad():                                          # start from what is normal lately
            self.count.bias.copy_(torch.tensor([[0., 2.5, .1, 3.]] * len(COUNT)).flatten())
        cell = torch.tensor(np.stack([h1, a1, h2, a2]))
        self.register_buffer("k", cell.float(), persistent=False)
        self.register_buffer("lf", torch.lgamma(cell.float() + 1).sum(0), persistent=False)
        self.register_buffer("first", cell[0] * A1 + cell[1], persistent=False)
        self.register_buffer("second", cell[2] * A2 + cell[3], persistent=False)
        self.register_buffer("end", (cell[0] + cell[2]).clamp(max=G - 1) * G + (cell[1] + cell[3]).clamp(max=G - 1), persistent=False)

    def judge(self, h, a, comp, gaps, neutral, price, normal, who, ref, round_):
        """Two memories and today's facts -> how likely each way the goals can fall is (as logs), the counts, and its impression
        of the match. `who`: who is missing. `ref`: what the referee is like (zeros: not named yet).
        `round_`: what surrounds the match: the table, the managers, the journey."""
        if self.training and VEIL:
            round_ = torch.cat([round_[:, :towns.SIZE], round_[:, towns.SIZE:] * (torch.rand(len(h), 1) > VEIL)], 1)
        v = self.view(torch.cat([h, a, self.place(comp), gaps, neutral[:, None], who, ref, round_], 1))
        z = torch.cat([v, self.hear(torch.cat([price, v], 1)), price], 1)
        w = self.shape(z)
        x, y, e = w[:, :A1 * A1], w[:, A1 * A1:A1 * A1 + A2 * A2], w[:, -G * G:]
        cells = self.goals(z).clamp(-4, 2) @ self.k - self.lf + x[:, self.first] + y[:, self.second] + e[:, self.end] + self.tie
        c = self.count(z).view(-1, len(COUNT), 4)
        return F.log_softmax(cells, 1), torch.cat([c[..., :1] + normal.log()[..., None], c[..., 1:]], 2), v

    def remember(self, mine, his, comp, seen):
        if self.training and HUSH:
            seen = F.dropout(seen, HUSH)
        x = self.notice(torch.cat([seen, his, self.place(comp)], 1))
        f = self.form(x, mine[:, self.slow:])
        return torch.cat([self.character(x, mine[:, :self.slow]), f], 1) if self.slow else f


def spread(c: torch.Tensor, h: torch.Tensor, a: torch.Tensor) -> torch.Tensor:
    """Log chance that the sides have h and a of something: how many there are in all, then how they are shared."""
    m, r, s, k = c[..., 0].clamp(-2, 5), c[..., 1].clamp(-1, 6).exp(), torch.sigmoid(c[..., 2]), c[..., 3].clamp(0, 7).exp()
    n, lg = h + a, torch.lgamma
    p, q = s * k, (1 - s) * k
    mu = m.exp()
    whole = lg(n + r) - lg(r) - lg(n + 1) + r * torch.log(r / (r + mu)) + n * torch.log(mu / (r + mu))
    share = lg(n + 1) - lg(h + 1) - lg(a + 1) + lg(h + p) + lg(a + q) - lg(n + k) + lg(k) - lg(p) - lg(q)
    return whole + share


def lesson(q: torch.Tensor, c: torch.Tensor, v: torch.Tensor, t: dict, idx, end: torch.Tensor) -> torch.Tensor:
    """How surprised it was by what happened."""
    ok = t["known"][idx]
    out = F.nll_loss(q[ok], t["y"][idx][ok], reduction="sum")
    if (~ok).any():                                                      # only the final score is known: any way there counts
        out = out - torch.logsumexp(q[~ok].masked_fill(end[None] != t["final"][idx][~ok][:, None], -1e9), 1).sum()
    x = t["count"][idx]
    have = ~torch.isnan(x[..., 0])
    if have.any():
        out = out - SIDE * spread(c[have], x[have][:, 0], x[have][:, 1]).sum()
    return out


MANNER = ["ball", "long", "crosses", "tackles", "steals", "s", "st", "c", "f", "ht"]      # what makes a portrait of how a club plays


def manner(m: pd.DataFrame, day: np.ndarray, comp: np.ndarray, h: np.ndarray, a: np.ndarray, nclub: int, ncomp: int) -> tuple[np.ndarray, np.ndarray]:
    """How each club plays and what it allows, over its last twenty matches or so, against what is normal in its competition
    lately: a settled portrait, not the noise of one match. -> (before each match [home, away], and now)"""
    k = len(MANNER)
    X = np.stack([np.stack([pd.to_numeric(m[c + s], errors="coerce").to_numpy(float) if c + s in m else np.full(len(m), np.nan) for c in MANNER], 1) for s in "ha"], 1)      # [match, side, thing]
    norm, seen = np.ones((ncomp, k)), np.zeros((ncomp, k))
    me, n = np.zeros((nclub, 2 * k)), np.zeros((nclub, 2 * k))
    out = np.zeros((len(m), 2, 2 * k), "float32")
    see = lambda c: me[c] * np.minimum(n[c] / 6, 1)                              # hardly seen yet: hardly any opinion
    for idx in np.split(np.arange(len(day)), np.flatnonzero(np.diff(day)) + 1):
        out[idx, 0], out[idx, 1] = see(h[idx]), see(a[idx])
        for i in idx:
            x, c = X[i], comp[i]
            t = x.mean(0)
            ok = ~np.isnan(t)
            if not ok.any():
                continue
            seen[c, ok] += 1
            norm[c, ok] += (t[ok] - norm[c, ok]) / np.minimum(seen[c, ok], 200)
            z = np.clip((x - norm[c]) / np.maximum(norm[c], .3), -1.5, 1.5)
            for q, own, opp in ((h[i], z[0], z[1]), (a[i], z[1], z[0])):
                v = np.concatenate([own, opp]); g = ~np.isnan(v)
                n[q, g] += 1
                me[q, g] += (v[g] - me[q, g]) / np.minimum(n[q, g], 20)
    return out.reshape(len(m), -1), see(np.arange(nclub)).astype("float32")


def gaps(last: np.ndarray, day: int) -> np.ndarray:
    d = np.clip(day - last, 0, 400).astype("float32")
    return np.stack([np.log1p(d) / 3, (d <= 4).astype("float32")], 1)


class History:
    """The table, numbered: clubs, competitions and the days in order."""

    def __init__(self, m: pd.DataFrame, clubs: list | None = None, comps: list | None = None):
        self.m = m
        self.clubs = clubs or sorted(set(m.home) | set(m.away))
        self.comps = comps or sorted(set(m.comp))
        ci, pi = {c: i for i, c in enumerate(self.clubs)}, {c: i for i, c in enumerate(self.comps)}
        self.h, self.a = m.home.map(ci).to_numpy(), m.away.map(ci).to_numpy()
        self.c = m.comp.map(pi).to_numpy()
        self.day = (m.date - pd.Timestamp("2000-01-01")).dt.days.to_numpy()
        self.x = look(m)
        self.t = {k: torch.from_numpy(v) for k, v in self.x.items() if k != "after"}
        normal, self.normal = lately(self.day, self.c, self.x["count"], len(self.comps))
        self.t["normal"] = torch.from_numpy(normal)
        ctx, self.house = people.context(m, self.x["count"], normal)
        self.t |= {k: torch.from_numpy(v) for k, v in ctx.items()}
        near, self.town = towns.context(m)
        self.ways, self.ways_now = manner(m, self.day, self.c, self.h, self.a, len(self.clubs), len(self.comps)) if ROLL else (np.zeros((len(m), 4 * len(MANNER)), "float32"), None)
        self.t["round"] = torch.from_numpy(np.concatenate([near, self.ways], 1))
        n = people.FULL                                                 # a result is remembered together with who was missing on each side
        self.after = [torch.from_numpy(v) for v in self.x["after"]] if LEAN else [torch.from_numpy(np.concatenate([v, ctx["sure"][:, a:a + n], ctx["sure"][:, b:b + n], ctx["ref"], near], 1)) for v, a, b in zip(self.x["after"], (0, n), (n, 0))]
        cut = np.flatnonzero(np.diff(self.day)) + 1
        self.days = np.split(np.arange(len(m)), cut)


def load() -> pd.DataFrame:
    m = pd.read_csv(STORE / "matches.csv.gz", parse_dates=["date"], low_memory=False, dtype={"season": str})
    m = m[m.home != m.away]
    # a club plays once a day: anything else is the same match told twice
    k = pd.concat([m[["date", "home"]].rename(columns={"home": "t"}), m[["date", "away"]].rename(columns={"away": "t"})])
    dup = k.duplicated(keep="first")
    return people.enrich(m[~(dup.iloc[:len(m)].to_numpy() | dup.iloc[len(m):].to_numpy())].reset_index(drop=True))


def live(net: Mind, H: History, start=None, opt=None, sch=None, stop: int | None = None, learn_until: int | None = None,
         window: int = WINDOW, out: int | None = None, read=None, looks=(0, 1, 2)):
    """Walk through the days in order: judge each match before seeing it, then remember it. With `opt`, learn on the way.
    `out`: from that row on, `read` what it says of each match, three times (own eyes; the price; line-ups and referee).
    -> (memories and when each club last played, [those three], how surprised it was on average)"""
    n = len(H.clubs)
    S, last, met = start or (None, np.full(n, -10_000), np.zeros(n, bool))
    if S is None:
        S = torch.zeros(n, net.size)
    P = [[], [], []] if out is not None else None
    loss, seen, since, total, count = 0.0, 0, 0, 0.0, 0
    for idx in H.days[:stop]:
        d = H.day[idx[0]]
        h, a, c = H.h[idx], H.a[idx], torch.from_numpy(H.c[idx])
        for who in (h, a):                                               # clubs met for the first time
            new = ~met[who]
            if new.any():
                w = torch.from_numpy(who[new])
                S = S.index_copy(0, w, net.born(c[torch.from_numpy(new)]))
                met[who[new]] = True
        ht, at = torch.from_numpy(h), torch.from_numpy(a)
        mh, ma = S[ht], S[at]
        gp = torch.from_numpy(np.concatenate([gaps(last[h], d), gaps(last[a], d)], 1))
        price, neu, nor, maybe, sure, ref, rnd = (H.t[k][idx] for k in ("price", "neutral", "normal", "maybe", "sure", "ref", "round"))
        # three times: with its own eyes; told the price; and told the line-ups and the referee too
        asked = ((torch.zeros_like(price), maybe, ref * 0), (price, maybe, ref * 0), (price, sure, ref))
        if out is not None and idx[0] >= out:
            for i in looks:
                x, who, r = asked[i]
                P[i].append(read(*net.judge(mh, ma, c, gp, neu, x, nor, who, r, rnd)))
        elif opt and (learn_until is None or d < learn_until):
            for (x, who, r), w in zip(asked, LOOKS):
                loss = loss + w * lesson(*net.judge(mh, ma, c, gp, neu, x, nor, who, r, rnd), H.t, idx, net.end)
            seen += len(idx)
        S = S.index_copy(0, torch.cat([ht, at]), torch.cat([net.remember(mh, ma, c, H.after[0][idx]), net.remember(ma, mh, c, H.after[1][idx])]))
        last[h], last[a] = d, d
        since += 1
        if opt and since >= window:
            if seen:
                opt.zero_grad(); (loss / seen).backward()
                nn.utils.clip_grad_norm_(net.parameters(), 1.0); opt.step(); sch.step()
                total += float(loss.detach()); count += seen
            loss, seen, since = 0.0, 0, 0
            S = S.detach()
    return (S.detach(), last, met), P and [np.concatenate(p) for p in P if p], total / max(count, 1)


def school(H: History, epochs: int, seed: int, learn_until: int | None = None, say=lambda *a: None, check=None) -> Mind:
    """Teach one mind: live through the whole history `epochs` times."""
    torch.manual_seed(seed); np.random.seed(seed)
    net = Mind(H.after[0].shape[1], len(H.comps))
    opt = torch.optim.AdamW(net.parameters(), lr=2e-3, weight_decay=DECAY)
    stop = next((i for i, d in enumerate(H.days) if learn_until and H.day[d[0]] >= learn_until), None)
    steps = epochs * (len(H.days[:stop]) // WINDOW)
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, 3e-3, total_steps=steps + epochs + 5, pct_start=.15)
    for e in range(epochs):
        net.train()
        _, _, l = live(net, H, opt=opt, sch=sch, stop=stop, learn_until=learn_until)
        say(e, round(l, 4), *(check(net) if check else ()))
    return net.eval()
