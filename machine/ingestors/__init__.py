"""One fetcher per source. A broken source returns nothing and logs why;
it never stops the rest of the pipeline."""
import functools
import traceback


def isolated(fn):
    @functools.wraps(fn)
    def wrap(*a, **k):
        try:
            return fn(*a, **k)
        except Exception as exc:
            print(f"[ingest] {fn.__module__}.{fn.__name__} failed: {exc}")
            traceback.print_exc(limit=1)
            return None
    return wrap
