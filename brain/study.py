"""THE STUDY, every night: once a sport's day has been played, its minds learn everything again from the start, that day included.

    python -m brain.study football        (or basketball, hockey, gridiron, tennis)

They study beside the ones in use and only take their place if they read the last four months no worse: a bad night at school never
reaches the picks. What happened is written to study/<sport>.json, for the owner's app.
"""
from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import torch

from . import choose as C
from . import learn, mind
from . import sense as S
from .collect import ROOT, STORE

MONTHS, SLACK = 120, 1.01                       # how far back the comparison looks, in days; and what counts as "no worse"


def surprise(said: np.ndarray, W: np.ndarray) -> float:
    """How surprised it was by what really happened, over every claim it could make"""
    p, k = np.clip(said, .001, .999), ~np.isnan(W)
    return float(-np.where(W == 1, np.log(p), np.log(1 - p))[k].mean())


def football(folder: str) -> float:
    team = learn.minds(folder)
    H = mind.History(mind.load(), comps=team[0][1]); at = int((H.day < H.day.max() - MONTHS).sum())
    with torch.no_grad():
        said = np.mean([mind.live(net, H, out=at, read=lambda q, c, v: C.chances(q, c), looks=(1,))[1][0] for net, _ in team], 0)
    return surprise(said, C.won(H.x)[at:])


def other(sport: str, folder: str) -> float:
    net, comps = S.minds(sport, folder)
    H = S.Past(S.load(sport)[0], sport, comps=comps, sd=net.sd.numpy()); at = int((H.day < H.day.max() - MONTHS).sum())
    with torch.no_grad():
        said = S.live(net, H, out=at, looks=(1,))[1][0].mean(0)[:, :len(S.CLAIMS[sport])]
    return surprise(said, S.won(H.x, sport)[at:])


def study(sport: str) -> dict:
    hold = STORE if sport == "football" else S.HOLD
    if sport == "football":
        learn.teach(None, "minds_new"); games, last = len(m := mind.load()), str(m.date.max().date())
        old, new = football("minds"), football("minds_new")
    else:
        d = S.load(sport, fresh=True)[0]; games, last = len(d), str(d.day.max().date())
        S.teach(sport, None, "minds_new"); old, new = other(sport, "minds"), other(sport, "minds_new")
    better = new <= old * SLACK
    if better:
        for p in (hold / "minds_new").glob("*.pt" if sport == "football" else f"{sport}.pt"):
            shutil.move(p, hold / "minds" / p.name)
    print(sport, "surprise", round(old, 5), "->", round(new, 5), "| the new minds take over" if better else "| the old minds stay")
    return {"at": int(datetime.now(ZoneInfo("Africa/Lagos")).timestamp() * 1000), "games": games, "last": last, "took": better}


if __name__ == "__main__":
    s = sys.argv[1]; out = study(s)
    (ROOT / "study").mkdir(exist_ok=True); (ROOT / "study" / f"{s}.json").write_text(json.dumps(out))
