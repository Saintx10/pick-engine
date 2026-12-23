"""Finch (19 Dec 2026, Admin). A separate workflow, apart from THE MACHINE's picks: the person asks for the
odds they want ("give me 5 odds") and Finch builds it, thinking only as the guide "How to Use Statistics to
Win on Prediction Markets" says. Used here and nowhere else in the app.

The one-page check, for every price, every run (thefinch/run.py):
  1 PRICE        the best real bookmaker price (DraftKings or Bet365, free via ESPN) is a probability: c = 1/odds.
                 The margin is taken out (c_i / S over the market) to see what the market really thinks.
  2 PROBABILITY  every market a bookmaker prices (the night's prices: app/finch/model/<day>.json), and the result
                 and goal lines fresh each run. Finch starts from the base rate: how often outcomes at this fair price
                 really happened in 30 seasons of closing prices (the favourite-longshot table). Then Bayes in log odds
                 with each club's own record against its prices, shrunk hard (a prior worth PRIOR_N matches), then a
                 step (MODEL_WEIGHT) towards the Machine's chance: evidence updates the price, never replaces it (on
                 26,204 real matches the price beat every model of ours: data/cortex/backtest.json). A market nobody
                 prices gets the Machine's own fair odds, said as such. 1.20 and up, no top.
  3 EDGE         p - c - fee. It counts only if it beats fee + half the spread + the model's own error
                 (measured from its graded forecasts; MODEL_ERROR until there are enough).
  4 EVIDENCE     every forecast is logged before kickoff and graded after: Brier, log loss, calibration, Brier
                 skill against the market, mean (outcome - price) with its t statistic grouped by match, closing
                 line value with its t, the trades still needed, every variant tried (Bonferroni). Four levels.
  5 SIZE         Kelly (p - c)/(1 - c), a quarter of it (a half only at evidence level 3 or more), each match a
                 theme capped at THEME_CAP, and scaled so the 1-in-20 drawdown of 10,000 bootstrapped runs of its
                 own past trades stays under MAX_DRAWDOWN. Ranked by return over time.
Judged by outcome minus price, never by win rate.
"""
VERSION = "F2"            # every change to anything below is a new variant (data/finch/variants.json)
PRIOR_N = 20              # the club evidence prior, in matches, centred on the price
MODEL_ERROR = 0.03        # before 200 graded forecasts: the model's assumed error, in probability
FEE = 0.0                 # a bookmaker charges no fee: its cost is the margin, and we pay the ask
DELAY = 0.005             # prices move between the run and the bet: a small allowance
KELLY, KELLY_STRONG = 0.25, 0.5
THEME_CAP = 0.15          # one match is one theme
MAX_DRAWDOWN = 0.25       # decided first; size so the 1-in-20 drawdown stays below it
MIN_ODDS = 1.20            # owner, 23 Dec 2026: 1.20 and up, no top
MODEL_WEIGHT = 0.35       # how far the Machine's chance moves the price, in log odds
