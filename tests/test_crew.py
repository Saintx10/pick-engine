from machine.crew import ade, femi, kemi, tunde
from machine.cortex import story


def test_tunde_lets_a_call_stand_only_if_it_holds_when_the_numbers_are_nudged():
    P = story.params({"home": "A", "away": "B"}, None, [])
    P["g"] = [2.6, 0.5]
    strong = tunde.holds(P, None, "1x2-home", 1.55, 1 / 1.45)       # the home win is far likelier than 1.55 says
    weak = tunde.holds(P, None, "1x2-away", 9.0, 1 / 12)           # the away win at 9.0 is not
    assert strong == tunde.WORLDS and weak == 0
    D = tunde.check({"call": True, "id": "1x2-away", "price": 9.0}, P, None, {}, 3)
    assert D["call"] is False and D["tunde"][0] < tunde.NEED


def test_kemi_tells_a_call_and_a_lean_differently_and_writes_the_morning_note():
    D = {"call": True, "price": 1.8, "chance": 0.62, "score": "2-0", "echo": True}
    call = kemi.story(D, "Arsenal to win", ("Arsenal", "Chelsea"), ["Arsenal have scored 14 in their last 6"], 1)
    lean = kemi.story({**D, "call": False, "echo": False, "book": "SportyBet"}, "Over 2.5 Goals", ("A", "B"), [], 1)
    assert call.startswith("The call: Arsenal to win at 1.80") and "about 6 times in 10, a little more than the price asks" in call and "Arsenal have scored 14" in call
    assert "2-0" in call and "%" not in call + lean and lean.startswith("A lean") and "stays a lean" in lean
    assert kemi.count(0.06) == "1 in 20" and kemi.count(0.72) == "7 times in 10" and kemi.story({"score": "1-1"}, None, ("A", "B"), [], 1).startswith("No pick")
    note = kemi.morning({"fixtures": [{"home": "A", "away": "B", "label": "A to win", "odds": 1.5, "p": 0.7}]})
    assert "1 call" in note["title"] and "A v B" in note["body"] and "%" not in note["body"]


def test_femi_rebuilds_the_match_from_its_play_by_play():
    c = lambda i, t, kind, text: {"sequence": i, "time": {"displayValue": t}, "text": text, "play": {"type": {"type": kind}}}
    summary = {"commentary": [
        c(1, "12'", "shot-on-target", "Attempt saved. Ann Bee (Home Town) right footed shot."),
        c(2, "13'", "corner-awarded", "Corner, Away City. Conceded by X."),
        {"sequence": 3, "time": {"displayValue": "45'"}, "text": "Second Half begins Home Town 0, Away City 0."},
        c(4, "60'", "goal", "Goal! Home Town 1, Away City 0. Ann Bee (Home Town) left footed shot."),
        c(5, "70'", "yellow-card", "Cee Dee (Away City) is shown the yellow card.")]}
    f = femi.film(summary, "Home Town", "Away City")
    assert [r[:4] for r in f["reel"]] == [[12, 1, 1, "on"], [13, 1, 2, "corner"], [60, 2, 1, "goal"], [70, 2, 2, "yellow"]]
    assert f["totals"]["on_target"] == [2, 0] and f["pressure"][2] == [3, 0.7] and f["pressure"][12] == [5, 0]


def test_ade_redacts_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("SOME_KEY", "abcdefghijklmnop")
    f = tmp_path / "x.json"
    f.write_text('{"a": "abcdefghijklmnop", "b": "ghp_' + "A" * 30 + '"}')
    monkeypatch.setattr(ade, "ROOT", tmp_path)
    monkeypatch.setattr(ade.subprocess, "run", lambda *a, **k: None)
    assert ade.gate(["x.json"]) == ["x.json"]
    assert "abcdefghijklmnop" not in f.read_text() and "ghp_" not in f.read_text()
