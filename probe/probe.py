"""Read-only probe: what the live site's /api/tickets says right now."""
import json, os, time, urllib.request
OUT = "probe-out3"; os.makedirs(OUT, exist_ok=True)
for i in range(2):
    body = urllib.request.urlopen(urllib.request.Request(f"https://the-machine.showemimomichael99.workers.dev/api/tickets?p={time.time()}",
        headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read()
    open(f"{OUT}/tickets{i}.json", "wb").write(body); time.sleep(15)
