"""The ESPN league top-up: placed only when sure, ignored once football-data has the match, never trained on."""
from datetime import date

import pandas as pd

from machine.feeds import leagues as L


def _fd(rows):
    return pd.DataFrame([dict(league="E1", season=2026, date=pd.Timestamp(d), home=h, away=a, hg=x, ag=y)
                         for d, h, a, x, y in rows])


def _espn(rows):
    return pd.DataFrame([dict(league="E1", date=pd.Timestamp(d), home_espn=h, away_espn=a, hg=x, ag=y, hg1=0, ag1=0,
                              hy=1, ay=2, hr=0, ar=0, season=2026, espn_id=str(i))
                         for i, (d, h, a, x, y) in enumerate(rows)])


FD = _fd([("2026-11-28", "QPR", "Stoke", 2, 1), ("2026-11-29", "Norwich", "Hull", 0, 0),
          ("2026-12-02", "Stoke", "Norwich", 3, 3), ("2026-12-02", "Hull", "QPR", 1, 4)])


def test_names_come_from_the_alias_list_the_overlap_and_only_the_leagues_own_clubs():
    new = _espn([("2026-11-28", "Queens Park Rangers", "Stoke City", 2, 1),
                 ("2026-11-29", "Norwich City", "Hull City", 0, 0),
                 ("2026-12-06", "Arsenal", "Stoke City", 1, 0)])
    to = L._names(new, FD)
    assert to[("E1", "Queens Park Rangers")] == "QPR"           # alias list
    assert to[("E1", "Norwich City")] == "Norwich"              # same day, same score in both sources
    assert to[("E1", "Stoke City")] == "Stoke"
    assert ("E1", "Arsenal") not in to                          # not a club of this league: never guessed


def test_a_match_football_data_already_has_is_not_added_even_a_day_apart():
    live = _espn([("2026-12-03", "x", "y", 3, 3), ("2026-12-06", "x", "y", 1, 1)])
    live["home"], live["away"] = ["Stoke", "Hull"], ["Norwich", "Stoke"]
    miss = L.missing(FD, live)                                  # 3 Dec in UTC is 2 Dec in football-data
    assert list(miss["home"]) == ["Hull"]


def test_update_keeps_what_football_data_lacks_and_top_up_adds_it_marked(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "LIVE_ROWS", tmp_path / "live.csv.gz")
    monkeypatch.setattr(L, "fetch", lambda a, b, lg=None: _espn([
        ("2026-12-02", "Stoke City", "Norwich City", 3, 3), ("2026-12-02", "Hull City", "Queens Park Rangers", 1, 4),
        ("2026-12-06", "Norwich City", "Queens Park Rangers", 2, 0), ("2026-12-06", "Arsenal", "Hull City", 1, 1)]))
    r = L.update(FD, today=date(2026, 12, 7))
    assert r["waiting"] == 1 and r["unplaced"] == 1 and r["latest"] == "2026-12-06"
    out = L.top_up(FD.assign(hcards=0.0, acards=0.0))
    new = out[out["src"] == "espn"]
    assert len(out) == len(FD) + 1 and list(new["home"]) == ["Norwich"] and new["acards"].iloc[0] == 2
    # football-data posts it: the ESPN row is ignored from then on
    fd2 = pd.concat([FD, _fd([("2026-12-06", "Norwich", "QPR", 2, 0)])], ignore_index=True)
    assert len(L.top_up(fd2)) == len(fd2)


def test_the_brains_never_train_on_the_top_up(monkeypatch):
    from machine.blackbox import live as LV
    from machine.v1 import cups as CU
    from machine.brain import data as D
    monkeypatch.setattr(D, "load", lambda: FD)
    monkeypatch.setattr(CU, "with_cups", lambda df: pd.concat([df, df.iloc[:1].assign(src="espn")], ignore_index=True))
    assert len(LV.history()) == len(FD) + 1
    assert len(LV.history(training=True)) == len(FD)
