"""Read-only probe: what the live site and free sources say about today's board right now."""
import json, os, sys, time, urllib.request, urllib.error
OUT = "probe-out"; os.makedirs(OUT, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36", "Accept": "application/json", "Accept-Language": "en"}
log = []
def get(url, name=None, keep=True):
    t = time.time()
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25)
        body = r.read(); code = r.status
    except urllib.error.HTTPError as e:
        body = e.read(); code = e.code
    except Exception as e:
        body = repr(e).encode(); code = -1
    log.append({"url": url, "code": code, "bytes": len(body), "ms": int((time.time() - t) * 1000)})
    if name and keep:
        open(f"{OUT}/{name}", "wb").write(body[:3_000_000])
    try: return code, json.loads(body)
    except Exception: return code, None

SITE = "https://the-machine.showemimomichael99.workers.dev"
board = json.load(open("app/latest.json"))
picks = board.get("fixtures", []) + board.get("irrelevant", [])
for i in range(int(os.environ.get("ROUNDS", "1"))):
    get(f"{SITE}/api/tickets?p={time.time()}", f"tickets{i}.json")
    if i + 1 < int(os.environ.get("ROUNDS", "1")): time.sleep(20)
day = board["date"].replace("-", "")
seen = set()
for p in picks:
    lv = p.get("live") or {}; slug, ev = lv.get("slug"), lv.get("event")
    if slug and slug not in seen:
        seen.add(slug)
        get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={day}", f"sb-{slug}.json")
    if ev:
        get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/summary?event={ev}", f"sum-{ev}.json")
        get(f"https://site.web.api.espn.com/apis/site/v2/sports/soccer/{slug}/summary?event={ev}&region=gb&lang=en", f"sumweb-{ev}.json")
        get(f"https://sports.core.api.espn.com/v2/sports/soccer/leagues/{slug}/events/{ev}/competitions/{ev}/competitors", f"core-{ev}.json")
get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/all/scoreboard?dates={day}", "sb-all.json")
# free sources tried as a backup (no account needed)
get(f"https://api.sofascore.com/api/v1/sport/football/scheduled-events/{board['date']}", "sofa-day.json")
get(f"https://www.sofascore.com/api/v1/sport/football/events/live", "sofa-live.json")
get(f"https://www.fotmob.com/api/data/matches?date={day}", "fotmob-day.json")
get(f"https://www.thesportsdb.com/api/v1/json/3/eventsday.php?d={board['date']}&s=Soccer", "tsdb-day.json")
get(f"https://www.scorebat.com/video-api/v3/", "scorebat.json", keep=False)
get(f"https://api.openligadb.de/getmatchdata/bl1", "openliga.json", keep=False)
json.dump(log, open(f"{OUT}/log.json", "w"), indent=1)
print(json.dumps(log, indent=1))
