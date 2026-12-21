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
    monkeypatch.setattr(B, "SOURCES", (("SportyBet", lambda: [ev]), ("1xBet", lambda: 1 / 0), ("football-data", lambda: [])))
    monkeypatch.setattr(B, "sportybet_markets", lambda i, h, a: [{"name": "@1X2", "values": [{"value": "Home", "odd": "2"}]}])
    monkeypatch.setattr(B.time, "sleep", lambda s: None)
    got = B.books("Chelsea", "Aston Villa", ko)
    assert [b["name"] for b in got] == ["SportyBet"] and B.STATUS["1xBet"].startswith("failed")
