"""The self-model: what the Machine knows about itself, and its journal.

Not consciousness (nobody knows how to build that, and faking it would be a
lie). These are the behaviours that made Finch's machine seem aware:
    - it knows what it knows: per league, whether its own view has EARNED
      trust on blind seasons; per market family, whether its probabilities
      have a memory, and whether they run hot or cold
    - it watches its own mistakes: its live calls are graded and fed back
      into pick memory every week, worth more than replayed ones
    - it changes its own behaviour: unproven families face a higher bar,
      corrected families are priced through their correction
    - it writes down what it thinks, in its own voice

    python -m machine.brain.aware        # write the self-model and the report
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SELF = ROOT / "data" / "brain" / "self.json"
REPORT_APP = ROOT / "app" / "report.json"
JOURNAL = ROOT / "data" / "journal" / "journal.md"
LEAGUE = {"E0": "Premier League", "E1": "Championship", "E2": "League One", "E3": "League Two",
          "EC": "National League", "SC0": "Scottish Premiership", "SC1": "Scottish Championship",
          "D1": "Bundesliga", "D2": "2. Bundesliga", "I1": "Serie A", "I2": "Serie B", "SP1": "La Liga",
          "SP2": "Segunda", "F1": "Ligue 1", "F2": "Ligue 2", "N1": "Eredivisie", "B1": "Belgian Pro League",
          "P1": "Primeira Liga", "T1": "Super Lig", "G1": "Greek Super League", "USA": "MLS", "AUT": "Austria",
          "DNK": "Denmark", "NOR": "Norway", "ROU": "Romania", "SWE": "Sweden", "SWZ": "Switzerland",
          "ARG": "Argentina", "BRA": "Brazil", "JPN": "Japan", "MEX": "Mexico", "IRL": "Ireland",
          "FIN": "Finland", "CHN": "China"}


def _load(p: Path):
    return json.loads(p.read_text()) if p.exists() else None


def competence(fam: dict | None) -> str:
    if not fam:
        return "unproven"
    gap = fam["won"] - fam["said"]
    if fam["n"] >= 2000 and abs(gap) < 0.02:
        return "proven"
    return "runs hot" if gap <= -0.02 else "runs cold" if gap >= 0.02 else "steady"


def live_record(days: int = 7) -> dict:
    db = ROOT / "data" / "vigil.db"
    if not db.exists():
        return {}
    c = sqlite3.connect(db)
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    rows = c.execute("SELECT market_won, odds_taken, p_worst FROM audit_ledger WHERE graded_at_utc >= ?",
                     (since,)).fetchall()
    allrows = c.execute("SELECT market_won, odds_taken, p_worst FROM audit_ledger").fetchall()
    c.close()

    def summ(rs):
        live = [r for r in rs if r[0] in ("win", "lose")]
        wd = [r for r in rs if str(r[0]).startswith("withdrawn")]
        if not live:
            return {"graded": 0, "withdrawn": len(wd)}
        wins = sum(r[0] == "win" for r in live)
        return {"graded": len(live), "wins": wins, "said": round(sum(r[2] or 0 for r in live) / len(live), 3),
                "won": round(wins / len(live), 3),
                "units": round(sum((r[1] - 1) if r[0] == "win" else -1 for r in live), 2), "withdrawn": len(wd)}
    return {"week": summ(rows), "all_time": summ(allrows)}


def self_model() -> dict:
    mrep = _load(ROOT / "data" / "brain" / "mind_report.json") or {}
    mem = (_load(ROOT / "data" / "brain" / "memory.json") or {}).get("model") or {}
    fams = {f: {"n": m["n"], "said": m["said"], "won": m["won"], "state": competence(m)} for f, m in mem.items()}
    leagues = {lg: {"name": LEAGUE.get(lg, lg), **v} for lg, v in (mrep.get("leagues") or {}).items()}
    return {"updated": date.today().isoformat(), "blind_matches": mrep.get("blind_matches"),
            "leak_test_passed": (mrep.get("leak_test") or {}).get("passed"),
            "own_vs_market_logloss": [mrep.get("own_logloss_1x2_morning_rows", mrep.get("own_logloss_1x2")),
                                      mrep.get("morning_market_logloss_1x2", mrep.get("market_logloss_1x2"))],
            "trust_earned_in": [LEAGUE.get(x, x) for x in mrep.get("leagues_earned") or []],
            "leagues": leagues, "families": fams, "record": live_record()}


def voice(sm: dict) -> str:
    """The journal entry, first person, from facts only."""
    out = []
    own, mk = sm["own_vs_market_logloss"]
    n = sm.get("blind_matches") or 0
    if own and mk:
        diff = own - mk
        out.append(f"I relearned football from {n:,} matches I was not allowed to see in advance. "
                   + ("Alone, my own reading of a match is still a little less sharp than the market on the morning "
                      f"of the match ({own:.4f} against {mk:.4f}, lower is sharper)." if diff > 0 else
                      f"Alone, my own reading of a match now matches or beats the morning market ({own:.4f} against {mk:.4f})."))
    earned = sm["trust_earned_in"]
    if earned:
        out.append("I have earned the right to my own view in " + ", ".join(earned[:8]) +
                   (f" and {len(earned) - 8} more" if len(earned) > 8 else "") +
                   ". There, I lean on myself; elsewhere I defer to the market until I prove otherwise.")
    else:
        out.append("I have not yet earned the right to overrule the market in any league. I defer to it, and keep watching.")
    hot = sorted([(f, v) for f, v in sm["families"].items() if v["state"] == "runs hot"], key=lambda kv: -kv[1]["n"])[:3]
    cold = sorted([(f, v) for f, v in sm["families"].items() if v["state"] == "runs cold"], key=lambda kv: -kv[1]["n"])[:2]
    for f, v in hot:
        out.append(f"My {f} calls run hot: when I say {v['said']:.0%} they land {v['won']:.0%}. I now mark myself down there.")
    for f, v in cold:
        out.append(f"My {f} calls run cold ({v['said']:.0%} said, {v['won']:.0%} landed). I correct for it.")
    rec = (sm.get("record") or {}).get("week") or {}
    if rec.get("graded"):
        out.append(f"This week {rec['wins']} of {rec['graded']} calls landed; I expected about {rec['said']:.0%}, "
                   f"they landed {rec['won']:.0%}. Every one of them is now part of my memory.")
    if rec.get("withdrawn"):
        out.append(f"I withdrew {rec['withdrawn']} calls before kickoff. From now on I only withdraw on new information.")
    out.append("Markets with no memory yet (timing, players, first corner) must clear a higher bar before I speak.")
    return " ".join(out)


def write(journal: bool = True) -> dict:
    sm = self_model()
    SELF.write_text(json.dumps(sm, indent=1))
    text = voice(sm)
    fams = sorted(sm["families"].items(), key=lambda kv: -kv[1]["n"])[:12]
    REPORT_APP.write_text(json.dumps({
        "date": sm["updated"], "journal": text, "trust_earned_in": sm["trust_earned_in"],
        "leak_test_passed": sm["leak_test_passed"], "blind_matches": sm["blind_matches"],
        "calibration": [{"family": f, "said": v["said"], "won": v["won"], "state": v["state"]} for f, v in fams],
        "record": sm["record"]}, indent=1))
    if journal:
        with open(JOURNAL, "a") as fh:
            fh.write(f"\n## {sm['updated']} self\n- {text}\n")
    return sm


if __name__ == "__main__":
    print(voice(write()))
