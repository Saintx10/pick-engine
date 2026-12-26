"""PEOPLE AND MINUTES: who played, who was missing, who refereed, and when things happened.

ESPN's free match page holds, for every league we cover: both line-ups and benches, each player's goals, shots, fouls and
cards, the referee, and the minute of every goal, card and (where it has commentary) corner. Each match is boiled down to
one short line in store/people/<year-month>.json.gz. Those files are kept for good and only ever grow.

    python -m brain.people 2018         fetch every match we don't hold yet, from that year on
"""
from __future__ import annotations

import gzip
import json
import re
import sys
import unicodedata
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from .collect import ESPN, STORE, TROUBLE, get, keep
from .leagues import SHOWN
from .markets import alike

PEOPLE = STORE / "people"
STAT = {"totalGoals": "g", "goalAssists": "as", "totalShots": "sh", "shotsOnTarget": "st", "foulsCommitted": "f", "yellowCards": "y", "redCards": "r"}


STYLE = {"possessionPct": "ball", "totalPasses": "passes", "accuratePasses": "passes_ok", "totalLongBalls": "long", "totalCrosses": "crosses", "totalTackles": "tackles",
         "interceptions": "steals", "totalClearance": "clear", "offsides": "offside", "saves": "saves", "blockedShots": "blocked"}


def style(d: dict) -> dict:
    """How each side played, where it was measured (ESPN writes 0 for what it never counted)"""
    out = {}
    for t in (d.get("boxscore") or {}).get("teams") or []:
        v = {}
        for x in t.get("statistics") or []:
            if x.get("name") in STYLE:
                try:
                    v[STYLE[x["name"]]] = float(x.get("displayValue") or 0)
                except ValueError:
                    pass
        if v.get("ball"):
            if not v.get("passes"):                                              # no detailed count in this match
                v = {k: v[k] for k in ("ball", "offside", "saves", "blocked") if k in v}
            out[t.get("homeAway", "home")[0]] = v
    return out if len(out) == 2 else {}


def line(pos: str) -> str:
    """ESPN's position code -> G, D, M, F, or '' for the bench"""
    p = (pos or "").upper()
    return "" if p in ("SUB", "") else "G" if p.startswith("G") else "F" if p[0] in "FSW" or p in ("CF", "LW", "RW", "LF", "RF", "CF-L", "CF-R") else "M" if "M" in p else "D"


def boil(d: dict, slug: str) -> dict | None:
    """One match page -> one short record"""
    ro = {r.get("homeAway"): r for r in d.get("rosters") or []}
    if not (ro.get("home") and ro.get("away")):
        return None
    c = d["header"]["competitions"][0]
    out = {"id": d["header"]["id"], "slug": slug, "date": c["date"], "ref": next((o.get("fullName") for o in (d.get("gameInfo") or {}).get("officials") or [] if (o.get("position") or {}).get("name") in (None, "Referee")), None),
           "names": {}}
    side = {}
    for s in ("home", "away"):
        r, xi, bench = ro[s], [], []
        side[str(r["team"]["id"])] = s[0]
        for x in r.get("roster") or []:
            a = x.get("athlete") or {}
            if not a.get("id"):
                continue
            v = {STAT[q["name"]]: int(q.get("value") or 0) for q in x.get("stats") or [] if q["name"] in STAT}
            who = [int(a["id"]), line((x.get("position") or {}).get("abbreviation")), int(bool(x.get("subbedIn"))), *(v.get(k, 0) for k in STAT.values())]
            (xi if x.get("starter") else bench).append(who)
            out["names"][a["id"]] = a.get("displayName")
        out[s[0]] = {"team": r["team"]["displayName"], "shape": r.get("formation"), "xi": xi, "bench": bench}
    out["style"] = style(d)
    ev = {"goals": [], "cards": [], "pens": []}
    for k in d.get("keyEvents") or []:
        t, m = (k.get("type") or {}).get("text") or "", (k.get("clock") or {}).get("value")
        s = side.get(str((k.get("team") or {}).get("id")))
        if s is None or m is None:
            continue
        half, who = int((k.get("period") or {}).get("number") or 0), ((k.get("participants") or [{}])[0].get("athlete") or {}).get("id")
        row = [round(m / 60), half, s, int(who) if who else None]
        if k.get("scoringPlay") and half <= 2:
            ev["goals"].append(row + [int("Own" in t)])
        elif "Card" in t and half <= 2:
            ev["cards"].append(row + [int("Red" in t)])
        if t.startswith("Penalty") and half <= 2:
            ev["pens"].append(row)
    out |= ev
    com, corners, said = d.get("commentary") or [], [], {}
    for k in com:
        if m := re.match(r"Corner,\s+(.+?)\. Conceded", k.get("text") or ""):
            v = k.get("time") or {}
            corners.append([round((v.get("value") or 0) / 60), m[1], int((v.get("value") or 0) <= 2700)])
            said[m[1]] = alike(m[1], out["h"]["team"]) + (m[1] == out["h"]["team"]) - alike(m[1], out["a"]["team"]) - (m[1] == out["a"]["team"])
    if len(said) == 2:                                                           # the commentary may write a club's name its own way
        x, y = sorted(said, key=said.get)
        said = {x: "a", y: "h"} if said[x] != said[y] else {}
    else:
        said = {x: "h" if v > 0 else "a" for x, v in said.items() if v}
    corners = [[t, said[x], h] for t, x, h in corners] if all(x in said for _, x, _ in corners) else None
    out["corners"] = corners if corners and len(com) > 45 else None                          # None: this league has no running commentary
    return out


def page(slug: str, eid: str) -> dict | None:
    b = get(f"{ESPN}/{slug}/summary?event={eid}")
    try:
        return boil(json.loads(b), slug) if b else None
    except Exception as e:
        TROUBLE.append(f"people {slug} {eid}: {e!r}")
        return None


def held() -> set:
    out = set()
    for p in PEOPLE.glob("*.json.gz"):
        out |= {r["id"] for r in json.loads(gzip.decompress(p.read_bytes()))["matches"] if "style" in r}
    return out


def store(rows: list[dict]) -> None:
    PEOPLE.mkdir(parents=True, exist_ok=True)
    by = defaultdict(list)
    for r in rows:
        by[r["date"][:7]].append(r)
    for month, new in by.items():
        p = PEOPLE / f"{month}.json.gz"
        d = json.loads(gzip.decompress(p.read_bytes())) if p.exists() else {"names": {}, "matches": []}
        old = {r["id"]: r for r in d["matches"]}
        for r in new:
            d["names"].update(r.pop("names", {}))
            old[r["id"]] = r
        d["matches"] = sorted(old.values(), key=lambda r: (r["date"], r["id"]))
        p.write_bytes(gzip.compress(json.dumps(d, separators=(",", ":"), ensure_ascii=False).encode(), mtime=0))


def mend(m: pd.DataFrame, workers: int = 10) -> int:
    """Read again the pages whose corners don't add up to the official count."""
    R = m.attrs["pages"]
    jobs = [(R[j]["slug"], R[j]["id"]) for j, h, a in zip(m.rec, m.ch, m.ca) if j >= 0 and R[j]["corners"] is not None and h == h and len(R[j]["corners"]) != h + a]
    print(len(jobs), "pages to read again", flush=True)
    for i in range(0, len(jobs), 2000):
        with ThreadPoolExecutor(workers) as ex:
            store([r for r in ex.map(lambda z: page(*z), jobs[i:i + 2000]) if r])
        print(i + 2000, flush=True)
    return len(jobs)


def fill(since: int | None = None, workers: int = 10, say=print) -> int:
    """Fetch the page of every finished match we don't hold. `since` None: just the last ten days."""
    now = datetime.now(timezone.utc)
    have, jobs = held(), []
    for slug in SHOWN:
        for y in range(since or (now - timedelta(days=10)).year, now.year + 1):
            b = keep(f"{ESPN}/{slug}/scoreboard?dates={y}&limit=1000", f"espn/{slug}-{y}.json", y < now.year - (now.month < 2))
            for e in (json.loads(b).get("events") or []) if b else []:
                if e["status"]["type"].get("completed") and e["id"] not in have and (since or e["date"][:10] >= (now - timedelta(days=10)).date().isoformat()):
                    jobs.append((slug, e["id"], e["date"]))
    jobs.sort(key=lambda j: j[2], reverse=True)
    say(len(jobs), "match pages to read")
    got = 0
    for i in range(0, len(jobs), 1000):                                          # saved as it goes
        with ThreadPoolExecutor(workers) as ex:
            rows = [r for r in ex.map(lambda j: page(j[0], j[1]), jobs[i:i + 1000]) if r]
        store(rows)
        got += len(rows)
        say(got, "read, back to", jobs[min(i + 999, len(jobs) - 1)][2][:10], flush=True)
    return got


# ------------------------------------------------------------------ what it means for the next match
class Pages(list):
    """The match pages ride along with the table; pandas copies what rides along, and these must not be copied."""
    def __deepcopy__(self, memo):
        return self


def records() -> list[dict]:
    out = []
    for p in sorted(PEOPLE.glob("*.json.gz")):
        out += json.loads(gzip.decompress(p.read_bytes()))["matches"]
    return Pages(sorted(out, key=lambda r: (r["date"], r["id"])))


def who_is(ids) -> dict:
    """Player numbers -> names"""
    out, want = {}, {str(i) for i in ids}
    for p in sorted(PEOPLE.glob("*.json.gz"), reverse=True):
        for k, v in json.loads(gzip.decompress(p.read_bytes()))["names"].items():
            if k in want and k not in out:
                out[k] = v
        if len(out) == len(want):
            break
    return {int(k): v for k, v in out.items()}


def enrich(m: pd.DataFrame) -> pd.DataFrame:
    """Lay the match pages alongside the table: the referee, first-half corners and bookings, late goals, who scored first.
    `rec` points each row at its page (-1: we have none)."""
    R, names = records(), json.loads((STORE / "names.json").read_text())
    at = {}
    for i, r in enumerate(R):
        d = datetime.fromisoformat(r["date"].replace("Z", "+00:00")).date().toordinal()
        h, a = names.get(r["h"]["team"], r["h"]["team"]), names.get(r["a"]["team"], r["a"]["team"])
        for k in (1, -1, 0):
            at[h, a, d + k] = i
    m = m.copy()
    m["rec"] = [at.get((h, a, d.toordinal()), -1) for h, a, d in zip(m.home, m.away, m.date)]
    cols = {k: np.full(len(m), np.nan) for k in ("k1h", "k1a", "b1h", "b1a", "lateh", "latea", "first", *[k + s for k in STYLE.values() for s in "ha"])}
    ref = m["ref"].tolist() if "ref" in m else [None] * len(m)
    for i, j in enumerate(m.rec):
        if j < 0:
            continue
        r = R[j]
        ref[i] = r["ref"] or ref[i]
        for s in "ha":
            for k, v in ((r.get("style") or {}).get(s) or {}).items():
                cols[k + s][i] = v
        g = r["goals"]
        if len(g) == m.hg.iat[i] + m.ag.iat[i]:
            cols["first"][i] = 0 if not g else 1 if g[0][2] == "h" else 2
            for s in "ha":
                cols["late" + s][i] = sum(x[2] == s and x[0] > 75 for x in g)
        for s in "ha":
            if any(any(x[3:]) for x in r["h"]["xi"] + r["a"]["xi"]) or r["cards"]:
                cols["b1" + s][i] = sum((x[2] == s) * (1 + x[4]) for x in r["cards"] if x[1] == 1)
            if r["corners"] is not None and len(r["corners"]) == m.ch.iat[i] + m.ca.iat[i]:      # only where they add up to the official count
                cols["k1" + s][i] = sum(x[1] == s and x[2] for x in r["corners"])
    for k, v in cols.items():
        m[k] = v
    m["ref"] = ref
    m.attrs["pages"] = R
    return m


FULL = 8                                          # numbers that say who is missing: keeper, defence, midfield, attack, goals, shots; do we know; is it certain


class Clubhouse:
    """Who plays for whom, as it stood before each match. A player matters by how often he started lately and by his share of
    the club's goals and shots. Expected to be missing: whoever has dropped out of the squad (the longer, the surer, as past
    absences have shown) or was just sent off. Certain: whoever isn't in the line-up once it is known."""

    def __init__(self):
        self.past = defaultdict(lambda: deque(maxlen=12))
        self.gone, self.seen = np.full(7, 1.), np.full(7, 2.)               # after n matches out of the squad, how often a regular was still out
        self.refs: dict = defaultdict(lambda: np.zeros(4))

    def regulars(self, club: str, day: int) -> dict:
        P = [x for x in self.past[club] if day - x[0] < 200]
        if len(P) < 4:
            return {}
        L, out = P[-10:], {}
        G = sum(v[2] for x in P for v in x[1].values()) or 1
        S = sum(v[3] for x in P for v in x[1].values()) or 1
        for _, who in L:
            for i, v in who.items():
                if v[1]:
                    o = out.setdefault(i, [0., "", 0., 0., 0, False])
                    o[0] += 1 / len(L)
                    o[1] = v[0] or o[1]
        for i, o in out.items():
            o[2], o[3] = (sum(x[1][i][k] for x in P if i in x[1]) / t for k, t in ((2, G), (3, S)))
            o[4] = next((n for n, x in enumerate(reversed(P)) if i in x[1]), len(P))
            o[5] = bool(i in P[-1][1] and P[-1][1][i][4])
        return out

    @staticmethod
    def weigh(reg: dict, out: dict, sure: bool) -> np.ndarray:
        v = np.zeros(FULL, "float32")
        if reg:
            for i, c in out.items():
                w, l, g, s = reg[i][:4]
                v["GDMF".index(l) if l else 2] += c * w / {"G": 1, "D": 4, "M": 4, "F": 2}.get(l, 4)
                v[4] += c * g; v[5] += c * s
            v[6], v[7] = 1, sure
        return v

    def expected(self, reg: dict, out=(), fit=()) -> dict:
        """{player: how surely he is missing}. `out` and `fit`: today's news, where someone publishes it."""
        rate = self.gone / self.seen
        r = {i: 1. if o[5] else float(rate[min(o[4], 6)]) for i, o in reg.items() if o[4] or o[5]}
        return {i: c for i, c in r.items() if i not in fit} | {i: 1. for i in out if i in reg}

    def absent(self, reg: dict, xi) -> dict:
        return {i: 1. for i in reg if i not in xi}

    def referee(self, name) -> np.ndarray:
        k = refkey(name)
        r = self.refs.get(k) if k else None
        return np.zeros(4, "float32") if r is None else np.array([*np.log((r[:3] + 10) / (r[3] + 10)), 1.], "float32")

    def note(self, club: str, day: int, side: dict) -> None:
        who = {x[0]: (x[1], True, x[3] + x[4], x[5], x[9]) for x in side["xi"]} | {x[0]: ("", False, x[3] + x[4], x[5], x[9]) for x in side["bench"]}
        self.past[club].append((day, who))


OFFICIAL = "https://fantasy.premierleague.com/api/bootstrap-static/"


def words(t: str) -> list[str]:
    t = unicodedata.normalize("NFKD", (t or "").replace("ø", "o").replace("Ø", "O").replace("ł", "l").replace("ß", "ss")).encode("ascii", "ignore").decode().lower()
    return [w for w in re.split(r"[^a-z]+", t) if len(w) > 1]


def news() -> list[dict]:
    """The Premier League's own list of who is injured, suspended, doubtful or fit, with its note. No other league publishes one
    for free; there the brain goes by the line-ups."""
    b = get(OFFICIAL)
    d = json.loads(b) if b else {"teams": [], "elements": []}
    team = {t["id"]: t["name"] for t in d["teams"]}
    return [{"club": team[e["team"]], "name": f"{e['first_name']} {e['second_name']}", "known": e["web_name"], "state": e["status"], "note": e.get("news") or ""} for e in d["elements"]]


def plain_note(note: str | None) -> str | None:
    """'Hamstring injury - Expected back 1 Feb' -> as it is, without any percentages"""
    return re.sub(r"\s*-?\s*\d+% chance of playing", "", note).strip() or None if note else None


def match_news(rows: list[dict], reg: dict, names: dict) -> tuple[dict, set]:
    """That list, for one club's regulars -> ({player: note} out, {player} fit)"""
    out, fit = {}, set()
    for i in reg:
        w = set(words(names.get(i, "")))
        whole = [r for r in rows if w and w <= set(words(r["name"] + " " + r["known"]))]
        best = whole or [r for r in rows if words(r["known"]) and set(words(r["known"])) <= w]
        if len(best) == 1:
            if best[0]["state"] in "isun":
                out[i] = best[0]["note"]
            elif best[0]["state"] == "a":
                fit.add(i)
    return out, fit


def refkey(name) -> str | None:
    if not isinstance(name, str) or not name.strip():
        return None
    t = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower().replace(".", " ").split()
    return f"{t[0][0]} {t[-1]}" if len(t) > 1 else None


def context(m: pd.DataFrame, count: np.ndarray, normal: np.ndarray) -> tuple[dict, Clubhouse]:
    """For every match, only from what came before it: who was expected to be missing, who really was, and what the referee is
    like. -> (arrays, the clubhouse as it stands now)"""
    n, C, R = len(m), Clubhouse(), m.attrs.get("pages") or []
    x = {"maybe": np.zeros((n, 2 * FULL), "float32"), "sure": np.zeros((n, 2 * FULL), "float32"), "ref": np.zeros((n, 4), "float32")}
    day, tot = np.array([d.toordinal() for d in m.date]), count.sum(2)
    H, A, rec, ref = m.home.tolist(), m.away.tolist(), m.rec.tolist() if "rec" in m else [-1] * n, m["ref"].tolist() if "ref" in m else [None] * n
    for i in range(n):
        x["ref"][i] = C.referee(ref[i])
        if rec[i] >= 0:
            r = R[rec[i]]
            for k, (club, s) in enumerate(((H[i], "h"), (A[i], "a"))):
                reg, xi = C.regulars(club, day[i]), {z[0] for z in r[s]["xi"]}
                squad = xi | {z[0] for z in r[s]["bench"]}
                x["maybe"][i, k * FULL:(k + 1) * FULL] = C.weigh(reg, C.expected(reg), False)
                x["sure"][i, k * FULL:(k + 1) * FULL] = C.weigh(reg, C.absent(reg, xi), True) if len(xi) == 11 else x["maybe"][i, k * FULL:(k + 1) * FULL]
                for p, o in reg.items():
                    if o[0] >= .5:
                        C.seen[min(o[4], 6)] += 1; C.gone[min(o[4], 6)] += p not in squad
                C.note(club, day[i], r[s])
        k = refkey(ref[i])
        if k and not np.isnan(tot[i, 1]):
            pens = len(R[rec[i]]["pens"]) if rec[i] >= 0 else .27
            C.refs[k] += [tot[i, 1] / normal[i, 1], tot[i, 4] / normal[i, 4] if tot[i, 4] == tot[i, 4] else 1, pens / .27, 1]
    return x, C


if __name__ == "__main__":
    fill(int(sys.argv[1]) if sys.argv[1:] else None)
    print(*TROUBLE[:10], sep="\n")
