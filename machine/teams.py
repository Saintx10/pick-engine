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
    "inter": "inter", "ac milan": "milan", "as roma": "roma", "hellas verona": "verona",
    "bayern munchen": "bayern munich", "bayer leverkusen": "leverkusen",
    "borussia dortmund": "dortmund", "borussia monchengladbach": "m'gladbach",
    "eintracht frankfurt": "ein frankfurt", "1. fc koln": "fc koln", "fc koln": "fc koln",
    "1899 hoffenheim": "hoffenheim", "vfb stuttgart": "stuttgart", "fsv mainz 05": "mainz",
    "vfl wolfsburg": "wolfsburg", "sc freiburg": "freiburg", "fc st. pauli": "st pauli",
    "fc heidenheim": "heidenheim", "1. fc heidenheim": "heidenheim", "hamburger sv": "hamburg",
    "union berlin": "union berlin", "werder bremen": "werder bremen", "rb leipzig": "rb leipzig",
    "paris saint germain": "paris sg", "saint etienne": "st etienne", "stade brestois 29": "brest",
    "olympique lyonnais": "lyon", "olympique marseille": "marseille", "as monaco": "monaco",
    "stade rennais": "rennes", "los angeles fc": "lafc", "la galaxy": "la galaxy",
    "inter miami": "inter miami cf", "new york city fc": "new york city fc", "st. louis city": "st. louis city sc", "ogc nice": "nice", "rc lens": "lens", "le havre": "le havre",
}


def norm(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9.' ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def match(api_name: str, candidates: list[str]) -> str | None:
    """Best football-data name for an API-Football name, or None."""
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
    best = difflib.get_close_matches(stripped or n, list(lookup), n=1, cutoff=0.72)
    return lookup[best[0]] if best else None
