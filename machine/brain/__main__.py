"""python -m machine.brain refresh: the latest results into the team picture."""
import sys

from . import data
from . import ratings as RT


def refresh():
    """Daily: the latest results into the Machine's picture of every team."""
    df = data.build(refresh_current=True)
    df = RT._cards(df).sort_values("date", kind="stable").reset_index(drop=True)
    from ..v1 import cups as CU
    df = CU.with_cups(df)      # the same cup and European results the models learned with
    _, R = RT.replay(df)
    RT.save_state(R)
    print(f"team picture rebuilt from {len(df):,} matches up to {df['date'].max().date()}")


if __name__ == "__main__":
    refresh()
