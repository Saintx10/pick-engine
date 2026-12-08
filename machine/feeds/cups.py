"""Cup and European results from ESPN (free), the same rows the brains learned from.

The Transfermarkt dataset the cup history came from stopped updating in July 2026, so
this season's Champions League, Europa League, Conference League and domestic cups were
missing. Every night this reads ESPN's scoreboards for every cup the Machine knows,
works out the 90-minute and half-time scores and the cards from the goal and card
times, and adds the finished matches to data/v1/cup_rows_live.csv.gz, which the
match history includes (v1/cups.with_cups).
"""
from __future__ import annotations

import json
import re
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
LIVE_ROWS = ROOT / "data" / "v1" / "cup_rows_live.csv.gz"
START = date(2026, 5, 8)                     # the day after the last cup match in the old rows
SLUGS = {"UCL": "uefa.champions", "UEL": "uefa.europa", "UECL": "uefa.europa.conf", "FAC": "eng.fa",
         "EFLC": "eng.league_cup", "CDR": "esp.copa_del_rey", "CIT": "ita.coppa_italia", "DFB": "ger.dfb_pokal",
         "SFA": "sco.tennents", "KNVB": "ned.cup"}
SB = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={a}-{b}&limit=200"


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Vigil)"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read())


def _minute(display: str) -> int:
    m = re.match(r"\s*(\d+)", display or "")
    return int(m.group(1)) if m else 999


def _event(code: str, ev: dict) -> dict | None:
    comp = ev["competitions"][0]
    if not comp["status"]["type"].get("completed"):
        return None
    side = {c["homeAway"]: c for c in comp["competitors"]}
    if set(side) != {"home", "away"}:
        return None
    hid, aid = side["home"]["team"]["id"], side["away"]["team"]["id"]
    g = {"hg": 0, "ag": 0, "hg1": 0, "ag1": 0, "hy": 0, "ay": 0, "hr": 0, "ar": 0}
    extra_time = False
    for d in comp.get("details") or []:
        if d.get("shootout"):
            continue
        minute = _minute((d.get("clock") or {}).get("displayValue"))
        if minute > 90:
            extra_time = True
            continue
        tid = (d.get("team") or {}).get("id")
        h = tid == hid
        if d.get("scoringPlay"):
            g["hg" if h else "ag"] += 1
            if minute <= 45:
                g["hg1" if h else "ag1"] += 1
        if d.get("yellowCard"):
            g["hy" if h else "ay"] += 1
        if d.get("redCard"):
            g["hr" if h else "ar"] += 1
    fh, fa = int(side["home"].get("score") or 0), int(side["away"].get("score") or 0)
    if not extra_time and (g["hg"], g["ag"]) != (fh, fa):
        return None                                  # the goal times don't add up: not trusted
    if extra_time and (g["hg"] > fh or g["ag"] > fa):
        return None
    day = pd.Timestamp(ev["date"][:10])
    note = (comp.get("altGameNote") or "") + " " + ((ev.get("season") or {}).get("slug") or "")
    from ..v1 import cups as CU
    return {"league": code, "home_espn": side["home"]["team"]["displayName"], "away_espn": side["away"]["team"]["displayName"],
            "date": day, "season": day.year if day.month >= 7 else day.year - 1, **g,
            "knockout": int(CU.knockout(note)) if code in ("UCL", "UEL", "UECL") else 1, "espn_id": ev["id"]}


def fetch(since: date, until: date) -> pd.DataFrame:
    out = []
    for code, slug in SLUGS.items():
        a = since
        while a <= until:
            b = min(a + timedelta(days=9), until)
            try:
                body = _get(SB.format(slug=slug, a=a.strftime("%Y%m%d"), b=b.strftime("%Y%m%d")))
                out += [r for r in (_event(code, ev) for ev in body.get("events", [])) if r]
            except Exception as exc:
                try:                                   # some cups refuse a range: ask day by day
                    for k in range((b - a).days + 1):
                        dd = (a + timedelta(days=k)).strftime("%Y%m%d")
                        body = _get(SB.format(slug=slug, a=dd, b=dd).replace(f"{dd}-{dd}", dd))
                        out += [r for r in (_event(code, ev) for ev in body.get("events", [])) if r]
                except Exception as exc2:
                    print("cups", slug, a, repr(exc)[:80], repr(exc2)[:80])
            a = b + timedelta(days=1)
    return pd.DataFrame(out)


def update(hist_names: list[str] | None = None) -> dict:
    """Add every finished cup and European match from START (or the last saved day) to yesterday."""
    from ..elo import resolve_all
    old = pd.read_csv(LIVE_ROWS, parse_dates=["date"]) if LIVE_ROWS.exists() else pd.DataFrame()
    since = START if old.empty else (old["date"].max() - pd.Timedelta(days=3)).date()
    until = date.today() - timedelta(days=1)
    new = fetch(since, until)
    if new.empty:
        return {"added": 0, "total": int(len(old)), "latest": None if old.empty else str(old["date"].max().date())}
    if hist_names is None:
        from ..brain import data as D
        h = D.load()
        hist_names = sorted(set(h["home"]) | set(h["away"]))
    names = pd.concat([new["home_espn"], new["away_espn"]]).value_counts().to_dict()
    to = resolve_all(names, hist_names)
    new["home"], new["away"] = new["home_espn"].map(to).fillna(new["home_espn"]), new["away_espn"].map(to).fillna(new["away_espn"])
    # ESPN sends ids as text but the saved file reads them back as numbers: compare them as text, or the
    # 3-day overlap is never de-duplicated and those cup matches are counted twice (8 Dec: 29 doubles)
    for df in (old, new):
        if "espn_id" in df:
            df["espn_id"] = df["espn_id"].astype(str)
    allr = pd.concat([old, new], ignore_index=True).drop_duplicates(subset=["espn_id"], keep="last")
    allr = allr[allr["home"] != allr["away"]].sort_values("date", kind="stable")
    LIVE_ROWS.parent.mkdir(parents=True, exist_ok=True)
    allr.to_csv(LIVE_ROWS, index=False, compression="gzip")
    before = set(old["espn_id"]) if "espn_id" in old else set()
    # new matches are the ones not saved before (not the change in the total, which goes negative when
    # duplicates are cleared: "-16 new" on 8 Dec)
    return {"added": int(len(set(allr["espn_id"]) - before)), "total": int(len(allr)), "latest": str(allr["date"].max().date()),
            "matched_names": int(sum(1 for k in names if k in to))}
