"""Settings the Machine starts with. The learning loop may change the
values stored in data/state/, never the starting beliefs written here."""

TIMEZONE = "Africa/Lagos"
PICKS_READY_BY = "09:00"
MAX_FIXTURES = 12
MLS_MIN, MLS_MAX = 3, 6           # the MLS corner, separate from the 12
OVERNIGHT_UNTIL = "06:00"         # research runs from now to 06:00 next day
DAILY_REQUEST_BUDGET = 80         # API-Football free plan allows 100; staying well clear of the cap after the 29 Nov suspension
RESERVED_REQUESTS = 4             # small safety margin (no lineup checks)

# API-Football league ids -> (name, priority: lower = picked first,
# football-data.co.uk code for history, or None)
COMPETITIONS = {
    2: ("UEFA Champions League", 1, None),
    39: ("Premier League", 2, "E0"),
    140: ("La Liga", 2, "SP1"),
    135: ("Serie A", 2, "I1"),
    78: ("Bundesliga", 2, "D1"),
    61: ("Ligue 1", 2, "F1"),
    88: ("Eredivisie", 3, "N1"),
    94: ("Primeira Liga", 3, "P1"),
    3: ("UEFA Europa League", 3, None),
    848: ("UEFA Conference League", 4, None),
    # domestic cups: learned from their own history, silent until the blind test proves them
    45: ("FA Cup", 5, None),
    48: ("EFL Cup", 5, None),
    143: ("Copa del Rey", 5, None),
    137: ("Coppa Italia", 5, None),
    81: ("DFB-Pokal", 5, None),
    181: ("Scottish Cup", 5, None),
    90: ("KNVB Beker", 5, None),
    # More leagues: every one has years of history the Machine learns from
    # (football-data.co.uk) and free ESPN results for grading
    40: ("Championship", 3, "E1"),
    41: ("League One", 4, "E2"),
    42: ("League Two", 4, "E3"),
    43: ("National League", 5, "EC"),
    179: ("Scottish Premiership", 3, "SC0"),
    180: ("Scottish Championship", 5, "SC1"),
    79: ("2. Bundesliga", 3, "D2"),
    136: ("Serie B", 4, "I2"),
    141: ("Segunda Division", 4, "SP2"),
    62: ("Ligue 2", 4, "F2"),
    144: ("Belgian Pro League", 3, "B1"),
    197: ("Greek Super League", 4, "G1"),
    203: ("Super Lig", 3, "T1"),
    218: ("Austrian Bundesliga", 4, "AUT"),
    119: ("Danish Superliga", 4, "DNK"),
    103: ("Eliteserien", 4, "NOR"),
    283: ("Liga I", 5, "ROU"),
    113: ("Allsvenskan", 4, "SWE"),
    207: ("Swiss Super League", 4, "SWZ"),
    128: ("Liga Profesional Argentina", 4, "ARG"),
    71: ("Brasileirao Serie A", 3, "BRA"),
    98: ("J1 League", 4, "JPN"),
    262: ("Liga MX", 4, "MEX"),
    357: ("League of Ireland Premier", 5, "IRL"),
    244: ("Veikkausliiga", 5, "FIN"),
    169: ("Chinese Super League", 5, "CHN"),
    # International breaks
    1: ("FIFA World Cup", 1, None),
    4: ("UEFA Euro", 1, None),
    6: ("Africa Cup of Nations", 1, None),
    9: ("Copa America", 1, None),
    5: ("UEFA Nations League", 3, None),
    32: ("World Cup Qualifiers - Europe", 3, None),
    29: ("World Cup Qualifiers - Africa", 3, None),
    34: ("World Cup Qualifiers - South America", 3, None),
    10: ("International Friendlies", 5, None),
    30: ("World Cup Qualifiers - Asia", 3, None),
    31: ("World Cup Qualifiers - CONCACAF", 3, None),
    7: ("AFC Asian Cup", 1, None),
    22: ("CONCACAF Gold Cup", 1, None),
    536: ("CONCACAF Nations League", 3, None),
    960: ("Euro Qualifiers", 3, None),
    36: ("Africa Cup of Nations Qualifiers", 3, None),
    35: ("Asian Cup Qualifiers", 3, None),
}

# What the Machine watches (Admin, 9 Dec 2026: fewer leagues, done perfectly). Every league above still
# teaches the brain (its history stays in training); only these are observed and picked.
WATCH_LEAGUES = {
    39: "Premier League", 140: "La Liga", 135: "Serie A", 78: "Bundesliga", 61: "Ligue 1",
    88: "Eredivisie", 94: "Primeira Liga", 144: "Belgian Pro League", 203: "Super Lig", 40: "Championship",
    179: "Scottish Premiership", 218: "Austrian Bundesliga", 207: "Swiss Super League", 119: "Danish Superliga",
    197: "Greek Super League", 103: "Eliteserien",                       # Norway: plays through Europe's summer
    71: "Brasileirao Serie A", 128: "Liga Profesional Argentina", 262: "Liga MX", 253: "MLS",
}
WATCH_EUROPE = {2: "UEFA Champions League", 3: "UEFA Europa League", 848: "UEFA Conference League"}
WATCH_CUPS = {45: "FA Cup", 143: "Copa del Rey", 137: "Coppa Italia", 81: "DFB-Pokal"}   # quarter-finals on only
# national teams, whenever they play (9 Dec 2026: their own brain, blind-tested; machine/blackbox/nations.py)
WATCH_INTERNATIONAL = {1: "World Cup", 4: "Euro", 6: "Africa Cup of Nations", 9: "Copa America", 7: "Asian Cup",
                       22: "Gold Cup", 5: "UEFA Nations League", 536: "CONCACAF Nations League",
                       32: "World Cup qualifiers (Europe)", 29: "World Cup qualifiers (Africa)",
                       34: "World Cup qualifiers (South America)", 30: "World Cup qualifiers (Asia)",
                       31: "World Cup qualifiers (CONCACAF)", 960: "Euro qualifiers", 36: "AFCON qualifiers",
                       35: "Asian Cup qualifiers", 10: "International friendlies"}
WATCH = set(WATCH_LEAGUES) | set(WATCH_EUROPE) | set(WATCH_CUPS) | set(WATCH_INTERNATIONAL)

# The owner's clubs: their matches always make the list when in the window
# (API-Football team ids: Liverpool, Barcelona, Inter Miami, Argentina)
FOLLOWED_TEAMS = {40, 529, 9568, 26}
# Signals tested on history; edges built mostly on anything else stay "Lean"
PROVEN_PARAMETERS = {"performance", "tactical", "context", "market"}

# MLS lives in its own corner, not in the 12
MLS = {253: ("MLS", 1, "USA")}

# Your starting weights (sum to 1)
WEIGHTS = {"context": 0.10, "performance": 0.25, "squad": 0.20,
           "tactical": 0.15, "external": 0.10, "market": 0.20}

# Decision gates (starting values; the learning loop retunes them)
GATES = {
    "min_research_score": 70.0,   # S must reach this
    # Starts strict: the parameters' adjustments are untested guesses until
    # the ledger proves them, and choosing the best of ~900 selections
    # flatters small edges (the winner's curse).
    "min_edge": 0.06,             # evidence-driven shift vs market, relative
    "min_probability": 0.25,      # avoid long shots where models are weakest
    "max_probability": 0.92,      # tiny-odds picks carry no real edge
    "odds_safety_margin": 0.02,   # minimum odds = fair odds x (1 + margin)
    "min_pick_odds": 1.30,        # no near-certainties at tiny prices
}

SIMULATIONS = 20000
