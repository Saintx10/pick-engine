"""Free feeds in place of API-Football (two accounts suspended, 28-29 Nov).

Speaks the same language as the old API-Football client (.get(endpoint,
**params) returning API-Football-shaped rows), so the rest of the Machine
doesn't change:

    fixtures   ESPN's public scoreboards, one per league (free, no key)
    odds       ESPN's match summary: DraftKings and Bet365 prices (free, no key;
               machine/espnodds.py), cached for the run
    injuries   none here: the headline and press-conference reader covers them
    lineups    the player memory (ESPN) predicts the XI; ESPN confirms it an
               hour before kickoff (finch.teamsheet)

Teams carry ESPN ids offset by 9,000,000 so they never collide with the old
API-Football ids in the player memory.
"""
from __future__ import annotations

import json
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
TZ = ZoneInfo("Africa/Lagos")
ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={d}"
OFFSET = 9_000_000
EUROPE = {2: "uefa.champions", 3: "uefa.europa", 848: "uefa.europa.conf"}
# Europe and the domestic cups the Machine learned (machine/v1/cups.py)
CUP_SLUGS = {45: "eng.fa", 48: "eng.league_cup", 143: "esp.copa_del_rey", 137: "ita.coppa_italia",
             81: "ger.dfb_pokal", 181: "sco.tennents", 90: "ned.cup"}
STATUS = {"pre": "NS", "in": "LIVE", "post": "FT"}
HALTED = {"STATUS_SUSPENDED", "STATUS_POSTPONED", "STATUS_ABANDONED", "STATUS_CANCELED", "STATUS_DELAYED",
          "STATUS_FORFEIT", "STATUS_RESCHEDULED"}


ESPN_LEAGUE = {39: "eng.1", 140: "esp.1", 135: "ita.1", 78: "ger.1", 61: "fra.1", 88: "ned.1", 94: "por.1",
               253: "usa.1", 40: "eng.2", 41: "eng.3", 42: "eng.4", 43: "eng.5", 179: "sco.1", 180: "sco.2",
               79: "ger.2", 136: "ita.2", 141: "esp.2", 62: "fra.2", 144: "bel.1", 197: "gre.1", 203: "tur.1",
               218: "aut.1", 119: "den.1", 103: "nor.1", 283: "rou.1", 113: "swe.1", 207: "sui.1", 128: "arg.1",
               71: "bra.1", 98: "jpn.1", 262: "mex.1", 357: "irl.1", 244: "fin.1", 169: "chn.1"}
def slug_of(r: dict) -> str | None:
    """ESPN's league code for a record; a fixture from a backup feed has none, so take it from its league id."""
    return r.get("slug") or ESPN_LEAGUE.get(r.get("competition_id") or r.get("league_id"))


NATIONS = {1: "fifa.world", 4: "uefa.euro", 6: "caf.nations", 9: "conmebol.america", 5: "uefa.nations",
           32: "fifa.worldq.uefa", 29: "fifa.worldq.caf", 34: "fifa.worldq.conmebol", 10: "fifa.friendly",
           30: "fifa.worldq.afc", 31: "fifa.worldq.concacaf", 7: "afc.asian.cup", 22: "concacaf.gold",
           536: "concacaf.nations.league", 960: "uefa.euroq", 36: "caf.nations_qual", 35: "afc.cupq"}


def _slugs() -> dict[int, str]:
    """Only what the Machine watches is fetched (config.WATCH): a shorter, surer night."""
    from .config import WATCH
    return {k: v for k, v in {**ESPN_LEAGUE, **EUROPE, **CUP_SLUGS, **NATIONS}.items() if k in WATCH}


def _get(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Vigil)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


class FreeFeed:
    """Drop-in for ApiFootball: no request budget to run out of."""

    def __init__(self, day: str | None = None, **_):
        self.day = day or date.today().isoformat()
        self.cache = ROOT / "data" / "cache" / self.day / "free"
        self.cache.mkdir(parents=True, exist_ok=True)
        self.used, self.budget = 0, 10 ** 6

    @property
    def remaining(self) -> int:
        return self.budget

    # ------------------------------------------------------------ fixtures
    def _scoreboard(self, slug: str, d: date) -> list:
        p = self.cache / f"espn_{slug}_{d:%Y%m%d}.json"
        if p.exists() and (datetime.now().timestamp() - p.stat().st_mtime) < 1800:
            return json.loads(p.read_text())
        try:
            ev = _get(ESPN.format(slug=slug, d=f"{d:%Y%m%d}")).get("events", [])
        except Exception as exc:
            print("espn", slug, exc)
            return []
        p.write_text(json.dumps(ev))
        return ev

    def fixtures(self, day: str) -> list:
        """Every fixture whose Lagos kickoff date is `day`."""
        want = date.fromisoformat(day)
        out, seen = [], set()
        for lid, slug in _slugs().items():
            from .config import COMPETITIONS
            name = COMPETITIONS.get(lid, (slug,))[0]
            for d in (want - timedelta(days=1), want):   # ESPN dates follow US time
                for e in self._scoreboard(slug, d):
                    ko = datetime.fromisoformat(e["date"].replace("Z", "+00:00")).astimezone(TZ)
                    if ko.date() != want or e["id"] in seen:
                        continue
                    seen.add(e["id"])
                    comp = (e.get("competitions") or [{}])[0]
                    teams = {c["homeAway"]: c for c in comp.get("competitors", [])}
                    if "home" not in teams or "away" not in teams:
                        continue
                    st = (e.get("status") or {}).get("type") or {}
                    venue = comp.get("venue") or {}
                    # 9 Dec 2026: a suspended match resumed later (Rayo v Athletic, abandoned after 52 minutes
                    # in October, finished on 9 Dec) is not a match the Machine can read: it was picked as a
                    # fresh 90 minutes. Suspended, postponed, abandoned, or already started: never studied.
                    halted = st.get("name") in HALTED or (st.get("state") == "post" and st.get("completed") is False)
                    begun = st.get("state") == "pre" and ((comp.get("status") or e.get("status") or {}).get("period") or 0) > 0
                    if halted or begun:
                        print("not a fresh match:", e.get("name"), st.get("name"), "period",
                              (comp.get("status") or {}).get("period"))
                        continue

                    def side(c):
                        t = c["team"]
                        return {"id": OFFSET + int(t["id"]), "name": t.get("displayName") or t.get("name"),
                                "logo": t.get("logo")}
                    out.append({"fixture": {"id": int(e["id"]), "date": ko.isoformat(), "timezone": "Africa/Lagos",
                                            "status": {"short": STATUS.get(st.get("state"), "NS"), "long": st.get("description")},
                                            "venue": {"name": venue.get("fullName"),
                                                      "city": (venue.get("address") or {}).get("city")},
                                            "referee": None},
                                "league": {"id": lid, "name": name, "round": (e.get("season") or {}).get("slug"),
                                           "season": (e.get("season") or {}).get("year")},
                                "teams": {"home": side(teams["home"]), "away": side(teams["away"])},
                                "goals": {"home": _int(teams["home"].get("score")) if st.get("state") != "pre" else None,
                                          "away": _int(teams["away"].get("score")) if st.get("state") != "pre" else None},
                                "score": {"halftime": {"home": _half(teams["home"]), "away": _half(teams["away"])}},
                                "_espn": {"id": e["id"], "slug": slug}})
        return out

    # ------------------------------------------------------------ odds
    def odds(self, fixture: int) -> list:
        """Real prices, free and keyless: Nigerian bookmakers first (machine/bookies.py), then ESPN's DraftKings
        and Bet365 (machine/espnodds.py) and football-data.co.uk. Each source that fails is skipped."""
        from . import bookies, espnodds
        f = None
        for d in (self.day, (date.fromisoformat(self.day) + timedelta(days=1)).isoformat()):
            f = next((x for x in self.fixtures(d) if x["fixture"]["id"] == int(fixture)), None)
            if f:
                break
        e = (f or {}).get("_espn") or {}
        if not e.get("id"):
            return []
        p = self.cache / f"odds_{e['id']}.json"
        if p.exists():
            return json.loads(p.read_text())
        t = f["teams"]
        try:
            local = bookies.books(t["home"]["name"], t["away"]["name"], datetime.fromisoformat(f["fixture"]["date"]))
        except Exception as exc:
            print(f"[bookies] {fixture}: {exc}")
            local = []
        espn = espnodds.odds(e["slug"], e["id"])
        found = local + [b for item in espn for b in item.get("bookmakers", [])]
        out = [{"bookmakers": found}] if found else []
        p.write_text(json.dumps(out))
        return out

    # ------------------------------------------------------------ the interface
    def get(self, endpoint: str, reserve: int = 0, **params) -> list:
        ep = endpoint.strip("/")
        if ep == "fixtures" and "date" in params:
            return self.fixtures(params["date"])
        if ep == "odds" and "fixture" in params:
            return self.odds(params["fixture"])
        return []   # injuries, events, statistics, players, coaches: covered elsewhere or not needed


def _half(c: dict):
    ls = c.get("linescores") or []
    return _int(ls[0].get("value")) if ls else None


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None

