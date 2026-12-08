"""Cups and European competitions: learned at 90 minutes, read per league, silent until proven."""
import numpy as np
import pandas as pd

from machine.brain import ratings as RT
from machine.v1 import cups as CU
from machine.v1 import engine as EN


def _games():
    return pd.DataFrame([
        # 1-1 after 90, 2-1 after extra time: the 90-minute score is what markets settle on
        {"game_id": 1, "competition_id": "FAC", "season": 2023, "round": "Third Round", "date": "2024-01-06",
         "home_club_id": 10, "away_club_id": 20, "home_club_goals": 2, "away_club_goals": 1,
         "home_club_name": "Arsenal FC", "away_club_name": "Liverpool FC"},
        # events missing a goal: not trusted, dropped
        {"game_id": 2, "competition_id": "CL", "season": 2023, "round": "Group A", "date": "2023-10-03",
         "home_club_id": 10, "away_club_id": 30, "home_club_goals": 2, "away_club_goals": 0,
         "home_club_name": "Arsenal FC", "away_club_name": "Real Madrid"},
        # a club nobody knows from the leagues: dropped
        {"game_id": 3, "competition_id": "FAC", "season": 2023, "round": "First Round", "date": "2023-11-04",
         "home_club_id": 99, "away_club_id": 20, "home_club_goals": 0, "away_club_goals": 3,
         "home_club_name": "Zzyzx Town", "away_club_name": "Liverpool FC"},
    ])


def _events():
    return pd.DataFrame([
        {"game_id": 1, "minute": 30, "type": "Goals", "club_id": 10, "description": ""},
        {"game_id": 1, "minute": 88, "type": "Goals", "club_id": 20, "description": ""},
        {"game_id": 1, "minute": 105, "type": "Goals", "club_id": 10, "description": ""},
        {"game_id": 1, "minute": 60, "type": "Cards", "club_id": 20, "description": "1. Yellow card  , Foul"},
        {"game_id": 1, "minute": 75, "type": "Cards", "club_id": 20, "description": "Second yellow"},
        {"game_id": 2, "minute": 10, "type": "Goals", "club_id": 10, "description": ""},
        {"game_id": 3, "minute": 10, "type": "Goals", "club_id": 20, "description": ""},
    ])


def test_cup_rows_use_the_90_minute_score_and_drop_what_does_not_add_up():
    fd = pd.DataFrame({"league": ["E0"], "home": ["Arsenal"], "away": ["Liverpool"]})
    C = CU.rows(_games(), _events(), {10: "Arsenal", 20: "Liverpool", 30: "Real Madrid"}, fd)
    assert len(C) == 1
    r = C.iloc[0]
    assert (r.league, r.hg, r.ag, r.hg1, r.ag1) == ("FAC", 1, 1, 1, 0)
    assert (r.ay, r.ar, r.hy) == (2, 1, 0)
    assert r.knockout == 1


def test_knockout_reads_feed_round_names():
    assert CU.knockout("league-stage") == 0 and CU.knockout("Group C") == 0
    assert CU.knockout("round-of-16") == 1 and CU.knockout("Third Round") == 1


def test_a_cup_tie_reads_each_club_in_its_own_league():
    R = RT.Ratings()
    day = pd.Timestamp("2024-01-01")
    for i in range(6):
        for h, a, lg in (("Arsenal", "Spurs", "E0"), ("Spurs", "Arsenal", "E0"), ("Leeds", "Hull", "E1"), ("Hull", "Leeds", "E1")):
            R.update(pd.Series({"home": h, "away": a, "league": lg, "season": 2023, "date": day + pd.Timedelta(days=i),
                                "hg": 2, "ag": 1, "hs": 10, "as_": 8, "hst": 4, "ast": 3, "hc": 5, "ac": 4,
                                "hcards": 2, "acards": 2}))
    f = CU.features(R, "Leeds", "Arsenal", "FAC", 2023, day + pd.Timedelta(days=10), 1)
    assert f["comp_kind"] == 1 and f["knockout"] == 1
    assert (f["tier_h"], f["tier_a"]) == (2, 1)
    assert f["rank_frac_h"] is not None and f["rank_frac_a"] is not None


def test_a_cup_speaks_only_when_proven_and_both_clubs_are_known():
    d = {"competition": {"id": 2}, "home": {"fd_name": "Arsenal"}, "away": {"fd_name": "Real Madrid"}}
    assert not EN.speaks(d, {"proven_comps": []})
    assert EN.speaks(d, {"proven_comps": ["UCL"]})
    d["away"]["fd_name"] = None
    assert not EN.speaks(d, {"proven_comps": ["UCL"]})
    league = {"competition": {"id": 39}, "home": {"fd_name": "Arsenal"}, "away": {"fd_name": "Spurs"}}
    assert EN.speaks(league, {})


def test_update_does_not_double_a_match_seen_again_in_the_overlap(tmp_path, monkeypatch):
    """The saved file reads ids back as numbers while ESPN sends text: the overlap must still de-duplicate."""
    from machine.feeds import cups as C
    p = tmp_path / "cups.csv.gz"
    monkeypatch.setattr(C, "LIVE_ROWS", p)
    row = {"league": "FAC", "home_espn": "Port Vale", "away_espn": "Leyton Orient", "date": pd.Timestamp("2026-12-05"),
           "season": 2026, "hg": 2, "ag": 2, "hg1": 1, "ag1": 1, "hy": 0, "ay": 0, "hr": 0, "ar": 0,
           "knockout": 1, "espn_id": "401933788"}
    monkeypatch.setattr(C, "fetch", lambda a, b: pd.DataFrame([dict(row)]))
    import machine.elo as E
    monkeypatch.setattr(E, "resolve_all", lambda names, hist: {})
    C.update(hist_names=["Port Vale", "Leyton Orient"])
    r = C.update(hist_names=["Port Vale", "Leyton Orient"])
    assert r["total"] == 1 and r["added"] == 0
