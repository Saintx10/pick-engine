from machine.feeds import wiki as W

PAGE = """{{Infobox football club
| clubname = Sevilla
| ground = [[Ramón Sánchez Pizjuán Stadium|Ramón Sánchez-Pizjuán]]
| manager = [[Matías Almeyda]]<ref>x</ref>
}}
==Players==
===Current squad===
{{Fs start}}
{{Fs player|no=1|nat=ESP|pos=GK|name=[[Ørjan Nyland]]}}
{{Fs player|no=4|nat=ESP|pos=DF|name=[[Kike Salas]]|other=[[Captain (association football)|captain]]}}
{{Fs end}}
===Out on loan===
{{Fs player|no=—|nat=ESP|pos=FW|name=[[Isaac Romero (footballer)|Isaac Romero]]|other=at [[Levante]]}}
===Sevilla Atlético===
{{Fs player|no=30|nat=ESP|pos=MF|name=[[Some Kid]]}}
==History==
"""


def test_reads_the_manager_squad_and_loans():
    assert W.infobox(PAGE, "manager") == "Matías Almeyda"
    assert W.infobox(PAGE, "ground") == "Ramón Sánchez-Pizjuán"
    sq = W.squad(PAGE)
    assert [p["name"] for p in sq["first_team"]] == ["Ørjan Nyland", "Kike Salas"]
    assert sq["first_team"][1]["note"] == "captain"
    assert [p["name"] for p in sq["on_loan"]] == ["Isaac Romero"]


def test_the_current_claim_is_the_one_without_an_end():
    old = {"rank": "normal", "mainsnak": {"datavalue": {"value": {"id": "Q1"}}},
           "qualifiers": {"P580": [{"datavalue": {"value": {"time": "+2023-01-01T00:00:00Z"}}}],
                          "P582": [{"datavalue": {"value": {"time": "+2025-06-01T00:00:00Z"}}}]}}
    new = {"rank": "normal", "mainsnak": {"datavalue": {"value": {"id": "Q2"}}},
           "qualifiers": {"P580": [{"datavalue": {"value": {"time": "+2025-06-02T00:00:00Z"}}}]}}
    c = W._current([old, new])
    assert W._val(c) == "Q2" and W._qual(c, "P580") == "2025-06-02"


def test_one_manager_spelt_two_ways_is_one_manager():
    assert W.same_person("Iñigo Pérez", "Inigo Perez") and W.same_person("Míchel", "Michel")
    assert W.same_person("Bruno Génésio", "Bruno Genesio")
    assert not W.same_person("Simone Inzaghi", "Filippo Inzaghi")
    assert not W.same_person("Pierre Sage", "Thomas Frank") and not W.same_person(None, "Thomas Frank")


def test_a_vacant_post_or_a_caretaker_note_is_read_plainly():
    assert W._person("Vacante") is None and W._person("position not filled") is None
    assert W._person("Thomas Frank (caretaker)") == "Thomas Frank"


def test_the_brain_keeps_a_manager_spelt_differently_but_takes_a_new_one(monkeypatch):
    from machine.blackbox import live2 as L2
    from machine.feeds import people
    from machine import reader as RD
    import pandas as pd
    monkeypatch.setattr(L2.CX, "managers", lambda h: None)
    monkeypatch.setattr(people, "managers_now", lambda: {"Villarreal": "Inigo Perez", "Crystal Palace": "Pierre Sage"})
    monkeypatch.setattr(W, "managers_now", lambda: {"Villarreal": "Iñigo Pérez", "Crystal Palace": "Thomas Frank"})
    monkeypatch.setattr(RD, "managers", lambda: {})
    monkeypatch.setattr(W, "vacant_now", lambda: [])
    monkeypatch.setattr(W, "history_name", lambda c: None)
    got = L2._live_managers(pd.DataFrame())
    assert got == {"Villarreal": "Inigo Perez", "Crystal Palace": "Thomas Frank"}
    # 9 Dec: a word for "vacant" is never a manager
    monkeypatch.setattr(W, "managers_now", lambda: {"Botafogo RJ": "vago"})
    monkeypatch.setattr(people, "managers_now", lambda: {})
    assert L2._live_managers(pd.DataFrame()) == {}


def test_the_season_and_the_club_history():
    from datetime import date
    assert W.season_now("Q145", date(2026, 12, 7)) == "2026–27"      # England: August to May
    assert W.season_now("Q155", date(2026, 12, 7)) == "2026"              # Brazil: the calendar year
    assert W.season_now("Q29", date(2027, 3, 1)) == "2026–27"
    page = {"text": "{{Infobox football club\n| season = 2025–26\n| position = [[EFL Championship|Championship]], 1st of 24 (promoted)\n}}",
            "edited": "2026-12-06T10:00:00Z"}
    season = {"text": "{{Infobox football club season\n| league = [[Premier League]]\n| league result = 9th\n| league topscorer = [[A. Striker]] (7)\n}}",
              "edited": "2026-12-07T08:00:00Z"}
    h = W.history({}, page, season, "2026–27 Club F.C. season")
    assert h["last_season"]["moved"] == "promoted" and h["last_season"]["finish"].startswith("Championship, 1st")
    assert h["this_season"]["position"] == "9th" and h["this_season"]["league"] == "Premier League"
    assert h["this_season"]["top_scorer"] == "A. Striker (7)"


def test_managers_read_plainly_from_every_kind_of_page():
    season = "{{Infobox football club season\n| manager = [[Paulo Fonseca]]<br>[[Jorge Maciel]] (caretaker)<br>[[Carlos Vicens]]\n| stadium_title =\n| stadium = Groupama\n}}"
    assert W._person(W.infobox(season, "manager"), last=True) == "Carlos Vicens"    # the season's latest
    assert W.infobox(season, "stadium_title") is None                              # an empty line stays empty
    assert W._person("曺貴裁") is None and W._person("Ιμανόλ Αλγουαθίλ}}") is None   # not Latin letters
    assert W._person("Eugen Polanski Jan-Moritz Lichte Alexander Blessin") is None
    assert W.same_person("Ferran Costa Pinazo", "Ferran Costa")


def test_a_manager_with_an_end_date_has_left():
    assert W._person("José Luis Mendilibar / (1 June 2026 - 9 September 2026)", last=True) is None
    assert W._person("Pierre Sage / (until 12 November) / Thomas Frank / (from 16 November)", last=True) == "Thomas Frank"
    assert W._person("Paolo Vanoli", last=True) == "Paolo Vanoli"


def test_a_start_date_known_only_to_the_year_or_month_is_not_a_day():
    from machine.feeds.wiki import _full_date
    from datetime import date
    assert _full_date("2026-11-20") == date(2026, 11, 20)
    assert _full_date("2026-00-00") is None
    assert _full_date("2026-05-00") is None
    assert _full_date(None) is None
