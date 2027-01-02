"""Live on a phone: what is being watched, a pick while it is good, how it ended, and nothing at all when nothing is on. In every world, light and dark."""
import json
import re
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]; BOARD = json.loads((ROOT / "tests" / "board.sample.json").read_text()); DAY = BOARD["day"]; AT = f"{DAY}T16:40"
for p in BOARD["picks"]:
    p["final"] = p["result"] = None
fb = [p for p in BOARD["picks"] if p.get("sport", "football") == "football"][:3]
for p in fb:
    p["kickoff"] = f"{DAY}T15:30+01:00"
ON = [{"id": p["id"], "t": 62, "ht": False, "goals": [0, 1], "pulse": [[.1] * 12 + [0] * 6, [.05] * 12 + [0] * 6], "shots": [9, 4], "corners": [5, 2], "reds": [0, i % 2], "next": [.9, .5], "was": [.7, .5]} for i, p in enumerate(fb)]
pick = lambda p, **k: {"id": p["id"], "match": "x", "min": 58, "score": [0, 1], "key": ["8", "goalnr=2", "Home"], "say": f"{p['home']} to score next", "odds": 1.9, "take": 1.78, "why": "They had the last 7 shots.", "open": True, "now": 1.95, "made": f"{AT}:00+01:00", "result": None, "final": None, "goals": [0, 1], "at": 61, **k}
DOC = {"day": DAY, "at": f"{AT}:00+01:00", "on": ON, "picks": [pick(fb[1], open=False, result="won"), pick(fb[2], open=False), pick(fb[0])], "before": [{"result": "won"}, {"result": "lost"}, {"result": "void"}]}


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=ROOT / "public")); threading.Thread(target=srv.serve_forever, daemon=True).start(); url, bad = f"http://localhost:{srv.server_port}/", []
with sync_playwright() as pw:
    chrome = pw.chromium.launch(executable_path="/usr/bin/google-chrome" if Path("/usr/bin/google-chrome").exists() else None)

    def phone(doc, page="live", size=(390, 844), look=None):
        c = chrome.new_context(viewport={"width": size[0], "height": size[1]}, timezone_id="Africa/Lagos", service_workers="block")
        c.add_init_script(f"const D=Date,skew=D.parse('{AT}+01:00')-D.now();Date=class extends D{{constructor(...a){{a.length?super(...a):super(D.now()+skew)}}static now(){{return D.now()+skew}}}};localStorage.setItem('nod.guided','1');localStorage.setItem('nod.news','99');localStorage.setItem('nod.year',JSON.stringify('off'));localStorage.setItem('nod.hailed',Date.now());" + (f"localStorage.setItem('nod.look',JSON.stringify({json.dumps(look)}));" if look else ""))
        c.route("**/api/**", lambda r: r.fulfill(json={"me": None}) if r.request.url.endswith("/me") else r.fulfill(status=503, json={"error": "Not now"})); c.route("**/board.json", lambda r: r.fulfill(json=BOARD)); c.route("**/results.json", lambda r: r.fulfill(json={"days": []})); c.route("**/boom.json", lambda r: r.fulfill(status=404, body="")); c.route("**/live.json", lambda r: r.fulfill(json=doc)); c.route("https://site.api.espn.com/**", lambda r: r.fulfill(json={"events": []}))
        g = c.new_page(); g.on("pageerror", lambda e: bad.append(str(e))); g.goto(f"{url}#/{page}"); g.wait_for_selector("#main > :not([aria-hidden])"); g.wait_for_timeout(700); return g

    g = phone(DOC); t = g.inner_text("main"); assert "to score next" in g.inner_text(".said_live h1") and "1.95" in t and "Good down to 1.78" in t and "Watching 3 matches" in t and "The price has gone" in t and "Live so far: 2 landed, 1 missed" in t, t
    assert g.locator(".game_").count() == 3 and g.locator(".pulse_ rect").count() > 40 and g.locator(".list .line.good").count() == 1; g.click(".game_ a >> nth=0"); g.wait_for_selector(".match")
    g = phone(DOC, "today"); g.wait_for_selector(".live_now.open_"); g.click(".live_now"); g.wait_for_selector(".said_live"); g.click("#back"); g.wait_for_selector(".live_now")
    g = phone({**DOC, "picks": []}, "today"); assert "Nod is watching 3 matches" in g.inner_text(".live_now"); g = phone({}, "today"); assert not g.locator(".live_now").count(); g = phone({}); assert "Nothing on right now" in g.inner_text("main")
    g = phone({**DOC, "at": f"{DAY}T16:10:00+01:00"}); assert not g.locator(".said_live").count(), "nothing old is offered"
    for w in ("space", "eclipse", "saturn", "aurora", "deep", "neon"):
        for m, size in (("dark", (390, 844)), ("light", (320, 568))):
            g = phone(DOC, size=size, look={"theme": w, "mode": m}); assert g.evaluate("document.documentElement.scrollWidth <= innerWidth"), (w, size); assert not re.search(r"%|undefined|null|NaN", g.inner_text("main"))
assert not bad, bad; print("live: watched, said, ended, and quiet when there is nothing")
