"""Boom on a phone: nothing chosen at first, any odds typed, one match or several, the best paid of the day, in every world, light and dark."""
import json
import re
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]; BOARD = json.loads((ROOT / "tests" / "board.sample.json").read_text()); DAY = BOARD["day"]
ODDS = [(1.4, 1.43, "Total", "Under 3.5"), (1.9, 1.94, "Result", "{h}"), (3.3, 3.4, "Result", "Draw"), (7, 7.6, "Result and Total", "{a} and Over 2.5"), (26, 29, "Correct Score", "3:1")]
M = {p["id"]: [{"n": n, "say": s.format(h=p["home"], a=p["away"]), "odds": round(o + i % 7 / 50, 2), "fair": round(f + i % 7 / 50, 3)} for o, f, n, s in ODDS] for i, p in enumerate(BOARD["picks"])}
first = [p["id"] for p in BOARD["picks"]][:5]; BOOM = {"day": DAY, "five": [{"id": i, "bet": "b1", "odds": 1.9} for i in first], "done": [{"day": DAY, "odds": 2, "result": r} for r in ("won", "lost", "won", "void")], "m": M}


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=ROOT / "public")); threading.Thread(target=srv.serve_forever, daemon=True).start(); url, bad = f"http://localhost:{srv.server_port}/#/boom", []
with sync_playwright() as pw:
    chrome = pw.chromium.launch(executable_path="/usr/bin/google-chrome" if Path("/usr/bin/google-chrome").exists() else None)

    def phone(size=(390, 844), look=None, kinds=None, boom=BOOM):
        c = chrome.new_context(viewport={"width": size[0], "height": size[1]}, timezone_id="Africa/Lagos", service_workers="block")
        c.add_init_script(f"const D=Date,skew=D.parse('{DAY}T09:00+01:00')-D.now();Date=class extends D{{constructor(...a){{a.length?super(...a):super(D.now()+skew)}}static now(){{return D.now()+skew}}}};localStorage.setItem('nod.guided','1');localStorage.setItem('nod.news','99');localStorage.setItem('nod.hailed',Date.now());localStorage.setItem('nod.sound','{{}}');" + (f"localStorage.setItem('nod.look',JSON.stringify({json.dumps(look)}));" if look else "") + (f"localStorage.setItem('nod.kinds',JSON.stringify({json.dumps(kinds)}));" if kinds else ""))
        c.route("**/api/**", lambda r: r.fulfill(json={"me": None}) if r.request.url.endswith("/me") else r.fulfill(status=503, json={"error": "Not now"})); c.route("**/board.json", lambda r: r.fulfill(json=BOARD)); c.route("**/results.json", lambda r: r.fulfill(json={"days": []})); c.route("**/boom.json", lambda r: r.fulfill(json=boom) if boom else r.fulfill(status=404, body="")); c.route("https://site.api.espn.com/**", lambda r: r.fulfill(json={"events": []}))
        g = c.new_page(); g.on("pageerror", lambda e: bad.append(str(e))); g.goto(url); g.wait_for_selector("#cut"); return g

    g = phone(); assert not g.locator("[data-odds][aria-pressed=true], [data-do=kind][aria-pressed=true]").count() and not g.locator("#total").count(), "nothing is chosen until you choose"
    assert g.locator(".paid_ li").count() == 5 and "2 landed, 1 missed" in g.inner_text(".paid_")
    g.fill("#odds", "40"); g.keyboard.press("Enter"); g.wait_for_timeout(400); assert "Which sport?" in g.inner_text("#cut"); g.click("[data-do=kind][data-v=football]"); g.wait_for_selector("#total")
    got = lambda: float(g.get_attribute("#total", "data-value")); rows = lambda: g.locator("#cut > .list").first.locator("li").count()
    assert 39 < got() < 46 and re.search(r"about 1 time in 4\d", g.inner_text("#cut")), (got(), g.inner_text("#cut")); fair = [float(x) for x in re.findall(r"fair ([\d.]+)", g.locator("#cut > .list").first.inner_text())]; assert len(fair) == rows()
    g.fill("#odds", "26"); g.keyboard.press("Enter"); g.click("[data-do=fine-legs][data-v='1']"); g.wait_for_timeout(300); assert rows() == 1 and abs(got() - 26) < 1.5 and "3-1" in g.inner_text("#cut").replace(":", "-")
    g.click("[data-do=fine-legs][data-v='0']"); g.click("[data-odds='3']"); g.wait_for_timeout(300); assert 2.9 < got() < 3.4 and "times in 10" in g.inner_text("#cut")
    g.click("[data-do=fine-each][data-v='1']"); g.click("[data-odds='10']"); g.wait_for_timeout(300); assert rows() > 4, "each one short"
    g.click("[data-keep]"); g.wait_for_timeout(200); s = g.evaluate("JSON.parse(localStorage.getItem('nod.slips'))"); assert len(s) == 1 and all(re.match(r"b\d+$", x["bet"]) and x["say"] for x in s[0]["legs"]); assert g.inner_text("[data-keep]") == "Saved"
    g.wait_for_timeout(600); g.locator("#sheet[open]").count() and g.click("#sheet [data-do=shut]"); g.click("#cut > .list a.line >> nth=0"); g.wait_for_selector(".pickbox"); assert "Boom's pick" in g.inner_text(".pickbox"); g.click("#back"); g.wait_for_selector(".paid_"); g.click(".paid_ button.add >> nth=0"); assert g.locator("#mine:not([hidden])").count(), "on my own slip"
    g = phone(boom=None); assert "Reading the prices" in g.inner_text("#cut")
    for size in ((320, 568), (360, 740), (844, 390), (1280, 800)):
        g = phone(size, kinds=["football"]); g.click("[data-odds='100']"); g.wait_for_timeout(200); assert g.evaluate("document.documentElement.scrollWidth <= innerWidth"), size
    for w in ("space", "eclipse", "saturn", "aurora", "deep", "neon"):
        for m in ("dark", "light"):
            g = phone(look={"theme": w, "mode": m}, kinds=["football"]); g.click("[data-odds='10']"); g.wait_for_selector("#total"); assert g.evaluate("getComputedStyle(document.querySelector('.paid_ button.add')).opacity") == "1" and not re.search(r"%|undefined|null|NaN", g.inner_text("main"))
assert not bad, bad; print("boom: any odds, one match or several, kept, opened, in every world")
