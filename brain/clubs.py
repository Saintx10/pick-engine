"""THE CLUBS: who they are, not just what they scored.

    Wikipedia's season pages   every manager and every change of manager, with dates; each club's own article
    Wikidata                   when and where each club was founded, its ground and where on earth that is
    the match table itself     where each club stands before every match, and what it still has to play for

Read slowly, one page at a time, waiting whenever Wikipedia asks; pages of finished seasons are read once and kept.

    python -m brain.clubs          read what is new -> store/clubs/
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime

import numpy as np
import pandas as pd
from lxml import html

from .collect import RAW, STORE, TROUBLE
from .leagues import AMERICAS, TOP

CLUBS = STORE / "clubs"
SINCE = 2005
WHO = {"User-Agent": "pick-engine/1.0 (https://github.com/Saintx10/pick-engine)"}
span = lambda y: f"{y}–{(y + 1) % 100:02d}"
TITLE = {"E0": lambda y: f"{span(y)} Premier League", "SP1": lambda y: f"{span(y)} La Liga", "I1": lambda y: f"{span(y)} Serie A", "D1": lambda y: f"{span(y)} Bundesliga", "F1": lambda y: f"{span(y)} Ligue 1",
         "N1": lambda y: f"{span(y)} Eredivisie", "P1": lambda y: f"{span(y)} Primeira Liga", "E1": lambda y: f"{span(y)} " + ("EFL Championship" if y >= 2016 else "Football League Championship"),
         "B1": lambda y: f"{span(y)} " + ("Belgian First Division A" if 2016 <= y <= 2021 else "Belgian Pro League"), "T1": lambda y: f"{span(y)} Süper Lig", "SC0": lambda y: f"{span(y)} Scottish " + ("Premiership" if y >= 2013 else "Premier League"),
         "USA": lambda y: f"{y} Major League Soccer season", "BRA": lambda y: f"{y} Campeonato Brasileiro Série A",
         "ARG": lambda y: f"{y} Argentine Primera División" if y >= 2021 or y in (2014, 2015, 2016) and False else (f"{y} Argentine Primera División" if y in (2015, 2016) else f"{span(y)} Argentine Primera División"),
         "MEX": lambda y: f"{span(y)} Liga MX season"}


# ------------------------------------------------------------------ polite reading
def ask(url: str, tries: int = 12) -> dict | None:
    for _ in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=WHO | {"Accept": "application/json"}), timeout=90) as r:
                time.sleep(1.5)
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503):
                TROUBLE.append(f"{url[:120]}: {e}")
                return None
            time.sleep(int(e.headers.get("retry-after") or 30) + 2)
        except Exception as e:
            err = e
            time.sleep(10)
    TROUBLE.append(f"{url[:120]}: gave up")
    return None


def wiki(title: str, old: bool, days: int = 3) -> str:
    """A Wikipedia page, kept: for good if its season is over, for a few days if not"""
    p = RAW / "wiki" / (hashlib.md5(title.encode()).hexdigest() + ".html")
    if p.exists() and (old or time.time() - p.stat().st_mtime < days * 86400):
        return p.read_text()
    d = ask("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({"action": "parse", "page": title, "prop": "text", "format": "json", "redirects": 1, "formatversion": 2}))
    if d is None:
        return p.read_text() if p.exists() else ""
    t = (d.get("parse") or {}).get("text", "")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(t)
    return t


# ------------------------------------------------------------------ reading the tables
def tidy(cell) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\[[^\]]*\]", "", "".join(cell.itertext()))).strip(" *†‡\xa0")


def grid(t) -> list[list]:
    """A table with its merged cells filled in -> rows of cells"""
    rows, carry, heading = [], {}, False
    for tr in t.iter("tr"):
        row, c = [], 0
        cells = [x for x in tr if x.tag in ("td", "th")]
        if heading and any(x.tag == "td" for x in cells):
            carry = {}                                                           # a heading that claims to reach into the rows below is a slip
        heading = bool(cells) and all(x.tag == "th" for x in cells)
        while cells or c in carry:
            if c in carry:
                cell, left = carry.pop(c)
                if left > 1:
                    carry[c] = (cell, left - 1)
                row.append(cell); c += 1
                continue
            cell = cells.pop(0)
            n = lambda k: int((re.match(r"\d+", cell.get(k) or "1") or ["1"])[0]) or 1
            for _ in range(min(n("colspan"), 30)):
                if n("rowspan") > 1:
                    carry[c] = (cell, n("rowspan") - 1)
                row.append(cell); c += 1
        rows.append(row)
    return rows


def person(t: str) -> str:
    """'Leonardo Ponzio (caretaker) 13' -> 'Leonardo Ponzio'; '' where it isn't a name"""
    t = re.sub(r"\([^)]*\)", "", t)
    t = re.sub(r"[\d,]+$", "", t.strip()).strip()
    return "" if t.lower() in ("vacant", "tba", "tbd", "none", "pre-season", "–", "-", "") or re.search(r"\d", t) else t


def day(t: str) -> str | None:
    m = re.search(r"(\d{1,2})\s+([A-Z][a-z]+)\s+(\d{4})", t) or re.search(r"([A-Z][a-z]+)\s+(\d{1,2}),?\s+(\d{4})", t)
    if not m:
        return None
    try:
        return pd.to_datetime(m[0]).date().isoformat()
    except ValueError:
        return None


def season(text: str) -> dict:
    """One season page -> who managed whom, and every change"""
    out = {"teams": {}, "now": {}, "changes": [], "champions": []}
    if not text:
        return out
    doc = html.fromstring(text)
    for r in doc.xpath("//table[contains(@class,'infobox')]//tr"):                # who really won it, and which title that was for them
        c = [x for x in r if x.tag in ("th", "td")]
        if len(c) == 2 and tidy(c[0]).lower() in ("champions", "champion", "mls cup") and not out["champions"]:
            said = tidy(c[1])
            for a in c[1].iter("a"):
                u = urllib.parse.unquote((a.get("href") or "")[6:]).split("#")[0]
                if (a.get("href") or "").startswith("/wiki/") and not re.match(r"(File:|List_of|\d{4}|Apertura|Clausura)", u) and not re.search(r"title|shield", tidy(a), re.I):
                    out["champions"].append([u, max([int(n) for n in re.findall(r"(\d+)(?:st|nd|rd|th)", said)] or [0]) if said.lower().count("title") <= 2 and "clausura" not in said.lower() else 0])
    for t in doc.iter("table"):
        if "wikitable" not in (t.get("class") or ""):
            continue
        g = grid(t)
        if len(g) < 4:
            continue
        head = [tidy(x).lower() for x in g[0]]
        col = lambda *w: next((i for i, h in enumerate(head) if any(h == z or h.startswith(z) for z in w)), None)
        team = col("team", "club")
        if team is None:
            continue
        out_, in_ = col("outgoing"), col("incoming", "replaced by", "new manager", "new head coach", "replacement")
        man = col("manager", "head coach", "coach")
        left, came = col("date of vacancy", "date of departure", "vacancy"), col("date of appointment", "date hired", "appointed")
        for r in g[1:]:
            if len({id(x) for x in r}) < 2 or len(r) <= team or r[team].tag == "th" and tidy(r[team]).lower() in ("team", "club"):
                continue
            name = tidy(r[team])
            a = next((x for x in r[team].iter("a") if (x.get("href") or "").startswith("/wiki/") and ":" not in x.get("href")), None)
            if a is not None and name and len(name) < 60:
                out["teams"].setdefault(name, urllib.parse.unquote(a.get("href")[6:]).split("#")[0])
            v = lambda i: tidy(r[i]) if i is not None and i < len(r) else ""
            if out_ is not None and in_ is not None:
                if name not in out["teams"] and out["teams"]:                      # written short and without its link here
                    best = max(out["teams"], key=lambda z: near(z, name))
                    name = best if near(best, name) > .6 else name
                if person(v(in_)):
                    out["changes"].append([name, person(v(out_)), day(v(left)), person(v(in_)), day(v(came)), "caretaker" in v(in_).lower() or "interim" in v(in_).lower()])
            elif man is not None and out_ is None and len(g) >= 10 and col("player", "month", "position") is None and person(v(man)):
                out["now"].setdefault(name, person(v(man)))
    return out


def seasons(now: date) -> list[tuple]:
    out = []
    for code in TITLE:
        for y in range(now.year, SINCE - 1, -1):
            if y < 2010 and code not in [v[1] for v in TOP.values()]:
                continue
            if code in ("USA", "BRA", "ARG") or y < now.year or now.month >= 7:
                out.append((code, y, TITLE[code](y), y < now.year - 1 or y < now.year and now.month >= 3 and (code in ("USA", "BRA") or now.month >= 8)))
    return sorted(out, key=lambda z: -z[1])                                      # the newest first: they matter most


def refresh(m: pd.DataFrame) -> None:
    """The nightly part: this season's pages, and the facts of any club we meet for the first time"""
    read(say=lambda *z, **k: None)
    facts(link(m))


def read(now: date | None = None, say=print) -> dict:
    now = now or datetime.now().date()
    CLUBS.mkdir(parents=True, exist_ok=True)
    p = CLUBS / "seasons.json"
    held = json.loads(p.read_text()) if p.exists() else {}
    for code, y, title, old in seasons(now):
        k = f"{code} {y}"
        if old and k in held:
            continue
        s = season(wiki(title, old))
        if s["teams"] or k not in held:
            held[k] = s
        say(k, title, len(s["teams"]), "teams", len(s["now"]), "managers", len(s["changes"]), "changes", flush=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(held, ensure_ascii=False, separators=(",", ":")))
        tmp.replace(p)                                                            # never half-written
    return held


# ------------------------------------------------------------------ whose page is whose
def near(a: str, b: str) -> float:
    from difflib import SequenceMatcher
    from .markets import alike
    x, y = " ".join(words(a)), " ".join(words(b))
    return .6 * alike(a, b) + .4 * SequenceMatcher(None, x, y).ratio() + (x == y)


def words(t: str) -> list[str]:
    import unicodedata
    t = unicodedata.normalize("NFKD", t.replace("_", " ").replace("'", "").replace("’", "").replace("ø", "o").replace("ß", "ss").replace("ı", "i")).encode("ascii", "ignore").decode().lower()
    return [w for w in re.split(r"[^a-z0-9]+", t) if w and w not in ("fc", "sc", "cf", "afc", "ac", "club", "de", "football")]


def link(m: pd.DataFrame) -> dict:
    """Our name for each club -> its Wikipedia article. Twenty names against the same twenty clubs, season by season, so each
    can only take one; and the seasons must agree."""
    held, names = json.loads((CLUBS / "seasons.json").read_text()), json.loads((STORE / "names.json").read_text())
    also = defaultdict(set)
    for e, o in names.items():
        also[o].add(e)
    votes, every = defaultdict(lambda: defaultdict(float)), {}
    for k, s in held.items():
        code, y = k.split()
        ours = sorted(set(m[(m.comp == code) & (m.season == y)].home))
        pages = defaultdict(set)
        for n, a in s["teams"].items():
            pages[a].add(n)
        pair = sorted(((max(near(o2, w) for o2 in {o, *also[o]} for w in {a.replace("_", " "), *ws}), o, a) for o in ours for a, ws in pages.items()), reverse=True)
        done = set()
        for v, o, a in pair:
            if v > .6 and o not in done and a not in done:
                done |= {o, a}
                votes[o][a] += v
    for o, v in votes.items():                                                   # Wikipedia has moved some pages over the years: every address a club had
        for a in v:
            if a not in every or v[a] > votes[every[a]][a]:
                every[a] = o
    (CLUBS / "addresses.json").write_text(json.dumps(every, ensure_ascii=False, indent=0, sort_keys=True))
    return {o: max(v, key=v.get) for o, v in votes.items()}


def facts(articles: dict) -> dict:
    """Our name -> founded, ground, where on earth (Wikidata, through the club's own Wikipedia article)"""
    p = CLUBS / "facts.json"
    out = json.loads(p.read_text()) if p.exists() else {}
    todo, ids = sorted({a for o, a in articles.items() if out.get(o, {}).get("article") != a}), {}
    for i in range(0, len(todo), 40):
        d = ask("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({"action": "query", "prop": "pageprops", "ppprop": "wikibase_item", "titles": "|".join(todo[i:i + 40]), "redirects": 1, "format": "json", "formatversion": 2})) or {}
        q = d.get("query") or {}
        back = {}
        for z in (q.get("normalized") or []) + (q.get("redirects") or []):
            back.setdefault(z["to"], []).append(z["from"])
        for g in q.get("pages") or []:
            if w := (g.get("pageprops") or {}).get("wikibase_item"):
                names, new = {g["title"]}, True
                while new:
                    more = {f for n in names for f in back.get(n, [])} - names
                    names |= more; new = bool(more)
                for n in names:
                    ids[n.replace(" ", "_")] = w
    qs, info = sorted(set(ids.values())), {}
    for i in range(0, len(qs), 80):
        sparql = "SELECT ?c ?born ?g ?gLabel ?at ?cap ?cityLabel WHERE { VALUES ?c {" + " ".join("wd:" + q for q in qs[i:i + 80]) + """}
          OPTIONAL{?c wdt:P571 ?born} OPTIONAL{?c wdt:P115 ?g. OPTIONAL{?g wdt:P625 ?at} OPTIONAL{?g wdt:P1083 ?cap}} OPTIONAL{?c wdt:P159 ?city}
          SERVICE wikibase:label { bd:serviceParam wikibase:language "en,mul,es,pt,de,fr,it,nl,tr" } }"""
        d = ask("https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": sparql, "format": "json"})) or {}
        for b in (d.get("results") or {}).get("bindings") or []:
            v = {k: x["value"] for k, x in b.items()}
            r = info.setdefault(v["c"].rsplit("/", 1)[1], {})
            if v.get("born"):
                r["founded"] = min(r.get("founded", 9999), int(v["born"][:4]))
            r.setdefault("city", v.get("cityLabel"))
            z = re.match(r"Point\(([-\d.]+) ([-\d.]+)\)", v.get("at") or "")
            if z and ("at" not in r or float(v.get("cap") or 0) > r.get("holds", 0)):
                r |= {"ground": v.get("gLabel"), "at": [round(float(z[2]), 4), round(float(z[1]), 4)], "holds": int(float(v.get("cap") or 0))}
    for o, a in articles.items():
        if a in ids and ids[a] in info:
            out[o] = {"article": a, "item": ids[a], **info[ids[a]]}
    p.write_text(json.dumps(out, ensure_ascii=False, indent=0, sort_keys=True))
    return out


# ------------------------------------------------------------------ what it means for a match
def same(a: str, b: str) -> bool:
    """One man under two spellings"""
    x, y = words(a), words(b)
    return bool(x and y) and (x[-1] == y[-1] or set(x) <= set(y) or set(y) <= set(x))


class Benches:
    """Who manages each club, and since when"""

    def __init__(self):
        held = json.loads((CLUBS / "seasons.json").read_text()) if (CLUBS / "seasons.json").exists() else {}
        art = json.loads((CLUBS / "facts.json").read_text()) if (CLUBS / "facts.json").exists() else {}
        ours = {v["article"]: o for o, v in art.items()} | (json.loads((CLUBS / "addresses.json").read_text()) if (CLUBS / "addresses.json").exists() else {})
        self.came, self.seen, self.now, self.won = defaultdict(list), defaultdict(set), {}, defaultdict(list)
        for k in sorted(held, key=lambda z: int(z.split()[1])):
            s, y = held[k], int(k.split()[1])
            for n, a in s["teams"].items():
                if a in ours:
                    self.seen[ours[a]].add(y)
            for a, nth in s.get("champions") or []:
                if a in ours:
                    self.won[ours[a]].append((y, nth, k.split()[0]))
            for n, left, gone, who, came, cover in s["changes"]:
                o = ours.get(s["teams"].get(n))
                if not (o and who):
                    continue
                d = date.fromisoformat(came or gone).toordinal() if came or gone else date(y, 1 if k[:3] in ("USA", "BRA") else 7, 1).toordinal()
                if not (came or gone) and self.came[o]:                          # no date given: the rows run in order, so not before the one above
                    d = max(d, self.came[o][-1][0] + 1)
                if (d, who, cover) not in self.came[o]:
                    self.came[o].append((d, who, cover))
        self.came = {o: sorted(v, key=lambda z: z[0]) for o, v in self.came.items()}
        # Someone who arrived while a club was in a division we don't read shows up only in the next season's list of managers:
        # then he counts from the start of that season (his true first day is earlier).
        for k in sorted(held, key=lambda z: int(z.split()[1])):
            code, y = k.split()[0], int(k.split()[1])
            one = code in ("USA", "BRA") or code == "ARG" and y >= 2021
            start, end = date(y, 1 if one else 7, 1).toordinal(), date(y if one else y + 1, 12 if one else 6, 28).toordinal()
            for n, who in held[k]["now"].items():
                if not (o := ours.get(held[k]["teams"].get(n))):
                    continue
                self.now[o] = (y, who)
                past = self.came.setdefault(o, [])
                known = [z for z in past if z[0] <= end]
                there = [z for z in known if z[0] >= start - 60] + [z for z in known if z[0] < start - 60][-1:]      # in charge at some point of it
                if known and not any(same(z[1], who) for z in there):
                    if there[0][0] >= start - 60 and len(there) == len(known):
                        continue                                                 # he was there before our first record: nothing to add
                    past.append((max(start, known[-1][0] + 1), who, False)); past.sort(key=lambda z: z[0])

    def who(self, club: str, day: int) -> tuple | None:
        """(manager, days in the job, only standing in) on that day; the name is None where he has been there since before our records"""
        y = date.fromordinal(day).year
        if not self.seen[club] & {y - 1, y}:
            return None
        past = [z for z in self.came.get(club, []) if z[0] <= day]
        if past:
            return past[-1][1], day - past[-1][0], past[-1][2]
        first = min(self.seen[club])
        return None, day - date(first, 7, 1).toordinal(), False


def far(a, b) -> float:
    """Kilometres between two grounds"""
    (x1, y1), (x2, y2) = np.radians(a), np.radians(b)
    return 12742 * float(np.arcsin(np.sqrt(np.sin((x2 - x1) / 2) ** 2 + np.cos(x1) * np.cos(x2) * np.sin((y2 - y1) / 2) ** 2)))


class Table:
    """The league tables as they stood, built from the results themselves"""

    def __init__(self, m: pd.DataFrame):
        self.t, self.size, self.last = {}, {}, {}
        g = m[m.season.notna()].groupby(["comp", "season"])
        for k, x in g:
            self.size[k] = len(set(x.home) | set(x.away))
        n = g.size()
        self.games = {k: 2 * v / self.size[k] for k, v in n.items()}

    def total(self, comp, season) -> float:
        """How many matches a season has: as many as last time, or everyone twice"""
        prev = self.games.get((comp, str(int(season) - 1)))
        n = self.size.get((comp, season), 20)
        return max(prev or 0, 10) if prev and self.size.get((comp, str(int(season) - 1))) == n else 2 * (n - 1)

    def note(self, comp, season, h, a, hg, ag):
        t = self.t.setdefault((comp, season), {})
        for c, f, g in ((h, hg, ag), (a, ag, hg)):
            z = t.setdefault(c, [0, 0, 0, 0])
            z[0] += 3 if f > g else f == g; z[1] += f - g; z[2] += f; z[3] += 1
        self.last[comp] = season

    def stand(self, comp, season, club) -> np.ndarray:
        """[known, how far into the season, place (0 top, 1 bottom), how reachable the top is, how close the drop is]"""
        t = self.t.get((comp, season)) or {}
        if club not in t or t[club][3] < 3:
            return np.zeros(5, "float32")
        order = sorted(t, key=lambda c: (-t[c][0], -t[c][1], -t[c][2]))
        z, total = t[club], self.total(comp, season)
        left = 3 * max(total - z[3], 0) + 3
        top = t[order[0]][0] if order[0] != club else t[order[1]][0]
        drop = t[order[-3]][0] if club not in order[-3:] else t[order[-4]][0]
        return np.array([1, min(z[3] / total, 1), order.index(club) / (len(order) - 1), np.clip((z[0] - top) / left, -1.5, 1.5), np.clip((z[0] - drop) / left, -1.5, 1.5)], "float32")


SIZE = 2 * (5 + 3) + 3          # each side: the table and the manager; and the journey


def around(tab: Table, men: Benches, art: dict, comp, season, h, a, day: int) -> np.ndarray:
    """Everything around a match that is known before it"""
    v = []
    for c in (h, a):
        w = men.who(c, day)
        v += [tab.stand(comp, season, c) if isinstance(season, str) else np.zeros(5, "float32"), np.array([1, np.log1p(max(w[1], 0)) / 7, w[2]] if w else [0, 0, 0], "float32")]
    x, y = (art.get(h) or {}).get("at"), (art.get(a) or {}).get("at")
    km = far(x, y) if x and y else None
    v.append(np.array([1, np.log1p(km) / 7, km < 20] if km is not None else [0, 0, 0], "float32"))
    return np.concatenate(v)


def season_of(comp: str, d: date) -> str:
    return str(d.year if comp in ("USA", "BRA", "ARG", "SWE", "NOR", "FIN", "IRL") or d.month >= 7 else d.year - 1)


def context(m: pd.DataFrame) -> tuple[np.ndarray, tuple]:
    """For every match, from what came before it. -> (numbers, what is needed to do the same today)"""
    p = CLUBS / "facts.json"
    art = json.loads(p.read_text()) if p.exists() else {}
    if "season" not in m:
        m = m.assign(season=np.nan)
    tab, men, out = Table(m), Benches(), np.zeros((len(m), SIZE), "float32")
    row = list(zip(m.comp, m.season, m.home, m.away, m.hg, m.ag, [d.toordinal() for d in m.date]))
    done = 0
    for i, (c, s, h, a, hg, ag, d) in enumerate(row):
        while row[done][6] < d:                                                  # nothing from the same day is known yet
            q = row[done]
            if isinstance(q[1], str):
                tab.note(q[0], q[1], *q[2:6])
            done += 1
        out[i] = around(tab, men, art, c, s, h, a, d)
    for q in row[done:]:
        if isinstance(q[1], str):
            tab.note(q[0], q[1], *q[2:6])
    return out, (tab, men, art)


if __name__ == "__main__":
    read()
    print(*TROUBLE[:20], sep="\n", file=sys.stderr)
