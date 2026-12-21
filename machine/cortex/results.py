"""Last night's results from ESPN (free, keyless), so the match table is never more than a day old.

football-data.co.uk refreshes its files about twice a week and has no cups; ESPN's scoreboards fill the gap every
night. Rows go where the memory reads them (data/v1/league_rows_live.csv.gz, cup_rows_live.csv.gz), with each club
under the memory's own name.

    python -m machine.cortex.results [days]
"""
from __future__ import annotations

import json
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from ..timeline import parse_event
from . import know as K

ROOT = Path(__file__).resolve().parents[2]
SB = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={d}"     # one day a call (ranges: 400)
LEAGUES = {"E0": "eng.1", "E1": "eng.2", "E2": "eng.3", "E3": "eng.4", "EC": "eng.5", "SC0": "sco.1", "SC1": "sco.2",
           "D1": "ger.1", "D2": "ger.2", "I1": "ita.1", "I2": "ita.2", "SP1": "esp.1", "SP2": "esp.2", "F1": "fra.1",
           "F2": "fra.2", "N1": "ned.1", "B1": "bel.1", "P1": "por.1", "T1": "tur.1", "G1": "gre.1", "USA": "usa.1",
           "AUT": "aut.1", "DNK": "den.1", "NOR": "nor.1", "SWE": "swe.1", "ARG": "arg.1", "BRA": "bra.1",
           "JPN": "jpn.1", "MEX": "mex.1", "IRL": "irl.1", "FIN": "fin.1", "CHN": "chn.1"}
CUPS = {"UCL": "uefa.champions", "UEL": "uefa.europa", "UECL": "uefa.europa.conf", "FAC": "eng.fa",
        "EFLC": "eng.league_cup", "CDR": "esp.copa_del_rey", "CIT": "ita.coppa_italia", "DFB": "ger.dfb_pokal",
        "SFA": "sco.tennents", "KNVB": "ned.cup"}
CALENDAR = {"USA", "NOR", "SWE", "ARG", "BRA", "JPN", "MEX", "IRL", "FIN", "CHN"}       # seasons that run Jan-Dec


def _rows(code: str, slug: str, day: date, cup: bool) -> list[dict]:
    req = urllib.request.Request(SB.format(slug=slug, d=day.strftime("%Y%m%d")), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=40) as r:
        events = json.loads(r.read()).get("events", [])
    out = []
    for e in events:
        m = parse_event(e)
        if not m:
            continue
        d = date.fromisoformat(m["date"])
        n = lambda t, half=None, red=False: sum(1 for x in (m["goals"] if not red and half else m["cards"])
                                                 if x[2] == t and (half is None or x[1] == half) and (len(x) < 4 or x[3] == red))
        row = {"league": code, "home_espn": m["home"], "away_espn": m["away"], "date": m["date"],
               "season": d.year if code in CALENDAR else d.year - (d.month < 7), "hg": m["hg"], "ag": m["ag"],
               "hg1": sum(1 for x in m["goals"] if x[2] == 1 and x[1] == 1), "ag1": sum(1 for x in m["goals"] if x[2] == 2 and x[1] == 1),
               "hy": n(1), "ay": n(2), "hr": n(1, red=True), "ar": n(2, red=True), "espn_id": int(e["id"]),
               "home": K.name(m["home"]) or m["home"], "away": K.name(m["away"]) or m["away"]}
        if cup:
            row["knockout"] = 1
        out.append(row)
    return out


def update(days: int = 10) -> dict:
    """Fetch every watched league and cup from `days` ago to yesterday; returns {file: rows added}."""
    got, span = {}, [date.today() - timedelta(days=k) for k in range(days, 0, -1)]
    for table, name, cup in ((LEAGUES, "league_rows_live.csv.gz", False), (CUPS, "cup_rows_live.csv.gz", True)):
        path = ROOT / "data" / "v1" / name
        old = pd.read_csv(path) if path.exists() else pd.DataFrame()
        new = []
        for code, slug in table.items():
            for day in span:
                try:
                    new += _rows(code, slug, day, cup)
                except Exception as exc:
                    print("results:", code, day, repr(exc)[:120])
        if not new:
            continue
        df = pd.concat([old, pd.DataFrame(new)], ignore_index=True).drop_duplicates("espn_id", keep="last")
        df = df[pd.to_datetime(df.date) >= pd.Timestamp(date.today() - timedelta(days=400))].sort_values("date")
        df.to_csv(path, index=False)
        got[name] = len(df) - len(old)
    print("results:", got)
    return got


if __name__ == "__main__":
    update(int(sys.argv[1]) if sys.argv[1:] else 10)
