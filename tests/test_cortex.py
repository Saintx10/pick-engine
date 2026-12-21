from datetime import date

import numpy as np
import pandas as pd

from machine.cortex import echo, learn, news, pick, sim, story
from machine.cortex.ledger import Ledger


def _frame(n=1500, seed=3):
    """A made-up league: 'Strong' scores a lot, 'Weak' very little; prices that roughly follow the goals."""
    rng = np.random.default_rng(seed)
    teams = ["Strong", "Weak", "Mid1", "Mid2", "Mid3", "Mid4"]
    att = {"Strong": 2.0, "Weak": 0.5}
    rows = []
    for i in range(n):
        h, a = rng.choice(teams, 2, replace=False)
        lh, la = 1.4 * att.get(h, 1) / att.get(a, 1) ** 0.5, 1.1 * att.get(a, 1) / att.get(h, 1) ** 0.5
        hg, ag = rng.poisson(lh), rng.poisson(la)
        ph = min(max(0.45 + 0.15 * (lh - la), 0.08), 0.85)
        rows.append({"date": pd.Timestamp("2026-12-01") - pd.Timedelta(days=int(i // 3)), "home": h, "away": a, "hg": hg, "ag": ag,
                     "hg1": rng.binomial(hg, 0.45), "ag1": rng.binomial(ag, 0.45), "hc": rng.poisson(5 * lh / 1.4), "ac": rng.poisson(4),
                     "hs": rng.poisson(12), "as_": rng.poisson(10), "hst": rng.poisson(4), "ast": rng.poisson(3), "hf": rng.poisson(11),
                     "af": rng.poisson(11), "hy": rng.poisson(1.7), "ay": rng.poisson(1.9), "hr": 0, "ar": 0,
                     "avg_h": 0.95 / ph, "avg_d": 0.95 / 0.26, "avg_a": 0.95 / max(1 - ph - 0.26, 0.05), "comp": "E0"})
    return pd.DataFrame(rows)


P = {"g": [1.6, 1.1], "s": [14, 11], "t": [5, 4], "c": [6, 4.5], "f": [10, 11], "o": [2, 1.8], "y": [1.7, 1.9],
     "r": [0.06, 0.07], "lead": [0.92, 0.92], "trail": [1.12, 1.12], "pen": 0.1, "prof": [[0.15] * 3 + [0.55 / 3] * 3] * 2}


def test_the_ledger_sees_who_is_strong():
    L = Ledger(_frame(), pd.Timestamp("2026-12-02"))
    e = L.expect("Strong", "Weak")
    assert e["g"][0] > 2 * e["g"][1] and L.expect("Weak", "Strong")["g"][1] > L.expect("Weak", "Strong")["g"][0]
    assert L.knows("Strong") and not L.knows("Nobody") and L.rest("Strong", pd.Timestamp("2026-12-02")) <= 3


def test_the_simulator_reads_the_whole_market_list_consistently():
    F = sim.simulate(P, 4000)
    R = sim.read(F)
    assert len(R) > 1500                                                    # every market but the player ones
    assert abs(sum(R[k][0] for k in ("1x2-home", "1x2-draw", "1x2-away")) - 1) < 1e-9
    assert abs(np.mean(F["hg"]) - 1.6) < 0.12 and abs(np.mean(F["tc"]) - 10.5) < 0.6
    assert (F["tg"] == F["tg1"] + F["tg2"]).all() and (F["fg"][F["tg"] == 0] == 0).all()
    assert ((F["mlh"] > 0) | ~(F["hg"] > F["ag"])).all()                    # a side that won led at some point


def test_a_finished_match_settles_by_the_same_rules():
    F = {"hg": np.array([2]), "ag": np.array([1])}
    rule = pick.CATALOG["1x2-home"]["rule"]
    assert sim.settle(F, rule) == "win" and sim.settle({"hc": np.array([3])}, {"win": "(tc > 9.5)"}) is None


def test_story_threads_push_the_numbers_and_learned_weights_scale_them():
    T = [{"kind": "form", "side": "h", "says": "x", "push": {"g_h": 1.1}}, {"kind": "late", "side": "a", "says": "y", "push": {"late_a": 1.2}}]
    m = {"home": "A", "away": "B"}
    base, pushed = story.params(m, None, []), story.params(m, None, T)
    assert abs(pushed["g"][0] / base["g"][0] - 1.1) < 1e-9 and pushed["prof"][1][5] > base["prof"][1][5]
    muted = story.params(m, None, T, {"form": 0.0})
    assert muted["g"][0] == base["g"][0]
    assert story.kind((1.5, 1.4), "E0", False) == "league:even" and story.kind((2.8, 0.6), "UCL", True) == "cup:lopsided"


def test_a_call_needs_all_three_readings_and_a_price_of_1_30():
    F = sim.simulate(P, 4000)
    R = sim.read(F)
    q = lambda p, book="SportyBet": {"best": p, "book": book}
    home = R["1x2-home"][0]
    quotes = {"1x2-home": q(round(1.15 / home, 2)), "1x2-draw": q(1.2)}          # the draw is under the 1.30 floor
    D = pick.decide(R, R, R, quotes, F)
    assert D["call"] and D["id"] == "1x2-home" and D["price"] >= pick.FLOOR
    assert all(t["price"] >= pick.FLOOR for t in D["thoughts"])
    doubt = {**R, "1x2-home": (home * 0.8, 0.0)}                                 # Echo doubts it
    D = pick.decide(R, R, doubt, quotes, F)
    assert not D["call"] and D["thoughts"][0]["doubter"] == "echo"
    hg, ag = (int(x) for x in pick.score(F, "1x2-home").split("-"))
    assert hg > ag


def test_without_any_bookmaker_the_machine_prices_it_itself():
    F = sim.simulate(P, 4000)
    R = sim.read(F)
    D = pick.decide(R, R, R, {}, F)
    assert D["id"] and D["book"] is None and not D["call"] and D["price"] >= pick.FLOOR


def test_echo_finds_matches_priced_alike():
    E = echo.Echo(_frame())
    idx = E.near(0.7, 0.1, k=200)
    R = E.read(idx)
    assert R["1x2-home"][0] > R["1x2-away"][0] and "over-under-over-2-5" in R


def test_learning_trusts_threads_that_held_and_doubts_those_that_did_not():
    doc = {"w": {}, "seen": {}}
    rec = {"kind": "league:even", "base": {"g": [1.4, 1.1], "y": [1.7, 1.9], "c": [5, 4]},
           "threads": [{"kind": "form", "push": {"g_h": 1.06}}, {"kind": "rest", "push": {"g_a": 0.95}}]}
    assert learn.update(doc, rec, {"hg": 3, "ag": 2, "hbk": 1, "abk": 2}, [0, 0]) == 2
    w = doc["w"]["league:even"]
    assert w["form"] > 1 > w["rest"] and doc["seen"]["league:even"]["form"] == [1, 1]
    assert learn.held({"trail_h": 1.1}, rec["base"], {"hg": 1, "ag": 2, "trh": False}, [0, 0]) is None


def test_grading_a_night_keeps_its_lessons(monkeypatch, tmp_path):
    import json
    from machine import timeline
    from machine.cortex import run as R
    ko = pd.Timestamp.now(tz="Africa/Lagos") - pd.Timedelta(days=1)
    day, picks = ko.date().isoformat(), tmp_path / "picks"
    picks.mkdir()
    game = {"fixture_id": 1, "kickoff": ko.isoformat(), "slug": "eng.1", "home": "Arsenal", "away": "Chelsea", "final_score": None,
            "kind": "league:even", "base": {"g": [1.4, 1.1], "y": [1.7, 1.9]}, "pick": None,
            "lean": {"id": "1x2-home", "result": None}, "threads": [{"kind": "form", "push": {"g_h": 1.06}}]}
    for name in (day, "latest"):
        (picks / f"{name}.json").write_text(json.dumps({"date": day, "architecture": "cortex", "fixtures": [game]}))
    monkeypatch.setattr(R, "PICKS", picks)
    monkeypatch.setattr(R, "public", lambda doc: None)
    monkeypatch.setattr(R.learn, "PATH", tmp_path / "w.json")
    monkeypatch.setattr(timeline, "results_on", lambda slug, d: [{"home": "Arsenal", "away": "Chelsea", "cards": [], "stats": {},
                                                                  "goals": [(10, 1, 1), (50, 2, 1), (80, 2, 2)]}])
    seen = lambda: json.loads((tmp_path / "w.json").read_text())["seen"]
    R.grade()
    r = json.loads((picks / f"{day}.json").read_text())["fixtures"][0]
    assert r["final_score"] == "2-1" and r["lean"]["result"] == "win" and seen() == {"league:even": {"form": [1, 1]}}
    R.grade()                                                    # a match teaches once
    assert seen() == {"league:even": {"form": [1, 1]}}
    (tmp_path / "w.json").write_text('{"seen": {}, "w": {}}')    # graded, but its lesson was lost: read again
    R.grade()
    assert seen() == {"league:even": {"form": [1, 1]}}


def test_threads_from_the_memory_are_plain_sentences():
    T = story.threads({"home": "Arsenal", "away": "Aston Villa", "comp": "E0"}, None, date(2026, 12, 21))
    assert all(isinstance(t["says"], str) and "%" not in t["says"] and t["push"] for t in T)


def test_the_night_run_publishes_once_and_freezes(monkeypatch, tmp_path):
    from machine.cortex import run as R
    fx = lambda i, h, a: {"fixture": {"id": 401000000 + i, "date": "2026-12-21T20:00:00+01:00", "referee": None, "status": {"short": "NS"}},
                          "league": {"id": 39, "name": "Premier League"}, "_espn": {"slug": "eng.1"},
                          "teams": {"home": {"name": h, "logo": None}, "away": {"name": a, "logo": None}}}
    games = [fx(1, "Strong", "Weak"), fx(2, "Mid1", "Mid2")]

    class Feed:
        def __init__(self, day): pass
        def fixtures(self, day): return games
        def get(self, ep, **kw):
            return [{"bookmakers": [{"name": "SportyBet", "bets": [{"name": "@1X2", "values": [
                {"value": "Home", "odd": "1.45"}, {"value": "Draw", "odd": "4.5"}, {"value": "Away", "odd": "7.5"}]}]}]}]

    for k, v in {"PICKS": tmp_path / "picks", "APP": tmp_path / "app", "FreeFeed": Feed, "frame": _frame}.items():
        monkeypatch.setattr(R, k, v)
    (tmp_path / "app").mkdir()
    monkeypatch.setattr(R.learn, "PATH", tmp_path / "w.json")
    monkeypatch.setattr(R.news, "absences", lambda: {"Arsenal": [["Saka", 0.25]]})
    monkeypatch.setattr(R, "datetime", type("D", (), {"now": staticmethod(lambda tz=None: pd.Timestamp("2026-12-21T12:00", tz=tz).to_pydatetime()),
                                                       "fromisoformat": staticmethod(R.datetime.fromisoformat)}))
    doc = R.run("2026-12-21")
    assert doc["architecture"] == "cortex" and len(doc["fixtures"]) == 2
    r = doc["fixtures"][0]
    assert (r["pick"] or r["lean"])["min_odds"] >= 1.30 and r["prediction"]["score"] and "ends" in r["story"]
    board = __import__("json").loads((tmp_path / "app" / "latest.json").read_text())
    assert board["matches"] == 2 and len(board["fixtures"]) + len(board["irrelevant"]) == 2 and board["note"]["title"]
    assert all(x["odds"] >= 1.30 and "%" not in (x["story"] or "") for x in board["fixtures"] + board["irrelevant"])
    assert all(m["odds"] >= 1.30 and m["live"]["win"] for x in board["fixtures"] + board["irrelevant"] for m in x["more"])
    latest = (tmp_path / "app" / "latest.json").read_text()
    early = R.preview("2026-12-22")                               # tomorrow's early look: a board, never the day's picks
    look = __import__("json").loads((tmp_path / "app" / "boards" / "2026-12-22.json").read_text())
    idx = __import__("json").loads((tmp_path / "app" / "boards" / "index.json").read_text())
    assert look["preview"] and early["studied"] == 2 and idx[0] == {**idx[0], "date": "2026-12-22", "preview": True}
    assert (tmp_path / "app" / "latest.json").read_text() == latest and not (tmp_path / "picks" / "2026-12-22.json").exists()
    games.append(fx(3, "Mid3", "Mid4"))
    first = {x["fixture_id"]: x for x in doc["fixtures"]}
    doc2 = R.run("2026-12-21")                                   # FROZEN: the first two stand, the new one is added
    assert len(doc2["fixtures"]) == 3 and all(first[x["fixture_id"]] == x for x in doc2["fixtures"] if x["fixture_id"] in first)


def test_team_news_weighs_a_missing_player_by_his_goals():
    d = {"teams": [{"id": 1, "name": "Arsenal"}],
         "elements": [{"team": 1, "web_name": "Saka", "goals_scored": 6, "status": "i", "chance_of_playing_next_round": 0},
                      {"team": 1, "web_name": "Odegaard", "goals_scored": 2, "status": "d", "chance_of_playing_next_round": 75},
                      {"team": 1, "web_name": "Havertz", "goals_scored": 4, "status": "s", "chance_of_playing_next_round": None},
                      {"team": 1, "web_name": "Rice", "goals_scored": 0, "status": "a"}]}
    out = news.fpl(d)["Arsenal"]
    assert [x[0] for x in out] == ["Saka", "Havertz"] and out[0][1] == 0.5
    T = story.threads({"home": "Arsenal", "away": "Chelsea", "out": {"h": [["Saka", 0.5]]}}, None, date(2026, 12, 21))
    assert any(t["kind"] == "absence" and "Saka" in t["says"] for t in T)


def test_the_ladder_offers_each_price_band_its_likeliest_fair_markets():
    T = [{"id": f"m{i}", "price": pr, "worth": w, "p": q} for i, (pr, w, q) in enumerate(
        [(1.35, 0.95, 0.7), (1.40, 0.90, 0.69), (1.45, 0.96, 0.66), (1.5, 0.97, 0.6), (1.5, 0.94, 0.62), (1.9, 0.99, 0.5), (3.0, 1.0, 0.33), (6.0, 0.80, 0.2)])]
    L = pick.ladder(T)
    assert [t["id"] for t in L] == ["m0", "m2", "m4", "m5", "m6"]          # overpriced ones (worth below 0.93) left out
