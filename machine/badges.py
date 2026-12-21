"""Every club's and nation's badge, from ESPN's free team lists (no key): {our name: image url}.

ESPN names are mapped to ours by the names our own ESPN rows already pair (data/v1/*_rows_live.csv.gz), then
by a strict look-alike; a nation keeps ESPN's name, which is also the international results' name.
"""
from __future__ import annotations

import json
import urllib.request

from . import teams as T

URL = "https://site.api.espn.com/apis/site/v2/sports/soccer/{s}/teams"
CLUBS = ["eng.1", "eng.2", "eng.3", "eng.4", "eng.5", "esp.1", "esp.2", "ita.1", "ita.2", "ger.1", "ger.2", "fra.1",
         "fra.2", "ned.1", "por.1", "sco.1", "sco.2", "bel.1", "gre.1", "tur.1", "aut.1", "den.1", "nor.1", "swe.1",
         "sui.1", "rou.1", "irl.1", "fin.1", "usa.1", "mex.1", "arg.1", "bra.1", "jpn.1", "chn.1", "ksa.1",
         "uefa.champions", "uefa.europa", "uefa.europa.conf", "eng.fa", "eng.league_cup", "esp.copa_del_rey",
         "ita.coppa_italia", "ger.dfb_pokal", "fra.coupe_de_france"]
NATIONS = ["fifa.world", "uefa.euro", "caf.nations", "conmebol.america", "afc.asian.cup", "concacaf.gold",
           "fifa.worldq.uefa", "fifa.worldq.caf", "fifa.worldq.afc", "fifa.worldq.concacaf", "fifa.worldq.conmebol",
           "fifa.worldq.ofc", "uefa.nations", "fifa.friendly"]


def _teams(slug: str) -> list[tuple[str, str]]:
    try:
        req = urllib.request.Request(URL.format(s=slug), headers={"User-Agent": "the-machine/1.0 (free data)"})
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.loads(r.read())
        return [(t["team"]["displayName"], t["team"]["logos"][0]["href"])
                for t in d["sports"][0]["leagues"][0]["teams"] if t["team"].get("logos")]
    except Exception:
        return []


def collect(ours: list[str], alias: dict) -> tuple[dict, dict]:
    """({our club: logo}, {nation: logo})"""
    clubs, nations = {}, {}
    for s in CLUBS:
        for name, logo in _teams(s):
            me = alias.get(name) or T.match(name, ours, strict=True)
            if me and me not in clubs:
                clubs[me] = logo
    for s in NATIONS:
        for name, logo in _teams(s):
            nations.setdefault(name, logo)
    return clubs, nations
