"""The other sports: what must never break. python -m pytest -q"""
import json

import numpy as np
import pandas as pd
import pytest
import torch

from brain import features, games as G, sense as S, tonight as N

SPORTS = list(S.CLAIMS)


def table(sport, n=80, seed=0):
    r = np.random.default_rng(seed); rows = []
    for i in range(n):
        h, a = r.choice(list("ABCDEF"), 2, replace=False)
        q = {f"p{k}{s}": float(r.integers(0, 3) if sport == "hockey" else r.integers(15, 35)) for k in range(1, G.SPORTS[sport]["periods"] + 1) for s in "ha"}
        if sport == "tennis":
            q = {k: np.nan for k in q}; hs, as_ = (2, 0) if r.random() < .5 else (0, 2)
            for k in (1, 2):
                q[f"p{k}h"], q[f"p{k}a"] = (6., float(r.integers(0, 5))) if hs else (float(r.integers(0, 5)), 6.)
            if r.random() < .4:                                                     # one that went the distance
                q["p3h"], q["p3a"] = q["p2h"], q["p2a"]; q["p2h"], q["p2a"] = q["p2a"], q["p2h"]; hs, as_ = (2, 1) if hs else (1, 2)
        else:
            hs, as_ = (sum(q[f"p{k}{s}"] for k in range(1, G.SPORTS[sport]["periods"] + 1)) for s in "ha"); hs += hs == as_
        rows.append({"id": str(100 + i), "ko": f"2024-01-01T00:{i % 60:02d}Z", "comp": "ATP1" if sport == "tennis" else "X", "season": 2024, "post": 0, "neutral": 0, "home": h, "away": a, "hs": float(hs), "as": float(as_), "bo": 3. if sport == "tennis" else np.nan, "day": pd.Timestamp("2024-01-01") + pd.Timedelta(days=i), "win": .6, "hcp": -2.5, "tot": 40.} | q)
    d = pd.DataFrame(rows)
    return d.reindex(columns=list(dict.fromkeys([*G.COLS, *d.columns])))


@pytest.mark.parametrize("sport", SPORTS)
def test_every_claim_is_on_the_site_word_for_word(sport):
    cat = json.loads((G.HOLD / f"{sport}_markets.json").read_text())["markets"]
    for c in S.CLAIMS[sport]:
        m, line, word = c["site"]
        assert m in cat and cat[m]["worked_out"], c["key"]
        kinds = lambda x: "|".join(p.split("=")[0] for p in x.split("|")) if x else ""
        assert kinds(line) in {kinds(x) for x in cat[m]["lines"] or [""]}, (c["key"], line, cat[m]["lines"][:3])
        assert word.split(" (")[0].split(" ")[0] in {p.split(" ")[0] for p in cat[m]["picks"]}, (c["key"], word, cat[m]["picks"])
    assert len({c["key"] for c in S.CLAIMS[sport]}) == len({c["site"] for c in S.CLAIMS[sport]}) == len(S.CLAIMS[sport])


def test_claims_settle_right():
    d = table("basketball", 1).assign(p1h=30., p1a=25., p2h=20., p2a=28., hs=112., **{"as": 108.})
    w = dict(zip([c["key"] for c in S.CLAIMS["basketball"]], S.won(S.scores(d, "basketball"), "basketball")[0]))
    for k in ("full.win.home", "full.spread.home.-3.5", "full.spread.away.4.5", "full.total.over.219.5", "full.total.under.220.5", "full.home.over.111.5", "h1.spread.away.-2.5", "q1.spread.home.-4.5", "q1.total.under.55.5"):
        assert w[k] == 1, k
    for k in ("full.win.away", "full.spread.home.-4.5", "full.total.over.220.5", "h1.spread.home.2.5", "h1.total.over.103.5"):
        assert w[k] == 0, k
    d = table("hockey", 1).assign(hs=3., **{"as": 2.}, p1h=0., p1a=1., p2h=1., p2a=1., p3h=1., p3a=0.)          # won in overtime: a draw in normal time
    w = dict(zip([c["key"] for c in S.CLAIMS["hockey"]], S.won(S.scores(d, "hockey"), "hockey")[0]))
    assert w["full.win.home"] == 1 and w["reg.spread.home.-0.5"] == 0 and w["reg.spread.home.0.5"] == w["reg.spread.away.0.5"] == 1 and w["reg.home.over.2.5"] == 0 and w["full.total.over.4.5"] == 1


@pytest.mark.parametrize("sport", SPORTS)
def test_a_picture_is_whole_and_opposites_share_it(sport):
    H = S.Past(table(sport), sport); net = S.Sense(sport, H.after[0].shape[1], len(H.comps), H.sd).eval(); net.start_from(H, 10 ** 6)
    with torch.no_grad():
        m = torch.randn(S.MINDS, 3, S.SIZE); pic, _ = net.judge(m, -m, torch.zeros(3, dtype=torch.long), H.t_near[:3], H.t_facts[:3], H.t_norm[:3], H.t_price[:3])
        f = S.falls(S.one(pic, 0), sport); p = S.chances(S.one(pic, 0), sport)
    for k, (q, _) in f.items():
        assert torch.allclose(q.sum(1), torch.ones(3), atol=.03), k
    at = {c["key"]: i for i, c in enumerate(S.CLAIMS[sport])}
    for k, i in at.items():
        if ".total.over." in k:
            assert np.allclose(p[:, i] + p[:, at[k.replace("over", "under")]], 1, atol=1e-3), k


@pytest.mark.parametrize("sport", SPORTS)
def test_no_peeking(sport):
    d = table(sport, 360); e = d.copy(); e.loc[320:, ["hs", "as"]] = [[2., 0.]] * 40 if sport == "tennis" else [[9., 1.]] * 40; e.loc[321:, "win"] = .9
    A = S.Past(d, sport); B = S.Past(e, sport, sd=A.sd)
    torch.manual_seed(1); net = S.Sense(sport, A.after[0].shape[1], len(A.comps), A.sd).eval()
    with torch.no_grad():
        for p in net.out.values(): torch.nn.init.normal_(p.w, std=.05)
        x, y = S.live(net, A, out=0)[1], S.live(net, B, out=0)[1]
    assert np.allclose(x[0][:, :321], y[0][:, :321], atol=1e-6) and not np.allclose(x[0][:, 325:], y[0][:, 325:], atol=1e-6)


def espn(h=("1", 110), a=("2", 104), state="post", name="STATUS_FINAL"):
    line = lambda t: [{"value": t / 4}] * 4
    return json.dumps({"events": [{"id": "9", "date": "2026-12-27T00:00Z", "name": "x", "season": {"year": 2027, "type": 2}, "status": {"type": {"state": state, "name": name}},
                                   "competitions": [{"id": "9", "date": "2026-12-27T00:00Z", "competitors": [{"id": h[0], "homeAway": "home", "score": str(h[1]), "linescores": line(h[1]), "team": {"id": h[0], "displayName": "Home Side"}},
                                                                                                          {"id": a[0], "homeAway": "away", "score": str(a[1]), "linescores": line(a[1]), "team": {"id": a[0], "displayName": "Away Side"}}]}]}]}).encode()


def book(tmp_path, monkeypatch, page, side_h):
    monkeypatch.setattr(N, "PICKS", tmp_path); monkeypatch.setattr(N, "get", lambda u: page)
    ids = sorted(G.rows(page, "basketball", "NBA")[0][0][k] for k in ("home", "away")); first = next(i for i in ids if i.endswith(side_h)); other = next(i for i in ids if i != first)
    N.write({"day": "2026-12-27", "picks": [{"id": "9", "sport": "basketball", "slug": "basketball/nba", "kickoff": "2026-12-27T01:00+01:00", "side_h": first, "side_a": other, "bet": "full.win.home", "result": None, "final": None, "claims": [{"bet": "full.win.home"}, {"bet": "full.home.over.109.5"}]}]})
    N.settle("2026-12-27")
    return N.read("2026-12-27")["picks"][0]


def test_results_are_marked_the_way_the_site_names_the_sides(tmp_path, monkeypatch):
    r = book(tmp_path, monkeypatch, espn(), "1"); assert (r["result"], r["final"], r["claims"][1]["result"]) == ("won", "110-104", "won")
    r = book(tmp_path, monkeypatch, espn(), "2"); assert (r["result"], r["final"], r["claims"][1]["result"]) == ("lost", "104-110", "lost")          # we had turned them
    r = book(tmp_path, monkeypatch, espn(name="STATUS_POSTPONED"), "1"); assert r["result"] == "void" and r["final"] is None
    r = book(tmp_path, monkeypatch, espn(state="in", name="STATUS_IN_PROGRESS"), "1"); assert r["result"] is None


def test_games_are_found_on_the_site_even_turned_round():
    ko = pd.Timestamp("2026-12-27T01:00+01:00"); ms = ko.timestamp() * 1000
    f = lambda sport, h, a: {"sport": sport, "ko": ko, "home": "H", "away": "A", "h": {"name": h}, "a": {"name": a}}
    shelf = [{"id": "s1", "home": "LA Clippers", "away": "Boston Celtics", "ms": ms, "path": "p", "prices": {}}, {"id": "s2", "home": "Los Angeles Lakers", "away": "Miami Heat", "ms": ms, "path": "p", "prices": {}}, {"id": "s3", "home": "Sinner, Jannik", "away": "Prizmic, Dino", "ms": ms, "path": "p", "prices": {}}]
    r = f("basketball", "Boston Celtics", "Los Angeles Clippers"); N.put_on_sale([r], shelf); assert r["site_id"] == "s1" and r["turned"] and r["home"] == "A" and r["h"]["name"] == "Los Angeles Clippers"
    r = f("tennis", "Jannik Sinner", "Dino Prizmic"); N.put_on_sale([r], shelf); assert r["site_id"] == "s3" and not r["turned"]
    r = f("basketball", "Utah Jazz", "Denver Nuggets"); N.put_on_sale([r], shelf); assert "site_id" not in r


def test_football_first_then_the_others_and_tonight():
    from datetime import datetime
    at = lambda t: datetime.fromisoformat(f"2026-12-28T{t}+01:00")
    p = lambda i, ko, s, w, o=1.4: {"id": str(i), "sport": s, "kickoff": f"{ko}+01:00", "bet": "b", "firm": True, "claims": [{"bet": "b", "say": "x", "odds": o, "weight": w}]}
    picks = [p(1, "2026-12-28T02:00", "football", 1), p(2, "2026-12-28T20:00", "football", 5), p(3, "2026-12-29T01:30", "hockey", 2), p(4, "2026-12-28T21:00", "football", 9)]
    doc = {"day": "2026-12-28"}; features.set_day(doc, at("00:30"), picks)
    assert [x["id"] for x in doc["features"]["six"]] == ["2", "4", "3"]                                    # last night's small hours are over; football before a surer pick of another sport
    features.set_day(doc, at("09:30"), picks + [p(5, "2026-12-28T22:00", "tennis", 0)])
    assert [x["id"] for x in doc["features"]["six"]] == ["2", "4", "3", "5"]                               # what was chosen stays; empty places fill
    many = [p(i, "2026-12-28T20:00", "football", 50 + i) for i in range(10, 18)] + [p(i, "2026-12-28T20:00", "basketball", i) for i in range(8)]
    six = features.set_day({"day": "2026-12-28"}, at("00:30"), many)["features"]["six"]
    assert [x["id"] for x in six] == [str(i) for i in range(10, 16)]                                       # enough football: nothing else gets in


def test_one_fifty_is_footballs_when_it_can_be():
    from datetime import datetime
    now = datetime.fromisoformat("2026-12-28T00:30+01:00")
    p = lambda i, s, w, o: {"id": str(i), "sport": s, "kickoff": "2026-12-28T20:00+01:00", "bet": "b", "firm": True, "claims": [{"bet": "b", "say": "x", "odds": o, "weight": w}]}
    ids = lambda *z: [x["id"] for x in (features.set_day({"day": "2026-12-28"}, now, list(z))["features"].get("fifty") or {"legs": []})["legs"]]
    puck = p(1, "hockey", 1, 1.55)
    assert ids(puck, p(2, "football", 90, 1.52)) == ["2"]                                                  # one football bet at the price
    assert ids(puck, p(2, "football", 90, 1.25), p(3, "football", 80, 1.24)) == ["3", "2"]                 # or two that make it
    assert ids(puck, p(2, "football", 90, 1.9)) == ["1"]                                                   # football has nothing there: then the others
    assert ids(p(2, "football", 9, 3.0)) == []


def test_nothing_is_chosen_before_the_nights_football(tmp_path, monkeypatch):
    import json
    from brain import run
    day = run.datetime.now(run.TZ).date().isoformat(); ko = run.after(day) + "T01:00+01:00"
    puck = {"id": "9", "sport": "hockey", "kickoff": ko, "bet": "b", "firm": True, "claims": [{"bet": "b", "say": "x", "odds": 1.55, "weight": 1}]}; ball = {**puck, "id": "7", "claims": [{"bet": "b", "say": "y", "odds": 1.52, "weight": 5}]}; ball.pop("sport")
    monkeypatch.setattr(run, "PICKS", tmp_path); monkeypatch.setattr(run.tonight, "read", lambda d: {"picks": [puck] if d == day else []}); f = tmp_path / f"{day}.json"
    run.features(day); assert not f.exists()                                                               # just after midnight, no page yet
    f.write_text(json.dumps({"day": day, "made": "2026-01-01T00:14+01:00", "picks": []})); run.features(day); assert "features" not in json.loads(f.read_text())      # only yesterday's look at tonight's small hours
    f.write_text(json.dumps({"day": day, "made": f"{day}T00:14+01:00", "picks": [ball]})); run.features(day); x = json.loads(f.read_text())["features"]
    assert [z["id"] for z in x["six"]] == ["7", "9"] and x["fifty"]["legs"][0]["id"] == "7"


def test_rugby_clubs_are_known_by_their_french_names_and_a_ghost_is_let_go():
    ko = pd.Timestamp("2027-01-02 16:35", tz=N.TZ); ms = ko.timestamp() * 1000; e = lambda i, h, a, m=ms: {"id": i, "home": h, "away": a, "ms": m, "path": "", "prices": {1: 1}}
    f = lambda h, a, t=ko: {"sport": "rugby", "ko": t, "home": "H", "away": "A", "h": {"name": h}, "a": {"name": a}}
    shelf = [e("s1", "Union Bordeaux Begles", "USA Perpignan"), e("s2", "Bayonne", "Stade Toulousain"), e("s3", "Stade Rochelais", "Section Paloise"), e("s4", "Stade Francais Paris", "Castres Olympique")]
    ghost, real, b, c, d = f("Bordeaux", "Perpignan", ko - pd.Timedelta(minutes=5)), f("Bordeaux Begles", "Perpignan"), f("Bayonne", "Toulouse"), f("La Rochelle", "Pau"), f("Stade Francais Paris", "Castres Olympique")
    N.put_on_sale([ghost, real, b, c, d], shelf)
    assert real["site_id"] == "s1" and real["prices"] and not ghost.get("prices"); assert b["site_id"] == "s2" and d["site_id"] == "s4" and not any(r["turned"] for r in (real, b, d))
    assert c.get("site_id") in (None, "s3")


def test_a_cup_keeps_company_with_cups_and_a_draw_loses_a_win():
    assert S.kind("rugby", "Six Nations") == S.kind("rugby", "Champions Cup") != S.kind("rugby", "URC") == "URC" and S.kind("tennis", "ATP 9", 5) == "ATP5" and S.kind("hockey", "NHL") == "NHL"
    w = dict(zip([c["key"] for c in S.CLAIMS["rugby"]], S.won({"full": np.array([[20., 20.]])}, "rugby")[0]))
    assert w["full.spread.home.-0.5"] == 0 and w["full.spread.away.0.5"] == 1 and np.isnan(w["full.win.home"]) and w["full.spread.home.7.5"] == 1


def test_mens_competitions_only():
    """Nod is about men's sport: no league, no name on the site and no tennis draw of the other kind ever comes in again."""
    from brain import games as G
    import json, re
    for sport, s in G.SPORTS.items():
        assert not [n for n, v in s["leagues"].items() if re.search(r"\bW(TA|NBA|SL)\b|women|nwsl", f"{n} {v[0]}", re.I)], sport
    for name in ("WTA/Hobart, Singles", "USA/WNBA", "Rugby Union/Six Nations Women"):
        assert not any(re.search(p, name) for p in G.SITE_NAMES.values()), name
    def side(i, where): return {"homeAway": where, "id": i, "athlete": {"displayName": f"Player {i}"}, "linescores": [{"value": 6}]}
    game = lambda i: {"id": str(i), "date": "2027-01-02T10:00Z", "status": {"type": {"state": "pre", "name": "STATUS_SCHEDULED"}}, "competitors": [side(str(i * 10), "home"), side(str(i * 10 + 1), "away")]}
    page = {"events": [{"id": "1-2027", "date": "2027-01-02T10:00Z", "name": "A tournament", "groupings": [{"grouping": {"slug": "mens-singles"}, "competitions": [game(1)]}, {"grouping": {"slug": "womens-singles"}, "competitions": [game(2)]}]}]}
    assert [r["id"] for r in G.rows(json.dumps(page).encode(), "tennis", "ATP")[0]] == ["1"]


def test_an_exam_that_goes_badly_is_said(tmp_path):
    from brain import clock
    (tmp_path / "games").mkdir(); f, e = tmp_path / "exams.json", tmp_path / "games" / "tennis_exam.json"; say = lambda ok: {"firm": {"landed": 10, "missed": 2 if ok else 9}, "exam_to": "2027-01-02", "subjects": {"win": {"earned": ok}, "sets": {"earned": True}}}
    (tmp_path / "exam.json").write_text(json.dumps({"leagues": {"landed": 5, "missed": 1}, "exam_to": "2027-01-02", "subjects": {"goals": {"earned": True}}})); e.write_text(json.dumps(say(True))); told = []; clock.did, was = lambda *x: told.append(x), clock.did
    try:
        assert clock.exams(tmp_path, f)["tennis"]["may"] == ["win", "sets"] and not told
        e.write_text(json.dumps(say(False))); assert clock.exams(tmp_path, f)["tennis"]["not"] == ["win"]; assert told[0][:2] == ("coach", "look") and "no longer pick from win" in told[0][2]; clock.exams(tmp_path, f); assert len(told) == 1
    finally:
        clock.did = was


def test_a_ranking_is_never_read_before_it_was_published():
    from brain import tour
    k = tour.Known(); assert len(k.days) > 500 and (np.diff(k.days) > 0).all()
    d = int(k.days[300]); best = next(i for i, (r, _) in k.weeks[300][0].items() if r == 1); assert k.rank(f"ATP:{best}", d) == 1
    before = k.of(f"ATP:{best}", d - 1); k.weeks[300] = ({}, 300.); assert np.allclose(k.of(f"ATP:{best}", d - 1), before); assert k.rank(f"ATP:{best}", d) is None
    x = k.of("ATP:nobody", d); assert np.isfinite(x).all() and abs(x).max() < 4


def test_every_tournament_has_its_ground():
    from brain import tour
    assert not (tour.CLAY & tour.GRASS | tour.CLAY & tour.INDOOR | tour.GRASS & tour.INDOOR | tour.HARD & (tour.CLAY | tour.GRASS | tour.INDOOR))
    for c, n in (("ATP 172", "clay"), ("ATP 188", "grass"), ("ATP 189", "hard"), ("ATP 13", "indoor")): assert tour.ground(c, 2026, 1) == n
    assert tour.ground("ATP 49", 2014, 7) == "clay" and tour.ground("ATP 49", 2016, 6) == "grass"
    known = tour.CLAY | tour.GRASS | tour.INDOOR | tour.HARD | set(tour.MOVED); d = pd.read_csv(G.HOLD / "tennis.csv.gz", usecols=["comp"]); left = d.comp[~d.comp.str.split(" ").str[-1].isin(known)]; assert len(left) < 60, left.value_counts().head()


def test_prices_seen_are_kept_the_right_way_round(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "HOLD", tmp_path)
    q = {("186", "", "Home"): (1.25, .77), ("187", "hcp=-3.5", "Home (-3.5)"): (1.9, .5), ("189", "total=21.5", "Over 21.5"): (1.9, .5)}
    fx = [{"id": "1", "sport": "tennis", "home": "ATP:9", "away": "ATP:4", "prices": q}, {"id": "2", "sport": "tennis", "home": "ATP:4", "away": "ATP:9", "prices": q}, {"id": "3", "sport": "tennis", "home": "ATP:4", "away": "ATP:9", "prices": {}}]
    N.remember("tennis", fx); N.remember("tennis", fx[:1]); d = pd.read_csv(tmp_path / "tennis_odds_new.csv").set_index("id"); assert len(d) == 2
    assert d.win[1] == .23 and d.hcp[1] == 3.5 and d.win[2] == .77 and d.hcp[2] == -3.5 and d.tot[1] == 21.5
    t = table("tennis", 60).assign(win=.9, hcp=-3., tot=20.); H = S.Past(t, "tennis"); assert not H.hears and not H.t_price.any()
    monkeypatch.setattr(S, "ENOUGH", 50); H = S.Past(t, "tennis"); assert H.hears and sorted(set(H.d.win.round(1))) == [.1, .9]


def test_a_booking_code_has_a_number_for_everything_nod_may_say():
    from brain import codes, choose
    assert [codes.bare(x) for x in ("Over 2.5", "Home (-1.5)", "Home or Draw", "2", "1:0", "Home by 6-10")] == ["Over", "Home", "Home or Draw", "2", "1:0", "Home by 6-10"]
    for site in {*choose.SITE.values(), *(c["site"] for s in S.CLAIMS for c in S.CLAIMS[s])}: assert codes.number(list(site)), site
    r = {"id": "1", "site_id": "sr:match:1", "kickoff": "x", "bet": "b", "market": {"id": "18", "line": "total=2.5", "pick": "Over 2.5"}, "claims": [{"bet": "c", "market": ["1", "", "Away"]}, {"bet": "d"}]}
    assert codes.sheet([r, {**r, "id": "2", "final": "1-0"}, {**r, "id": "3", "site_id": None}], {"1": {"m": [{"key": ["900", "", "Somebody"], "o": "sr:player:7"}, {"key": ["901", "", "Nobody"]}]}}) == {"1": {"e": "sr:match:1", "k": "x", "b": {"b": ["18", "total=2.5", "12"], "c": ["1", "", "3"], "x0": ["900", "", "sr:player:7"]}}}
