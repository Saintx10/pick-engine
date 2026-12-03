"""The weekly two-minute read: where each part of Vigil stands, judged by outsiders.

Rebuilt nightly (cheap) and weekly with the history benchmark (heavy, in the
Monday rebuild). Verdicts follow data/v1/protocol.json, written before any R1
result existed; until a product reaches its first checkpoint it reads
"not enough evidence yet", whatever the numbers look like.
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "v1" / "scorecard.json"
APP = ROOT / "app" / "scorecard.json"
BENCH = ROOT / "data" / "v1" / "benchmark.json"
ABL = ROOT / "data" / "v1" / "ablation.json"
PROTOCOL = ROOT / "data" / "v1" / "protocol.json"
TZ = ZoneInfo("Africa/Lagos")
THRESH = {"Machine": -0.05, "The One": -0.08, "The Number": -0.10}


def _read(p: Path):
    try:
        return json.loads(p.read_text())
    except Exception:
        return None


def verdict(product: str, n: int, lmh: dict | None, proto: dict) -> dict:
    """Apply the pre-registered rule. lmh = landed-minus-said interval."""
    P = proto["products"][product]
    first, final, t = P["checkpoints"][0], P["verdict_at"], THRESH[product]
    reached = max([c for c in P["checkpoints"] if c <= n], default=None)
    out = {"graded": n, "needed": final, "checkpoint": reached}
    if reached is None or not lmh or lmh.get("hi") is None:
        out.update(status="not enough evidence yet",
                   line=f"{n} of {final} needed. Too early to say anything; the numbers below are not a verdict.")
        return out
    if lmh["hi"] < t:
        out.update(status="kill", line=f"Clearly says more than it lands (by {-lmh['mean']:.0%}). Protocol: stop it.")
    elif n >= final and lmh["lo"] > t:
        out.update(status="keep", line="Lands as often as it says, within the agreed margin. Protocol: keep.")
    elif n >= final:
        out.update(status="fix", line="Neither clearly right nor clearly wrong at the final count. Protocol: fix and re-test.")
    else:
        out.update(status="no verdict yet",
                   line=f"Checkpoint {reached} passed without a stop signal. {final - n} more to the verdict.")
    return out


def _stamps() -> dict:
    d = ROOT / "data" / "v1" / "stamps"
    ots = sorted(d.glob("*.ots")) if d.exists() else []
    done = 0
    for p in ots:
        try:
            r = subprocess.run(["ots", "info", str(p)], capture_output=True, text=True, timeout=30)
            done += "BitcoinBlockHeaderAttestation" in r.stdout
        except Exception:
            pass
    return {"stamped_files": len(ots), "in_bitcoin": done}


def build() -> dict:
    from ..brain import data as D
    from . import baseline as BL
    from . import calls as C
    from . import scoring as S
    from .rules import version
    proto = _read(PROTOCOL)
    rows = C.build()
    try:
        rows = BL.for_calls(rows, D.load())
    except Exception as exc:
        print("benchmarks per call", exc)
    # only calls that went out before kickoff count
    rows = [r for r in rows if not (r.get("published_at") and r["published_at"] >= r["kickoff"][:16])]
    cur = version()
    r1 = [r for r in rows if r["rules"] == cur]          # the evidence counts one rule version at a time
    card = {"built": datetime.now(TZ).isoformat(timespec="minutes"), "rules": version(),
            "products": {}, "before_r1": {}}
    for prod in ("Machine", "The One"):
        mine = [r for r in r1 if r["product"] == prod]
        s = S.summary(mine)
        card["products"][prod] = {"verdict": verdict(prod, s.get("graded", 0), s.get("landed_minus_said"), proto),
                                  "scores": s, "vs_closing_line": S.versus([r for r in mine if r.get("score_settled")], "p_close"),
                                  "vs_dixon_coles": S.versus([r for r in mine if r.get("score_settled")], "p_dc")}
        card["before_r1"][prod] = S.summary([r for r in rows if r["product"] == prod and r["rules"] != cur])
    lean = [r for r in r1 if r["product"] == "Lean"]
    card["control"] = {"what": "The Machine's leans on matches it stayed silent on. If its real calls know "
                               "something, they should land clearly further above normal than these.",
                       "leans": S.summary(lean),
                       "calls_above_normal": S.boot_mean([r["y"] - r["normal"] for r in r1 if r["product"] == "Machine"
                                                          and r.get("y") is not None and r.get("normal") is not None]),
                       "leans_above_normal": S.boot_mean([r["y"] - r["normal"] for r in lean
                                                          if r.get("y") is not None and r.get("normal") is not None])}
    sl = [s for s in C.slips() if s["day"] and C._doc(s["day"]) and (C._doc(s["day"]).get("rules") == cur)]
    ss = S.slips(sl)
    card["products"]["The Number"] = {"verdict": verdict("The Number", ss.get("slips", 0), ss.get("landed_minus_said"), proto),
                                      "slips": ss, "legs": S.summary([r for r in r1 if r["product"] == "The Number"])}
    card["before_r1"]["The Number"] = S.slips([s for s in C.slips() if s not in sl])
    mach = [r for r in r1 if r["product"] == "Machine"]
    kf = S.knew_first(mach)
    status = "not enough evidence yet"
    if kf.get("n", 0) >= proto["knew_first"]["checkpoints"][0]:
        status = ("knew first" if kf["clv"]["lo"] > 0 else
                  "did not know first" if kf["n"] >= proto["knew_first"]["checkpoints"][-1] and kf["clv"]["hi"] <= 0
                  else "no verdict yet")
    card["knew_first"] = {"status": status, "needed": proto["knew_first"]["checkpoints"][0], **kf,
                          "waiting": S.waiting(mach), "where": S.relevance_map(mach)}
    card["history_benchmark"] = _read(BENCH)
    card["ablation"] = _read(ABL)
    card["stamps"] = _stamps()
    card["not_judged_by_outsiders"] = ("Cards, corners, halves and player calls: no outside price or model here, "
                                       "so they are judged on calibration only.")
    OUT.write_text(json.dumps(card, indent=1, default=str))
    APP.write_text(json.dumps(card, default=str))
    return card


def benchmark(blind=None) -> dict:
    """Weekly (Monday rebuild): the learned score model vs Dixon-Coles vs the closing line, blind seasons."""
    import pandas as pd
    from ..brain import data as D
    from ..v1 import score as SC
    from . import baseline as BL
    if blind is None:
        blind = pd.read_csv(SC.BLIND, parse_dates=["date"])
    rep = BL.history(blind, D.load())
    rep["built"] = datetime.now(TZ).isoformat(timespec="minutes")
    BENCH.write_text(json.dumps(rep, indent=1))
    return rep


def full() -> None:
    """The heavy evidence (monthly, or on demand): blind seasons, benchmark, ablation."""
    from datetime import date
    from ..v1 import score as SC
    from . import ablation as AB
    df, X, *_ = SC.prepare()
    SC.FIRST_TEST = (date.today().year if date.today().month >= 7 else date.today().year - 1) - 2
    blind = SC.walk_forward(X, df)
    print(json.dumps(benchmark(blind), indent=1), flush=True)
    print(json.dumps(AB.run(2, df, X), indent=1), flush=True)


if __name__ == "__main__":
    import sys
    if "--full" in sys.argv:
        full()
    if "--benchmark" in sys.argv:
        print(json.dumps(benchmark(), indent=1))
    if "--upgrade" in sys.argv:
        from .stamp import upgrade
        print("stamps upgraded:", upgrade())
    print(json.dumps(build(), indent=1, default=str)[:3000])
