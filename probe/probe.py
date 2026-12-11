"""Read-only probe: what the live site serves right now (app pages and /api/tickets)."""
import json, os, time, urllib.request
OUT = "probe-out4"; os.makedirs(OUT, exist_ok=True)
SITE = "https://the-machine.showemimomichael99.workers.dev"
def get(path, name):
    r = urllib.request.urlopen(urllib.request.Request(SITE + path, headers={"User-Agent": "Mozilla/5.0"}), timeout=30)
    open(f"{OUT}/{name}", "wb").write(r.read())
get("/?t=%d" % time.time(), "index.html")
get("/lines.js?t=%d" % time.time(), "lines.js")
get("/sw.js?t=%d" % time.time(), "sw.js")
for i in range(2):
    get("/api/tickets?p=%f" % time.time(), f"tickets{i}.json"); time.sleep(15)
