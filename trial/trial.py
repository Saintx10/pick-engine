"""Which way of learning gives the brain the best judgement? Studied to June 2023, asked about the season after. For us, not for the app."""
import json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np, pandas as pd, torch
sys.path.insert(0, os.getcwd())
from brain import choose as C, mind as M
from brain.leagues import AMERICAS, TOP
CFG = json.loads(os.environ["CFG"])
def setup():
    for k, v in CFG.items():
        if hasattr(M, k): setattr(M, k, tuple(v) if isinstance(v, list) else v)
    if CFG.get("NOPLAY"):
        for k in M.PLAY: M.SEEN.remove(k)
day = lambda d: (pd.Timestamp(d) - pd.Timestamp("2000-01-01")).days
def one(seed):
    setup(); torch.set_num_threads(1); H = M.History(M.load()); m = H.m
    a, b = int((m.date < "2023-07-01").sum()), int((m.date < "2024-07-01").sum())
    log = []
    net = M.school(H, CFG.get("EPOCHS", 6), seed, day("2023-07-01"), say=lambda e, l, *z: log.append(l))
    stop = next(i for i, d in enumerate(H.days) if d[0] >= b)
    with torch.no_grad(): P = M.live(net, H, out=a, stop=stop, read=lambda q, c, v: C.chances(q, c))[1]
    return [p.astype("float32") for p in P], log
if __name__ == "__main__":
    t = time.time()
    with ProcessPoolExecutor(4) as ex: R = list(ex.map(one, range(4)))
    setup(); m = M.load(); a, b = int((m.date < "2023-07-01").sum()), int((m.date < "2024-07-01").sum())
    W, x = C.won(M.look(m.iloc[a:b])), m.iloc[a:b]
    ok = x.comp.isin([v[1] for v in {**TOP, **AMERICAS}.values()]).to_numpy(); w = W[ok]; z = ~np.isnan(w)
    res = np.where(x.hg > x.ag, 0, np.where(x.hg == x.ag, 1, 2))[ok]
    def s(p):
        p = p[ok]; r = -np.log(p[np.arange(len(p)), res]).mean(); e = -(w * np.log(p) + (1 - w) * np.log(1 - p))
        return [round(float(r), 4)] + [round(float(np.nanmean(e[:, C.FAMILY == f])), 4) for f in dict.fromkeys(C.FAMILY)]
    print("RESULT", json.dumps({"cfg": CFG, "minutes": round((time.time() - t) / 60, 1), "learned": R[0][1],
          "eyes": s(np.mean([r[0][0] for r in R], 0)), "eyes_alone": round(float(np.mean([s(r[0][0])[0] for r in R])), 4),
          "price": s(np.mean([r[0][1] for r in R], 0)), "lineups": s(np.mean([r[0][2] for r in R], 0))}))
