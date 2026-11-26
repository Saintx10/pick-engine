"""Cleaning parser for the scraped SportyBet market list.

Fixes four scraping artifacts before anything is loaded:
1. Repeated anonymised player-prop blocks (Player Assists, Player Goals,
   Player shots, Player shots on goal, Player passes, Player tackles,
   Player to be carded, ...) collapse into one parameterised template each:
   {side} Player {threshold}+.
2. Corrupted merged rows are split where a market name leaked into the
   selection list (1st Half - Handicap; Excluded Goals - 1st Half +
   1st Half - Correct Score; 1st Half - Away Total Bookings; Home Team Goal
   Kicks + Away Team Goal Kicks).
3. Real player names left in goalscorer markets are stripped; only generic
   slots remain (Home Player / Away Player / No Goal), filled at run time
   with the predicted XI.
4. In-play markets ("Rest of Match", "Rest of 1st Half", "Which Team Wins
   The Rest") are tagged live_only so pre-match runs never use them.
"""
from __future__ import annotations

import re
from pathlib import Path

RAW = Path(__file__).parent / "sportybet_markets_raw.txt"

# market names that leaked into selection lists -> the market they start
LEAKED = {"1st Half - Handicap": "1st Half - Handicap", "1st Half - Correct Score": "1st Half - Correct Score",
          "1st Half Away Team Total Bookings": "1st Half - Away Total Bookings",
          "Home Team Goal Kicks Over/Under": "Home Team Goal Kicks Over/Under",
          "Away Team Goal Kicks Over/Under": "Away Team Goal Kicks Over/Under"}
OVERTIME = {"Player assists (incl. overtime)", "Player goals (incl. overtime)"}
GOALSCORER = {"Anytime Goalscorer", "Player to Score 2+", "To Score a Hattrick", "Xth Goalscorer", "Last Goalscorer"}
SLOTS = {"Home Player", "Away Player", "No Goal", "No GoalScorer"}
PROP = re.compile(r"^(Home|Away) Player (\d+)\+$")
LIVE = re.compile(r"^(Rest |Rest of |Rest Of |1st H - Which Team Wins The Rest)")


def blocks(path: Path = RAW):
    """Raw (market, [selections]) as scraped."""
    market = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        if line.startswith("  "):
            if market:
                yield market, [s.strip() for s in line.split("|") if s.strip()]
            market = None
        else:
            market = line.strip()


def clean(path: Path = RAW) -> tuple[list[dict], dict]:
    """-> (catalog rows, report). One row per (market, selection) or per template."""
    report = {"split_rows": 0, "templates": {}, "names_stripped": 0, "live_only": 0, "raw_blocks": 0}
    merged: dict[str, list[str]] = {}
    order: list[str] = []
    for market, sels in blocks(path):
        report["raw_blocks"] += 1
        current, bucket, parts = market, [], []
        for s in sels:
            if s in LEAKED:
                parts.append((current, bucket))
                current, bucket = LEAKED[s], []
            elif s in OVERTIME:
                continue  # league football has no overtime: same market
            else:
                bucket.append(s)
        parts.append((current, bucket))
        if len(parts) > 1:
            report["split_rows"] += 1
        for m, b in parts:
            if m not in merged:
                merged[m], _ = [], order.append(m)
            for s in b:
                if s not in merged[m]:
                    merged[m].append(s)
    rows = []
    for m in order:
        sels = merged[m]
        live = bool(LIVE.match(m))
        if m in GOALSCORER or m == "Player Not to Score":
            kept = [s for s in sels if s in SLOTS]
            report["names_stripped"] += len(sels) - len(kept)
            if "No GoalScorer" in kept:
                kept = ["No Goal" if s == "No GoalScorer" else s for s in kept]
            sels = list(dict.fromkeys(kept))
        props = [PROP.match(s) for s in sels]
        if sels and all(props):  # a player-prop block -> one template
            thresholds = sorted({int(p.group(2)) for p in props})
            sides = sorted({p.group(1) for p in props})
            report["templates"][m] = {"sides": sides, "thresholds": thresholds}
            rows.append({"market": m, "selection": "{side} Player {n}+", "template": True,
                         "params": {"side": sides, "n": thresholds}, "live_only": live})
            continue
        for s in sels:
            rows.append({"market": m, "selection": s, "template": False, "params": None, "live_only": live})
            report["live_only"] += live
    return rows, report


if __name__ == "__main__":
    import json
    rows, rep = clean()
    print(json.dumps({k: (len(v) if isinstance(v, dict) else v) for k, v in rep.items()}))
    print(len(rows), "rows,", len({r["market"] for r in rows}), "markets")
    for m in ("1st Half - Handicap", "Excluded Goals - 1st Half", "1st Half - Correct Score",
              "1st Half - Away Total Bookings", "Home Team Goal Kicks Over/Under", "Away Team Goal Kicks Over/Under",
              "Anytime Goalscorer", "Player Goals", "Player Passes"):
        print(m, "->", [r["selection"] for r in rows if r["market"] == m])
