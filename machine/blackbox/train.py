"""Teach the black box from history: every match up to a cut, judged on the season after.

    python -m machine.blackbox.train --cut 2023-07-01 --until 2024-07-01   # blind test
"""
from __future__ import annotations

import argparse
import math
import pickle
import time

import numpy as np
import torch
import torch.nn.functional as F_

from .feed import GOALS
from .model import BlackBox

torch.set_num_threads(2)


def tensors(D, idx):
    t = lambda a, dt=torch.float32: torch.as_tensor(a[idx], dtype=dt)
    return (t(D["seq_h"]), t(D["seq_a"]), t(D["now"]), t(D["league"], torch.long),
            t(D["hg"], torch.long), t(D["ag"], torch.long), t(D["corners"]), t(D["cards"]))


def loss_of(model, batch):
    sh, sa, now, lg, hg, ag, co, ca = batch
    logits, rates, _ = model(sh, sa, now, lg)
    nll = F_.cross_entropy(logits, hg * GOALS + ag)
    extra = 0.0
    for k, y in ((0, co), (2, ca)):
        ok = ~torch.isnan(y[:, 0])
        if ok.any():
            lr = rates[ok][:, k:k + 2]
            extra = extra + F_.poisson_nll_loss(lr, y[ok], log_input=True, full=False)
    return nll + 0.2 * extra, nll


def fit(D, train_idx, val_idx, epochs=14, batch=512, lr=2e-3, seed=7, log=print):
    torch.manual_seed(seed)
    np.random.seed(seed)
    model = BlackBox(len(D["leagues"]))
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    steps = epochs * math.ceil(len(train_idx) / batch)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lr, total_steps=steps)
    V = tensors(D, val_idx)
    best, best_state = 9e9, None
    for ep in range(epochs):
        t0 = time.time()
        model.train()
        perm = np.random.permutation(train_idx)
        for s in range(0, len(perm), batch):
            b = tensors(D, perm[s:s + batch])
            loss, _ = loss_of(model, b)
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
        model.eval()
        with torch.no_grad():
            v = np.mean([loss_of(model, tuple(x[s:s + 4096] for x in V))[1].item() for s in range(0, len(val_idx), 4096)])
        log(f"epoch {ep + 1}: scoreline loss on the held-out season {v:.4f} ({time.time() - t0:.0f}s)")
        if v < best:
            best, best_state = v, {k: x.clone() for k, x in model.state_dict().items()}
    model.load_state_dict(best_state)
    return model, best


def predict(model, D, idx, chunk=4096):
    """Scoreline grids [n, GOALS, GOALS] and rates [n, 4] (corners h/a, cards h/a)."""
    model.eval()
    G, R = [], []
    with torch.no_grad():
        for s in range(0, len(idx), chunk):
            sh, sa, now, lg, *_ = tensors(D, idx[s:s + chunk])
            logits, rates, _ = model(sh, sa, now, lg)
            G.append(torch.softmax(logits, 1).reshape(-1, GOALS, GOALS).numpy())
            R.append(torch.exp(rates).numpy())
    return np.concatenate(G), np.concatenate(R)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--feed", default="/tmp/bb_feed.pkl")
    a.add_argument("--cut", default="2023-07-01")
    a.add_argument("--until", default="2024-07-01")
    a.add_argument("--epochs", type=int, default=14)
    a.add_argument("--out", default="/tmp/bb_model.pt")
    args = a.parse_args()
    D = pickle.load(open(args.feed, "rb"))
    date = D["frame"]["date"].to_numpy("datetime64[D]")
    ok = D["scored"] & (date >= np.datetime64("2002-01-01"))
    tr = np.where(ok & (date < np.datetime64(args.cut)))[0]
    va = np.where(ok & (date >= np.datetime64(args.cut)) & (date < np.datetime64(args.until)))[0]
    print(f"learning from {len(tr):,} matches; held-out season {len(va):,}")
    model, best = fit(D, tr, va, epochs=args.epochs)
    torch.save({"state": model.state_dict(), "leagues": D["leagues"], "cut": args.until}, args.out)
    print("best", round(best, 4))
