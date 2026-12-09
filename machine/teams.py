"""Match API-Football team names to football-data.co.uk names."""
from __future__ import annotations

import difflib
import re
import unicodedata

ALIASES = {
    "manchester united": "man united", "manchester city": "man city",
    "newcastle": "newcastle", "nottingham forest": "nott'm forest",
    "wolves": "wolves", "wolverhampton wanderers": "wolves",
    "tottenham": "tottenham", "brighton": "brighton", "west ham": "west ham",
    "sheffield utd": "sheffield united", "leeds": "leeds",
    "atletico madrid": "ath madrid", "athletic club": "ath bilbao",
    "real betis": "betis", "celta vigo": "celta", "rayo vallecano": "vallecano",
    "real sociedad": "sociedad", "deportivo alaves": "alaves", "alaves": "alaves",
    "espanyol": "espanol", "real oviedo": "oviedo", "elche": "elche",
    "inter": "inter", "internazionale": "inter", "fc internazionale milano": "inter", "inter milan": "inter",
    "botafogo": "botafogo rj", "flamengo": "flamengo rj", "bsc young boys": "young boys", "rb salzburg": "salzburg",
    "nec nijmegen": "nijmegen", "pec zwolle": "zwolle", "rkc waalwijk": "waalwijk", "ado den haag": "den haag",
    "union st. gilloise": "st. gilloise", "union saint gilloise": "st. gilloise", "royale union saint gilloise": "st. gilloise",
    "1. fc magdeburg": "magdeburg", "dynamo dresden": "dresden", "eintracht braunschweig": "braunschweig",
    "energie cottbus": "cottbus", "scr altach": "altach", "jagiellonia": "jagiellonia bialystok",
    "sarpsborg fk": "sarpsborg 08", "sarpsborg 08 ff": "sarpsborg 08", "ik start": "start",
    "academico de viseu": "academico viseu", "fagiano okayama": "okayama", "jef united ichihara chiba": "chiba",
    "racing santander": "santander", "real racing club": "santander", "sc paderborn 07": "paderborn",
    "sv darmstadt 98": "darmstadt", "standard liege": "standard", "club brugge kv": "club brugge",
    "viborg ff": "viborg", "lyngby boldklub": "lyngby", "odense boldklub": "odense", "mjallby aif": "mjallby",
    "hammarby ff": "hammarby",
    "west bromwich albion": "west brom", "queens park rangers": "qpr", "sheffield wednesday": "sheffield weds",
    "brighton & hove albion": "brighton", "brighton and hove albion": "brighton", "afc bournemouth": "bournemouth",
    "tokyo verdy 1969": "verdy", "tokyo verdy": "verdy", "ac milan": "milan",
    "sporting cp": "sp lisbon", "sporting lisbon": "sp lisbon", "sporting braga": "sp braga", "sc braga": "sp braga",
    "braga": "sp braga", "olympiacos": "olympiakos", "olympiacos piraeus": "olympiakos", "olympiakos piraeus": "olympiakos",
    "vitoria de guimaraes": "guimaraes", "vitoria guimaraes": "guimaraes", "red bull salzburg": "salzburg",
    "fc red bull salzburg": "salzburg", "plzen": "viktoria plzen", "slavia praha": "slavia prague",
    "sparta praha": "sparta prague", "caykur rizespor": "rizespor", "ferencvarosi tc": "ferencvaros",
    "hnk hajduk split": "hajduk split", "celje": "nk celje", "oh leuven": "oud heverlee leuven",
    "f.c. kobenhavn": "fc copenhagen", "kobenhavn": "fc copenhagen", "brondby if": "brondby",
    "sonderjyske fodbold": "sonderjyske", "sc rheindorf altach": "altach", "sv josko ried": "ried",
    "wsg swarovski tirol": "tirol", "greenock morton": "morton", "hamarkameratene": "hamkam",
    "hapoel beer sheva": "hapoel be'er", "red bull bragantino": "bragantino",
    "austria lustenau": "a. lustenau", "deportivo la coruna": "la coruna", "fc cologne": "fc koln",
    "goztepe": "goztep", "levadiakos": "levadeiakos", "st. truiden": "st truiden", "sint truiden": "st truiden",
    "urawa red diamonds": "urawa reds", "urawa": "urawa reds", "lafc": "los angeles fc",
    "basaksehir": "buyuksehyr", "istanbul basaksehir": "buyuksehyr", "rams basaksehir": "buyuksehyr", "as roma": "roma", "hellas verona": "verona",
    "bayern munchen": "bayern munich", "bayer leverkusen": "leverkusen",
    "borussia dortmund": "dortmund", "borussia monchengladbach": "m'gladbach",
    "eintracht frankfurt": "ein frankfurt", "1. fc koln": "fc koln", "fc koln": "fc koln",
    "1899 hoffenheim": "hoffenheim", "vfb stuttgart": "stuttgart", "fsv mainz 05": "mainz",
    "vfl wolfsburg": "wolfsburg", "sc freiburg": "freiburg", "fc st. pauli": "st pauli",
    "fc heidenheim": "heidenheim", "1. fc heidenheim": "heidenheim", "hamburger sv": "hamburg",
    "union berlin": "union berlin", "werder bremen": "werder bremen", "rb leipzig": "rb leipzig",
    "paris saint germain": "paris sg", "saint etienne": "st etienne", "stade brestois 29": "brest",
    "olympique lyonnais": "lyon", "olympique marseille": "marseille", "as monaco": "monaco",
    "stade rennais": "rennes", "los angeles fc": "lafc", "la galaxy": "los angeles galaxy",
    "inter miami": "inter miami cf", "new york city fc": "new york city fc", "st. louis city": "st. louis city sc", "ogc nice": "nice", "rc lens": "lens", "le havre": "le havre",
}


def norm(name: str) -> str:
    name = name.translate(str.maketrans({"ø": "o", "Ø": "O", "æ": "ae", "Æ": "AE", "å": "a", "Å": "A", "ß": "ss",
                                         "ı": "i", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D"}))
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9.' ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _words(n: str) -> list[str]:
    n = re.sub(r"\b(fc|cf|ac|afc|sc|ss|us|as|sv|rc|ogc|cd|ca|fk|sk|if|bk|1\.)\b", " ", n)
    same = {"utd": "united", "rvs": "rovers", "ath": "athletic", "wdrs": "wanderers"}
    return [same.get(w, w) for w in re.sub(r"\b(18|19|20)\d\d\b", " ", n).split() if w]


GENERIC = {"city", "united", "utd", "town", "county", "athletic", "albion", "rovers", "rvs", "wanderers",
           "hotspur", "club", "football", "calcio", "the"}


def _core(n: str) -> list[str]:
    return [w for w in _words(n) if w not in GENERIC]


def _same_club(a: str, b: str, prefix: bool = False) -> bool:
    """A careful look-alike test. Only words that name no club ('City', 'United', 'County', 'FC'...) may be
    dropped: "Stoke City" is "Stoke", but "York City" is never "New York City", "Lincoln Red Imps" never
    "Lincoln", "FC Eindhoven" never "PSV Eindhoven". Otherwise the same words, spelled nearly the same, in
    the same order, and the same first word ("Manchester United" is never "Minnesota United",
    "Internazionale" never "Internacional")."""
    ca, cb = _core(a), _core(b)
    if not ca or not cb:
        return False
    ga, gb = set(_words(a)) & GENERIC, set(_words(b)) & GENERIC
    if ga and gb and not (ga & gb):          # "Oxford United" is never "Oxford City"
        return False
    if ca == cb:
        return True
    if prefix and len(cb) < len(ca) and ca[:len(cb)] == cb:      # "Preston North End" -> "Preston"
        return True
    return (len(ca) == len(cb) and ca[0] == cb[0]
            and difflib.SequenceMatcher(None, " ".join(ca), " ".join(cb)).ratio() >= 0.85)


def match(api_name: str, candidates: list[str], strict: bool = False, fuzzy: bool = True,
          prefix: bool = True) -> str | None:
    """Best football-data name for an API-Football name, or None. strict: a look-alike must pass
    _same_club and be the only one that does (9 Dec 2026: Internazionale was read as Brazil's
    Internacional, Manchester United as Minnesota United). fuzzy=False: exact names and aliases only."""
    if not candidates:
        return None
    lookup = {norm(c): c for c in candidates}
    n = norm(api_name)
    for key in (n, ALIASES.get(n, "")):
        if key and key in lookup:
            return lookup[key]
    stripped = re.sub(r"\b(fc|cf|ac|afc|sc|ss|us|as|sv|rc|ogc|1\.)\b", "", n).strip()
    for key in (stripped, ALIASES.get(stripped, "")):
        if key and key in lookup:
            return lookup[key]
    if not fuzzy:
        return None
    if strict:
        ok = [k for k in lookup if _same_club(n, k, prefix)]
        if len(ok) == 1:
            return lookup[ok[0]]
        if len(ok) > 1:              # several: the closest, only if clearly closer than the next
            r = sorted(((difflib.SequenceMatcher(None, n, k).ratio(), k) for k in ok), reverse=True)
            return lookup[r[0][1]] if r[0][0] - r[1][0] >= 0.10 else None
        return None
    best = difflib.get_close_matches(stripped or n, list(lookup), n=1, cutoff=0.72)
    return lookup[best[0]] if best else None
