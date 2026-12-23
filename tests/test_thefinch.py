"""Finch follows its guide: the guide's own worked numbers, checked."""
import math

from thefinch import stats as S
from thefinch.run import wins


def test_overround_and_arbitrage():
    f = S.fair([0.55, 0.50])                      # asks sum to 1.05: the margin is taken out
    assert abs(sum(f) - 1) < 1e-12 and abs(f[0] - 0.55 / 1.05) < 1e-12
    assert S.arbitrage([0.48, 0.49]) and not S.arbitrage([0.55, 0.50])


def test_edge_bar_and_bayes():
    assert abs(S.edge(0.60, 0.55, 0.01) - 0.04) < 1e-12
    assert not S.clears(0.60, 0.55, 0.01, 0.01, 0.03) and S.clears(0.66, 0.55, 0.01, 0.01, 0.03)
    assert abs(S.bayes(0.5, math.log(3)) - 0.75) < 1e-9           # even money, evidence 3x as likely: 0.75
    assert abs(S.shrink(7, 10) - 9 / 14) < 1e-12                   # 7-3 with Beta(2,2) -> Beta(9,5) = 64.3%


def test_grading():
    ps, ys = [0.9, 0.1, 0.8, 0.3], [1, 0, 1, 0]
    assert abs(S.brier(ps, ys) - (0.01 + 0.01 + 0.04 + 0.09) / 4) < 1e-12
    assert S.log_loss(ps, ys) > 0 and S.brier_skill(ps, [0.5] * 4, ys) > 0
    assert S.calibration(ps, ys)[0][1] == 1


def test_trades_needed_and_kelly():
    assert abs(S.trades_needed(0.02) - 2750) < 10 and abs(S.trades_needed(0.10) - 110) < 2 and abs(S.trades_needed(0.05) - 440) < 2
    assert abs(S.kelly(0.6, 0.5) - 0.2) < 1e-12 and abs(S.kelly(0.4, 0.5, "no") - 0.2) < 1e-12 and S.kelly(0.4, 0.5) == 0
    capped = S.cap({1: 0.1, 2: 0.1, 3: 0.05}, {1: "a", 2: "a", 3: "b"}, 0.15)
    assert abs(capped[1] + capped[2] - 0.15) < 1e-12 and capped[3] == 0.05


def test_return_over_time_and_evidence():
    assert abs(S.ret(0.6, 0.5) - 0.2) < 1e-12
    assert S.annual(0.02, 7) > S.annual(0.05, 90)                 # a small quick edge beats a slow bigger one
    assert S.level(0, 0, None, None, None) == 0 and S.level(10, -1, None, None, None) == 1
    assert S.level(500, 10, 3.5, 0.01, 2.5) == 4 and S.level(500, 10, 2.0, 0.01, 2.5) == 2


def test_bias_table_and_bootstrap():
    t = S.bias_table([0.05] * 100 + [0.95] * 100, [0] * 97 + [1] * 3 + [1] * 97 + [0] * 3)
    assert t[0][2] < 0 < t[-1][2]                                   # longshots overpriced, favourites under
    mc = S.bootstrap([0.05, -0.05, 0.04, -0.03], 50, runs=500)
    assert 0 <= mc["dd_median"] <= mc["dd_1_in_20"] <= 1


def test_settles():
    assert wins("1X2", "Home", 2, 1) and wins("DC", "Draw/Away", 1, 1) and not wins("DC", "Home/Away", 0, 0)
    assert wins("OU2.5", "Over 2.5", 2, 1) and wins("OU3", "Over 3", 2, 1) is None


def _model():
    from machine.cortex import pick, sim
    from tests.test_cortex import P, _priced
    R = sim.read(sim.simulate(P, 4000))
    return pick.model(R, R, _priced(R, 0.95)), R


def test_every_real_price_travels_with_the_chances():
    from thefinch import run as F
    model, R = _model()
    assert len(model["w"]) == len(F.CATALOG) and len(model["q"]) > 700 and min(q[0] for q in model["q"].values()) >= 1.2
    assert max(q[0] for q in model["q"].values()) > 20                       # no top
    rest = F.more(model, {"1x2-home"})
    assert len(rest) > 150 and all(i in F.SCORE and 0 < p < 1 for i, _, _, _, p in rest)
    assert F.INDEX["1x2-home"] not in {x[0] for x in rest}
    assert F.settled(F.INDEX["1x2-home"], 2, 1) is True and F.settled(F.INDEX["gg-ng-yes"], 2, 0) is False


def test_finch_steps_from_the_price_towards_the_machine_in_log_odds():
    from thefinch import run as F, stats as S
    model, R = _model()
    mk = {"1X2": {s: {"fair": f, "odds": 1 / f} for s, f in (("Home", 0.40), ("Draw", 0.30), ("Away", 0.30))}}
    e = {"home": "A", "away": "B"}
    p0, p1 = F.probabilities(e, mk, {}, {}), F.probabilities(e, mk, {}, {}, model)
    m = R["1x2-home"][0]
    want = S.bayes(p0[("1X2", "Home")], F.MODEL_WEIGHT * (S.logit(m) - S.logit(p0[("1X2", "Home")])))
    assert abs(p1[("1X2", "Home")] - want) < 1e-3 and F.cid_of("OU2.5", "Over 2.5") == "over-under-over-2-5"
    assert F.cid_of("DC", "Home/Draw") == "double-chance-home-or-draw"


def test_a_whole_finch_run_checks_every_market_stays_small_and_grades_its_trades(tmp_path, monkeypatch):
    import json
    from datetime import datetime, timezone
    from thefinch import run as F
    model, R = _model()
    i = F.INDEX["gg-ng-yes"]
    model["q"][i] = [round(1.4 / R["gg-ng-yes"][0], 2), model["q"][i][1], "SportyBet"]                    # a generous price
    (tmp_path / "app" / "model").mkdir(parents=True)
    (tmp_path / "app" / "model" / "2026-12-23.json").write_text(json.dumps({"m": {"777": model}}))
    monkeypatch.setattr(F, "APP", tmp_path / "app"); monkeypatch.setattr(F, "DATA", tmp_path / "data")
    monkeypatch.setattr(F, "BASE", tmp_path / "data" / "base.json"); monkeypatch.setattr(F, "VARIANTS", tmp_path / "data" / "v.json")
    ev = {"id": "777", "slug": "eng.1", "league": "Premier League", "kickoff": "2026-12-23T20:00Z", "state": "pre", "done": False,
          "home": "A", "away": "B", "hl": "", "al": "", "hg": 0, "ag": 0}
    evs = [ev, {**ev, "id": "888"}]                                          # 888: the brain never read it
    monkeypatch.setattr(F, "events", lambda days: evs)
    monkeypatch.setattr(F, "markets", lambda slug, eid: {"1X2": {
        "Home": {"odds": 1.9, "book": "DraftKings", "fair": 0.5}, "Draw": {"odds": 3.4, "book": "DraftKings", "fair": 0.27},
        "Away": {"odds": 4.0, "book": "Bet365", "fair": 0.23}}})
    doc = F.run(datetime(2026, 12, 23, 12, tzinfo=timezone.utc))
    assert [m["event"] for m in doc["board"]] == ["777"] and len(doc["board"][0]["lines"]) == 3 and doc["priced"] > 150
    assert len((tmp_path / "app" / "today.json").read_text()) < 20000
    gg = next(c for c in doc["picks"] if c["id"] == "gg-ng-yes")
    assert gg["label"] and set(gg["checks"]) == {"price", "probability", "edge", "evidence", "size"} and 0 < gg["size"] <= F.THEME_CAP
    evs[0] = {**ev, "state": "post", "done": True, "hg": 2, "ag": 1}
    F.run(datetime(2026, 12, 23, 23, tzinfo=timezone.utc))
    row = next(r for r in F.read_ledger().values() if r.get("i") == i)
    assert row["trade"] and row["y"] == 1
