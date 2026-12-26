"""The one list of competitions. Picks are made for SHOWN; the rest are only remembered (they feed what we know of a club).

Each row: ESPN's code -> (name, football-data.co.uk code or None).
"""
TOP = {"eng.1": ("Premier League", "E0"), "esp.1": ("La Liga", "SP1"), "ita.1": ("Serie A", "I1"),
       "ger.1": ("Bundesliga", "D1"), "fra.1": ("Ligue 1", "F1"), "ned.1": ("Eredivisie", "N1"),
       "por.1": ("Primeira Liga", "P1"), "eng.2": ("Championship", "E1"), "bel.1": ("Belgian Pro League", "B1"),
       "tur.1": ("Super Lig", "T1"), "sco.1": ("Scottish Premiership", "SC0")}
AMERICAS = {"usa.1": ("MLS", "USA"), "arg.1": ("Liga Profesional Argentina", "ARG"),
            "bra.1": ("Brasileirao", "BRA"), "mex.1": ("Liga MX", "MEX")}
EUROPE = {"uefa.champions": ("Champions League", None), "uefa.europa": ("Europa League", None),
          "uefa.europa.conf": ("Conference League", None)}
NATIONS = {"fifa.world": ("World Cup", None), "uefa.euro": ("Euro", None), "caf.nations": ("Africa Cup of Nations", None),
           "conmebol.america": ("Copa America", None), "afc.asian.cup": ("Asian Cup", None),
           "concacaf.gold": ("Gold Cup", None), "uefa.nations": ("UEFA Nations League", None),
           "concacaf.nations.league": ("CONCACAF Nations League", None),
           "fifa.worldq.uefa": ("World Cup qualifiers (Europe)", None), "fifa.worldq.caf": ("World Cup qualifiers (Africa)", None),
           "fifa.worldq.conmebol": ("World Cup qualifiers (South America)", None), "fifa.worldq.afc": ("World Cup qualifiers (Asia)", None),
           "fifa.worldq.concacaf": ("World Cup qualifiers (CONCACAF)", None), "uefa.euroq": ("Euro qualifiers", None),
           "caf.nations_qual": ("AFCON qualifiers", None), "afc.cupq": ("Asian Cup qualifiers", None),
           "fifa.friendly": ("International friendlies", None)}
SHOWN = {**TOP, **AMERICAS, **EUROPE, **NATIONS}

# remembered only: second divisions (where promoted clubs come from) and the big domestic cups (who is tired)
SECOND = ["E2", "SP2", "I2", "D2", "F2", "SC1"]
CUPS = ["eng.fa", "eng.league_cup", "esp.copa_del_rey", "ita.coppa_italia", "ger.dfb_pokal", "fra.coupe_de_france"]
# more leagues, remembered only: the clubs the European cups bring in
WIDER = {"gre.1": "G1", "aut.1": "AUT", "den.1": "DNK", "nor.1": "NOR", "swe.1": "SWE", "sui.1": "SWZ", "rou.1": "ROU",
         "rus.1": "RUS", "irl.1": "IRL", "pol.1": "POL", "fin.1": "FIN"}
