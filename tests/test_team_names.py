from machine.teams import match

T = ["Inter", "Internacional", "Man United", "Minnesota United", "Stoke", "Bristol City", "York City", "Porto",
     "Morton", "Lens", "Le Mans", "Leeds", "Lochee United", "Derby", "Derry City", "Sp Lisbon", "Sporting Gijón",
     "Oxford", "Telford United", "Olympiakos", "Salzburg", "Brondby"]


def test_the_wrong_clubs_of_9_december_never_again():
    for name, want in [("Internazionale", "Inter"), ("Manchester United", "Man United"), ("Stoke City", "Stoke"),
                       ("FC Porto", "Porto"), ("Lens", "Lens"), ("Leeds United", "Leeds"), ("Derby County", "Derby"),
                       ("Sporting CP", "Sp Lisbon"), ("Oxford United", "Oxford"), ("Olympiacos", "Olympiakos"),
                       ("Red Bull Salzburg", "Salzburg"), ("Brøndby IF", "Brondby")]:
        assert match(name, T, strict=True) == want, name


def test_careful_says_nothing_rather_than_guess():
    assert match("Minnesota United", ["Man United"], strict=True) is None
    assert match("Internacional", ["Inter"], strict=True) is None
    assert match("Bristol City", ["Stoke", "York City"], strict=True) is None
