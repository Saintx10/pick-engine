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
        "machine": {"pick_bar_from": "the Doctrine's SPEAK statement", "choose_by": _choose_by(), "decides_by": "brain v2 (machine/blackbox/live2.py): of the calls at its own price of 1.30 or more that are more likely to land than not, the one furthest above an ordinary match, if it clears the Doctrine's bar; never chosen because its price is short; no bookmaker numbers in the choice; the Jury is a second opinion",
                    "scale": "the chance the bet wins (R18: x (1 - refund))",
                    "one_chooses": "the call most likely to win, 1.50+ (R19)",
                    "pick_chooses": "R22: the brain's four readings x three tempos, simulated (machine/sim); a call must be backed by the pattern, hold in all 12 scenarios, have a real bookmakers' price of 1.30+ for that exact selection, and expect a return of at least the minimum edge at that price; of those the brain's surest",
                    "price": {"bookmakers_only": _sim("BOOKMAKERS_ONLY"), "min_edge": _sim("MIN_EDGE")},
                    "sim": {"pattern": _sim("PATTERN"), "backed": _simroot("BACKED"), "holds": _simroot("HOLDS"),
                            "tempos": _simroot("TEMPOS"), "n": _sim("N_LIVE"), "engine": _engine()},
                    "watch": sorted(__import__("machine.config", fromlist=["WATCH"]).WATCH),
                    "v2_floor": _v2("FLOOR"), "v2_more_likely": _v2("MORE_LIKELY"),
                    "questioning": {"asks": list(_v2("QUESTIONS")), "collapse": _v2("COLLAPSE"),
                                    "rule": "a call whose chance falls by collapse or more under any one question is never published"},
                    "one_and_number_from": "brain v2's own calls (machine/blackbox/live2.pool), the same rule as its picks",
                    "never_offered": "booking points; goalscorer markets; the No side of an OR call; any OR-with-goals call off the 2.5 line (machine/labels.allowed)",
                    "reads_goals_and_results": "the new brain (machine/blackbox), weights rebuilt every night by its own challenger", "jury": _jury(),
                    "sure": _finch("SURE"), "the_one_chooses_by": "furthest above an ordinary match",
                    "family_lift": MK.LIFT, "family_keep": MK.KEEP, "strong": SEL.STRONG,
                    "family_cap": FI.FAMILY_CAP, "study": [FI.MIN_STUDY, FI.MAX_STUDY], "frozen_days": FI.FROZEN,
                    "cups_min_blind_calls": SEL.MIN_CUP,
                    "out_of_scope": sorted(FI.OUT_OF_SCOPE), "late_stage_only": sorted(FI.LATE_STAGE_ONLY),
                    "late_stages": list(FI.LATE_STAGES)},
        "number": {"name": "NORTHERN LIGHTS", "legs": [FI.LIGHTS_MIN, FI.LIGHTS_MAX], "cap": FI.LIGHTS_CAP,
                   "legs_by": "each match's surest qualifying call, surest first, while the total stays at or under the cap"},
        "the_one": {"name": "THE ASSET", "odds": [FI.ASSET_LO, FI.ASSET_HI], "chooses": "the surest qualifying call in the band"},
        "independence": {"min_losing_futures": FI.MIN_LOSING_FUTURES,
                         "reads": "lower of this match's futures and 240k real matches"},
    }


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
