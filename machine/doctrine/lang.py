"""The Doctrine language.

A Doctrine is a text the Machine can read and write. One statement per line:

    DOCTRINE D1                                   its version
    SPEAK WHEN ABOVE NORMAL >= 0.14               a call must beat normal by this much (worst case)
    SPEAK ONLY AT ODDS >= 1.30                    and be worth at least this price (Admin's)
    LIMIT CARDS TO 3 PER DAY                      at most this many cards calls a day
    LIMIT CORNERS TO 3 PER DAY
    LIMIT OTHERS TO 3 PER DAY                     any other kind of market (Draw No Bet, totals...)
    LISTEN early_prices                           inputs it learns from ...
    IGNORE team_sheets                            ... and inputs it has decided to ignore
    NUMBER SURE 0.70 LEGS 6 KINDS 2               The Number: sure bar, most legs, most of one kind
    ONE ODDS 1.85 TO 2.20 HOLD 0.90               Admin's One: its price band, independence hold
    MUTABLE SPEAK LIMIT LISTEN                    what the Machine itself may change
    PRINCIPLE <plain words>                       Admin's first principles: how it thinks. They change no
                                                  number, and the Machine can never change or drop them
    # comments start with a hash

Anything else is refused: the Machine cannot write itself a new kind of power.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "data" / "v1" / "doctrine"
CURRENT = DIR / "current.doctrine"
GROUPS = ("early_prices", "team_sheets", "table_and_form", "shots_and_rates", "cup_history")
MUTABLE_OK = {"SPEAK", "LIMIT", "LISTEN"}


@dataclass(frozen=True)
class Doctrine:
    version: str = "D1"
    speak: float = 0.14
    min_odds: float = 1.0
    limits: dict = field(default_factory=lambda: {"cards": 3, "corners": 3, "others": 3})
    ignore: frozenset = frozenset()
    number_sure: float = 0.70
    number_legs: int = 6
    number_kinds: int = 2
    one_lo: float = 1.85
    one_hi: float = 2.20
    one_hold: float = 0.90
    mutable: frozenset = frozenset(MUTABLE_OK)
    principles: tuple = ()
    notes: tuple = ()

    def listens(self, group: str) -> bool:
        return group not in self.ignore

    def text(self, principles: bool = True) -> str:
        L = [f"DOCTRINE {self.version}"]
        L += [f"# {n}" for n in self.notes]
        if principles:
            L += [f"PRINCIPLE {p}" for p in self.principles]
        L.append(f"SPEAK WHEN ABOVE NORMAL >= {self.speak:.2f}")
        L.append(f"SPEAK ONLY AT ODDS >= {self.min_odds:.2f}")
        for k in ("cards", "corners", "others"):
            L.append(f"LIMIT {k.upper()} TO {self.limits[k]} PER DAY")
        for g in GROUPS:
            L.append(f"{'IGNORE' if g in self.ignore else 'LISTEN'} {g}")
        L.append(f"NUMBER SURE {self.number_sure:.2f} LEGS {self.number_legs} KINDS {self.number_kinds}")
        L.append(f"ONE ODDS {self.one_lo:.2f} OR MORE HOLD {self.one_hold:.2f}" if self.one_hi == float("inf")
                 else f"ONE ODDS {self.one_lo:.2f} TO {self.one_hi:.2f} HOLD {self.one_hold:.2f}")
        L.append("MUTABLE " + " ".join(sorted(self.mutable)))
        return "\n".join(L) + "\n"


PATTERNS = [
    (r"DOCTRINE (D\d+)", lambda d, m: replace(d, version=m[1])),
    (r"SPEAK WHEN ABOVE NORMAL >= (0\.\d+)", lambda d, m: replace(d, speak=float(m[1]))),
    (r"SPEAK ONLY AT ODDS >= (\d\.\d+)", lambda d, m: replace(d, min_odds=float(m[1]))),
    (r"LIMIT (CARDS|CORNERS|OTHERS) TO (\d) PER DAY", lambda d, m: replace(d, limits={**d.limits, m[1].lower(): int(m[2])})),
    (r"(LISTEN|IGNORE) (\w+)", lambda d, m: _listen(d, m[1], m[2])),
    (r"NUMBER SURE (0\.\d+) LEGS (\d) KINDS (\d)",
     lambda d, m: replace(d, number_sure=float(m[1]), number_legs=int(m[2]), number_kinds=int(m[3]))),
    (r"ONE ODDS (\d\.\d+) OR MORE HOLD (0\.\d+)",
     lambda d, m: replace(d, one_lo=float(m[1]), one_hi=float("inf"), one_hold=float(m[2]))),
    (r"ONE ODDS (\d\.\d+) TO (\d\.\d+) HOLD (0\.\d+)",
     lambda d, m: replace(d, one_lo=float(m[1]), one_hi=float(m[2]), one_hold=float(m[3]))),
    (r"MUTABLE ([A-Z ]+)", lambda d, m: replace(d, mutable=frozenset(m[1].split()))),
    (r"PRINCIPLE (.{10,400})", lambda d, m: replace(d, principles=d.principles + (m[1].strip(),))),
]


def _listen(d: Doctrine, verb: str, group: str) -> Doctrine:
    if group not in GROUPS:
        raise ValueError(f"unknown input group: {group}")
    ig = set(d.ignore)
    (ig.add if verb == "IGNORE" else ig.discard)(group)
    return replace(d, ignore=frozenset(ig))


def parse(text: str) -> Doctrine:
    d, notes = Doctrine(), []
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            notes.append(line[1:].strip())
            continue
        for pat, fn in PATTERNS:
            m = re.fullmatch(pat, line)
            if m:
                d = fn(d, m)
                break
        else:
            raise ValueError(f"line {n}: the Doctrine has no such statement: {line!r}")
    validate(d)
    return replace(d, notes=tuple(notes))


def validate(d: Doctrine) -> None:
    """The bounds no Doctrine may cross, whoever wrote it."""
    assert 0.06 <= d.speak <= 0.40, "SPEAK out of bounds"
    assert 1.0 <= d.min_odds <= 3.0, "odds floor out of bounds"
    assert all(1 <= v <= 6 for v in d.limits.values()), "LIMIT out of bounds"
    assert len(d.ignore) <= 3, "it may not stop listening to most of what it knows"
    assert 0.50 <= d.number_sure <= 0.95 and 2 <= d.number_legs <= 8 and 1 <= d.number_kinds <= 4
    assert 1.20 <= d.one_lo < d.one_hi and (d.one_hi <= 5.0 or d.one_hi == float("inf")) and 0.5 <= d.one_hold <= 1.0
    assert d.mutable <= MUTABLE_OK, "the Machine may never be given more than SPEAK, LIMIT and LISTEN"


_CACHE = None


def current() -> Doctrine:
    global _CACHE
    if _CACHE is None:
        _CACHE = parse(CURRENT.read_text()) if CURRENT.exists() else Doctrine()
    return _CACHE


def write(d: Doctrine) -> Path:
    """Make d the current Doctrine (and keep it in the history)."""
    global _CACHE
    validate(d)
    DIR.mkdir(parents=True, exist_ok=True)
    (DIR / f"{d.version}.doctrine").write_text(d.text())
    CURRENT.write_text(d.text())
    _CACHE = None
    return CURRENT


def silenced_columns(d: Doctrine | None = None) -> list[str]:
    """The model inputs the Doctrine has chosen to ignore (blanked in training and live)."""
    from ..evidence.ablation import GROUPS as G
    d = d or current()
    cols = []
    for g in d.ignore:
        cols += G.get(g.replace("_", " "), [])
    return cols
