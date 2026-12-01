"""Build a whole version from scratch: score model (leak test, blind seasons,
ensemble), scorer model, pick memory, the report.

    python -m machine.v1.build            # everything
    python -m machine.v1.build after      # scorer + memory + report (score model already built)
"""
from __future__ import annotations

import sys

import pandas as pd

from . import loop
from . import markets as MK
from . import memory_v1 as MEM
from . import score as SC
from . import scorer as SCO
from . import tm


def after(ctx: dict | None = None) -> dict:
    blind = pd.read_csv(SC.BLIND, parse_dates=["date"])
    if ctx is None:
        df, X, t, mapping, club = SC.prepare()
        ctx = {"df": df, "t": t, "mapping": mapping, "X": X}
    sco = SCO.build(ctx["t"]["players"], ctx["t"]["games"], ctx["mapping"], ctx["df"], blind)
    MK.build(ctx["df"], ctx.get("X"))
    MK._ART = None
    from . import selection as SEL      # the bar comes with the models, never without them
    SEL.run(ctx["df"], ctx["X"] if ctx.get("X") is not None else SC.prepare()[1])
    MK._ART = None
    SC._ART = None
    MEM.build()
    loop.report(journal=True)
    return sco


def all():
    rep, ctx = SC.build(return_ctx=True)
    sco = after(ctx)
    return rep, sco


if __name__ == "__main__":
    after() if "after" in sys.argv else all()
