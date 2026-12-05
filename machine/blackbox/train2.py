"""Teach brain v2: every market at once, from real outcomes, one standard for all."""
from __future__ import annotations

import math
import time

import numpy as np
import torch
import torch.nn.functional as F_

from .feed import GOALS
from .model import BlackBox2

torch.set_num_threads(2)


def batch(D, L, idx):
    t = lambda a, dt=torch.float32: torch.as_tensor(a[idx], dtype=dt)
    now = torch.cat([t(D["now"]), t(D["ctx"])], 1)
    return (t(D["seq_h"]), t(D["seq_a"]), t(D["fixture"]), now, t(D["league"], torch.long),
            t(D["hg"], torch.long), t(D["ag"], torch.long), t(L["Y"]), t(L["OK"]))


def loss_of(model, b):
    sh, sa, fx, now, lg, hg, ag, Y, OK = b
    score, _, mk = model(sh, sa, fx, now, lg)
    l_score = F_.cross_entropy(score, hg * GOALS + ag)
    bce = F_.binary_cross_entropy_with_logits(mk, Y, reduction="none")
    l_mk = (bce * OK).sum() / OK.sum().clamp(min=1)
    return l_score + 4.0 * l_mk, l_mk


def fit(D, L, tr, va, epochs=12, bs=512, lr=2e-3, seed=7, log=print):
    torch.manual_seed(seed)
    np.random.seed(seed)
    model = BlackBox2(len(D["leagues"]), L["Y"].shape[1], D["now"].shape[1] + D["ctx"].shape[1])
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lr, total_steps=epochs * math.ceil(len(tr) / bs))
    best, state = 9e9, None
    for ep in range(epochs):
        t0 = time.time()
        model.train()
        perm = np.random.permutation(tr)
        for s in range(0, len(perm), bs):
            loss, _ = loss_of(model, batch(D, L, perm[s:s + bs]))
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
        model.eval()
        with torch.no_grad():
            v = np.mean([loss_of(model, batch(D, L, va[s:s + 4096]))[1].item() for s in range(0, len(va), 4096)])
        log(f"epoch {ep + 1}: market loss on held-out matches {v:.5f} ({time.time() - t0:.0f}s)")
        if v < best:
            best, state = v, {k: x.clone() for k, x in model.state_dict().items()}
    model.load_state_dict(state)
    return model, best


def predict(model, D, L, idx, chunk=4096):
    model.eval()
    P, G, R = [], [], []
    with torch.no_grad():
        for s in range(0, len(idx), chunk):
            sh, sa, fx, now, lg, *_ = batch(D, L, idx[s:s + chunk])
            score, rates, mk = model(sh, sa, fx, now, lg)
            P.append(torch.sigmoid(mk).numpy())
            G.append(torch.softmax(score, 1).reshape(-1, GOALS, GOALS).numpy())
            R.append(torch.exp(rates).numpy())
    return np.concatenate(P), np.concatenate(G), np.concatenate(R)
