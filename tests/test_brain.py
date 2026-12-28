"""What must never break. python -m pytest -q"""
import json

import numpy as np
import pandas as pd
import torch

from brain import choose as C
from brain.collect import COLS, _dec, espn_event, same_clubs
from brain import markets as K
from brain import clubs, people
from brain.mind import COUNT, MANNER, manner, History, Mind, fair, live, look, spread


def table(n=60, seed=0):
    r = np.random.default_rng(seed)
    clubs = list("ABCDEF")
    rows = []
    for i in range(n):
        h, a = r.choice(clubs, 2, replace=False)
        rows.append({"date": pd.Timestamp("2024-01-01") + pd.Timedelta(days=i), "comp": "X", "home": h, "away": a, "hg": r.integers(0, 4), "ag": r.integers(0, 4),
                     "o1": 2.1, "ox": 3.4, "o2": 3.6, "oo": 1.9, "ou": 1.9})
    return pd.DataFrame(rows).reindex(columns=COLS)


def test_statements_settle_right():
    m = table(1).assign(hg=2, ag=1, hth=0, hta=1, ch=6, ca=5, yh=1, ya=2, rh=0, ra=1, sh=14, sa=9)
    w = dict(zip(C.NAMES, C.won(look(m))[0]))
    for k in ("home", "home_draw", "goals_over25", "both", "goals_under35", "home_over15", "away_under15", "h1_away", "h2_home", "more_h2", "goal_each_half",
              "corners_over105", "corners_home", "cards_over45", "away_cards_over25", "shots_over225"):
        assert w[k] == 1, k
    for k in ("away", "draw", "goals_over35", "not_both", "h1_both", "home_both_halves", "corners_over115", "cards_over55", "shots_over245"):
        assert w[k] == 0, k
    assert np.isnan(w["fouls_over215"])                                          # never recorded: neither won nor lost
    rough = dict(zip(C.NAMES, C.won(look(m.assign(hth=np.nan, hta=np.nan)))[0]))
    assert rough["home"] == 1 and rough["both"] == 1 and np.isnan(rough["h1_away"])


def test_every_statement_is_on_the_site_and_understood():
    cat = json.loads(K.CATALOGUE.read_text())["markets"]
    for k, (i, line, word) in C.SITE.items():
        assert i in cat, k
        if len(cat[i]["picks"]) < 12:
            assert word in cat[i]["picks"], (k, cat[i]["picks"])


def test_opposites_share_every_match():
    pairs = [("1", "", ("Home", "Draw", "Away")), ("18", "total=2.5", ("Over 2.5", "Under 2.5")), ("29", "", ("Yes", "No")), ("52", "", ("1st half", "2nd half", "Equal")), ("30", "", ("None", "Only Home", "Only Away", "Both teams")),
             ("15", "", ("Home by 1", "Home by 2", "Home by 3+", "Away by 1", "Away by 2", "Away by 3+", "Draw")), ("55", "", ("No/No", "Yes/No", "Yes/Yes", "No/Yes")), ("169", "", ("0-8", "9-11", "12+")), ("139", "total=3.5", ("Over 3.5", "Under 3.5"))]
    for i, line, words in pairs:
        assert (sum(K.meaning(i, line, w)[1] for w in words) == 1).all(), i


def test_stakes_that_come_back():
    at = lambda *x: next(z for z in range(K.CELLS) if (K.h1[z], K.a1[z], K.h2[z], K.a2[z]) == x)
    _, w, v = K.meaning("11", "", "Home")
    assert w[at(1, 0, 0, 0)] == 1 and v[at(0, 0, 1, 1)] == 1 and w[at(0, 1, 0, 0)] == v[at(0, 1, 0, 0)] == 0
    _, w, v = K.meaning("16", "hcp=-0.25", "Home (-0.25)")
    assert (w[at(0, 0, 0, 0)], v[at(0, 0, 0, 0)]) == (0, .5) and w[at(1, 0, 0, 0)] == 1
    _, w, v = K.meaning("14", "hcp=0:1", "Home (0:1)")
    assert w[at(1, 0, 1, 0)] == 1 and w[at(1, 0, 0, 0)] == 0
    assert K.meaning("40", "", "Somebody") is None                               # a player bet: not yet


def test_one_doubter_breaks_a_claim():
    n, (i, j, z) = len(C.NAMES), (C.NAMES.index(x) for x in ("away", "goals_over15", "corners_over95"))
    usual, minds, juries = np.full((1, n), .5), np.full((3, 1, n), .4), np.full((4, 1, n), .4)
    usual[0, [i, j, z]] = .3, .95, np.nan
    minds[:, 0, [i, j, z]], juries[:, 0, [i, j, z]] = (.7, .98, .99), .9
    pick, firm, _ = C.decide(minds, juries, usual)
    assert C.NAMES[pick[0]] == "away" and firm[0]                                # telling, not obvious; and quiet where it has no record
    for voices in (minds, juries):
        old = voices[1, 0, i]; voices[1, 0, i] = .45
        pick, firm, _ = C.decide(minds, juries, usual)
        assert C.NAMES[pick[0]] == "goals_over15" and firm[0]
        voices[1, 0, i] = old
    minds[0, 0], juries[0, 0] = .4, .4
    pick, firm, _ = C.decide(minds, juries, usual)
    assert not firm[0] and C.NAMES[pick[0]] == "away"                            # an open match still gets its best claim


def test_recall_finds_the_matches_that_felt_the_same():
    r = np.random.default_rng(0)
    then = np.concatenate([r.normal(0, .1, (200, 5)), r.normal(5, .1, (200, 5))])
    came = np.full((400, len(C.NAMES)), 0.); came[200:] = 1
    j = C.recall(np.array([[0.] * 5, [5.] * 5]), then, came)
    assert j.shape == (C.JURIES, 2, len(C.NAMES)) and (j[:, 0] == 0).all() and (j[:, 1] == 1).all()


def test_no_peeking():
    """A match's own result, and anything later, must not change what the brain said before it."""
    m = table()
    torch.manual_seed(0)
    H = History(m); net = Mind(H.after[0].shape[1], 1).eval()
    m2 = m.copy(); m2.loc[40:, ["hg", "ag"]] = 7; m2.loc[40:, "c1"] = 1.2; m2.loc[40:, ["cx", "c2"]] = 9.0
    with torch.no_grad():
        p, q = live(net, H, out=0, read=lambda q, c, v: C.chances(q, c))[1], live(net, History(m2), out=0, read=lambda q, c, v: C.chances(q, c))[1]
    for x, y in zip(p, q):
        assert (x[:41] == y[:41]).all() and not (x[42:] == y[42:]).all()


def test_pictures_are_chances():
    m = table(); H = History(m); net = Mind(H.after[0].shape[1], 1).eval()
    with torch.no_grad():
        q, c, _ = net.judge(*(torch.zeros(3, 64),) * 2, torch.zeros(3, dtype=torch.long), torch.zeros(3, 4), torch.zeros(3), torch.zeros(3, 6), torch.tensor([[10., 4, 25, 9, 24, 4.7, 1.4]] * 3), torch.zeros(3, 2 * people.FULL), torch.zeros(3, 4), torch.zeros(3, clubs.SIZE + 4 * len(MANNER)))
        P = C.picture(q, c)
        for k in ["goals", *COUNT]:
            assert torch.allclose(P[k].sum(1), torch.ones(3), atol=1e-3), k
        g = K.GRID["corners"]                                                    # nearly nothing falls off the edge of the picture
        assert float(spread(c[:, None, 0], torch.tensor(g[0]).float()[None], torch.tensor(g[1]).float()[None]).exp().sum(1).min()) > .98


def club_night(day, xi, bench=(), red=()):
    return {"xi": [[i, "GDDDDMMMFFF"[n], 0, int(i == 11), 0, 1, 0, 0, 0, int(i in red)] for n, i in enumerate(xi)], "bench": [[i, "", 0, 0, 0, 0, 0, 0, 0, 0] for i in bench]}


def test_who_is_missing():
    c = people.Clubhouse()
    full = list(range(1, 12))
    for d in range(1, 7):
        c.note("A", d, club_night(d, full, [12]))
    assert not c.expected(c.regulars("A", 8))                                    # everybody was there last time
    c.note("A", 8, club_night(8, full[:10] + [12], red=[3]))                     # 11, who scores the goals, dropped out; 3 was sent off
    reg = c.regulars("A", 9)
    out = c.expected(reg)
    assert set(out) == {3, 11} and out[3] == 1 and 0 < out[11] < 1
    assert c.expected(reg, fit=[11]) == {3: 1} and c.expected(reg, out=[5])[5] == 1
    v = c.weigh(reg, c.absent(reg, set(full[:10]) | {12}), True)
    assert v[3] > 0 and v[4] > .8 and v[0] == 0 and v[7] == 1                    # an attacker is gone, and most of the goals with him
    assert not c.regulars("A", 400)                                              # last season's team tells us nothing now


def test_same_referee_under_two_spellings():
    assert people.refkey("J Brooks") == people.refkey("John Brooks") == "j brooks" and people.refkey(None) is None and people.refkey(float("nan")) is None


def test_who_scores_first():
    at = lambda *x: next(z for z in range(K.CELLS) if (K.h1[z], K.a1[z], K.h2[z], K.a2[z]) == x)
    home, away, none = (K.meaning("8", "goalnr=1", w)[1] for w in ("Home", "Away", "None"))
    assert np.allclose(home + away + none, 1) and home[at(1, 0, 0, 3)] == 1 and home[at(0, 0, 1, 1)] == .5 and none[at(0, 0, 0, 0)] == 1


def test_prices():
    assert _dec("+120") == 2.2 and _dec("-200") == 1.5 and _dec("EVEN") == 2.0 and _dec("OFF") is None
    assert abs(fair([2.0], [3.5], [4.0]).sum() - 1) < 1e-9


def test_same_club_found_by_its_matches():
    m = table(); e = m.assign(slug="eng.1", done=True, home=m.home.map(lambda x: "FC " + x * 3), away=m.away.map(lambda x: "FC " + x * 3))
    names = same_clubs(e, m.assign(comp="E0"))
    assert names == {"FC " + x * 3: x for x in "ABCDEF"}


def test_extra_time_does_not_count():
    g = lambda team, t: {"scoringPlay": True, "team": {"id": team}, "clock": {"value": t}}
    e = {"id": "1", "date": "2026-01-01T20:00Z", "status": {"type": {"name": "STATUS_FINAL_AET", "completed": True}},
         "competitions": [{"competitors": [{"homeAway": "home", "score": "2", "team": {"id": "1", "displayName": "A"}}, {"homeAway": "away", "score": "1", "team": {"id": "2", "displayName": "B"}}],
                           "details": [g("1", 600), g("2", 4000), g("1", 6300)]}]}
    r = espn_event(e, "eng.fa")
    assert (r["hg"], r["ag"]) == (1, 1)


def test_final_look_is_due_only_just_before_kickoff(tmp_path):
    from datetime import datetime
    from brain.due import due
    t = lambda x: datetime.fromisoformat(f"2026-12-26T{x}+01:00")
    (tmp_path / "2026-12-26.json").write_text(json.dumps({"picks": [{"kickoff": "2026-12-26T16:00+01:00"}, {"kickoff": "2026-12-26T21:00+01:00", "late": {"stands": True}}]}))
    assert due(t("15:10"), tmp_path) and not due(t("12:00"), tmp_path) and not due(t("16:05"), tmp_path) and not due(t("20:30"), tmp_path)


def test_no_percentages_reach_the_board():
    assert people.plain_note("Knock - 50% chance of playing") == "Knock" and people.plain_note("Hamstring injury - Expected back 1 Feb") == "Hamstring injury - Expected back 1 Feb"
    assert people.plain_note(None) is None


def test_corners_are_counted_when_the_commentary_names_a_club_its_own_way():
    side = lambda s, i, n: {"homeAway": s, "team": {"id": i, "displayName": n}, "roster": []}
    c = lambda n, t: {"text": f"Corner,  {n}. Conceded by Somebody.", "time": {"value": t}}
    d = {"header": {"id": "1", "competitions": [{"date": "2026-01-01T20:00Z"}]}, "rosters": [side("home", "1", "Bayern Munich"), side("away", "2", "TSG Hoffenheim")],
         "commentary": [c("FC Bayern München", 600), c("TSG 1899 Hoffenheim", 2700), c("FC Bayern München", 3000)] + [{"text": "Foul", "time": {}}] * 50}
    assert [x[1:] for x in people.boil(d, "ger.1")["corners"]] == [["h", 1], ["a", 1], ["h", 0]]


def test_the_table_and_what_is_at_stake():
    rows = [("A", "B", 1, 0), ("C", "D", 0, 0), ("A", "C", 2, 0), ("B", "D", 0, 1), ("A", "D", 1, 1), ("B", "C", 0, 3)]
    m = pd.DataFrame([{"date": pd.Timestamp("2026-08-01") + pd.Timedelta(days=i), "comp": "E0", "season": "2026", "home": h, "away": a, "hg": x, "ag": y} for i, (h, a, x, y) in enumerate(rows)])
    t = clubs.Table(m)
    for r in m.itertuples():
        t.note(r.comp, r.season, r.home, r.away, r.hg, r.ag)
    z = {c: t.stand("E0", "2026", c) for c in "ABCD"}
    assert z["A"][2] == 0 and z["B"][2] == 1 and z["A"][3] > 0 > z["B"][3] and z["B"][4] < 0
    assert (clubs.Table(m).stand("E0", "2026", "A") == 0).all()                  # no table before anything was played


def test_a_change_of_manager_counts_from_the_day_he_came():
    b = clubs.Benches.__new__(clubs.Benches)
    from datetime import date
    d = lambda *x: date(*x).toordinal()
    b.came, b.seen, b.now = {"A": [(d(2025, 11, 1), "Old", False), (d(2026, 3, 1), "New", True)]}, __import__("collections").defaultdict(set, {"A": {2025, 2026}}), {}
    assert b.who("A", d(2026, 2, 1))[0] == "Old" and b.who("A", d(2026, 3, 11)) == ("New", 10, True) and b.who("Z", d(2026, 1, 1)) is None


def test_wikipedia_tables_with_merged_cells():
    t = """<table class="wikitable"><tr><th>Team</th><th>Outgoing manager</th><th>Manner</th><th rowspan=2>Date of vacancy</th><th>Position</th><th>Incoming manager</th><th>Date of appointment</th></tr>
      <tr><td rowspan="2"><a href="/wiki/A_F.C.">A</a></td><td>X[1]</td><td>Sacked</td><td>1 May 2026</td><td rowspan=3>Pre-season</td><td>Y (caretaker)</td><td>2 May 2026[3]</td></tr>
      <tr><td>Y</td><td>End</td><td>1 June 2026</td><td>Z</td><td>3 June 2026</td></tr><tr><td><a href="/wiki/B_F.C.">B</a></td><td>P</td><td>Left</td><td>4 May 2026</td><td>Q</td><td></td></tr></table>"""
    s = clubs.season(t)
    assert s["changes"] == [["A", "X", "2026-05-01", "Y", "2026-05-02", True], ["A", "Y", "2026-06-01", "Z", "2026-06-03", False], ["B", "P", "2026-05-04", "Q", None, False]]
    assert s["teams"] == {"A": "A_F.C.", "B": "B_F.C."}


def test_managers_names_come_clean():
    assert clubs.person("Leonardo Ponzio (caretaker) 13") == "Leonardo Ponzio" and clubs.person("Vacant") == clubs.person("Pre-season") == clubs.person("24 May 2026") == ""
    assert clubs.same("Gary O'Neil", "Gary O’Neil") and clubs.same("Vitor Bruno", "Vítor Bruno") and not clubs.same("Xabi Alonso", "Enzo Maresca")


def test_a_portrait_forms_slowly_and_never_peeks():
    n = 60
    m = table(n).assign(**{k + s: 10. for k in MANNER for s in "ha"})
    m["ballh"], m["balla"] = np.where(m.home == "A", 65., np.where(m.away == "A", 35., 50.)), np.where(m.away == "A", 65., np.where(m.home == "A", 35., 50.))
    day, i = np.arange(n), {c: k for k, c in enumerate("ABCDEF")}
    h, a = m.home.map(i).to_numpy(), m.away.map(i).to_numpy()
    out, now = manner(m, day, np.zeros(n, int), h, a, 6, 1)
    assert (out[0] == 0).all() and now[0, 0] > .2 > abs(now[1:, 0]).max()
    m2 = m.copy(); m2.loc[40:, ["ballh", "balla"]] = 1.
    assert np.array_equal(manner(m2, day, np.zeros(n, int), h, a, 6, 1)[0][:41], out[:41])


def test_a_priced_pick_is_about_this_match_and_hard_to_break():
    n = len(C.NAMES)
    a, b, c = (C.NAMES.index(x) for x in ("h2_over05", "home", "home_draw"))
    usual, minds, juries = np.full((1, n), .5), np.full((2, 1, n), .3), np.full((2, 1, n), .3)
    usual[0, [a, b, c]] = .80, .45, .70
    minds[:, 0, a], minds[:, 0, b], minds[:, 0, c] = .79, [.62, .70], .80
    juries[:, 0, a], juries[:, 0, b], juries[:, 0, c] = .79, .66, [.68, .90]
    may = np.zeros((1, n), bool); may[0, [a, b, c]] = True
    j, firm, _ = C.decide(minds, juries, usual, may, np.array([True]))
    assert C.NAMES[j[0]] == "home" and firm[0]          # the other two are surer, but true of any match


def day_doc(n, odds=1.4):
    say = lambda i, o, w, b="home": {"bet": b, "say": f"T{i} to win", "odds": o, "weight": w, "about": "result", "market": ["1", "", "Home"]}
    return {"day": "2026-12-26", "picks": [{"id": str(i), "kickoff": f"2026-12-26T{15 + i % 6}:00+01:00", "firm": True, "bet": "home", "pick": f"T{i} to win", "odds": odds, "home": f"T{i}", "away": f"U{i}", "claims": [say(i, odds, 100 + i)]} for i in range(n)]}


def test_the_six_never_pads_itself_and_never_changes():
    from datetime import datetime
    from brain import features
    set_day = lambda d, now: features.set_day(d, now, d["picks"])
    now = datetime.fromisoformat("2026-12-26T09:00+01:00")
    d = set_day(day_doc(4), now)
    assert [x["id"] for x in d["features"]["six"]] == ["0", "1", "2", "3"]
    first = [dict(x) for x in d["features"]["six"]]
    d["picks"] = day_doc(9)["picks"]
    assert set_day(d, now)["features"]["six"][:4] == first and len(d["features"]["six"]) == 6
    assert set_day(day_doc(5, 1.25), now)["features"]["six"] == []               # nothing at 1.30: nothing offered


def test_one_fifty_is_one_bet_or_the_surest_pair():
    from datetime import datetime
    from brain import features
    set_day = lambda d, now: features.set_day(d, now, d["picks"])
    now, d = datetime.fromisoformat("2026-12-26T09:00+01:00"), day_doc(3, 1.24)
    f = set_day(d, now)["features"]["fifty"]
    assert len(f["legs"]) == 2 and 1.5 <= f["odds"] <= 1.65 and f["legs"][0]["id"] != f["legs"][1]["id"]
    d = day_doc(3, 1.24); d["picks"][2]["claims"][0]["odds"] = 1.52
    assert set_day(d, now)["features"]["fifty"] == {"legs": [{"id": "2", "bet": "home", "say": "T2 to win", "odds": 1.52}], "odds": 1.52}
    assert "fifty" not in set_day(day_doc(3, 3.0), now)["features"]


def test_view_and_results_disagreeing():
    import numpy as np
    from brain.run import rates
    x = "last 6 matches: won 0, drew 2, lost 4, scored 6, let in 14"
    assert rates("Bournemouth", np.float32(.1), x).startswith("It still rates Bournemouth above")
    assert rates("Bournemouth", np.float32(-.1), x) == f"It rates Bournemouth below the usual side in this competition ({x})"
