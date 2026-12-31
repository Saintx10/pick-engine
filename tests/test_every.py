"""The score, the other markets and the players: one story, never two."""
import numpy as np
import pytest

from brain import every as E, players as P

SIT = lambda n: np.meshgrid(range(n), range(n), indexing="ij")


def sheet(h, a, n=9):
    """Goals of two sides that average h and a"""
    from math import factorial
    f = lambda m: np.array([np.exp(-m) * m ** k / factorial(k) for k in range(n)])
    H, A = (x.ravel() for x in SIT(n)); p = np.outer(f(h), f(a)).ravel(); return H, A, p / p.sum()


def test_the_score_lands_the_pick_and_names_a_winner():
    s = {"reg": sheet(3.4, 2.6), "full": sheet(3.4, 2.6), "p1": sheet(1.1, .9)}
    for pick in (("19", "total=3.5", "Under 3.5"), ("20", "total=2.5", "Over 2.5"), ("18", "total=4.5", "Under 4.5"), ("1", "", "Away"), ("1", "", "Draw")):
        r = E.score("hockey", s, pick); part, read = E.meaning("hockey", pick); level = [min(r["full"])] * 2 if r.get("ot") else r["full"]
        assert read(*[np.array([x]) for x in level])[0][0] == 1, (pick, r); assert r["full"][0] != r["full"][1]
    assert E.score("hockey", s, ("18", "total=6.5", "Under 6.5"))["full"][0] > E.score("hockey", s, ("18", "total=6.5", "Under 6.5"))["full"][1]            # the better side, not a draw because draws come in one piece


def test_answers_agree_with_the_score():
    H, A, p = sheet(2.1, .8); at = (2, 0); mean = {k: E.meaning("hockey", k) for k in [("1", "", "Home"), ("1", "", "Draw"), ("29", "", "Yes"), ("29", "", "No"), ("18", "total=2.5", "Over 2.5"), ("18", "total=2.5", "Under 2.5")]}
    sale = {k: 1.8 for k in mean} | {("1", "", "Away"): 1.05}
    l = E.answers(sale, lambda k: float(p @ mean[k][1](H, A)[0]) if k in mean else None, lambda k: mean[k][1](np.array([at[0]]), np.array([at[1]]))[0][0] > .5, {}, ("Jets", "Kings"))
    assert {q["say"] for q in l} == {"Jets", "No", "Under 2.5"} and all(q["odds"] >= 1.3 for q in l)


def test_marked_like_everything_else():
    x = {"s": {"key": ["199", "", "3:1"], "odds": 9}, "m": [{"key": ["1", "", "Home"], "odds": 1.5}, {"key": ["18", "total=3.5", "Under 3.5"], "odds": 1.9}, {"key": ["11", "", "Away"], "odds": 1.9}], "p": [{"who": "1", "odds": 1.5}]}
    one = lambda h, a: (np.array([h]), np.array([a])); assert E.mark("hockey", x, {"reg": one(3, 1), "full": one(3, 1)}) == 4
    assert x["s"]["r"] == "won" and [q["r"] for q in x["m"]] == ["won", "lost", "lost"] and "r" not in x["p"][0]


@pytest.mark.parametrize("name,want", [("1x2 & total", "Result and total"), ("Competitor2 total", "Kings total"), ("Handicap 2 (incl. OT and pen.)", "Handicap"), ("Handicap 3 way", "Handicap"), ("3 Way", "Result"), ("xth quarter - total", "1st quarter - total"), ("Home O/U (incl. OT)", "Jets total"), ("Halftime/fulltime", "Half-time and full time")])
def test_names_a_person_would_use(name, want):
    assert E.tidy(name, "Jets", "Kings") == want


def test_players_are_kept_whole():
    for s in ("basketball", "hockey", "gridiron"):
        d, names = P.load(s); assert names and len(d) > 10000 and set(P.SPORTS[s][1]) <= set(d.columns)


def test_the_chance_of_reaching_a_line():
    """Checked against the sum itself, written the slow way"""
    from math import comb
    n, p = 3, .2; slow = lambda line: 1 - sum(comb(k + n - 1, k) * p ** n * (1 - p) ** k for k in range(line))
    got = P.reach(np.array([0, 1, 7, 30]), np.full(4, 3.), np.full(4, p)); assert np.allclose(got, [slow(x) for x in (0, 1, 7, 30)])
