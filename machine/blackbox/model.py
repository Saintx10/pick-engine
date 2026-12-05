"""The black box: a memory for every club, learned, not written.

Each club's last matches go through the same recurrent memory (a GRU), oldest to
newest; what it keeps and what it lets go is learned from 200,000 matches, not
chosen by anyone. The two memories, the league and what is known before kick-off
are read together, and the brain answers with:

    every scoreline from 0-0 to 6-6 (6 meaning 6 or more), as one distribution
    each side's corners and cards (as rates)

Everything else (every market, the simulations, the number) is read off those.
"""
from __future__ import annotations

import torch
from torch import nn

from .feed import GOALS, NOW, STEP

HIDDEN = 64


class BlackBox(nn.Module):
    def __init__(self, n_leagues: int, hidden: int = HIDDEN):
        super().__init__()
        self.memory = nn.GRU(len(STEP), hidden, batch_first=True)
        self.league = nn.Embedding(n_leagues + 64, 16)       # room for leagues it meets later
        width = 2 * hidden + hidden + 16 + len(NOW)
        self.read = nn.Sequential(nn.Linear(width, 256), nn.GELU(), nn.Dropout(0.1),
                                  nn.Linear(256, 128), nn.GELU())
        self.score = nn.Linear(128, GOALS * GOALS)
        self.rates = nn.Linear(128, 4)                       # log-rates: corners h/a, cards h/a

    def remember(self, seq):
        _, h = self.memory(seq)
        return h[-1]

    def forward(self, seq_h, seq_a, now, league):
        mh, ma = self.remember(seq_h), self.remember(seq_a)
        z = torch.cat([mh, ma, mh * ma, self.league(league), now], 1)
        z = self.read(z)
        return self.score(z), self.rates(z), (mh, ma)


class BlackBox2(nn.Module):
    """Brain v2: three memories (each club's matches and the fixture's own meetings), the detective
    file, and one answer for every market at once, all read the same way: no market is favoured."""

    def __init__(self, n_leagues: int, n_markets: int, n_now: int, hidden: int = HIDDEN):
        super().__init__()
        self.memory = nn.GRU(len(STEP), hidden, batch_first=True)
        self.fixture = nn.GRU(len(STEP), 32, batch_first=True)
        self.league = nn.Embedding(n_leagues + 64, 16)
        width = 3 * hidden + 32 + 16 + n_now
        self.read = nn.Sequential(nn.Linear(width, 384), nn.GELU(), nn.Dropout(0.1),
                                  nn.Linear(384, 256), nn.GELU())
        self.score = nn.Linear(256, GOALS * GOALS)
        self.rates = nn.Linear(256, 4)
        self.markets = nn.Linear(256, n_markets)

    def forward(self, seq_h, seq_a, fx, now, league):
        _, h1 = self.memory(seq_h)
        _, h2 = self.memory(seq_a)
        _, h3 = self.fixture(fx)
        mh, ma = h1[-1], h2[-1]
        z = self.read(torch.cat([mh, ma, mh * ma, h3[-1], self.league(league), now], 1))
        return self.score(z), self.rates(z), self.markets(z)
