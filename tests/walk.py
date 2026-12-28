"""Opens the real app in a real browser and walks through it, the easy days and the awkward ones. python tests/walk.py [folder for pictures]"""
import copy, json, sys, threading
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT, SHOTS = Path(__file__).resolve().parents[1], Path(sys.argv[1]) if len(sys.argv) > 1 else None
BOARD = json.loads((ROOT / "tests" / "board.sample.json").read_text())
DAY = BOARD["day"]


RULES = next(l.split(":", 1)[1].strip() for l in (ROOT / "public" / "_headers").read_text().splitlines() if "Content-Security-Policy" in l)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def end_headers(self): self.send_header("Content-Security-Policy", RULES.replace("upgrade-insecure-requests", "")); super().end_headers()      # the live site's own rules


def results(b):
    f = b["features"].get("fifty")
    by = {p["id"]: p for p in b["picks"]}
    return {"days": [{"day": b["day"], "picks": [{k: p.get(k) for k in ("id", "sport", "kickoff", "home", "away", "logo_h", "logo_a", "league", "bet", "odds", "final", "result")} | {"say": p["pick"]} for p in b["picks"]],
                      "six": [x["id"] for x in b["features"].get("six", [])],
                      "fifty": f and {**f, "legs": [{**x, **{k: by[x["id"]][k] for k in ("sport", "kickoff", "home", "away", "logo_h", "logo_a", "final")}} for x in f["legs"]], "result": "won"}}] if b["picks"] else []}


def played(b):
    b = copy.deepcopy(b)
    for i, p in enumerate(b["picks"]):
        p["final"], p["result"] = "2-1", ("won", "won", "lost", "won", "void")[i % 5]
        for c in p.get("claims") or []: c["result"] = "won"
    return b


def awkward(b):
    b = copy.deepcopy(b); s = b["features"]["six"]; b["features"]["six"] = s[:4]
    b["features"]["fifty"] = {"legs": s[:2], "odds": 1.77}
    p = next(p for p in b["picks"] if p["id"] == s[0]["id"]); p["late"] = {"at": f"{DAY}T15:15+01:00", "stands": False, "now_says": "under 3.5 goals"}
    p["home"] = "Borussia Mönchengladbach"; p["away"] = "Wolverhampton Wanderers"
    return b


def other(p, minute):
    """The same for the other sports: the second period, the home side ahead"""
    k = datetime.fromisoformat(p["kickoff"]); m = minute + 960 - (k.hour * 60 + k.minute + 1440 * (k.date().isoformat() > DAY)); on, each = 0 <= m < 150, {"hockey": 1, "tennis": 6}.get(p["sport"], 28)
    c = {"id": p["id"], "status": {"displayClock": "6:30", "period": 2, "type": {"name": "STATUS_IN_PROGRESS" if on else "STATUS_SCHEDULED", "state": "in" if on else "pre"}},
         "competitors": [{"id": k, "homeAway": k, "team": {"id": k}, "score": str(each * 2 - (k == "away") * 1), "linescores": [{"value": each}, {"value": each - (k == "away"), **({"winner": k == "home"} if p["sport"] == "tennis" else {})}]} for k in ("home", "away")]}
    return {"id": p["id"], "status": c["status"], "competitions": [c], **({"groupings": [{"competitions": [c]}]} if p["sport"] == "tennis" else {})}


def espn(board, minute):
    """What ESPN would say `minute` minutes after four o'clock: every home side one up, a corner and two bookings each."""
    def answer(route):
        road = route.request.url.split("/sports/")[1].split("/scoreboard")[0].split("/summary")[0]; slug = road.replace("soccer/", ""); ev = []
        for p in board["picks"]:
            if p["slug"] != slug: continue
            if p["sport"] != "football": ev.append(other(p, minute)); continue
            m = minute + (16 - int(p["kickoff"][11:13])) * 60 - int(p["kickoff"][14:16]); on = 0 <= m < 110
            ev.append({"id": p["id"], "status": {"clock": min(m, 90) * 60, "displayClock": f"{min(m, 90)}'", "period": 1 if m < 47 else 2, "type": {"name": "STATUS_IN_PROGRESS" if on else "STATUS_SCHEDULED", "state": "in" if on else "pre"}},
                       "competitions": [{"competitors": [{"homeAway": k, "team": {"id": k}, "score": "1" if k == "home" else "0", "statistics": [{"name": "wonCorners", "displayValue": "1"}]} for k in ("home", "away")],
                                         "details": [{"clock": {"displayValue": "8'"}, "team": {"id": "home"}, "scoringPlay": True}] + [{"clock": {"displayValue": "9'"}, "team": {"id": k}, "yellowCard": True} for k in ("home", "home", "away", "away")]}]})
        route.fulfill(json={"events": ev})
    return answer


def quiet_day(b):
    return {**b, "picks": [], "features": {"six": [], "fifty": None}}


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=ROOT / "public")); threading.Thread(target=srv.serve_forever, daemon=True).start()
    url, bad = f"http://localhost:{srv.server_port}/", []
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(executable_path="/usr/bin/google-chrome" if Path("/usr/bin/google-chrome").exists() else None)

        def phone(board, at="14:45", size=(390, 844), **k):
            c = chrome.new_context(viewport={"width": size[0], "height": size[1]}, timezone_id="Africa/Lagos", permissions=["clipboard-read", "clipboard-write"], **{"service_workers": "block", **k})
            c.add_init_script(f"const D=Date,skew=D.parse('{DAY}T{at}+01:00')-D.now();Date=class extends D{{constructor(...a){{a.length?super(...a):super(D.now()+skew)}}static now(){{return D.now()+skew}}}};delete Navigator.prototype.share;")
            if board:
                c.route("**/board.json", lambda r: r.fulfill(json=board)); c.route("**/results.json", lambda r: r.fulfill(json=results(board)))
                c.route("https://site.api.espn.com/**", espn(board, int(at[:2]) * 60 + int(at[3:]) - 960)); c.route("**/claims/*.json", lambda r: r.fulfill(json={p["id"]: {"claims": {x["bet"]: "won" for x in p.get("claims") or []}} for p in board["picks"] if p["result"]}))
            g = c.new_page(); g.on("pageerror", lambda e: bad.append(str(e))); g.on("console", lambda m: m.type == "error" and "ERR_" not in m.text and bad.append(m.text))
            g.goto(url); g.wait_for_selector("#main > *")
            return g

        def snap(g, name):
            assert g.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{name} spills sideways"
            assert "%" not in g.inner_text("body") and "undefined" not in g.inner_text("body") and "null" not in g.inner_text("body"), name
            if SHOTS: g.screenshot(path=str(SHOTS / f"{name}.png"))

        for name, board, at in (("day", BOARD, "14:45"), ("live", BOARD, "16:40"), ("night", played(BOARD), "23:30"), ("awkward", awkward(BOARD), "14:45"), ("empty", quiet_day(BOARD), "09:00")):
            for size in ((390, 844), (320, 568), (844, 390), (820, 1180), (1440, 900)):
                g = phone(board, at, size); w = f"{name}-{size[0]}"; g.wait_for_timeout(1200 if SHOTS else 100); snap(g, w)
                for tab in ("tailor", "card", "history"):
                    g.click(f"nav a[href='#/{tab}']"); g.wait_for_selector(f"nav [aria-current][href='#/{tab}']"); g.wait_for_timeout(700 if SHOTS else 280); snap(g, f"{w}-{tab}")
                    assert g.evaluate("[...document.querySelectorAll('main, main *')].every((e) => !/auto|scroll/.test(getComputedStyle(e).overflowY))"), "one page, one scroll"
                if board["picks"]:
                    g.click("nav a[href='#/card']"); g.wait_for_timeout(300); g.click(".line >> nth=9"); g.wait_for_selector(".match"); g.wait_for_timeout(500 if SHOTS else 280); snap(g, f"{w}-match"); assert g.evaluate("scrollY") == 0
                    g.go_back(); g.wait_for_selector(".blocks"); g.wait_for_timeout(300); g.evaluate("scrollTo(0, 500)"); y = g.evaluate("scrollY"); g.evaluate("document.querySelectorAll('.line')[12].click()"); g.wait_for_selector(".match"); g.wait_for_timeout(300); g.go_back(); g.wait_for_selector(".blocks"); g.wait_for_timeout(300)
                    assert abs(g.evaluate("scrollY") - y) < 2, ("back returns to the same place", y, g.evaluate("scrollY"))
                g.context.close()

        # a finger can scroll from anywhere: the orb, the big number, a pick, a button. And a live update never moves the page.
        g = phone(BOARD, "16:40", has_touch=True); cdp = g.context.new_cdp_session(g)
        for tab, spots in (("today", (".hero canvas", ".hero h1", ".line .what")), ("tailor", ("#odds", ".quick button", "#cut .line")), ("card", (".line .price", ".head")), ):
            for spot in spots:
                g.goto(url + f"#/{tab}"); g.reload(); g.wait_for_selector(spot); g.wait_for_timeout(300); r = g.locator(spot).first.bounding_box(); x, y = min(r["x"] + r["width"] / 2, 380), min(r["y"] + r["height"] / 2, 700)
                cdp.send("Input.synthesizeScrollGesture", {"x": x, "y": y, "yDistance": -300, "speed": 1500}); assert g.evaluate("scrollY") >= min(60, g.evaluate("document.documentElement.scrollHeight - innerHeight")) > 0, f"{spot} on {tab} won't scroll"
        g.goto(url + "#/card"); g.reload(); g.wait_for_selector(".line.good"); g.evaluate("scrollTo(0, 700)"); y = g.evaluate("scrollY"); g.context.unroute("https://site.api.espn.com/**"); g.context.route("https://site.api.espn.com/**", espn(BOARD, 44)); was = g.inner_text("main")
        g.wait_for_selector("main .clock:has-text(\"44'\")", timeout=40000); assert g.evaluate("scrollY") == y and g.inner_text("main") != was, "a live update moved the page"

        # colours: a home win is green at 1-0, an away win red, an over that is already in is settled, a match called off is grey
        g = phone(BOARD, "16:40"); tone = lambda id, bet: g.evaluate("([i, b]) => import('/js/ui.js').then((u) => { const s = u.stand({ id: i, kickoff: '" + DAY + "T16:00+01:00' }, b, null); return [s.tone, s.over]; })", [id, bet])
        g.click("nav a[href='#/card']"); g.wait_for_selector(".line.good"); four = next(p["id"] for p in BOARD["picks"] if p["kickoff"][11:16] == "16:00")
        assert tone(four, "home") == ["good", False] and tone(four, "away") == ["bad", False] and tone(four, "cards_over25") == ["good", True] and tone(four, "h2_home") == ["wait", False] and tone(four, "goals_under05") == ["bad", True]
        v = played(BOARD); g = phone(v, "23:30"); g.click("nav a[href='#/card']"); g.wait_for_selector(".line.off .badge"); assert g.evaluate("getComputedStyle(document.querySelector('.line.off .badge')).backgroundColor") == "rgb(125, 135, 142)"

        g = phone(awkward(BOARD)); assert "Only 4 today" in g.inner_text("main") and "1.77" in g.inner_text(".hero")

        # Tailor: only the odds. Tap one, type one, save it, find it in History, share it, a friend opens it
        g = phone(BOARD); g.click("nav a[href='#/tailor']"); g.wait_for_selector("#cut .line"); num = lambda: float(g.get_attribute("#total", "data-value")); assert g.locator("main input, main select, main textarea").count() == 1
        for n in (2, 10, 100, 500): g.click(f"[data-odds='{n}']"); assert n * .95 < num() < n * 1.2, (n, num())
        g.click(".ask label"); g.keyboard.type("7.5"); g.wait_for_timeout(400); assert 7.3 < num() < 9; g.keyboard.press("Enter"); g.wait_for_timeout(100); n = g.locator("#cut .line").count()
        g.click(".ask label"); g.keyboard.type("<b>"); g.keyboard.press("Enter"); assert g.input_value("#odds") == "7.5" and g.locator("#cut .line").count() == n
        g.click("[data-keep]"); assert g.inner_text("[data-keep]") == "Saved"; g.click("[data-share]"); g.wait_for_timeout(150); text = g.evaluate("navigator.clipboard.readText()"); assert "Total" in text, text
        g.click("nav a[href='#/history']"); g.wait_for_selector(".fold"); assert g.locator(".fold").count() == 1; g.click("summary"); assert g.locator(".fold .line").count() == n; g.click("[data-tab=nod]"); g.wait_for_selector(".tally")
        f = phone(BOARD); f.goto(text.split("\n")[-1]); f.reload(); f.wait_for_selector("#cut .line"); assert f.locator("#cut .line").count() == n and "Shared with you" in f.inner_text("main"); snap(f, "shared")
        g.wait_for_timeout(2600); g.click("[data-get]"); g.wait_for_selector("#get[open]"); snap(g, "get")

        # caught in the middle of an update: the first load gets an old file, the second is whole
        c = chrome.new_context(service_workers="block"); g = c.new_page(); hits = []
        c.route("**/js/ui.js", lambda r: (hits.append(1), r.fulfill(body="export const old = 1", content_type="text/javascript") if len(hits) == 1 else r.continue_())); g.goto(url); g.wait_for_selector("#main > *", timeout=9000)

        # without a connection it still opens
        g = phone(None, service_workers="allow"); g.evaluate("navigator.serviceWorker.ready"); g.reload(); g.wait_for_selector("#main > *"); g.wait_for_timeout(600); g.context.set_offline(True); srv.shutdown(); srv.server_close()
        g.reload(); g.wait_for_selector("#main > *"); assert "No connection" not in g.inner_text("main"), "offline"
        chrome.close()
    assert not bad, bad
    print("every screen opens, nothing broken")


main()
