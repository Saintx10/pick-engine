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
    got = L2._live_managers(pd.DataFrame())
    assert got == {"Villarreal": "Inigo Perez", "Crystal Palace": "Thomas Frank"}
