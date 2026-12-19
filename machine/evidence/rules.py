"""The frozen rule set.

Every constant that decides what Vigil publishes, read from the live code.
Its fingerprint must match the version written down in data/v1/rules.json:
a silent change fails the tests and the evidence. A deliberate change means
a new version (R2, ...), and the evidence for each version is counted apart.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILE = ROOT / "data" / "v1" / "rules.json"


def current() -> dict:
    from .. import finch as FI
    from ..v1 import markets as MK
    from ..v1 import selection as SEL
    from ..doctrine.lang import current as doctrine
    return {
        "doctrine": doctrine().text(principles=False),     # principles change no rule
        "machine": {"pick_bar_from": "the Doctrine's SPEAK statement", "choose_by": _choose_by(), "decides_by": "R27 (18 Dec 2026): brain v2 (machine/blackbox/live2.py) reads the match; of the calls more likely to land than not, after THE LOOP's correction (machine/loop.py, one for every kind of bet), R28: the clearest thing the match says (its lift above an ordinary match x its chance); R29 (19 Dec 2026): only at a real bookmaker price (DraftKings or Bet365, free via ESPN) of 1.30 or more, the Machine's own price only when no book prices any call (and then said plainly); no favourite, no bet type preferred; the Jury is a second opinion",
                    "scale": "the chance the bet wins (R18: x (1 - refund))",
                    "pick_chooses": "R27: the brain's four readings x three tempos, simulated (machine/sim); a call must be backed by the pattern and hold in all 12 scenarios; the price is the bookmaker's (R29: real, 1.30 or more) and the Machine's own 1/chance only when no book prices the match, labelled as such; of those raised above an ordinary match, the clearest ((chance - ordinary chance) x chance); the correct score is the likeliest score that agrees with the pick",
                    "learns_by": "THE LOOP: every night at 00:00 Lagos it forgets and relives every recorded day blind; it learns only echo and lean, never market, team or price",
                    "sim": {"pattern": _sim("PATTERN"), "backed": _simroot("BACKED"), "holds": _simroot("HOLDS"),
                            "tempos": _simroot("TEMPOS"), "n": _sim("N_LIVE"), "engine": _engine()},
                    "watch": sorted(__import__("machine.config", fromlist=["WATCH"]).WATCH),
                    "v2_floor": _v2("FLOOR"), "v2_more_likely": _v2("MORE_LIKELY"),
                    "questioning": {"asks": list(_v2("QUESTIONS")), "collapse": _v2("COLLAPSE"),
                                    "rule": "a call whose chance falls by collapse or more under any one question is never published"},
                    "never_offered": "booking points; goalscorer markets; the No side of an OR call; any OR-with-goals call off the 2.5 line (machine/labels.allowed)",
                    "reads_goals_and_results": "the new brain (machine/blackbox), weights rebuilt every night by its own challenger", "jury": _jury(),
                    "sure": _finch("SURE"),
                    "family_lift": MK.LIFT, "family_keep": MK.KEEP, "strong": SEL.STRONG,
                    "family_cap": FI.FAMILY_CAP, "study": [FI.MIN_STUDY, FI.MAX_STUDY], "frozen_days": FI.FROZEN,
                    "cups_min_blind_calls": SEL.MIN_CUP,
                    "out_of_scope": sorted(FI.OUT_OF_SCOPE), "late_stage_only": sorted(FI.LATE_STAGE_ONLY),
                    "late_stages": list(FI.LATE_STAGES)},
        "tickets": _tickets(),
        "independence": {"min_losing_futures": FI.MIN_LOSING_FUTURES,
                         "reads": "lower of this match's futures and 240k real matches"},
    }


def _tickets() -> dict:
    """R23 (11 Dec 2026, Michael): the old products went; two tickets a day (machine/tickets.py)."""
    from .. import tickets as TK
    return {"made": "once a day, never changed; one leg per match; graded from the options' results",
            "leg_odds": f"R29: a real bookmaker price for that exact market (DraftKings or Bet365 via ESPN), {TK.FLOOR} or more",
            "leg_chance": "the lower of the main and worst-case simulation, through THE LOOP (R27: one correction for every kind of bet, adopted only when it reads the replayed days better blind)",
            "chooses": "exact search: the legs with the highest chance that all land, total odds in the window",
            "mix": f"R24: at most {TK.SAME_KIND} legs of one kind ({', '.join(TK.KINDS)}) unless no mixed ticket fits",
            "windows": {k: [v["low"], v["high"], v["max_legs"]] for k, v in TK.TICKETS.items()},
            "one": "R25: THE ONE is a single pick when one fits (1.50 to 2.20), else the fewest legs"}


def _sim(name: str):
    from ..sim import live
    return getattr(live, name)


def _simroot(name: str):
    from .. import sim
    return getattr(sim, name)


def _engine() -> str:
    """The simulator's own source: any change to how a match is played out is a new rules version."""
    d = ROOT / "machine" / "sim"
    return hashlib.sha256((d / "engine.c").read_bytes() + (d / "markets_gen.c").read_bytes()).hexdigest()[:16]


def _v2(name: str):
    from ..blackbox import live2
    return getattr(live2, name)


def _finch(name: str):
    from .. import finch
    return getattr(finch, name)


def _jury() -> str:
    """The Jury's text itself: any change to a juror is a new rules version."""
    return hashlib.sha256((ROOT / "machine" / "jury.js").read_bytes() + (ROOT / "machine" / "jury.py").read_bytes()).hexdigest()[:16]


def _choose_by() -> str:
    from ..v1 import engine as V1E
    return V1E.CHOOSE_BY


def fingerprint(rules: dict | None = None) -> str:
    return hashlib.sha256(json.dumps(rules or current(), sort_keys=True).encode()).hexdigest()[:16]


def frozen() -> dict:
    return json.loads(FILE.read_text())


def version() -> str:
    """The version in force, or "unregistered" if the code drifted from it."""
    try:
        f = frozen()
    except FileNotFoundError:
        return "unregistered"
    return f["version"] if f["fingerprint"] == fingerprint() else "unregistered"


def version_on(day: str) -> str:
    """Which rule version a given day was published under."""
    try:
        f = frozen()
    except FileNotFoundError:
        return "unregistered"
    for v in reversed(f.get("history", [])):
        if day >= v["from"]:
            return v["version"]
    return "before R1"


def register(version: str, start: str, note: str) -> dict:
    f = frozen() if FILE.exists() else {"history": []}
    f.update(version=version, fingerprint=fingerprint(), rules=current())
    f["history"].append({"version": version, "from": start, "fingerprint": f["fingerprint"], "note": note})
    FILE.write_text(json.dumps(f, indent=1))
    return f
