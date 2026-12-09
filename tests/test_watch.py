from machine.finch import in_scope


def f(lid, rnd="Regular Season - 15"):
    return {"league": {"id": lid, "round": rnd}}


def test_the_watch_list():
    assert in_scope(f(39)) and in_scope(f(2)) and in_scope(f(848)) and in_scope(f(253))
    assert not in_scope(f(98)) and not in_scope(f(169)) and not in_scope(f(41))      # J1, China, League One: not watched
    assert not in_scope(f(45, "3rd Round")) and in_scope(f(45, "Quarter-finals"))     # cups: from the quarter-finals
    assert not in_scope(f(48, "Quarter-finals"))                                       # the EFL Cup: not watched
