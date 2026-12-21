"""The Machine's long-term memory: historical results, match stats and odds
from football-data.co.uk (free CSVs), for the top five leagues."""
from __future__ import annotations

import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "history"

LEAGUES = {"E0": "Premier League", "SP1": "La Liga", "I1": "Serie A",
           "D1": "Bundesliga", "F1": "Ligue 1", "N1": "Eredivisie", "P1": "Primeira Liga",
           "E1": "Championship", "E2": "League One", "E3": "League Two", "EC": "National League",
           "SC0": "Scottish Premiership", "SC1": "Scottish Championship", "D2": "2. Bundesliga",
           "I2": "Serie B", "SP2": "Segunda", "F2": "Ligue 2", "B1": "Belgian Pro League",
           "G1": "Greek Super League", "T1": "Super Lig"}
EXTRA = {"USA": "MLS", "AUT": "Austria", "DNK": "Denmark", "NOR": "Norway", "ROU": "Romania",
         "SWE": "Sweden", "SWZ": "Switzerland", "ARG": "Argentina", "BRA": "Brazil", "JPN": "Japan",
         "MEX": "Mexico", "IRL": "Ireland", "FIN": "Finland", "CHN": "China"}   # football-data 'new leagues' files: results + closing odds
EXTRA_URL = "https://www.football-data.co.uk/new/{code}.csv"
URL = "https://www.football-data.co.uk/mmz4281/{season}/{league}.csv"

KEEP = {"Date": "date", "Time": "time", "HomeTeam": "home", "AwayTeam": "away",
        "FTHG": "hg", "FTAG": "ag", "HTHG": "hg1", "HTAG": "ag1", "Referee": "referee",
        "HxG": "hxg", "AxG": "axg",
        "HS": "hs", "AS": "as_", "HST": "hst", "AST": "ast", "HF": "hf", "AF": "af",
        "HC": "hc", "AC": "ac", "HY": "hy", "AY": "ay", "HR": "hr", "AR": "ar",
        # closing odds: Pinnacle (sharpest) and market average
        "PSCH": "ps_h", "PSCD": "ps_d", "PSCA": "ps_a",
        "AvgCH": "avg_h", "AvgCD": "avg_d", "AvgCA": "avg_a",
        "AvgC>2.5": "avg_o25", "AvgC<2.5": "avg_u25",
        "PC>2.5": "ps_o25", "PC<2.5": "ps_u25"}



def day(col: pd.Series) -> pd.Series:
    """football-data writes 10/08/2018 (day first); a saved copy may hold 2018-08-10, which dayfirst would swap."""
    iso = col.astype(str).str.match(r"\d{4}-")
    return pd.to_datetime(col.where(iso), errors="coerce").fillna(pd.to_datetime(col.where(~iso), dayfirst=True, errors="coerce", format="mixed"))

def read_any(path) -> pd.DataFrame:
    """football-data files are mostly UTF-8, a few older ones Windows-1252."""
    try:
        return pd.read_csv(path, encoding="utf-8-sig", on_bad_lines="skip", low_memory=False)
    except UnicodeDecodeError:
        return pd.read_csv(path, encoding="cp1252", on_bad_lines="skip", low_memory=False)


def season_codes(first: int, last: int) -> list[str]:
    """season_codes(2021, 2026) -> ['2122', ..., '2627']"""
    return [f"{y % 100:02d}{(y + 1) % 100:02d}" for y in range(first, last + 1)]


def fetch(league: str, season: str, refresh: bool = False) -> pd.DataFrame:
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{league}_{season}.csv"
    if refresh or not path.exists():
        req = urllib.request.Request(URL.format(season=season, league=league),
                                     headers={"User-Agent": "pick-engine/0.1"})
        with urllib.request.urlopen(req, timeout=60) as r:
            path.write_bytes(r.read())
    raw = read_any(path)
    df = raw[[c for c in KEEP if c in raw.columns]].rename(columns=KEEP)
    df = df.dropna(subset=["home", "away", "hg", "ag"])
    df["date"] = day(df["date"])
    df["league"], df["season"] = league, season
    return df


def fetch_extra(code: str, refresh: bool = False, first: int = 2019) -> pd.DataFrame:
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{code}_all.csv"
    if refresh or not path.exists():
        req = urllib.request.Request(EXTRA_URL.format(code=code), headers={"User-Agent": "pick-engine/0.1"})
        with urllib.request.urlopen(req, timeout=60) as r:
            path.write_bytes(r.read())
    raw = read_any(path)
    df = raw.rename(columns={"Home": "home", "Away": "away", "HG": "hg", "AG": "ag", "Date": "date",
                             "Time": "time", "PSCH": "ps_h", "PSCD": "ps_d", "PSCA": "ps_a",
                             "AvgCH": "avg_h", "AvgCD": "avg_d", "AvgCA": "avg_a"})
    df = df[[c for c in ("date", "time", "home", "away", "hg", "ag", "ps_h", "ps_d", "ps_a",
                         "avg_h", "avg_d", "avg_a", "Season") if c in df.columns]]
    df["date"] = day(df["date"])
    df = df.dropna(subset=["home", "away", "hg", "ag", "date"])
    df = df[df["date"].dt.year >= first]
    df["league"], df["season"] = code, df.pop("Season").astype(str)
    return df


def load(leagues=LEAGUES, first: int = 2019, last: int = 2026, refresh_current: bool = False) -> pd.DataFrame:
    frames = []
    seasons = season_codes(first, last)
    for lg in leagues:
        for s in seasons:
            try:
                frames.append(fetch(lg, s, refresh=refresh_current and s == seasons[-1]))
            except Exception as exc:  # a season may not exist yet
                print(f"skip {lg} {s}: {exc}")
    for code in EXTRA:
        try:
            frames.append(fetch_extra(code, refresh=refresh_current, first=first))
        except Exception as exc:
            print(f"skip {code}: {exc}")
    df = pd.concat(frames, ignore_index=True).sort_values("date").reset_index(drop=True)
    for c in ("hg", "ag", "hg1", "ag1", "hs", "as_", "hst", "ast", "hf", "af",
              "hc", "ac", "hy", "ay", "hr", "ar", "hxg", "axg"):
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


if __name__ == "__main__":
    d = load()
    print(d.groupby(["league", "season"]).size().unstack(0))
