"""The Hearing (Admin, 10 Dec 2026): after the simulations, the fixture itself is heard.

The simulations say how the brain thinks the match goes. The Hearing asks what the fixture is about: the
meetings between these clubs, what each side still plays for in this competition, its season in it, the
two managers, the knockout tie, the rest each side had, who will be on the pitch.

Each of those is a WITNESS. A witness reads only facts that existed before kickoff and gives TESTIMONY: what
it says, in words, and which of the match's possible stories it rules out (who wins, how many goals, whether
both sides score: the same 18 stories every simulated match is filed under). Then every call is
CROSS-EXAMINED: among the simulated matches the witness believes in, does the call still win?

    backs        the call wins in nearly every simulated match the witness believes in
    contradicts  the call loses in most of them
    silent       the witness has nothing to say about this call (or about this match)

A witness earns a SEAT only by proving itself blind, on seasons it never saw (machine/evidence/hearing_blind.py):
calls it contradicted must have lost clearly more often than the calls it let through, in every season tested.
A seated witness can stop a call. An unseated one is heard and shown, never obeyed. The seats are written
down in data/v1/hearing/seats.json and only the blind test writes them.

Every witness works on the same history frame live and in the blind test, so what is proven is what runs.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SEATS = ROOT / "data" / "v1" / "hearing" / "seats.json"

# the 18 stories (machine/sim.story): result (home, draw, away) x goals (0-1, 2-3, 4+) x both scored
_S = np.arange(18)
RES, BAND, BOTH = _S // 6, (_S % 6) // 2, _S % 2
HOME_NOT_LOSE, AWAY_NOT_LOSE = RES != 2, RES != 0
HOME_WIN, AWAY_WIN, NOT_DRAW = RES == 0, RES == 2, RES != 1
NOT_MANY, NOT_FEW = BAND != 2, BAND != 0
BOTH_YES, BOTH_NO = BOTH == 1, BOTH == 0

MEETINGS_LOOKBACK_YEARS = 8
LATE_SEASON = 0.70        # share of the season played when the table starts to mean something


def testimony(witness: str, says: str, allows: np.ndarray | None = None, **facts) -> dict:
    """allows: the stories the witness still believes in (None: it only tells the story, rules nothing out)."""
    return {"witness": witness, "says": says, "allows": None if allows is None else [int(x) for x in np.where(allows)[0]],
            "facts": facts}


# ------------------------------------------------------------------ the case: everything known before kickoff
class Case:
    """One fixture and the history before it. fr: matches sorted by date (history rows with scores, the fixture
    row itself without); i: the fixture's row; mgr: managers per row (mgr_h, mgr_a), aligned to fr, or None."""

    def __init__(self, fr: pd.DataFrame, i, mgr: pd.DataFrame | None = None, live: dict | None = None):
        self.fr, self.i, self.mgr, self.live = fr, i, mgr, live or {}
        self.home, self.away = fr.at[i, "home"], fr.at[i, "away"]
        self.day, self.league = pd.Timestamp(fr.at[i, "date"]), fr.at[i, "league"]
        self.knockout = bool(fr.at[i, "knockout"]) if "knockout" in fr.columns and pd.notna(fr.at[i, "knockout"]) else False
        past = fr[fr["date"] < self.day]
        self.past = past[past["hg"].notna() & past["ag"].notna()]

    def games(self, team: str, league_only: bool = False, season_only: bool = False) -> pd.DataFrame:
        g = self.past[(self.past["home"] == team) | (self.past["away"] == team)]
        if league_only:
            g = g[g["league"] == self.league]
        if season_only and "season" in g.columns and len(g):
            g = g[g["season"] == self.season()]
        return g

    def season(self):
        lg = self.past[self.past["league"] == self.league]
        if "season" in self.fr.columns and pd.notna(self.fr.at[self.i, "season"]):
            return self.fr.at[self.i, "season"]
        return lg["season"].iloc[-1] if len(lg) and "season" in lg.columns else None

    @staticmethod
    def side_view(g: pd.DataFrame, team: str) -> pd.DataFrame:
        """Each game from the team's side: gf, ga, at home or not."""
        home = g["home"] == team
        return pd.DataFrame({"date": g["date"], "home": home, "gf": np.where(home, g["hg"], g["ag"]),
                             "ga": np.where(home, g["ag"], g["hg"]), "opp": np.where(home, g["away"], g["home"])})


def _pattern(v: pd.DataFrame, who: str) -> list[tuple[str, np.ndarray, str]]:
    """What a run of games keeps doing, allowing one exception: (words, stories it allows, lean)."""
    n = len(v)
    out = []
    if n < 4:
        return out
    tests = [
        (v["gf"] >= v["ga"], f"{who} lost {{x}} of {n}", "not_lose"),
        (v["gf"] <= v["ga"], f"{who} won {{x}} of {n}", "not_win"),
        ((v["gf"] + v["ga"]) <= 3, f"{{x}} of {n} had four goals or more", "not_many"),
        ((v["gf"] > 0) & (v["ga"] > 0), f"one side was kept out in {{x}} of {n}", "both_yes"),
        ((v["gf"] == 0) | (v["ga"] == 0), f"both sides scored in {{x}} of {n}", "both_no"),
    ]
    for hit, words, lean in tests:
        miss = int((~hit).sum())
        if miss <= 1:
            out.append((words.format(x="none" if miss == 0 else "one"), hit, lean))
    return out


def _allows(lean: str, team_is_home: bool) -> np.ndarray:
    return {"not_lose": HOME_NOT_LOSE if team_is_home else AWAY_NOT_LOSE,
            "not_win": AWAY_NOT_LOSE if team_is_home else HOME_NOT_LOSE,
            "not_many": NOT_MANY, "both_yes": BOTH_YES, "both_no": BOTH_NO}[lean]


# ------------------------------------------------------------------ the witnesses
def meetings(c: Case) -> list[dict]:
    """The fixture's own history: the last six meetings, any competition, the last eight years."""
    p = c.past[(((c.past["home"] == c.home) & (c.past["away"] == c.away)) | ((c.past["home"] == c.away) & (c.past["away"] == c.home)))
               & (c.past["date"] >= c.day - pd.DateOffset(years=MEETINGS_LOOKBACK_YEARS))].tail(6)
    v = Case.side_view(p, c.home)
    out = []
    for words, _, lean in _pattern(v, c.home):
        out.append(testimony("meetings", f"The last {len(v)} meetings: {words}", _allows(lean, True), lean=lean, n=len(v)))
    return out


def season_in_comp(c: Case) -> list[dict]:
    """Each side's season in this competition, where it plays tonight: the home side at home, the away side away."""
    out = []
    for team, at_home, where in ((c.home, True, "at home"), (c.away, False, "away")):
        g = c.games(team, league_only=True, season_only=True)
        v = Case.side_view(g, team)
        v = v[v["home"] == at_home].tail(8)
        for words, _, lean in _pattern(v, team):
            if lean in ("not_lose", "not_win"):
                out.append(testimony("season", f"This season, {where} in this competition: {words}", _allows(lean, at_home),
                                     lean=lean, team=team, n=len(v)))
    return out


def stakes(c: Case) -> list[dict]:
    """What each side still plays for, from the table of this league season (leagues only, late in the season).
    A side with nothing left to win or lose meeting a side fighting for something."""
    if c.knockout:
        return []
    lg = c.past[(c.past["league"] == c.league)]
    if "season" in lg.columns and c.season() is not None:
        lg = lg[lg["season"] == c.season()]
    if len(lg) < 20:
        return []
    pts, n = {}, {}
    for r in lg.itertuples():
        for t, a, b in ((r.home, r.hg, r.ag), (r.away, r.ag, r.hg)):
            pts[t] = pts.get(t, 0) + (3 if a > b else 1 if a == b else 0)
            n[t] = n.get(t, 0) + 1
    teams = len(pts)
    if c.home not in pts or c.away not in pts or teams < 8:
        return []
    per_team = 2 * (teams - 1)                     # a double round robin
    played = np.mean(list(n.values())) / per_team
    if played < LATE_SEASON:
        return []
    order = sorted(pts, key=lambda t: -pts[t])
    top, drop = pts[order[0]], pts[order[-3]] if teams >= 3 else 0
    fate = {}
    for t in (c.home, c.away):
        left = 3 * max(per_team - n[t], 0)
        can_top = pts[t] + left >= top and t != order[0]
        leader = t == order[0]
        in_danger = pts[t] - left <= drop
        fate[t] = "title" if (leader or can_top) and order.index(t) < 3 else "survival" if in_danger else "nothing"
    words = {"title": "is still fighting for the title", "survival": "is still fighting to stay up", "nothing": "has nothing left to play for"}
    out = [testimony("stakes", f"{t} {words[f]}", None, fate=f, team=t) for t, f in fate.items()]
    if fate[c.home] != "nothing" and fate[c.away] == "nothing":
        out.append(testimony("stakes", f"{c.home} need it and {c.away} don't", HOME_NOT_LOSE, lean="need_home"))
    if fate[c.away] != "nothing" and fate[c.home] == "nothing":
        out.append(testimony("stakes", f"{c.away} need it and {c.home} don't", AWAY_NOT_LOSE, lean="need_away"))
    return out


def managers(c: Case) -> list[dict]:
    """The two men in the dugouts: a new manager's first games, and how these two managers' meetings went."""
    if c.mgr is None:
        return []
    out = []
    mh, ma = c.mgr.at[c.i, "mgr_h"], c.mgr.at[c.i, "mgr_a"]
    for team, m, is_home in ((c.home, mh, True), (c.away, ma, False)):
        if not isinstance(m, str):
            continue
        g = c.games(team).tail(12)
        names = [c.mgr.at[k, "mgr_h"] if c.fr.at[k, "home"] == team else c.mgr.at[k, "mgr_a"] for k in g.index]
        streak = 0
        for x in reversed(names):
            if x != m:
                break
            streak += 1
        if streak < len(names) and streak <= 3:
            out.append(testimony("managers", f"{m} has had {team} for {streak or 'no'} match{'es' if streak != 1 else ''}: a new manager",
                                 _allows("not_lose", is_home), lean="new_manager", team=team))
    if isinstance(mh, str) and isinstance(ma, str):
        both = _manager_meetings(c, mh, ma)
        if len(both) >= 4:
            rows = c.past.loc[both]
            gf = np.where(c.mgr.loc[both, "mgr_h"] == mh, rows["hg"], rows["ag"])
            ga = np.where(c.mgr.loc[both, "mgr_h"] == mh, rows["ag"], rows["hg"])
            vv = pd.DataFrame({"gf": gf, "ga": ga})
            for words, _, lean in _pattern(vv, mh):
                out.append(testimony("managers", f"{mh} v {ma}, their last {len(vv)} meetings: {words}", _allows(lean, True),
                                     lean=f"mgr_{lean}", n=len(vv)))
    return out


_MGR_INDEX: dict = {}


def _manager_meetings(c: Case, a: str, b: str) -> list:
    """Rows where these two managers met before this match (built once per history frame)."""
    key = id(c.fr)
    if key not in _MGR_INDEX:
        idx = {}
        for k, x, y in zip(c.mgr.index, c.mgr["mgr_h"], c.mgr["mgr_a"]):
            if isinstance(x, str) and isinstance(y, str):
                idx.setdefault(frozenset((x, y)), []).append(k)
        _MGR_INDEX.clear()
        _MGR_INDEX[key] = idx
    rows = _MGR_INDEX[key].get(frozenset((a, b)), [])
    return [k for k in rows if k in c.past.index][-6:]


def knockout(c: Case) -> list[dict]:
    """Cups: is this a second leg, and how does the tie stand? A side two goals down must come out; a side with
    the tie won has little to play for. (Settled at 90 minutes, like every market.)"""
    if not c.knockout:
        return []
    first = c.past[(c.past["home"] == c.away) & (c.past["away"] == c.home) & (c.past["league"] == c.league)
                   & (c.past["date"] >= c.day - pd.Timedelta(days=35))]
    if not len(first):
        return [testimony("knockout", "A knockout tie: a draw at 90 minutes means more football, not a result", None, leg="single or first")]
    r = first.iloc[-1]
    lead = int(r["ag"]) - int(r["hg"])          # the tonight-home side's lead from the first leg
    if lead == 0:
        return [testimony("knockout", f"Second leg, level after {int(r['hg'])}-{int(r['ag'])}: everything to play for", None, leg="second", lead=0)]
    leader, trailer = (c.home, c.away) if lead > 0 else (c.away, c.home)
    if abs(lead) >= 3:
        return [testimony("knockout", f"Second leg: {leader} lead by {abs(lead)}; the tie is as good as over", None,
                          leg="second", lead=lead)]
    return [testimony("knockout", f"Second leg: {trailer} trail by {abs(lead)} and must come out", NOT_FEW, leg="second", lead=lead,
                      lean="trailer_attacks")]


def rest(c: Case) -> list[dict]:
    """Days since each side last played: a side on short rest against a rested one."""
    days = {}
    for t in (c.home, c.away):
        g = c.games(t)
        days[t] = (c.day - pd.Timestamp(g["date"].iloc[-1])).days if len(g) else None
    h, a = days[c.home], days[c.away]
    if h is None or a is None:
        return []
    if h <= 3 and a >= 6:
        return [testimony("rest", f"{c.home} played {h} days ago, {c.away} {a}", AWAY_NOT_LOSE, lean="tired_home")]
    if a <= 3 and h >= 6:
        return [testimony("rest", f"{c.away} played {a} days ago, {c.home} {h}", HOME_NOT_LOSE, lean="tired_away")]
    return []


def lineups(c: Case) -> list[dict]:
    """Who will be on the pitch (live only: the Reader's team news and the absences judge). No history of
    line-ups exists for the blind test yet, so this witness cannot earn a seat until its own record can."""
    out = []
    news = c.live.get("reader") or {}
    for side, team, is_home in (("home", c.home, True), ("away", c.away, False)):
        s = news.get(side) or {}
        if s.get("rotation") == "heavy":
            out.append(testimony("lineups", f"{team} are expected to rotate heavily", _allows("not_win", is_home), lean="rotation", team=team))
        key = [o for o in ((c.live.get("absences") or {}).get(side) or {}).get("out", []) if o.get("verdict") in ("matters", "key")]
        if len(key) >= 2:
            out.append(testimony("lineups", f"{team} are without {len(key)} players they clearly miss: {', '.join(o['name'] for o in key[:3])}",
                                 _allows("not_win", is_home), lean="key_out", team=team))
    return out


# ------------------------------------------------------------------ the Watcher (11 Dec 2026): what is out of the ordinary
FORM_N = 10          # each side's last ten matches
LUCK_GOALS = 4.0     # goals above or below what its shots on target deserve, over those ten, to count as luck
STYLE_CORNERS, STYLE_CARDS, STYLE_REF = 2.0, 1.0, 1.2


def _recent(c: Case, team: str, cols: list[str]) -> pd.DataFrame | None:
    """The side's last ten matches that carry these numbers (cup and European games often don't)."""
    g = c.games(team).dropna(subset=cols).tail(FORM_N)
    if len(g) < FORM_N or (c.day - pd.Timestamp(g["date"].iloc[0])).days > 200:
        return None
    return g


def _leagues(c: Case, *gs) -> list:
    return list({x for g in gs if g is not None for x in g["league"].unique()}) or [c.league]


def _league_norm(c: Case, a: str, b: str, leagues: list | None = None) -> float | None:
    """What is normal for these numbers in the leagues the two sides' recent matches come from."""
    lg = c.past[c.past["league"].isin(leagues or [c.league])].tail(1500).dropna(subset=[a, b])
    return float((lg[a] + lg[b]).mean()) if len(lg) >= 100 else None


def luck(c: Case) -> list[dict]:
    """Finishing luck: goals scored and conceded against what the shots on target deserved (the league's goals per
    shot on target), over each side's last ten. Results flatter or wrong a side; the brain reads results."""
    out = []
    for team, is_home in ((c.home, True), (c.away, False)):
        g = _recent(c, team, ["hst", "ast"])
        if g is None:
            continue
        lg = c.past[c.past["league"].isin(_leagues(c, g))].tail(1500).dropna(subset=["hst", "ast"])
        if len(lg) < 200:
            continue
        rate = float((lg["hg"] + lg["ag"]).sum() / max((lg["hst"] + lg["ast"]).sum(), 1))
        home = g["home"] == team
        gf, ga = np.where(home, g["hg"], g["ag"]).sum(), np.where(home, g["ag"], g["hg"]).sum()
        sf, sa = np.where(home, g["hst"], g["ast"]).sum(), np.where(home, g["ast"], g["hst"]).sum()
        att, dfn = gf - rate * sf, rate * sa - ga             # positive: scoring more / conceding less than deserved
        if att >= LUCK_GOALS:
            out.append(testimony("luck", f"{team} have scored {int(gf)} from chances worth about {rate * sf:.0f} in their last ten: running hot",
                                 _allows("not_win", is_home), lean="hot_attack", team=team))
        elif att <= -LUCK_GOALS:
            out.append(testimony("luck", f"{team} have scored {int(gf)} from chances worth about {rate * sf:.0f} in their last ten: due more",
                                 _allows("not_lose", is_home), lean="cold_attack", team=team))
        if dfn >= LUCK_GOALS:                                   # conceding far less than deserved: the other side scores
            other_scores = (BOTH == 1) | (RES == (2 if is_home else 0))
            out.append(testimony("luck", f"{team} have let in {int(ga)} against chances worth about {rate * sa:.0f}: their defence has been lucky",
                                 other_scores, lean="lucky_defence", team=team))
        elif dfn <= -LUCK_GOALS:
            out.append(testimony("luck", f"{team} have let in {int(ga)} against chances worth about {rate * sa:.0f}: unlucky at the back",
                                 _allows("not_lose", is_home), lean="unlucky_defence", team=team))
    return out


def _avg(g: pd.DataFrame, team: str, hcol: str, acol: str) -> tuple[float, float]:
    home = g["home"] == team
    return float(np.where(home, g[hcol], g[acol]).mean()), float(np.where(home, g[acol], g[hcol]).mean())


def style(c: Case) -> list[dict]:
    """Style clashes: what these two sides do to corners and cards, against what is normal in this league; and a
    referee far off the league's booking norm. Speaks to the corners and bookings markets only."""
    out = []
    gh, ga = _recent(c, c.home, ["hc", "ac"]), _recent(c, c.away, ["hc", "ac"])
    norm = _league_norm(c, "hc", "ac", _leagues(c, gh, ga))
    if norm and gh is not None and ga is not None:
        hf, hagainst = _avg(gh, c.home, "hc", "ac")
        af, aagainst = _avg(ga, c.away, "hc", "ac")
        exp = (hf + aagainst) / 2 + (af + hagainst) / 2
        if exp >= norm + STYLE_CORNERS:
            out.append(testimony("style", f"Both sides' matches are corner-heavy: about {exp:.0f} expected, {norm:.0f} is normal here", None,
                                 lean="corners_high", against=["Corners", "Under"]))
        elif exp <= norm - STYLE_CORNERS:
            out.append(testimony("style", f"Few corners in both sides' matches: about {exp:.0f} expected, {norm:.0f} is normal here", None,
                                 lean="corners_low", against=["Corners", "Over"]))
    gh, ga = _recent(c, c.home, ["hy", "ay"]), _recent(c, c.away, ["hy", "ay"])
    norm = _league_norm(c, "hy", "ay", _leagues(c, gh, ga))
    if norm and gh is not None and ga is not None:
        hf, hagainst = _avg(gh, c.home, "hy", "ay")
        af, aagainst = _avg(ga, c.away, "hy", "ay")
        exp = (hf + aagainst) / 2 + (af + hagainst) / 2
        if exp >= norm + STYLE_CARDS:
            out.append(testimony("style", f"Both sides' matches are card-heavy: about {exp:.1f} yellows expected, {norm:.1f} is normal here", None,
                                 lean="cards_high", against=["Bookings", "Under"]))
        elif exp <= norm - STYLE_CARDS:
            out.append(testimony("style", f"Quiet matches for cards on both sides: about {exp:.1f} yellows expected, {norm:.1f} is normal", None,
                                 lean="cards_low", against=["Bookings", "Over"]))
    ref = c.fr.at[c.i, "referee"] if "referee" in c.fr.columns else None
    if isinstance(ref, str) and ref and norm:
        r = c.past[c.past["referee"] == ref].tail(15).dropna(subset=["hy", "ay"])
        if len(r) >= 10:
            rv = float((r["hy"] + r["ay"]).mean())
            if rv >= norm + STYLE_REF:
                out.append(testimony("style", f"The referee, {ref}, shows about {rv:.1f} yellows a match; {norm:.1f} is normal", None,
                                     lean="ref_strict", against=["Bookings", "Under"]))
            elif rv <= norm - STYLE_REF:
                out.append(testimony("style", f"The referee, {ref}, shows about {rv:.1f} yellows a match; {norm:.1f} is normal", None,
                                     lean="ref_lenient", against=["Bookings", "Over"]))
    return out


HABIT_GAMES, HABIT_RATE = 40, 0.85


def habit(c: Case) -> list[dict]:
    """THE MEMORY (19 Dec 2026): each side's long habit where it plays tonight, in this competition: the home side's
    last 40 home games, the away side's last 40 away games, every season the history holds. A habit is something it
    did in at least 85 of every 100 of them. Heard and shown; it stops a call only once the blind test seats it."""
    out = []
    for team, at_home, where in ((c.home, True, "at home"), (c.away, False, "away")):
        v = Case.side_view(c.games(team, league_only=True), team)
        v = v[v["home"] == at_home].tail(HABIT_GAMES)
        if len(v) < 20:
            continue
        for hit, words, lean in (((v.gf >= v.ga), "lost only {x}", "not_lose"), ((v.gf <= v.ga), "won only {x}", "not_win"),
                                 (((v.gf + v.ga) <= 3), "had four goals or more only {x} times", "not_many")):
            if hit.mean() >= HABIT_RATE:
                out.append(testimony("habit", f"{team} {where} in this competition, the last {len(v)}: " + words.format(x=int((~hit).sum())),
                                     _allows(lean, at_home), lean=lean, team=team, n=len(v)))
    return out


WITNESSES = {"habit": habit, "meetings": meetings, "season": season_in_comp, "stakes": stakes, "managers": managers,
             "knockout": knockout, "rest": rest, "lineups": lineups, "luck": luck, "style": style}


def hear(fr: pd.DataFrame, i, mgr: pd.DataFrame | None = None, live: dict | None = None, only: list | None = None) -> list[dict]:
    c = Case(fr, i, mgr, live)
    out = []
    for name, w in WITNESSES.items():
        if only and name not in only:
            continue
        try:
            out += w(c)
        except Exception as exc:          # a witness that can't read the case is simply not heard
            print("hearing", name, repr(exc)[:120])
    return out


# ------------------------------------------------------------------ the cross-examination
def seats() -> dict:
    try:
        return json.loads(SEATS.read_text())
    except Exception:
        return {}


def seat_key(t: dict) -> str:
    return f"{t['witness']}:{t['facts'].get('lean', '')}"


def against(t: dict, market: tuple[str, str] | None) -> bool | None:
    """A witness about a kind of market (corners, bookings): is this call the kind it speaks against?"""
    a = t["facts"].get("against")
    if not a or not market:
        return None
    return a[0].lower() in market[0].lower() and market[1].lower().startswith(a[1].lower())


def cross_examine(testimonies: list[dict], story_win: np.ndarray, story_n: np.ndarray, j: int,
                  backed: float = 0.80, holds: float = 0.50, market: tuple[str, str] | None = None) -> list[dict]:
    """story_win[18, M]: simulated wins per story (all scenarios); story_n[18]: simulated matches per story.
    For call j, each witness that rules stories out is asked: in the matches it believes in, does j win?"""
    out = []
    S = seats()
    for t in testimonies:
        hit = against(t, market)
        if hit is not None:
            if hit:
                out.append({"witness": t["witness"], "says": t["says"], "verdict": "contradicts",
                            "seated": bool(S.get(seat_key(t), {}).get("seat")), "key": seat_key(t)})
            continue
        if t["allows"] is None:
            continue
        m = np.zeros(18, bool)
        m[t["allows"]] = True
        n = story_n[m].sum()
        if n == 0:
            continue
        share = story_win[m, j].sum() / n
        verdict = "backs" if share >= backed else "contradicts" if share <= holds else "silent"
        out.append({"witness": t["witness"], "says": t["says"], "verdict": verdict,
                    "seated": bool(S.get(seat_key(t), {}).get("seat")), "key": seat_key(t)})
    return out


def stopped(exam: list[dict]) -> list[dict]:
    """The seated witnesses that contradict the call: any one of them stops it."""
    return [e for e in exam if e["seated"] and e["verdict"] == "contradicts"]
