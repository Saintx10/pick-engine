"""Wikipedia and Wikidata: what the world's editors know about every club the Machine meets,
read fresh every day. Facts only: nothing here is a calculation, and nothing here changes a pick.

    python -m machine.feeds.wiki update    every club: manager, squad, loans, ground, aliases (daily)
    python -m machine.feeds.wiki board     app/wiki.json: tonight's clubs and the last fortnight's changes

What it keeps (data/v1/wiki/):
    titles.json      the Machine's club name -> Wikidata id and Wikipedia titles (edit by hand to correct one)
    clubs.json       per club: manager (English page, home-language page, Wikidata), manager since,
                     first-team squad, players out on loan, ground, capacity, city, altitude, league,
                     every name the club goes by, and when each page was last edited
    changes.jsonl    one line per change seen: a new manager, a player in or out of the squad

The latest, but not the newest minute: a page edit counts only once it has stood for STOOD hours,
so a vandal's edit (usually reverted within minutes) never reaches the Machine.

Wikimedia asks automated readers to say who they are and to go slowly; this reads one request
a second, in batches of 50, and backs off when asked. No token: free and keyless.
"""
from __future__ import annotations

import glob
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "data" / "v1" / "wiki"
TITLES, CLUBS, CHANGES = DIR / "titles.json", DIR / "clubs.json", DIR / "changes.jsonl"
APP = ROOT / "app" / "wiki.json"
UA = "pick-engine/1.0 (https://github.com/Saintx10/pick-engine; football research, one request a second)"
STOOD = 3                 # hours an edit must have stood before the Machine believes it
PAUSE = 1.5               # seconds between requests (GitHub's machines share addresses with other bots)
NEW_PER_RUN = 150         # clubs looked up for the first time per run (the rest wait for tomorrow)
WD = "https://www.wikidata.org/w/api.php"

# the home-language Wikipedia for each country (Wikidata id of the country -> language code)
LANG = {"Q29": "es", "Q38": "it", "Q183": "de", "Q142": "fr", "Q45": "pt", "Q55": "nl", "Q43": "tr", "Q41": "el",
        "Q35": "da", "Q20": "no", "Q34": "sv", "Q155": "pt", "Q414": "es", "Q96": "es", "Q17": "ja", "Q31": "nl",
        "Q40": "de", "Q39": "de", "Q218": "ro", "Q33": "fi", "Q148": "zh", "Q27": "en", "Q30": "en", "Q16": "en",
        "Q21": "en", "Q22": "en", "Q145": "en", "Q25": "en"}
# the manager's line in each language's club infobox
MANAGER_FIELDS = {"en": ["manager", "head coach", "headcoach", "coach"], "es": ["entrenador", "director técnico"],
                  "it": ["allenatore"], "de": ["trainer", "cheftrainer"], "fr": ["entraîneur", "entraineur"],
                  "pt": ["treinador", "técnico"], "nl": ["trainer", "hoofdtrainer", "coach"],
                  "tr": ["teknik direktör", "teknikdirektör", "antrenör"], "el": ["προπονητής"], "da": ["træner", "cheftræner"],
                  "no": ["trener", "hovedtrener"], "sv": ["tränare", "huvudtränare"], "ja": ["監督"], "ro": ["antrenor"],
                  "fi": ["valmentaja", "päävalmentaja"], "zh": ["主教练", "主教練"]}
CLUB_WORDS = ("football club", "soccer club", "football team", "association football", "fußballverein", "club de fútbol",
              "sports club", "multi-sport", "multisport", "sport club", "sporting club", "soccer team")
NOT_A_CLUB = re.compile(r"player|footballer|stadium|arena|league|season|match|competition|manager|coach|"
                        r"basketball club|ice hockey|handball club|rugby|volleyball", re.I)
NOT_FIRST_TEAM = re.compile(r"women|femen|ladies|frauen|féminin|femminile|under-\d|u-?\d\d|youth|academy|reserve|"
                            r"\bb team\b|\bii\b|juvenil|primavera|jong|futsal", re.I)

FD_NAME: dict = {}        # the Machine's club name -> the match history's spelling (filled by our_clubs)
VACANT = re.compile(r"vacan|vacat|not filled|vakant|ledig|tba\b|tbd\b|to be (?:announced|determined)", re.I)
_token = None   # keyless (Admin hard rule: no keys)
_last = [0.0]
_spent = {"requests": 0, "refused": 0}


class Refused(Exception):
    """Wikimedia said no more for now."""


def _get(url: str, params: dict) -> dict:
    wait = PAUSE - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    # no maxlag: it protects servers from editing bots, and Wikidata counts its query service's lag in it
    # (23 minutes on 7 Dec), so a reader asking for it is refused for nothing
    q = urllib.parse.urlencode({**params, "format": "json", "formatversion": 2})
    headers = {"User-Agent": UA, "Accept-Encoding": "identity"}
    if _token:
        headers["Authorization"] = f"Bearer {_token}"
    why = None
    for attempt in range(5):
        _last[0] = time.time()
        _spent["requests"] += 1
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{url}?{q}", headers=headers), timeout=60) as r:
                body = json.loads(r.read())
                wait = int(r.headers.get("Retry-After") or 0)
            err = (body.get("error") or {}).get("code") or ""
            if err == "maxlag":
                why = f"maxlag: {(body.get('error') or {}).get('info', '')[:80]}"
                time.sleep(max(wait, 15))
                continue
            if err.startswith("mwoauth"):                  # the token was refused: carry on without it
                print("wiki: Wikimedia refused the token:", err, "- reading without it")
                headers.pop("Authorization", None)
                continue
            return body
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 503):
                _spent["refused"] += 1
                why = f"HTTP {exc.code}"
                time.sleep(min(int(exc.headers.get("Retry-After") or 0) or 30 * (attempt + 1), 180))
                continue
            raise
    raise Refused(f"{url} ({why})")


def _load(p: Path, default):
    try:
        return json.loads(p.read_text())
    except Exception:
        return default


# ------------------------------------------------------------------ which clubs, and which pages
def our_clubs(days: int = 60) -> dict:
    """Every club the Machine has studied in the last `days` days (its name -> competition)."""
    out = {}
    cut = (date.today() - timedelta(days=days)).isoformat()
    for f in sorted(glob.glob(str(ROOT / "data" / "dossiers" / "*.json"))):
        if Path(f).stem < cut:
            continue
        ds = _load(Path(f), [])
        for d in (ds if isinstance(ds, list) else ds.get("dossiers", [])):
            comp = d.get("competition")
            comp = comp.get("name") if isinstance(comp, dict) else comp
            for side in ("home", "away"):
                out[d[side]["name"]] = comp
                fd = d[side].get("fd_name")
                # only a name that really is this club (9 Dec 2026: old dossiers had Manchester United as
                # 'Minnesota United', Internazionale as Brazil's 'Internacional')
                from ..teams import _same_club, norm
                if fd and (_same_club(norm(d[side]["name"]), norm(fd)) or norm(fd) == norm(_alias(d[side]["name"]))):
                    FD_NAME[d[side]["name"]] = fd
    for f in sorted(glob.glob(str(ROOT / "data" / "v1" / "reader" / "fixtures-*.json")))[-3:]:
        for m in _load(Path(f), []):
            out.setdefault(m["home"], m.get("competition"))
            out.setdefault(m["away"], m.get("competition"))
    return out


def _clean_name(name: str) -> str:
    return re.sub(r"\b(FC|CF|SC|AC|AFC|FK|SK|IF|BK|CD|SD|UD|RC|SSC|AS|US)\b\.?", "", name).strip() or name


def _is_club(desc: str, label: str) -> bool:
    desc = (desc or "").lower()
    return any(w in desc for w in CLUB_WORDS) and not NOT_FIRST_TEAM.search(desc + " " + (label or "")) \
        and not NOT_A_CLUB.search(desc)


def resolve(name: str, competition: str | None = None) -> dict | None:
    """The club's Wikidata id. First Wikidata's own search (the first hit described as a football
    club that isn't a women's, youth or reserve side); then Wikipedia's full-text search for
    '<name> football club' (and the competition), which finds clubs whose short name is mostly a
    city or a word ('Braga', 'Bahia', 'Start')."""
    want = COMP_COUNTRY.get(competition or "")
    for q in dict.fromkeys([name, _clean_name(name)]):
        body = _get(WD, {"action": "wbsearchentities", "search": q, "language": "en", "type": "item", "limit": 30})
        hits = [h for h in body.get("search", []) if _is_club(h.get("description"), h.get("label"))][:6]
        if hits and want:                 # a league club comes from the league's country ('Braga' is also Bragantino)
            ents = _get(WD, {"action": "wbgetentities", "ids": "|".join(h["id"] for h in hits), "props": "claims"})
            hits = [h for h in hits if _val(_current(_claims((ents.get("entities") or {}).get(h["id"]) or {}, "P17")) or {})
                    in want]
        if hits:
            return {"qid": hits[0]["id"], "label": hits[0].get("label"), "found_by": q}
    for q in dict.fromkeys([f"{name} football club {competition or ''}".strip(), f"{name} football club"]):
        body = _get("https://en.wikipedia.org/w/api.php", {
            "action": "query", "generator": "search", "gsrsearch": q, "gsrlimit": 8, "gsrnamespace": 0,
            "prop": "pageprops|description", "ppprop": "wikibase_item"})
        hits = sorted((body.get("query") or {}).get("pages", []), key=lambda p: p.get("index", 99))
        for p in hits:
            qid = (p.get("pageprops") or {}).get("wikibase_item")
            if qid and _is_club(p.get("description"), p.get("title")) \
                    and _norm(_clean_name(name)).split()[0] in _norm(p.get("title", "")).split():
                return {"qid": qid, "label": p.get("title"), "found_by": f"wikipedia: {q}"}
    return None


# ------------------------------------------------------------------ Wikidata: the structured facts
def _claims(e: dict, prop: str) -> list[dict]:
    return [c for c in (e.get("claims") or {}).get(prop, []) if c.get("rank") != "deprecated"]


def _val(c: dict):
    v = ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value")
    if isinstance(v, dict) and "id" in v:
        return v["id"]
    if isinstance(v, dict) and "time" in v:
        return v["time"].lstrip("+")[:10]
    if isinstance(v, dict) and "amount" in v:
        return float(v["amount"])
    if isinstance(v, dict) and "latitude" in v:
        return [v["latitude"], v["longitude"]]
    return v


def _qual(c: dict, prop: str):
    for q in (c.get("qualifiers") or {}).get(prop, []):
        v = (q.get("datavalue") or {}).get("value")
        if isinstance(v, dict) and "time" in v:
            return v["time"].lstrip("+")[:10]
    return None


def _full_date(s: str | None) -> date | None:
    """A Wikidata start date as a day, or None when Wikidata only knows the year or month
    (it writes those as 2026-00-00 or 2026-05-00, which no calendar has)."""
    try:
        return date.fromisoformat(s) if s else None
    except ValueError:
        return None


def _current(cs: list[dict]) -> dict | None:
    """The claim that holds today: no end date, the preferred one first, the latest start first."""
    live = [c for c in cs if not _qual(c, "P582")]
    live.sort(key=lambda c: (c.get("rank") == "preferred", _qual(c, "P580") or ""), reverse=True)
    return live[0] if live else None


def entities(ids: list[str], props: str = "claims|sitelinks|aliases|labels") -> dict:
    out = {}
    for i in range(0, len(ids), 50):
        body = _get(WD, {"action": "wbgetentities", "ids": "|".join(ids[i:i + 50]), "props": props})
        out.update(body.get("entities") or {})
    return out


def labels(ids: list[str]) -> dict:
    ents = entities(sorted(set(i for i in ids if i)), props="labels")
    return {k: ((v.get("labels") or {}).get("en") or next(iter((v.get("labels") or {}).values()), {})).get("value")
            for k, v in ents.items()}


# ------------------------------------------------------------------ Wikipedia: the pages
def _strip(s: str) -> str:
    s = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>|<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\{\{(?:nowrap|nobr|small)\|([^{}]*)\}\}", r"\1", s, flags=re.I)
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"<br\s*/?>|\{\{\s*(?:plainlist|ubl|unbulleted list)\s*\|", " / ", s, flags=re.I)
    s = re.sub(r"<[^>]+>|'''?", "", s)
    return re.sub(r"\s+", " ", s).strip(" ,;")


def infobox(text: str, field: str) -> str | None:
    m = re.search(r"^[ \t]*\|[ \t]*" + re.escape(field) + r"[ \t]*=[ \t]*(.*)$", text, re.I | re.M)
    if not m:
        return None
    v = _strip(m.group(1))
    return v or None


def squad(text: str) -> dict:
    """First-team squad and players out on loan, from the squad templates on the page."""
    first, loan = [], []
    heads = [(m.start(), m.group(1).lower()) for m in re.finditer(r"^=+\s*(.*?)\s*=+\s*$", text, re.M)]
    tpl = re.compile(r"\{\{\s*(?:fs player|football squad player|fs2 player|nat fs player|nat fs g player)\s*\|"
                     r"((?:[^{}]|\{\{[^{}]*\}\})*)\}\}", re.I)
    squad_head = None            # the first team is the first section listing players; later ones are B teams
    for m in tpl.finditer(text):
        head = next((h for pos, h in reversed(heads) if pos < m.start()), "")
        if NOT_FIRST_TEAM.search(head) or "former" in head or "retired" in head or "notable" in head:
            continue
        if "loan" not in head:
            squad_head = head if squad_head is None else squad_head
            if head != squad_head:
                continue
        body = re.sub(r"\[\[([^\]|]*)\|([^\]]*)\]\]", r"[[\2]]", m.group(1))     # a link's own pipe isn't a field
        f = {}
        for part in body.split("|"):
            k, _, v = part.partition("=")
            if _:
                f[k.strip().lower()] = _strip(v)
        name = f.get("name")
        if not name:
            continue
        p = {"name": name, "pos": f.get("pos"), "no": f.get("no"), "nat": f.get("nat")}
        if f.get("other"):
            p["note"] = f["other"]
        (loan if "loan" in head else first).append(p)
    return {"first_team": first, "on_loan": loan}


def pages(lang: str, titles: list[str]) -> dict:
    """{title: {"text", "edited"}}: each page as it stood STOOD hours ago at the latest."""
    api = f"https://{lang}.wikipedia.org/w/api.php"
    out, recent = {}, []
    cut = datetime.now(timezone.utc) - timedelta(hours=STOOD)
    for i in range(0, len(titles), 50):
        body = _get(api, {"action": "query", "prop": "revisions", "rvprop": "content|timestamp", "rvslots": "main",
                          "titles": "|".join(titles[i:i + 50]), "redirects": 1})
        back = {r["to"]: r["from"] for r in (body.get("query") or {}).get("redirects", [])}
        for p in (body.get("query") or {}).get("pages", []):
            if p.get("missing") or not p.get("revisions"):
                continue
            title = back.get(p["title"], p["title"])
            rev = p["revisions"][0]
            if datetime.fromisoformat(rev["timestamp"].replace("Z", "+00:00")) > cut:
                recent.append((title, p["title"]))
            else:
                out[title] = {"text": rev["slots"]["main"]["content"], "edited": rev["timestamp"]}
    for title, real in recent:                       # edited in the last few hours: the version before it
        body = _get(api, {"action": "query", "prop": "revisions", "rvprop": "content|timestamp", "rvslots": "main",
                          "titles": real, "rvlimit": 1, "rvdir": "older",
                          "rvstart": cut.strftime("%Y-%m-%dT%H:%M:%SZ")})
        for p in (body.get("query") or {}).get("pages", []):
            if p.get("revisions"):
                rev = p["revisions"][0]
                out[title] = {"text": rev["slots"]["main"]["content"], "edited": rev["timestamp"], "newer_edit_waiting": True}
    return out


# ------------------------------------------------------------------ the daily read
def whoami() -> str | None:
    """With a token: the Wikimedia account it reads as (None when it reads anonymously)."""
    if not _token:
        return None
    try:
        u = (_get("https://meta.wikimedia.org/w/api.php", {"action": "query", "meta": "userinfo"}).get("query") or {}).get("userinfo") or {}
        return None if u.get("anon") is not None else u.get("name")
    except Exception:
        return None


def update(only: set | None = None) -> dict:
    """Read every club studied lately; with `only`, just those clubs (the daytime watch on today's clubs)."""
    DIR.mkdir(parents=True, exist_ok=True)
    print("wiki: reading as", whoami() or "anonymous")
    titles, old = _load(TITLES, {}), _load(CLUBS, {})
    clubs = our_clubs()
    if only is not None:
        clubs = {c: v for c, v in clubs.items() if c in only}
    today_ = date.today().isoformat()
    retry = (date.today() - timedelta(days=2)).isoformat()
    new = [c for c in clubs if c not in titles or (not titles[c].get("qid") and titles[c].get("tried", "") < retry)]
    new = new[:NEW_PER_RUN]
    try:
        for c in new:
            titles[c] = resolve(c, clubs.get(c)) or {"qid": None, "tried": today_}
    except Refused as exc:
        print("wiki: Wikidata refused the look-ups; the rest wait for tomorrow:", exc)
    TITLES.write_text(json.dumps(titles, indent=1, ensure_ascii=False, sort_keys=True))
    known = {c: t for c, t in titles.items() if t.get("qid") and c in clubs}
    if not known:
        return {"ok": False, "clubs": 0, **_spent}
    try:
        ents = entities(sorted({t["qid"] for t in known.values()}))
    except Refused as exc:              # Wikimedia said no for now: yesterday's facts stand, the light goes yellow
        print("wiki: Wikidata refused; yesterday's facts stand:", exc)
        return {"ok": False, "refused_today": True, "clubs": len(clubs), "found": len(known), "read": 0, "changes": 0, **_spent}
    # the venues (where, how big, how high) and every name that needs a label
    venue_ids = {q: _val(_current(_claims(e, "P115")) or {}) for q, e in ents.items() if _current(_claims(e, "P115"))}
    try:
        venues = entities(sorted(set(v for v in venue_ids.values() if v)), props="claims|labels") if venue_ids else {}
    except Refused:
        venues = {}
    need = []
    for e in ents.values():
        for p in ("P286", "P118", "P17"):
            c = _current(_claims(e, p))
            if c:
                need.append(_val(c))
    for v in venues.values():
        c = _current(_claims(v, "P131"))
        if c:
            need.append(_val(c))
    try:
        names = labels(need)
    except Refused:
        names = {}
    # the pages: English, then each club's home language
    by_lang = {}
    for club, t in known.items():
        e = ents.get(t["qid"]) or {}
        links = e.get("sitelinks") or {}
        country = _val(_current(_claims(e, "P17")) or {})
        lang = LANG.get(country)
        t["en"] = (links.get("enwiki") or {}).get("title")
        t["home"] = (lang, (links.get(f"{lang}wiki") or {}).get("title")) if lang and lang != "en" else None
        if t["en"]:
            by_lang.setdefault("en", []).append(t["en"])
        if t["home"] and t["home"][1]:
            by_lang.setdefault(t["home"][0], []).append(t["home"][1])
    text = {}
    for lang, ts in by_lang.items():
        try:
            text[lang] = pages(lang, sorted(set(ts)))
        except Refused:
            print(f"wiki: {lang}.wikipedia refused; its pages wait for tomorrow")
            text[lang] = {}
    seasons = {}
    for club, t in known.items():
        if t.get("en"):
            country = _val(_current(_claims(ents.get(t["qid"]) or {}, "P17")) or {})
            seasons[club] = f"{season_now(country)} {t['en']} season"
    try:
        text["season"] = pages("en", sorted(set(seasons.values()))) if seasons else {}
    except Refused:
        print("wiki: the season pages wait for tomorrow")
        text["season"] = {}
    today = date.today().isoformat()
    now = datetime.now(timezone.utc).isoformat(timespec="minutes")
    book, changes = {}, []
    for club, t in known.items():
        e = ents.get(t["qid"]) or {}
        en = text.get("en", {}).get(t.get("en") or "")
        home = text.get((t.get("home") or [None])[0] or "", {}).get((t.get("home") or [None, None])[1] or "")
        coach_c = _current(_claims(e, "P286"))
        wd_manager = names.get(_val(coach_c)) if coach_c else None
        en_manager = next((infobox(en["text"], f) for f in MANAGER_FIELDS["en"] if en and infobox(en["text"], f)), None)
        home_manager = None
        if home:
            lang = t["home"][0]
            home_manager = next((infobox(home["text"], f) for f in MANAGER_FIELDS.get(lang, []) if infobox(home["text"], f)), None)
        # the latest word: the page edited most recently wins; Wikidata when neither page says
        sp = text["season"].get(seasons.get(club) or "")
        season_manager = next((infobox(sp["text"], f) for f in ("manager", "head coach", "headcoach", "coach")
                               if sp and infobox(sp["text"], f)), None)
        said = [(p["edited"], m, src) for p, m, src in ((en, en_manager, "en"), (home, home_manager, (t.get("home") or [""])[0]),
                                                         (sp, season_manager, "season page"))
                if p and m and (VACANT.search(m) or _person(m, last=src == "season page"))]
        latest = max(said) if said else None              # the page edited most recently has the latest word
        vacant = bool(latest and VACANT.search(latest[1]))
        manager = _person(latest[1], last=latest[2] == "season page") if latest else _person(wd_manager)
        sq = squad(en["text"]) if en else {"first_team": [], "on_loan": []}
        if not sq["first_team"] and home:
            sq = squad(home["text"])
        vid = venue_ids.get(t["qid"])
        v = venues.get(vid) or {}
        city = _val(_current(_claims(v, "P131")) or {}) if v else None
        rec = {
            "wikidata": t["qid"], "en_page": t.get("en"), "home_page": t.get("home"), "fd_name": FD_NAME.get(club),
            "manager": manager, "manager_post_vacant": vacant,
            "manager_by": {"en": en_manager, "home": home_manager, "season page": season_manager, "wikidata": wd_manager},
            "manager_since": _qual(coach_c, "P580") if coach_c and wd_manager and manager and
                             wd_manager.split()[-1].lower() in manager.lower() else None,
            "squad": sq["first_team"], "on_loan": sq["on_loan"],
            "ground": ((v.get("labels") or {}).get("en") or {}).get("value") if v else
                      (infobox(en["text"], "ground") if en else None),
            "capacity": _val(_current(_claims(v, "P1083")) or {}) if v else None,
            "city": names.get(city), "coords": _val(_current(_claims(v, "P625")) or {}) if v else None,
            "altitude_m": _val(_current(_claims(v, "P2044")) or {}) if v else None,
            "league": names.get(_val(_current(_claims(e, "P118")) or {})),
            "names": sorted({a["value"] for lang in ("en", (t.get("home") or ["en"])[0]) for a in (e.get("aliases") or {}).get(lang, [])}
                            | {((e.get("labels") or {}).get("en") or {}).get("value") or club}),
            "history": history(e, en, sp, seasons.get(club)),
            "edited": {"en": en and en["edited"], "home": home and home["edited"], "season": sp and sp["edited"]},
            "read": now,
        }
        if not (en or home):                       # nothing could be read today: keep yesterday's
            if club in old:
                book[club] = old[club]
            continue
        book[club] = rec
        was = old.get(club)
        if was and was.get("wikidata") == rec["wikidata"]:    # the same club as before (not a corrected match)
            if was.get("manager") and rec["manager"] and not same_person(_person(was["manager"]), rec["manager"]):
                changes.append({"day": today, "at": now, "club": club, "what": "manager", "from": was["manager"], "to": rec["manager"]})
            if was.get("squad") and rec["squad"]:
                a, b = {_norm(p["name"]) for p in was["squad"]}, {_norm(p["name"]) for p in rec["squad"]}
                for p in rec["squad"]:
                    if _norm(p["name"]) not in a:
                        changes.append({"day": today, "club": club, "what": "joined the squad", "player": p["name"]})
                for p in was["squad"]:
                    if _norm(p["name"]) not in b:
                        changes.append({"day": today, "club": club, "what": "left the squad", "player": p["name"]})
    for c in old:
        book.setdefault(c, old[c])                 # clubs not studied lately stay as they were last read
    CLUBS.write_text(json.dumps(book, indent=1, ensure_ascii=False, sort_keys=True))
    TITLES.write_text(json.dumps(titles, indent=1, ensure_ascii=False, sort_keys=True))
    if changes:
        with CHANGES.open("a") as fh:
            for c in changes:
                fh.write(json.dumps(c, ensure_ascii=False) + "\n")
    read = sum(1 for c in known if book.get(c, {}).get("read") == now)
    return {"ok": read > 0, "clubs": len(clubs), "found": len(known), "read": read, "changes": len(changes),
            "unfound": sorted(c for c in clubs if c in titles and not titles[c].get("qid")), **_spent}


_UK = {"Q145", "Q21", "Q22", "Q25"}
COMP_COUNTRY = {**{c: _UK for c in ("Premier League", "Championship", "League One", "League Two", "National League",
                                    "Scottish Premiership", "Scottish Championship", "FA Cup", "EFL Cup")},
                **{c: {"Q29"} for c in ("La Liga", "Segunda Division", "Copa del Rey")},
                **{c: {"Q38"} for c in ("Serie A", "Serie B", "Coppa Italia")},
                **{c: {"Q183"} for c in ("Bundesliga", "2. Bundesliga", "DFB-Pokal")},
                **{c: {"Q142"} for c in ("Ligue 1", "Ligue 2", "Coupe de France")},
                **{c: {"Q55"} for c in ("Eredivisie", "KNVB Beker")},
                "Primeira Liga": {"Q45"}, "Super Lig": {"Q43"}, "Greek Super League": {"Q41"},
                "Danish Superliga": {"Q35"}, "Eliteserien": {"Q20"}, "Allsvenskan": {"Q34"},
                "Swiss Super League": {"Q39"}, "Belgian Pro League": {"Q31"}, "Austrian Bundesliga": {"Q40"},
                "MLS": {"Q30", "Q16"}, "Brasileirao Serie A": {"Q155"}, "Liga Profesional Argentina": {"Q414"},
                "Liga MX": {"Q96"}, "J1 League": {"Q17"}, "Liga I": {"Q218"}}
CALENDAR = {"Q155", "Q414", "Q30", "Q17", "Q20", "Q34", "Q33", "Q27", "Q148", "Q96"}   # leagues played Jan-Dec


def season_now(country: str | None, today: date | None = None) -> str:
    """'2026-27' for August-to-May leagues (from July), '2026' for calendar-year leagues."""
    t = today or date.today()
    if country in CALENDAR:
        return str(t.year)
    y = t.year if t.month >= 7 else t.year - 1
    return f"{y}\u2013{(y + 1) % 100:02d}"


def history(e: dict, en: dict | None, season: dict | None, season_title: str | None) -> dict:
    """Short and current: founded, how last season ended (promoted? relegated?), managers in two
    years, and this season so far from its own Wikipedia page."""
    h = {}
    founded = _val(_current(_claims(e, "P571")) or {}) if e else None
    if founded:
        h["founded"] = str(founded)[:4]
    if en:
        last, pos = infobox(en["text"], "season"), infobox(en["text"], "position")
        if pos:
            h["last_season"] = {"season": last, "finish": pos}
            low = pos.lower()
            h["last_season"]["moved"] = "promoted" if "promot" in low else "relegated" if "relegat" in low else None
    cut = (date.today() - timedelta(days=730)).isoformat()
    starts = [_qual(c, "P580") for c in _claims(e or {}, "P286")]
    h["managers_in_two_years"] = sum(1 for d in starts if d and d >= cut)
    if season:
        t = season["text"]
        h["this_season"] = {"page": season_title, "edited": season["edited"],
                            "league": infobox(t, "league"),
                            "position": infobox(t, "league result") or infobox(t, "league_result"),
                            "top_scorer": infobox(t, "league topscorer") or infobox(t, "season topscorer")
                            or infobox(t, "top goalscorer")}
    return h


def _person(s: str | None, last: bool = False) -> str | None:
    """A manager's name as a page gives it, without '(caretaker)' and the like; None for a vacant post,
    for anything that isn't a plausible name, and for a name not written in Latin letters (a Japanese or
    Greek page's spelling of the same man would look like a new manager). `last`: a season page lists
    the season's managers in order, so today's is the last."""
    if not s or VACANT.search(s):
        return None
    if last and re.search(r"\((?:[^()]*\buntil\b[^()]*|[^()]*\d{4}\s*[-\u2013]\s*\d{1,2}\s+\w+\s+\d{4}[^()]*)\)\s*/?\s*$", s, re.I):
        return None                       # the season page's last name has an end date: he has left
    s = re.sub(r"\s*\(.*?\)|\s*\[.*?\]|[{}|=]", " ", s).strip(" ,;/")
    parts = [x.strip() for x in re.split(r"\s*(?:/|;|,| and | & )\s*", s) if x.strip()]
    if not parts:
        return None
    s = parts[-1] if last else parts[0]
    if not (2 <= len(s) <= 40 and 1 <= len(s.split()) <= 4 and not re.search(r"\d", s)):
        return None
    if len(_norm(s).replace(" ", "")) < 0.8 * len(re.sub(r"[\s.'-]", "", s)):
        return None                       # not Latin letters
    return s


def same_person(a: str | None, b: str | None) -> bool:
    """Two spellings of one manager ('Iñigo Pérez' and 'Inigo Perez', 'Míchel' and 'Michel')."""
    a, b = _norm(a or ""), _norm(b or "")
    if not a or not b:
        return False
    if a == b:
        return True
    ta, tb = a.split(), b.split()
    if len(ta) >= 2 and len(tb) >= 2 and (set(ta) <= set(tb) or set(tb) <= set(ta)):
        return True
    if ta[-1] != tb[-1]:
        return False
    return len(ta) == 1 or len(tb) == 1 or ta[0][0] == tb[0][0]     # Simone and Filippo Inzaghi are two men


def _alias(name: str) -> str:
    from ..teams import ALIASES, norm
    return ALIASES.get(norm(name), name)


def history_name(club: str) -> str | None:
    """The club as the match history spells it, by the careful matcher (machine/teams.match, strict)."""
    from ..blackbox.live import history
    from ..teams import match
    if not _HIST:
        h = history()
        _HIST.extend(sorted(set(h["home"]) | set(h["away"])))
    return match(club, _HIST, strict=True)


_HIST: list = []


def vacant_now() -> list:
    """Clubs (history spelling) whose manager's post Wikipedia reads as vacant today."""
    out = []
    for club, v in _load(CLUBS, {}).items():
        m = v.get("manager")
        if v.get("manager_post_vacant") or (isinstance(m, str) and m.strip().lower() in
                                            {"vago", "vacant", "vacante", "vakant", "vacance"}):
            out.append(v.get("fd_name") or history_name(club) or club)
    return out


def managers_read_today() -> int:
    """How many clubs' managers Wikipedia gave in the last day (the "managers" light on the feed board)."""
    cut = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    return sum(1 for v in _load(CLUBS, {}).values() if v.get("manager") and (v.get("read") or "") >= cut)


def managers_now(days: int = 3) -> dict:
    """club (as the match history spells it) -> today's manager by Wikipedia, read in the last few days."""
    cut = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    return {(v.get("fd_name") or history_name(c) or c): v["manager"] for c, v in _load(CLUBS, {}).items()
            if v.get("manager") and str(v["manager"]).strip().lower() not in {"vago", "vacant", "vacante", "vakant", "vacance"}
            and (v.get("read") or "") >= cut}


def _norm(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", "", s).strip()


# ------------------------------------------------------------------ for the app
def board(day: str | None = None) -> dict:
    """app/wiki.json: tonight's clubs as Wikipedia knows them, and the last fortnight's changes."""
    from zoneinfo import ZoneInfo
    day = day or datetime.now(ZoneInfo("Africa/Lagos")).date().isoformat()
    book = _load(CLUBS, {})
    picks = _load(ROOT / "data" / "picks" / f"{day}.json", {}).get("fixtures") or []
    if not picks:
        picks = [{"home": m["home"], "away": m["away"], "kickoff": m["kickoff"], "competition": m.get("competition")}
                 for m in _load(DIR.parent / "reader" / f"fixtures-{day}.json", [])]
    since = (date.fromisoformat(day) - timedelta(days=14)).isoformat()
    recent = []
    if CHANGES.exists():
        for line in CHANGES.read_text().splitlines():
            try:
                c = json.loads(line)
            except Exception:
                continue
            if c.get("day", "") >= since:
                recent.append(c)

    def side(club):
        b = book.get(club) or {}
        ch = [c for c in recent if c["club"] == club]
        return {"club": club, "manager": b.get("manager"), "manager_since": b.get("manager_since"),
                "vacant": b.get("manager_post_vacant"),
                "squad_size": len(b.get("squad") or []), "on_loan": len(b.get("on_loan") or []),
                "ground": b.get("ground"), "capacity": b.get("capacity"), "city": b.get("city"),
                "altitude_m": b.get("altitude_m"), "page": b.get("en_page"), "changes": ch}

    matches = []
    for r in picks:
        h, a = side(r["home"]), side(r["away"])
        facts = []
        for s in (h, a):
            since = _full_date(s["manager_since"])
            if since and (date.fromisoformat(day) - since).days <= 60:
                facts.append(f"{s['club']}: new manager, {s['manager']} (since {s['manager_since']})")
            for c in s["changes"]:
                facts.append(f"{s['club']}: " + (f"manager {c['from']} to {c['to']}" if c["what"] == "manager"
                                                 else f"{c['player']} {c['what']}"))
        for s_ in (h, a):
            hist_ = (book.get(s_["club"]) or {}).get("history") or {}
            moved = (hist_.get("last_season") or {}).get("moved")
            if moved:
                facts.append(f"{s_['club']}: {moved} last season")
            ts = hist_.get("this_season") or {}
            if ts.get("position"):
                facts.append(f"{s_['club']}: {ts['position']} so far ({ts.get('league') or 'league'})"
                             + (f", top scorer {ts['top_scorer']}" if ts.get("top_scorer") else ""))
            if (hist_.get("managers_in_two_years") or 0) >= 3:
                facts.append(f"{s_['club']}: {hist_['managers_in_two_years']} managers in two years")
            if s_.get("vacant"):
                facts.append(f"{s_['club']}: the manager's post is vacant")
        if h.get("city") and h["city"] == a.get("city"):
            facts.append(f"Same city ({h['city']}): a local derby")
        if h.get("altitude_m") and h["altitude_m"] >= 1500:
            facts.append(f"Played at {int(h['altitude_m']):,} m above sea level")
        matches.append({"home": h, "away": a, "kickoff": r.get("kickoff"), "facts": facts})
    doc = {"date": day, "generated_at": datetime.now(timezone.utc).isoformat(timespec="minutes"),
           "matches": matches, "changes": sorted(recent, key=lambda c: c["day"], reverse=True)[:60],
           "clubs_known": len(book)}
    APP.write_text(json.dumps(doc, indent=1, ensure_ascii=False))
    return doc


if __name__ == "__main__":
    if sys.argv[1:2] == ["update"]:
        from .__main__ import record
        try:
            r = update()
            record("wiki", r["ok"], ("Wikimedia refused today's reading; yesterday's facts stand" if r.get("refused_today") else
                                     f"{r.get('read', 0)} of {r.get('clubs', 0)} clubs read; {r.get('changes', 0)} changes")
                   + (f"; {len(r['unfound'])} clubs not found" if r.get("unfound") else ""),
                   date.today().isoformat() if r["ok"] else None)
            if r["ok"] and not r.get("refused_today"):    # managers come from here since 19 Dec (feeds/people.coaches retired)
                n = managers_read_today()
                record("managers", n > 0, f"{n} clubs' managers read from Wikipedia", date.today().isoformat() if n else None)
            print(json.dumps(r, ensure_ascii=False)[:3000])
        except Exception as exc:
            record("wiki", False, f"failed: {repr(exc)[:100]}")
            raise
        board()
    elif sys.argv[1:2] == ["board"]:
        print(json.dumps(board(sys.argv[2] if len(sys.argv) > 2 else None), ensure_ascii=False)[:2000])
