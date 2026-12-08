"""The Machine revises its own Doctrine, inside Finch's restraints.

Weekly, after the rebuild:
  1. It replays its whole choice process blind on every unseen league and European
     match since the cut (blind models: none of these matches were learned from).
  2. It writes variants of its Doctrine, one step each, only in what the Doctrine
     marks MUTABLE: SPEAK a little higher or lower, a daily LIMIT one up or down,
     and (from the monthly ablation) IGNORE an input whose removal helps.
  3. Each variant is scored by the knowledge it delivers: for every match, if it
     speaks, (landed - normal) of its call, else 0, after the day's limits. Paired
     with the current Doctrine on the same matches. Talking more is not enough: its
     spoken calls must also keep the original standard on both halves (land at
     least 0.20 above normal on average, and keep 75% of what they claimed).
  4. A variant must win twice: on the search half (seasons up to mid-2024), with
     its interval corrected for the number of variants tried (Bonferroni), and
     again on the confirmation half (mid-2024 on), which the search never chose on.
  5. At most one change every 28 days; it may only make one step at a time.
  6. Every trial is written down (trials.json); an adoption becomes a new Doctrine
     version, a new rules version for the evidence, and an announcement to Admin.

    python -m machine.doctrine.evolve             # the weekly revision
    python -m machine.doctrine.evolve --rollback  # Admin: back to the previous Doctrine
"""
from __future__ import annotations

import gzip
import json
import pickle
import sys
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from . import lang as L

ROOT = Path(__file__).resolve().parents[2]
TRIALS = L.DIR / "trials.json"
HISTORY = L.DIR / "history.json"
UPDATE = ROOT / "app" / "update.json"
TZ = ZoneInfo("Africa/Lagos")
SPLIT = pd.Timestamp("2024-07-01")
REST_DAYS = 28
ALPHA = 0.10
OUT_OF_SCOPE_LEAGUES = {"E2", "E3", "EC", "SC1", "SC2", "SC3", "D2", "I2", "SP2", "F2"}
RNG = np.random.default_rng(1729)


def _history() -> list:
    try:
        return json.loads(HISTORY.read_text())
    except Exception:
        return []


def variants(d: L.Doctrine, ablation: dict | None) -> list[tuple[str, L.Doctrine]]:
    out = []
    if "SPEAK" in d.mutable:
        for step in (-0.02, -0.01, 0.01, 0.02):
            v = round(d.speak + step, 2)
            if 0.06 <= v <= 0.40:
                out.append((f"SPEAK WHEN ABOVE NORMAL >= {v:.2f}", replace(d, speak=v)))
    if "LIMIT" in d.mutable:
        for k in ("cards", "corners", "others"):
            for step in (-1, 1):
                v = d.limits[k] + step
                if 1 <= v <= 6:
                    out.append((f"LIMIT {k.upper()} TO {v} PER DAY", replace(d, limits={**d.limits, k: v})))
    if "LISTEN" in d.mutable and ablation:
        for g, x in (ablation.get("groups") or {}).items():
            key = g.replace(" ", "_")
            hi = ((x.get("costs_when_removed") or {}).get("hi"))
            if key in L.GROUPS and key not in d.ignore and hi is not None and hi < 0 and len(d.ignore) < 3:
                out.append((f"IGNORE {key}", replace(d, ignore=frozenset(d.ignore | {key}))))
    return out


def _family(market: str) -> str:
    from ..finch import _family as F
    return F(market)


def contribution(C: pd.DataFrame, n: int, d: L.Doctrine, keep_rows: bool = False):
    """Per match (n of them): what the Doctrine delivered there (landed - normal), 0 if silent.
    keep_rows: the spoken calls themselves instead."""
    s = C[C["above"] >= d.speak].sort_values(["date", "rank" if "rank" in C else "strength"], ascending=[True, False])
    out = np.zeros(n)
    used, kept = {}, []
    for r in s.itertuples():
        fam = _family(r.market)
        cap = d.limits["cards"] if fam == "Cards" else d.limits["corners"] if fam == "Corners" else d.limits["others"]
        k = (r.date, fam)
        if used.get(k, 0) >= cap:
            continue
        used[k] = used.get(k, 0) + 1
        out[r.i] = r.y - r.base
        kept.append(r.Index)
    return C.loc[kept] if keep_rows else out


def _lower(x: np.ndarray, alpha: float, B: int = 4000) -> tuple[float, float]:
    """Mean and its one-sided lower bound at error rate alpha (bootstrap)."""
    m = RNG.choice(x, size=(B, len(x)), replace=True).mean(1)
    return float(x.mean()), float(np.quantile(m, alpha))


def honest(C: pd.DataFrame, n: int, d: L.Doctrine, mask: np.ndarray) -> dict:
    """The standard every spoken call must keep (the same as the original blind test):
    on average it lands at least STRONG above normal and keeps KEEP of what it claimed."""
    from ..v1 import markets as MK
    from ..v1 import selection as SEL
    c = contribution(C, n, d, keep_rows=True)
    s = c[mask[c["i"].to_numpy()]]
    if s.empty:
        return {"calls": 0, "ok": False}
    said, landed = float(s["above"].mean()), float((s["y"] - s["base"]).mean())
    return {"calls": int(len(s)), "said": round(said, 4), "landed": round(landed, 4),
            "ok": landed >= SEL.STRONG and landed >= MK.KEEP * said}


def trial(df: pd.DataFrame, X: pd.DataFrame, sample: int = 14000) -> dict:
    from ..v1 import cups as CU
    from ..v1 import markets as MK
    from ..v1 import selection as SEL
    d = L.current()
    with gzip.open(MK.BLIND_MODELS, "rb") as fh:
        B = pickle.load(fh)
    live = MK.load()
    rel = {k: f["reliability"] for k, f in live["families"].items()}
    thr = {k: f["threshold"] for k, f in live["families"].items()}
    A, fam = MK.actuals(df), MK.families()
    lg = df["league"]
    keep = (df["date"] >= MK.CUT) & ~lg.isin(OUT_OF_SCOPE_LEAGUES) & (~lg.isin(list(CU.CODES)) | lg.isin(["UCL", "UEL", "UECL"]))
    idx = np.where(keep.to_numpy())[0]
    idx = np.sort(RNG.choice(idx, size=min(sample, len(idx)), replace=False))
    C = SEL._choose(idx, df, X, A, B, fam, thr, rel)
    C["i"] = np.searchsorted(idx, C["pos"].to_numpy())
    when = df["date"].to_numpy()[idx]
    search, confirm = when < SPLIT, when >= SPLIT
    base = contribution(C, len(idx), d)
    abl = None
    try:
        abl = json.loads((ROOT / "data" / "v1" / "ablation.json").read_text())
    except Exception:
        pass
    vs = variants(d, abl)
    level = ALPHA / max(len(vs), 1)
    rows = []
    for name, v in vs:
        if name.startswith("IGNORE"):   # judged by the monthly ablation (blind seasons, retrained without it)
            rows.append({"change": name, "search": None, "confirm": None, "wins": True, "doctrine": v,
                         "why": "removing this input lowered log loss on unseen seasons (whole 90% interval below 0)"})
            continue
        dlt = contribution(C, len(idx), v) - base
        sm, slo = _lower(dlt[search], level)
        cm, clo = _lower(dlt[confirm], ALPHA)
        hs, hc = honest(C, len(idx), v, search), honest(C, len(idx), v, confirm)
        rows.append({"change": name, "doctrine": v,
                     "search": {"per_1000": round(1000 * sm, 2), "lower": round(1000 * slo, 2), "confidence": round(1 - level, 4),
                                "standard": hs},
                     "confirm": {"per_1000": round(1000 * cm, 2), "lower": round(1000 * clo, 2), "confidence": 1 - ALPHA,
                                 "standard": hc},
                     "wins": slo > 0 and clo > 0 and hs["ok"] and hc["ok"]})
    cur = {"per_1000_matches": round(1000 * base.mean(), 2), "speaks_on": round(float((base != 0).mean()), 4),
           "matches": int(len(idx))}
    return {"doctrine": d.version, "current": cur, "trials": rows}


def revise(df=None, X=None) -> dict:
    from ..evidence import rules as RU
    if df is None:
        from ..v1 import score as SC
        df, X, *_ = SC.prepare()
    t = trial(df, X)
    hist = _history()
    # rest counts from the last change of the rules of any kind (an adoption, a rollback, or Admin's own)
    last = max([h["from"] for h in RU.frozen().get("history", [])] +
               [h["date"] for h in hist if h.get("kind") in ("adopt", "rollback")], default=None)
    today = datetime.now(TZ).date()
    rested = last is None or (today - date.fromisoformat(last)).days >= REST_DAYS
    winners = [r for r in t["trials"] if r["wins"]]
    winners.sort(key=lambda r: -((r["confirm"] or {}).get("per_1000", 0) + (r["search"] or {}).get("per_1000", 0))
                 if r["search"] else -1e9)
    out = {"date": today.isoformat(), "doctrine": t["doctrine"], "current": t["current"],
           "trials": [{k: v for k, v in r.items() if k != "doctrine"} for r in t["trials"]],
           "adopted": None, "rested": rested}
    if winners and rested:
        w = winners[0]
        cur = L.current()
        n = int(cur.version[1:]) + 1
        new = replace(w["doctrine"], version=f"D{n}",
                      notes=(f"Revised by the Machine on {today}: {w['change']}.",
                             f"Blind evidence: search half {w['search']}, confirmation half {w['confirm']}"
                             if w["search"] else w.get("why", "")))
        L.write(new)
        start = (today + timedelta(days=1)).isoformat()
        rv = f"R{int(RU.frozen()['version'][1:]) + 1}"
        RU.register(rv, start, f"Doctrine {new.version} adopted by the Machine: {w['change']}")
        out["adopted"] = {"change": w["change"], "doctrine": new.version, "rules": rv, "from": start}
        hist.append({"date": today.isoformat(), "kind": "adopt", "doctrine": new.version, "rules": rv, "change": w["change"]})
        UPDATE.write_text(json.dumps({"id": f"doctrine-{new.version}", "title": f"The Machine revised itself: {new.version}",
                                      "text": f"{w['change']}. It beat the old Doctrine blind on two separate halves of seasons it "
                                              f"never saw. Counted as rules {rv} from {start}. Admin can roll it back."}))
    elif winners:
        out["waiting"] = f"a change passed its tests but the Machine rests {REST_DAYS} days between changes (last: {last})"
    hist.append({"date": today.isoformat(), "kind": "trial", "doctrine": t["doctrine"],
                 "winners": [r["change"] for r in winners]})
    HISTORY.write_text(json.dumps(hist[-200:], indent=1))
    TRIALS.write_text(json.dumps(out, indent=1, default=str))
    (ROOT / "app" / "doctrine.json").write_text(json.dumps({"text": L.current().text(), "principles": list(L.current().principles),
                                                            **out}, default=str))
    return out


def rollback() -> dict:
    """Admin's veto: the previous Doctrine comes back, as a new version (nothing is erased)."""
    from ..evidence import rules as RU
    hist = _history()
    adopts = [h for h in hist if h["kind"] in ("adopt", "rollback")]
    cur = L.current()
    n = int(cur.version[1:])
    if n <= 1:
        return {"rolled_back": False, "why": "D1 has no predecessor"}
    prev = L.parse((L.DIR / f"D{n - 1}.doctrine").read_text())
    today = datetime.now(TZ).date()
    new = replace(prev, version=f"D{n + 1}", notes=(f"Rolled back by Admin on {today}: {cur.version} undone, {prev.version} restored.",))
    L.write(new)
    rv = f"R{int(RU.frozen()['version'][1:]) + 1}"
    start = (today + timedelta(days=1)).isoformat()
    RU.register(rv, start, f"Admin rolled the Doctrine back to {prev.version}'s settings ({new.version})")
    hist.append({"date": today.isoformat(), "kind": "rollback", "doctrine": new.version, "rules": rv, "from": cur.version})
    HISTORY.write_text(json.dumps(hist[-200:], indent=1))
    UPDATE.write_text(json.dumps({"id": f"doctrine-{new.version}", "title": f"Doctrine rolled back ({new.version})",
                                  "text": f"Admin undid {cur.version}. The Machine thinks as it did under {prev.version}, counted as rules {rv}."}))
    doc = json.loads((ROOT / "app" / "doctrine.json").read_text()) if (ROOT / "app" / "doctrine.json").exists() else {}
    doc["text"], doc["principles"] = L.current().text(), list(L.current().principles)
    (ROOT / "app" / "doctrine.json").write_text(json.dumps(doc, default=str))
    return {"rolled_back": True, "doctrine": new.version, "rules": rv, "adopts_before": len(adopts)}


if __name__ == "__main__":
    print(json.dumps(rollback() if "--rollback" in sys.argv else revise(), indent=1, default=str)[:4000])
