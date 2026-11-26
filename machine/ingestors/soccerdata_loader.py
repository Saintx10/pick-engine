"""soccerdata wraps ClubElo, Understat, FBref, Sofascore, WhoScored and
football-data.co.uk. Several of these block automated access, so every call
is tried and quietly skipped on failure; the Machine's own sources (Vigil Elo,
football-data.co.uk xG, ESPN) already cover what they provide."""
from __future__ import annotations

from . import isolated


@isolated
def club_elo(day: str) -> dict | None:
    import soccerdata as sd
    df = sd.ClubElo().read_by_date(day)
    return {str(i): float(r["elo"]) for i, r in df.iterrows()}


@isolated
def understat_team_xg(league: str, season: str):
    import soccerdata as sd
    return sd.Understat(leagues=league, seasons=season).read_team_match_stats()
