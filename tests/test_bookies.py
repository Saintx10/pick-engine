from datetime import datetime, timezone

from machine import bookies as B
from machine import market as M


def test_sportybet_names_reach_the_catalog():
    c = lambda d: B.canon(d, "Chelsea", "Aston Villa")
    assert c("1X2") == "1X2"
    assert c("Handicap 0:1") == "Handicap"
    assert c("Asian Handicap -1.5") == "Handicap"
    assert c("Chelsea Over/Under") == "Home O/U"
    assert c("1st half - Aston Villa Over/Under") == "1st Half - Away O/U"
    assert c("Correct Score [0:0]") == "Correct Score"
    assert c("1X2 & Over/Under 2.5") == "1X2 & Over/Under"
    assert c("Home Team to lead by 2 Goals at any time") == "Home Team to lead by 2 Goals"
    assert c("1st Goal") == "Next Goal"
    assert c("Player Saves") is None


def test_local_price_is_shown_first():
    q = M.parse_odds([{"bookmakers": [
        {"name": "Bet365", "bets": [{"name": "@1X2", "values": [{"value": v, "odd": o} for v, o in (("Home", "2.2"), ("Draw", "3.4"), ("Away", "3.3"))]}]},
        {"name": "SportyBet", "bets": [{"name": "@1X2", "values": [{"value": v, "odd": o} for v, o in (("Home", "2.1"), ("Draw", "3.5"), ("Away", "3.2"))]}]}]}])
    h = q["1x2-home"]
    assert (h["best"], h["top"], h["book"]) == (2.1, 2.2, "SportyBet")


def test_books_skips_a_failing_source(monkeypatch):
    ko = datetime(2026, 12, 21, 15, tzinfo=timezone.utc)
    ev = {"id": "sr:match:1", "home": "Chelsea", "away": "Aston Villa", "kickoff": ko, "league": "Premier League"}
    monkeypatch.setattr(B, "_LISTS", {})
    monkeypatch.setattr(B, "SOURCES", (("SportyBet", lambda: [ev]), ("BetKing", lambda: 1 / 0), ("football-data", lambda: [])))
    monkeypatch.setattr(B, "sportybet_markets", lambda i, h, a: [{"name": "@1X2", "values": [{"value": "Home", "odd": "2"}]}])
    monkeypatch.setattr(B.time, "sleep", lambda s: None)
    got = B.books("Chelsea", "Aston Villa", ko)
    assert [b["name"] for b in got] == ["SportyBet"] and B.STATUS["BetKing"].startswith("failed")


def test_betking_reads_its_main_markets(monkeypatch):
    odd = lambda n, o: {"OddAttribute": {"OddName": n}, "Outcome": {"OddOutcome": o}}
    item = {"ItemID": 1, "ItemName": "Chelsea - Aston Villa", "ItemDate": "2026-12-21T21:00:00+01:00", "TournamentName": "Premier League",
            "OddsCollection": [{"OddsType": {"OddsTypeName": "1X2"}, "MatchOdds": [odd("1", 1.9), odd("1", 1.9), odd("X", 3.6), odd("2", 4.1)]},
                               {"OddsType": {"OddsTypeName": "Total Goals 2.5"}, "MatchOdds": [odd("Over", 1.7), odd("Under", 2.1)]},
                               {"OddsType": {"OddsTypeName": "1X2 - Half-Time UP"}, "MatchOdds": [odd("1", 2.5), odd("X", 2.1), odd("2", 4.8)]}]}
    monkeypatch.setattr(B, "_get", lambda url: [{"AreaMatches": [{"Items": [item]}, {"Items": [item]}]}])
    (ev,) = B.betking()
    q = M.parse_odds([{"bookmakers": [{"name": "BetKing", "bets": ev["bets"]}]}])
    assert ev["home"] == "Chelsea" and q["1x2-home"]["best"] == 1.9 and q["1x2-home"]["books"] == 1
    assert q["over-under-over-2-5"]["best"] == 1.7 and q["1st-half-1x2-draw"]["best"] == 2.1


def test_a_bookmaker_that_shortens_club_names_is_still_matched_and_never_wrongly():
    from datetime import datetime, timezone
    from machine import bookies as B
    ko = datetime(2026, 12, 26, 15, tzinfo=timezone.utc)
    ev = [{"id": i, "home": h, "away": a, "kickoff": ko} for i, (h, a) in enumerate(
        [("Newcastle", "Man City"), ("Fulham", "Brighton"), ("Man Utd", "Nottingham Forest"), ("Genk", "Lommel SK"),
         ("RSC Anderlecht", "St. Truidense VV"), ("Chelsea FC Women", "Arsenal Women"), ("Real Betis", "Sevilla")])]
    got = lambda h, a: (B.find(h, a, ko, ev) or {}).get("id")
    assert got("Newcastle United", "Manchester City") == 0 and got("Fulham", "Brighton & Hove Albion") == 1
    assert got("Manchester United", "Nottingham Forest") == 2 and got("Racing Genk", "Lommel SK") == 3
    assert got("Anderlecht", "Sint-Truidense") == 4 and got("Chelsea", "Arsenal") is None and got("Real Madrid", "Sevilla") is None
    assert got("Newcastle United", "Manchester United") is None
