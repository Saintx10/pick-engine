"""Reachability probe (no API-Football requests)."""
import urllib.request

for url in ["http://api.clubelo.com/2026-11-24", "https://api.clubelo.com/2026-11-24",
            "https://www.eloratings.net/World.tsv", "https://www.eloratings.net/2026.tsv"]:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode("utf-8", "ignore")
        lines = body.splitlines()
        print("OK  ", url, len(lines), "lines |", lines[0][:90], "|", lines[1][:90] if len(lines) > 1 else "")
    except Exception as exc:
        print("FAIL", url, exc)
