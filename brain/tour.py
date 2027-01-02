"""THE SMALL THINGS ABOUT TENNIS PLAYERS, so that somebody Nod has hardly seen play is still somebody: the world ranking and its points
week by week, age, height, which hand, and the ground a tournament is played on. Two exams were sat side by side before this went in:
see README, "Knowing a stranger".

    python -m brain.tour base      every week since 2009, every player (once; kept in the project)

Everything comes from ESPN's public pages. What is new is added by games.load when it reads the latest results.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from .collect import STORE, get

HOLD = STORE / "games"
TOUR = "https://sports.core.api.espn.com/v2/sports/tennis/leagues/atp"
RANKS, NEW, PEOPLE = HOLD / "tennis_ranks.csv.gz", HOLD / "tennis_ranks_new.csv", HOLD / "tennis_people.json"
SEEN = 6                                                                     # points, ranking, age, distance from the best age, height, left-handed
# The ground of every tournament by its number. A new one is judged by its season until somebody writes it here.
CLAY = set("1 7 11 12 14 15 22 26 28 41 42 53 145 172 196 216 299 303 304 306 338 349 350 356 375 388 389 396 400 409 413 414 442 452 518 620 706 710 748 749 767 779 780 942 944 974".split())
GRASS = set("18 27 117 129 188 305 390 415 444 637".split())
INDOOR = set("4 10 13 23 29 37 110 114 115 128 148 274 275 281 286 339 351 403 404 419 440 453 705 707 708 747 836 892 893 894 1010 1039".split())
HARD = set("5 20 21 25 30 39 45 46 47 119 121 154 189 283 287 296 307 315 327 336 337 363 370 384 405 406 410 411 412 416 417 418 421 424 441 527 611 698 711 713 718 743 744 797 835 881 882 888 890 891 903 925 927 959 970 971 1001".split())
MOVED = {"6": (2014, "clay", "hard"), "49": (2015, "clay", "grass"), "443": (2020, "grass", "hard")}       # it changed its ground that year


def ground(comp: str, year: int, month: int) -> str:
    c = str(comp).split(" ")[-1]
    if c in MOVED:
        y, a, b = MOVED[c]; return a if year < y else b
    for name, l in (("clay", CLAY), ("grass", GRASS), ("indoor", INDOOR), ("hard", HARD)):
        if c in l:
            return name
    return {4: "clay", 5: "clay", 6: "grass", 7: "clay", 10: "indoor", 11: "indoor"}.get(month, "hard")


# ------------------------------------------------------------------ reading
def week(at: str) -> list[dict]:
    b = get(at.replace("http://", "https://"), tries=2); d = json.loads(b) if b else {}
    day = str(d.get("date") or d.get("lastUpdated") or "")[:10]
    return [{"day": day, "id": r["athlete"]["$ref"].split("athletes/")[1].split("?")[0], "rank": int(r["current"]), "points": r.get("points") or 0} for r in d.get("ranks") or [] if day and r.get("athlete") and r.get("current")]


def person(i: str) -> tuple[str, dict]:
    b = get(f"{TOUR}/athletes/{i}", tries=2); a = json.loads(b) if b else {}
    return i, {"born": (a.get("dateOfBirth") or "")[:10], "tall": a.get("height"), "hand": (a.get("hand") or {}).get("abbreviation") or ""}


def ranks() -> pd.DataFrame:
    l = [pd.read_csv(p, dtype={"id": str}) for p in (RANKS, NEW) if p.exists()]
    return pd.concat(l, ignore_index=True).drop_duplicates(["day", "id"]) if l else pd.DataFrame(columns=["day", "id", "rank", "points"])


def fresh(sides) -> None:
    """This week's ranking if we don't hold it yet, and whoever is new on the tour. A page that doesn't answer changes nothing."""
    b = get(f"{TOUR}/rankings", tries=2); at = [x["$ref"] for x in (json.loads(b) if b else {}).get("items") or []]
    l = pd.DataFrame(week(at[0])) if at else pd.DataFrame()
    if len(l) > 50 and l.day.iloc[0] > str(ranks().day.max()):
        old = pd.read_csv(NEW, dtype={"id": str}) if NEW.exists() else l.iloc[:0]
        pd.concat([old, l]).to_csv(NEW, index=False)
    who = json.loads(PEOPLE.read_text()) if PEOPLE.exists() else {}
    strangers = sorted({str(s).split(":")[-1] for s in sides} - set(who))[:80]
    if strangers:
        with ThreadPoolExecutor(4) as ex:
            who |= {i: x for i, x in ex.map(person, strangers) if x["born"] or x["hand"] or x["tall"]}
        PEOPLE.write_text(json.dumps(who, separators=(",", ":")))


# ------------------------------------------------------------------ as numbers
class Known:
    """What was known of a player on a given day: never anything published later"""

    def __init__(self):
        r = ranks(); self.days, self.weeks = np.array([], int), []
        self.who = json.loads(PEOPLE.read_text()) if PEOPLE.exists() else {}
        if len(r):
            r["n"] = (pd.to_datetime(r.day) - pd.Timestamp("2000-01-01")).dt.days; r = r.sort_values(["n", "rank"])
            for n, x in r.groupby("n"):
                self.days = np.append(self.days, n); p = x.points.to_numpy(float); low = p[p > 0].min() if (p > 0).any() else 300.
                self.weeks.append((dict(zip(x.id, zip(x["rank"], p))), low))
        self.born = {i: (pd.Timestamp(x["born"]) - pd.Timestamp("2000-01-01")).days for i, x in self.who.items() if x.get("born")}

    def rank(self, side: str, day: int) -> int | None:
        k = int(np.searchsorted(self.days, day, side="right")) - 1
        x = self.weeks[k][0].get(side.split(":")[-1]) if k >= 0 else None
        return int(x[0]) if x else None

    def of(self, side: str, day: int) -> np.ndarray:
        i = side.split(":")[-1]; k = int(np.searchsorted(self.days, day, side="right")) - 1
        top, low = self.weeks[k] if k >= 0 else ({}, 300.)
        n, p = top.get(i, (200, low * .55)); x = self.who.get(i) or {}
        age = (day - self.born[i]) / 365.25 if i in self.born else 27.
        return np.array([(np.log(max(p, 50.)) - 6.8) / .8, (np.log(n) - 4) / 1.1, (age - 27) / 5, (abs(age - 26) - 3) / 3, ((x.get("tall") or 73) - 73) / 3, float(x.get("hand") == "L")])


if __name__ == "__main__" and "base" in sys.argv:
    now = datetime.now(timezone.utc).year
    with ThreadPoolExecutor(5) as ex:
        rows = [r for l in ex.map(week, [f"{TOUR}/seasons/{y}/types/2/weeks/{w}/rankings/1" for y in range(2009, now + 1) for w in range(1, 54)]) for r in l]
        ids = [k.split(":")[-1] for k in json.loads((HOLD / "tennis_who.json").read_text())]
        PEOPLE.write_text(json.dumps(dict(ex.map(person, ids)), separators=(",", ":")))
    pd.DataFrame(rows).drop_duplicates(["day", "id"]).sort_values(["day", "rank"]).to_csv(RANKS, index=False, compression={"method": "gzip", "mtime": 0})
    print(len(rows), "rankings,", len(ids), "players")
