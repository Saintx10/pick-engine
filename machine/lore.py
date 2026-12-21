"""THE LORE: players, managers, referees and every cup, from the open Transfermarkt dataset.

Source: dcaribou/transfermarkt-datasets (CC0 public domain, free, no key), 88,000+ games from 2012/13 to
6 July 2026 with goal minutes, cards, substitutions, line-ups, managers, formations, referees and crowds, in
every top league, the domestic cups (FA Cup, Copa del Rey, DFB-Pokal, Coppa Italia, KNVB, Scottish Cup, Greek,
Danish, Russian and Ukrainian cups, super cups), every UEFA competition and the national tournaments (World
Cup, Euro, Copa America, AFCON, Asian Cup). Its updates paused in July 2026; ESPN carries the season since.

Clubs are matched to our names by the games themselves: a Transfermarkt league game and a football-data game
on the same day with the same score name the same two clubs, so no spelling is guessed.

    python -m machine.lore          (downloads once into data/history/tm_*.csv.gz, then prints a summary)
"""
from __future__ import annotations

import sys
import urllib.request
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "history"
URL = "https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data/{t}.csv.gz"
TABLES = ("games", "game_events", "appearances", "game_lineups", "players", "clubs", "competitions", "national_teams")
BIG = 4            # a "big game": the opponent stood in the top four before kick-off
LATE = 75          # a late goal: after the 75th minute


def load(t: str, refresh: bool = False) -> pd.DataFrame:
    p = CACHE / f"tm_{t}.csv.gz"
    if refresh or not p.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(URL.format(t=t), headers={"User-Agent": "the-machine/1.0 (free data)"})
        with urllib.request.urlopen(req, timeout=300) as r:
            p.write_bytes(r.read())
    return pd.read_csv(p, low_memory=False)


def ready() -> bool:
    return all((CACHE / f"tm_{t}.csv.gz").exists() for t in TABLES)


# ---------------------------------------------------------------- names
def names(games: pd.DataFrame, ours: pd.DataFrame) -> dict:
    """{transfermarkt club_id: our name}: a TM league game and one of ours on the same day with the same score
    name the same clubs; each club takes the name most of its games agree on."""
    o = ours.dropna(subset=["hg", "ag"]).copy()
    o["k"] = o["date"].dt.strftime("%Y-%m-%d") + " " + o["hg"].astype(int).astype(str) + "-" + o["ag"].astype(int).astype(str)
    once = o.drop_duplicates("k", keep=False).set_index("k")[["home", "away"]]
    g = games.dropna(subset=["home_club_goals", "away_club_goals"]).copy()
    g["k"] = g["date"].astype(str).str[:10] + " " + g["home_club_goals"].astype(int).astype(str) + "-" + g["away_club_goals"].astype(int).astype(str)
    g = g[g.competition_type.eq("domestic_league")].join(once, on="k", how="inner")
    votes: dict = {}
    for side in ("home", "away"):
        for cid, nm in zip(g[f"{side}_club_id"], g[side]):
            votes.setdefault(cid, Counter())[nm] += 1
    return {cid: c.most_common(1)[0][0] for cid, c in votes.items() if c.most_common(1)[0][1] >= 3}


def club_names(games: pd.DataFrame, ids: dict) -> dict:
    """Every club id to a name: ours where matched, else Transfermarkt's own."""
    out = {}
    for side in ("home", "away"):
        out.update(dict(zip(games[f"{side}_club_id"], games[f"{side}_club_name"])))
    out = {k: v for k, v in out.items() if isinstance(v, str)}
    out.update(ids)
    return out


# ---------------------------------------------------------------- the matches, for THE MEMORY
def matches(G: pd.DataFrame, nm: dict) -> pd.DataFrame:
    """Every non-league game in the memory's shape: date, season, home, away, goals, comp, knockout."""
    g = G[~G.competition_type.eq("domestic_league")].dropna(subset=["home_club_goals", "away_club_goals"])
    g = g.dropna(subset=["season", "date"])
    return pd.DataFrame({"date": pd.to_datetime(g["date"]), "season": g["season"].astype(int),
                         "home": g["home_club_id"].map(nm), "away": g["away_club_id"].map(nm),
                         "hg": g["home_club_goals"], "ag": g["away_club_goals"],
                         "comp": "tm:" + g["competition_id"].astype(str), "ko": True}).dropna(subset=["home", "away"])


# ---------------------------------------------------------------- what the goal minutes say
def game_states(G: pd.DataFrame, E: pd.DataFrame) -> pd.DataFrame:
    """One row per club per game: scored first, conceded first, led at some point, trailed at some point, late goals."""
    goals = E[E.type.eq("Goals")].dropna(subset=["minute"]).sort_values(["game_id", "minute"])
    seq = goals.groupby("game_id").club_id.agg(list).to_dict()
    mins = goals.groupby("game_id").minute.agg(list).to_dict()
    out = []
    for r in G.dropna(subset=["home_club_goals", "away_club_goals"]).itertuples():
        h, a, s, mm = r.home_club_id, r.away_club_id, seq.get(r.game_id, []), mins.get(r.game_id, [])
        led, trailed, d = {h: False, a: False}, {h: False, a: False}, 0
        for c in s:
            d += 1 if c == h else -1 if c == a else 0
            led[h] |= d > 0; led[a] |= d < 0; trailed[h] |= d < 0; trailed[a] |= d > 0
        late = Counter(c for c, m in zip(s, mm) if m >= LATE)
        f = s[0] if s else None
        for me, op, gf, ga, v in ((h, a, r.home_club_goals, r.away_club_goals, "H"), (a, h, r.away_club_goals, r.home_club_goals, "A")):
            out.append((r.game_id, me, op, v, gf, ga, f == me, f == op, led[me], trailed[me], late[me], late[op]))
    return pd.DataFrame(out, columns=["game_id", "club", "opp", "v", "gf", "ga", "sf", "cf", "led", "trailed", "lf", "la"])


def _n(x) -> int:
    """A whole number, 0 for anything missing."""
    try:
        return 0 if x is None or pd.isna(x) else int(x)
    except (TypeError, ValueError):
        return 0


def _s(x) -> str:
    return "" if x is None or (isinstance(x, float) and np.isnan(x)) else str(x)


def _wdl(s: pd.DataFrame) -> list:
    r = np.sign(s.gf - s.ga)
    return [len(s), int((r > 0).sum()), int((r == 0).sum()), int((r < 0).sum()), _n(s.gf.sum()), _n(s.ga.sum())]


def states(S: pd.DataFrame) -> list:
    """[scored first n, won; conceded first n, not lost; led n, lost; trailed n, won; late for, late against]"""
    r = np.sign(S.gf - S.ga)
    return [int(S.sf.sum()), int((S.sf & (r > 0)).sum()), int(S.cf.sum()), int((S.cf & (r >= 0)).sum()),
            int(S.led.sum()), int((S.led & (r < 0)).sum()), int(S.trailed.sum()), int((S.trailed & (r > 0)).sum()),
            int(S.lf.sum()), int(S.la.sum())]


# ---------------------------------------------------------------- managers
def managers(G: pd.DataFrame, S: pd.DataFrame, E: pd.DataFrame, nm: dict) -> dict:
    """Every manager with 20+ games: spells, record home and away, big games, knockouts, how his teams react to
    the score, late goals, formations, when he makes his first change, his teams' cards."""
    m = pd.concat([G.assign(club=G.home_club_id, mgr=G.home_club_manager_name, form=G.home_club_formation, opp_pos=G.away_club_position),
                   G.assign(club=G.away_club_id, mgr=G.away_club_manager_name, form=G.away_club_formation, opp_pos=G.home_club_position)])
    m = m.dropna(subset=["mgr"]).merge(S, left_on=["game_id", "club"], right_on=["game_id", "club"], how="inner")
    subs = E[E.type.eq("Substitutions")].groupby(["game_id", "club_id"]).minute.min().rename("sub1")
    cards = E[E.type.eq("Cards")].groupby(["game_id", "club_id"]).size().rename("cards")
    m = m.join(subs, on=["game_id", "club"]).join(cards, on=["game_id", "club"])
    out = {}
    for who, s in m.sort_values("date").groupby("mgr"):
        if len(s) < 20:
            continue
        run = (s.club != s.club.shift()).cumsum()
        spells = [[nm.get(t.club.iloc[0], str(t.club.iloc[0])), str(t.date.min())[:10], str(t.date.max())[:10], *_wdl(t)] for _, t in s.groupby(run)]
        forms = s.form.dropna().value_counts().head(3)
        out[who] = {"sp": [x for x in spells if x[3] >= 3][-10:], "r": _wdl(s), "h": _wdl(s[s.v == "H"]), "a": _wdl(s[s.v == "A"]),
                    "big": _wdl(s[s.opp_pos <= BIG]), "ko": _wdl(s[~s.competition_type.eq("domestic_league")]),
                    "st": states(s), "fm": [[f, int(n)] for f, n in forms.items()],
                    "sub1": round(float(s.sub1.mean()), 1) if s.sub1.notna().any() else None,
                    "cards": round(float(s.cards.fillna(0).mean()), 2)}
    return out


# ---------------------------------------------------------------- referees
def referees(G: pd.DataFrame, E: pd.DataFrame) -> dict:
    """[games, cards a game, red cards a game, penalties a game, home wins, draws, away wins, goals a game]"""
    c = E[E.type.eq("Cards")].groupby("game_id").description.agg(lambda d: (d.size, d.astype(str).str.contains("Red|Second yellow", case=False).sum()))
    pens = E[E.type.eq("Goals") & E.description.astype(str).str.contains("Penalty", case=False)].groupby("game_id").size()
    g = G.dropna(subset=["referee", "home_club_goals"]).set_index("game_id")
    out = {}
    for ref, s in g.groupby("referee"):
        if len(s) < 15:
            continue
        cc = c.reindex(s.index).dropna()
        r = np.sign(s.home_club_goals - s.away_club_goals)
        out[ref] = [len(s), round(sum(x[0] for x in cc) / len(s), 2), round(sum(x[1] for x in cc) / len(s), 3),
                    round(float(pens.reindex(s.index).fillna(0).mean()), 3), int((r > 0).sum()), int((r == 0).sum()),
                    int((r < 0).sum()), round(float((s.home_club_goals + s.away_club_goals).mean()), 2)]
    return out


# ---------------------------------------------------------------- players
PLAYER = ("name, position, foot, born, nation, apps, starts, minutes, goals, assists, yellows, reds, "
          "late goals (75+), openers (the game's first goal), goals off the bench, big-game goals, penalties, "
          "home goals, away goals, last season [apps, minutes, goals, assists], value in euros")


def players(G: pd.DataFrame, E: pd.DataFrame, A: pd.DataFrame, L: pd.DataFrame, P: pd.DataFrame, nm: dict) -> dict:
    """{club: [player rows (see PLAYER)]}: each club's squad of its last season in the data, with each player's
    whole record since 2012 and how he scores."""
    last = A.sort_values("date").drop_duplicates("player_id", keep="last").set_index("player_id")["player_club_id"]
    starts = L[L.type.eq("starting_lineup")].groupby("player_id").size()
    goals = E[E.type.eq("Goals")].dropna(subset=["player_id"]).merge(
        G[["game_id", "home_club_id", "home_club_position", "away_club_position"]], on="game_id", how="left")
    goals["opp_pos"] = np.where(goals.club_id == goals.home_club_id, goals.away_club_position, goals.home_club_position)
    first = E[E.type.eq("Goals")].sort_values(["game_id", "minute"]).drop_duplicates("game_id")
    came_on = E[E.type.eq("Substitutions")][["game_id", "player_in_id"]].rename(columns={"player_in_id": "player_id"}).assign(sub=True)
    goals = goals.merge(came_on, on=["game_id", "player_id"], how="left")
    gb = goals.groupby("player_id")
    late, big, bench = gb.apply(lambda s: int((s.minute >= LATE).sum())), gb.apply(lambda s: int((s.opp_pos <= BIG).sum())), gb["sub"].sum()
    pens = goals[goals.description.astype(str).str.contains("Penalty", case=False)].groupby("player_id").size()
    home = goals[goals.club_id == goals.home_club_id].groupby("player_id").size()
    opens = first.groupby("player_id").size()
    tot = A.groupby("player_id").agg(apps=("game_id", "size"), mins=("minutes_played", "sum"), g=("goals", "sum"),
                                      a=("assists", "sum"), y=("yellow_cards", "sum"), r=("red_cards", "sum"))
    season_end = pd.to_datetime(A["date"]).max() - pd.Timedelta(days=365)
    ls = A[pd.to_datetime(A["date"]) >= season_end].groupby("player_id").agg(apps=("game_id", "size"), mins=("minutes_played", "sum"),
                                                                             g=("goals", "sum"), a=("assists", "sum"))
    P = P.set_index("player_id")
    out: dict = {}
    for pid, club in last.items():
        if pid not in ls.index or club not in nm:
            continue
        p, t, q = P.loc[pid] if pid in P.index else pd.Series(dtype=object), tot.loc[pid], ls.loc[pid]
        if isinstance(p, pd.DataFrame):
            p = p.iloc[0]
        i = lambda s: _n(s.get(pid, 0))
        g = _n(t.g)
        out.setdefault(nm[club], []).append([
            _s(p.get("name")), _s(p.get("sub_position")) or _s(p.get("position")), _s(p.get("foot")),
            _s(p.get("date_of_birth"))[:4], _s(p.get("country_of_citizenship")),
            _n(t.apps), i(starts), _n(t.mins), g, _n(t.a), _n(t.y), _n(t.r),
            i(late), i(opens), i(bench), i(big), i(pens), i(home), g - i(home),
            [_n(q.apps), _n(q.mins), _n(q.g), _n(q.a)], _n(p.get("market_value_in_eur"))])
    return {c: sorted(v, key=lambda r: -r[19][1])[:30] for c, v in out.items()}


# ---------------------------------------------------------------- clubs: what only the minutes and sheets show
def clubs(G: pd.DataFrame, S: pd.DataFrame, C: pd.DataFrame, nm: dict) -> dict:
    """{club: {"st": game states, "fm": formations [f, n, w, d, l], "crowd": mean attendance, "value", "age"}}"""
    g = G.set_index("game_id")
    out = {}
    for cid, s in S.groupby("club"):
        if cid not in nm or len(s) < 10:
            continue
        side = np.where(g.loc[s.game_id, "home_club_id"].to_numpy() == cid, "home", "away")
        fm = pd.Series(np.where(side == "home", g.loc[s.game_id, "home_club_formation"], g.loc[s.game_id, "away_club_formation"]))
        res = np.sign(s.gf.to_numpy() - s.ga.to_numpy())
        f = [[k, int((fm == k).sum()), int(((fm == k) & (res > 0)).sum()), int(((fm == k) & (res == 0)).sum()), int(((fm == k) & (res < 0)).sum())]
             for k in fm.dropna().value_counts().index[:4]]
        crowd = g.loc[s.game_id[side == "home"], "attendance"].dropna()
        row = C[C.club_id == cid]
        out[nm[cid]] = {"st": states(s), "fm": f, "crowd": _n(crowd.mean()) if len(crowd) else None,
                        "value": (_n(row.total_market_value.iloc[0]) or None) if len(row) else None,
                        "age": round(float(row.average_age.iloc[0]), 1) if len(row) and pd.notna(row.average_age.iloc[0]) else None}
    return out


def build(ours: pd.DataFrame, refresh: bool = False) -> dict:
    """Everything THE MEMORY takes from the dataset, keyed by our names."""
    T = {t: load(t, refresh) for t in TABLES}
    G = T["games"]
    G["date"] = pd.to_datetime(G["date"], errors="coerce")
    ids = names(G, ours)
    nm = club_names(G, ids)
    S = game_states(G, T["game_events"])
    return {"matches": matches(G, nm), "managers": managers(G, S, T["game_events"], nm),
            "referees": referees(G, T["game_events"]), "players": players(G, T["game_events"], T["appearances"], T["game_lineups"], T["players"], ids),
            "clubs": clubs(G, S, T["clubs"], ids), "comps": dict(zip("tm:" + T["competitions"].competition_id.astype(str), T["competitions"].name)),
            "matched": len(ids)}


if __name__ == "__main__":
    for t in TABLES:
        print(t, len(load(t, "--refresh" in sys.argv)))
