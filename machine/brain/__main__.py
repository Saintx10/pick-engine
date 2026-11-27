"""python -m machine.brain build | refresh"""
import sys

from . import aware, data, memory, mind
from . import ratings as RT


def refresh():
    """Daily: the latest results into the Machine's picture of every team."""
    df = data.build(refresh_current=True)
    df = RT._cards(df).sort_values("date", kind="stable").reset_index(drop=True)
    _, R = RT.replay(df)
    RT.save_state(R)
    print(f"team picture rebuilt from {len(df):,} matches up to {df['date'].max().date()}")


def build(sample: int = 30000):
    data.build(refresh_current=True)
    mind.build()
    memory.build(sample=sample)
    aware.write()


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "refresh"
    {"refresh": refresh, "build": build}[cmd]()
