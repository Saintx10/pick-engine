import json
import time
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Vigil; football research)"}


def get(url: str, headers: dict | None = None, timeout: int = 30, retries: int = 2, as_text: bool = False):
    last = None
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={**UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read().decode("utf-8", "replace")
                hdr = dict(r.headers)
            return (body if as_text else json.loads(body)), hdr
        except Exception as exc:
            last = exc
            time.sleep(2 * (i + 1))
    raise last
