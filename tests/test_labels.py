"""Every pick reads as the bet it is (Michael, 11 Dec 2026: "0 goals" said nothing)."""
from machine.labels import _line

H, A = "Bolton", "Wrexham"


def say(m, s):
    return _line(m, s, H, A)


def test_level_handicap_is_draw_no_bet():
    assert say("Handicap", "Away (0)") == "Wrexham to win (Draw No Bet)"
    assert say("1st Half - Handicap", "Home (0)") == "1st Half: Bolton to win (Draw No Bet)"


def test_no_on_an_or_market_means_neither():
    assert say("Home Team Or Over X.5", "No (2.5)") == "Bolton not to win and Under 2.5 Goals"
    assert say("Away Team Or GG/NG", "No (GG)") == "Wrexham not to win and Not Both Teams to Score"
    assert say("Draw Or Under X.5", "No (2.5)") == "No draw and Over 2.5 Goals"
    assert say("Home Or Any Clean Sheet", "No") == "Bolton not to win and Both Teams to Score"
    assert say("Home Team Or Over X.5", "Yes (2.5)") == "Bolton or Over 2.5 Goals"


def test_european_handicap_in_plain_words():
    assert say("Handicap", "Home (0:1)") == "Bolton to win by 2 or more (handicap 0:1)"
    assert say("Handicap", "Away (0:1)") == "Wrexham to win or draw (handicap 0:1)"
    assert say("Handicap", "Draw (1:0)") == "Wrexham to win by exactly 1 (handicap 1:0)"


def test_shots_and_fouls_are_not_goals():
    assert say("Shots Over/Under", "Over 27.5") == "Over 27.5 Shots"
    assert say("Home Team Shots on Target O/U", "Under 3.5") == "Bolton Under 3.5 Shots on Target"
    assert say("Fouls Over/Under", "Under 19.5") == "Under 19.5 Fouls"
    assert say("Total Booking Points", "Over 25.5") == "Over 25.5 Booking Points"


def test_the_half_is_always_named():
    assert say("1st Half - Corner Range", "5-6") == "1st Half: 5 to 6 Corners"
    assert say("1st Half - Exact Bookings", "0") == "1st Half: Exactly 0 Bookings"
    assert say("1st Half - Away Total Corners", "Under 1.5") == "1st Half: Wrexham Under 1.5 Corners"
    assert say("1st Half - Corner Handicap", "Away (+2.5)") == "1st Half: Corner handicap: Wrexham +2.5"


def test_firsts_and_leads():
    assert say("Next Goal", "Away") == "Wrexham to score first"
    assert say("Xth Booking", "None") == "No Bookings"
    assert say("Any Team to lead by 3 Goals", "No") == "Neither side ever to lead by 3 Goals"
    assert say("1X2 - 1UP", "Home") == "Bolton to win or go 1 goal up"
    assert say("Multigoals", "No goal") == "No goals"
    assert say("Goal Bounds", "2-5+") == "2 or more Goals"
    assert say("Over/Under - Early Goals", "Under 3.5") == "Fewer than 3 Goals by minute 50"


def test_the_everyday_markets_stay_as_they_were():
    assert say("1X2", "Home") == "Bolton to win"
    assert say("Over/Under", "Under 2.5") == "Under 2.5 Goals"
    assert say("Corners - Over/Under", "Under 10.5") == "Under 10.5 Corners"
    assert say("Away Team Total Corners", "Under 5.5") == "Wrexham Under 5.5 Corners"
    assert say("Sending Off", "No") == "No red card for either side"
    assert say("Double Chance", "Home or Away") == "Bolton or Wrexham (no draw)"
