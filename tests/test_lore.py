"""THE LORE on a tiny made-up season: names by matching games, game states, managers, referees, players."""
import pandas as pd

from machine import lore as LO


def _data():
    G = pd.DataFrame([
        # id, comp, type, season, date, home, away, hg, ag, hpos, apos, hname, aname, hmgr, amgr, hform, aform, att, ref
        (1, "GB1", "domestic_league", 2024, "2024-08-10", 10, 20, 2, 1, 1, 5, "Arsenal FC", "Chelsea FC", "Mikel", "Enzo", "4-3-3", "4-2-3-1", 60000, "Ref A"),
        (2, "GB1", "domestic_league", 2024, "2024-08-17", 20, 10, 0, 0, 5, 1, "Chelsea FC", "Arsenal FC", "Enzo", "Mikel", "4-2-3-1", "4-3-3", 40000, "Ref A"),
        (3, "GB1", "domestic_league", 2024, "2024-08-24", 10, 20, 1, 3, 1, 5, "Arsenal FC", "Chelsea FC", "Mikel", "Enzo", "4-3-3", "4-2-3-1", 60000, "Ref B"),
        (4, "FAC", "domestic_cup", 2024, "2025-01-11", 10, 30, 4, 0, 1, 15, "Arsenal FC", "Small Town", "Mikel", "Bob", "4-3-3", "5-4-1", 50000, "Ref A"),
    ], columns=["game_id", "competition_id", "competition_type", "season", "date", "home_club_id", "away_club_id",
                "home_club_goals", "away_club_goals", "home_club_position", "away_club_position", "home_club_name",
                "away_club_name", "home_club_manager_name", "away_club_manager_name", "home_club_formation",
                "away_club_formation", "attendance", "referee"])
    G["date"] = pd.to_datetime(G["date"])
    G.loc[1, "home_club_position"] = float("nan")
    E = pd.DataFrame([
        (1, 10, 101, "Goals", 20, "Right-footed shot", None), (1, 20, 201, "Goals", 50, "Penalty", None),
        (1, 10, 102, "Goals", 88, "Header", None), (1, 10, 102, "Substitutions", 60, "", 102),
        (3, 10, 101, "Goals", 5, "", None), (3, 20, 201, "Goals", 30, "", None), (3, 20, 201, "Goals", 70, "", None),
        (3, 20, 202, "Goals", 80, "", None), (3, 10, 101, "Cards", 40, "Yellow card", None),
        (4, 10, 101, "Goals", 10, "", None), (4, 10, 101, "Goals", 30, "", None), (4, 10, 102, "Goals", 77, "", None),
        (4, 10, 101, "Goals", 85, "Penalty", None),
    ], columns=["game_id", "club_id", "player_id", "type", "minute", "description", "player_in_id"])
    A = pd.DataFrame([(g, p, c, d, 0, 0, n, 0, 90) for g, d in [(1, "2024-08-10"), (3, "2024-08-24"), (4, "2025-01-11")]
                      for p, c, n in [(101, 10, 0), (102, 10, 0), (201, 20, 0)]],
                     columns=["game_id", "player_id", "player_club_id", "date", "yellow_cards", "red_cards", "goals", "assists", "minutes_played"])
    A["goals"] = A.apply(lambda r: int(((E.game_id == r.game_id) & (E.player_id == r.player_id) & (E.type == "Goals")).sum()), axis=1)
    L = pd.DataFrame([(1, 101, 10, "starting_lineup"), (1, 102, 10, "substitutes")], columns=["game_id", "player_id", "club_id", "type"])
    P = pd.DataFrame([(101, "Bukayo", "Attack", "Right Winger", "left", "2001-09-05", "England", 120000000),
                      (201, "Cole", None, None, None, None, None, float("nan"))],
                     columns=["player_id", "name", "position", "sub_position", "foot", "date_of_birth", "country_of_citizenship", "market_value_in_eur"])
    ours = pd.DataFrame({"date": pd.to_datetime(["2024-08-10", "2024-08-17", "2024-08-24"]), "home": ["Arsenal", "Chelsea", "Arsenal"],
                         "away": ["Chelsea", "Arsenal", "Chelsea"], "hg": [2, 0, 1], "ag": [1, 0, 3]})
    return G, E, A, L, P, ours


def test_names_come_from_matching_games_not_spelling():
    G, *_, ours = _data()
    assert LO.names(G, ours) == {10: "Arsenal", 20: "Chelsea"}


def test_game_states_and_managers():
    G, E, *_ = _data()
    S = LO.game_states(G, E).set_index(["game_id", "club"])
    assert S.loc[(3, 10)].sf and S.loc[(3, 10)].led and S.loc[(3, 10)].trailed and S.loc[(3, 20)].cf
    assert S.loc[(1, 10)].lf == 1 and S.loc[(4, 10)].lf == 2
    M = LO.managers(G.loc[G.index.repeat(5)].assign(game_id=lambda d: d.game_id + 100 * (d.groupby("game_id").cumcount())),
                    LO.game_states(G.loc[G.index.repeat(5)].assign(game_id=lambda d: d.game_id + 100 * (d.groupby("game_id").cumcount())), E),
                    E, {10: "Arsenal", 20: "Chelsea"})
    assert M["Mikel"]["r"][:4] == [20, 10, 5, 5] and M["Mikel"]["fm"][0][0] == "4-3-3"


def test_players_and_matches():
    G, E, A, L, P, ours = _data()
    pl = LO.players(G, E, A, L, P, {10: "Arsenal", 20: "Chelsea"})
    saka = next(r for r in pl["Arsenal"] if r[0] == "Bukayo")
    assert saka[8] == 5 and saka[13] == 3 and saka[16] == 1 and saka[12] == 1         # goals, openers, penalties
    m = LO.matches(G, {10: "Arsenal", 20: "Chelsea", 30: "Small Town"})
    assert len(m) == 1 and m.iloc[0].comp == "tm:FAC"
