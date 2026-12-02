"""The evidence: is Vigil right, judged by things other than Vigil.

    rules       the frozen rule set (R1): every call carries its version
    calls       every published call: what it said, when, at what price, how it ended
    baseline    two outsiders: a Dixon-Coles model and the market's closing price
    scoring     log loss, Brier, calibration, bootstrap intervals, slip correlation
    protocol    what counts as a verdict, written down before the results
    ablation    what each input adds, on seasons the models never saw
    stamp       an outside timestamp (OpenTimestamps, anchored in Bitcoin) on each day's calls
    scorecard   the two-minute weekly read
"""
