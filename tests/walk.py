"""Opens the real app in a real browser and walks through it, the easy days and the awkward ones. python tests/walk.py [folder for pictures]"""
import re
import os, copy, json, sys, threading
from datetime import datetime
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT, SHOTS = Path(__file__).resolve().parents[1], Path(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] != "quick" else None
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
    b["features"]["fifty"] = {"legs": s[:2], "odds": 1.9}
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


MIX = "localStorage.getItem('nod.kinds')||localStorage.setItem('nod.kind','\"mix\"');"      # which sport has been answered, except where a test asks
QUIET = "localStorage.setItem('nod.year','\"off\"');const T=Math.floor((Date.now()+36e5)/864e5);localStorage.getItem('nod.nudge')||localStorage.setItem('nod.nudge',JSON.stringify({day:T,saved:{n:1,at:T}}));localStorage.getItem('nod.news')||localStorage.setItem('nod.news','99');localStorage.setItem('nod.heard','1');localStorage.getItem('nod.sound')||localStorage.setItem('nod.sound','{\"music\":false,\"taps\":true}');"      # already asked today, so the other tests aren't interrupted


def quiet_day(b):
    return {**b, "picks": [], "features": {"six": [], "fifty": None}}


CONTRAST = """() => { const pen = document.createElement('canvas').getContext('2d', { willReadFrequently: true }), rgba = (c) => { pen.clearRect(0, 0, 1, 1); pen.fillStyle = c; pen.fillRect(0, 0, 1, 1); const d = pen.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const lay = (a, b) => [0, 1, 2].map((i) => a[i] * a[3] + b[i] * (1 - a[3])).concat(1), lum = (c) => { const f = c.slice(0, 3).map((v) => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]; };
  const under = (e) => { const s = []; for (let x = e; x; x = x.parentElement) { const c = rgba(getComputedStyle(x).backgroundColor); if (c[3] > 0) { s.push(c); if (c[3] > .99) break; } } return s.reverse().reduce((b, c) => lay(c, b), [0, 0, 0, 1]); }, out = [];
  const w = document.createTreeWalker(document.body, 4); while (w.nextNode()) { const t = w.currentNode.textContent.trim(), e = w.currentNode.parentElement; if (!t || !e.checkVisibility({ opacityProperty: true }) || e.closest('.hide, #toast, dialog:not([open]), script, noscript, :disabled, number-flow')) continue; const s = getComputedStyle(e), b = under(e), c = lay(rgba(s.color), b), [x, y] = [lum(c), lum(b)].sort((p, q) => q - p), r = (x + .05) / (y + .05), big = parseFloat(s.fontSize) >= 24 || (parseFloat(s.fontSize) >= 18.6 && s.fontWeight >= 700); if (r < (big ? 3 : 4.5) - .02) out.push(`${t.slice(0, 24)} ${r.toFixed(2)}`); } return out; }"""


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=ROOT / os.environ.get("PUBLIC", "public"))); threading.Thread(target=srv.serve_forever, daemon=True).start()
    url, bad = f"http://localhost:{srv.server_port}/", []
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(executable_path="/usr/bin/google-chrome" if Path("/usr/bin/google-chrome").exists() else None)

        def phone(board, at="14:45", size=(390, 844), look=None, new=False, app=False, mix=True, **k):
            c = chrome.new_context(viewport={"width": size[0], "height": size[1]}, timezone_id="Africa/Lagos", permissions=["clipboard-read", "clipboard-write"], **{"service_workers": "block", **k})
            c.add_init_script(f"const D=Date,skew=D.parse('{DAY}T{at}+01:00')-D.now();Date=class extends D{{constructor(...a){{a.length?super(...a):super(D.now()+skew)}}static now(){{return D.now()+skew}}}};delete Navigator.prototype.share;" + QUIET + (MIX if mix else "") + ("" if new else "localStorage.getItem('nod.guided')||localStorage.setItem('nod.guided','1');") + (f"localStorage.getItem('nod.look')||localStorage.setItem('nod.look',JSON.stringify({json.dumps(look)}));" if look else "") + ("sessionStorage.setItem('nod.app','1');" if app else ""))
            c.route("**/api/**", lambda r: r.fulfill(json={"me": None}) if r.request.url.endswith("/me") else r.fulfill(status=503, json={"error": "Not now"}))
            if board:
                c.route("**/board.json", lambda r: r.fulfill(json=board)); c.route("**/results.json", lambda r: r.fulfill(json=results(board)))
                c.route("https://site.api.espn.com/**", espn(board, int(at[:2]) * 60 + int(at[3:]) - 960)); c.route("**/claims/*.json", lambda r: r.fulfill(json={p["id"]: {"claims": {x["bet"]: "won" for x in p.get("claims") or []}} for p in board["picks"] if p["result"]}))
            g = c.new_page(); g.on("pageerror", lambda e: bad.append(str(e))); g.on("console", lambda m: m.type == "error" and "ERR_" not in m.text and "Failed to load resource" not in m.text and bad.append(m.text))
            g.goto(url); g.wait_for_selector("#main > :not([aria-hidden])")
            return g

        def snap(g, name):
            assert g.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{name} spills sideways"
            wrong = re.search(r".{0,60}(%|undefined|null).{0,60}", g.inner_text("body")); assert not wrong, (name, wrong)
            if SHOTS: g.screenshot(path=str(SHOTS / f"{name}.png"))

        for name, board, at in (("day", BOARD, "14:45"), ("live", BOARD, "16:40"), ("night", played(BOARD), "23:30"), ("awkward", awkward(BOARD), "14:45"), ("empty", quiet_day(BOARD), "09:00")):
            for size in ((390, 844), (320, 568), (844, 390), (820, 1180), (1440, 900)) if "quick" not in sys.argv else ():
                g = phone(board, at, size); w = f"{name}-{size[0]}"; g.wait_for_timeout(1200 if SHOTS else 100); snap(g, w)
                for tab in ("tailor", "climb", "card", "history", "people", "best"):
                    g.evaluate("(t) => { location.hash = `#/${t}`; }", tab); g.wait_for_selector("nav [aria-current]"); g.wait_for_timeout(700 if SHOTS else 280); snap(g, f"{w}-{tab}")
                    assert g.evaluate("[...document.querySelectorAll('main, main *')].every((e) => !/auto|scroll/.test(getComputedStyle(e).overflowY))"), "one page, one scroll"
                if board["picks"]:
                    g.click("nav a[href='#/card']"); g.wait_for_timeout(300); g.click(".line >> nth=9"); g.wait_for_selector(".match"); g.wait_for_timeout(500 if SHOTS else 280); snap(g, f"{w}-match"); assert g.evaluate("scrollY") == 0
                    g.go_back(); g.wait_for_selector(".blocks"); g.wait_for_timeout(300); g.evaluate("scrollTo(0, 500)"); y = g.evaluate("scrollY"); g.evaluate("document.querySelectorAll('.line')[12].click()"); g.wait_for_selector(".match"); g.wait_for_timeout(300); g.go_back(); g.wait_for_selector(".blocks"); g.wait_for_timeout(300)
                    assert abs(g.evaluate("scrollY") - y) < 2, ("back returns to the same place", y, g.evaluate("scrollY"))
                g.click("#you"); g.wait_for_selector(".pitch"); g.wait_for_timeout(400); snap(g, f"{w}-you")
                g.context.close()

        # a finger can scroll from anywhere: the orb, the big number, a pick, a button. And a live update never moves the page.
        g = phone(BOARD, "16:40", has_touch=True); cdp = g.context.new_cdp_session(g)
        for tab, spots in (("today", (".hero canvas", ".hero h1", ".line .what")), ("climb", (".peak", ".set small", ".set .name_")), ("card", (".line .price", ".head")), ):
            for spot in spots:
                g.goto(url + f"#/{tab}"); g.reload(); g.wait_for_selector(spot); g.wait_for_timeout(300); r = g.locator(spot).first.bounding_box(); x, y = min(r["x"] + r["width"] / 2, 380), min(r["y"] + r["height"] / 2, 700)
                cdp.send("Input.synthesizeScrollGesture", {"x": x, "y": y, "yDistance": -300, "speed": 1500}); assert g.evaluate("scrollY") >= min(60, g.evaluate("document.documentElement.scrollHeight - innerHeight")) > 0, f"{spot} on {tab} won't scroll"
        g.goto(url + "#/card"); g.reload(); g.wait_for_selector(".line.play"); g.wait_for_timeout(500); g.evaluate("scrollTo(0, 700)"); y = g.evaluate("scrollY"); g.context.unroute("https://site.api.espn.com/**"); g.context.route("https://site.api.espn.com/**", espn(BOARD, 44)); was = g.inner_text("main")
        g.wait_for_selector("main .clock:has-text(\"44'\")", timeout=40000); assert g.evaluate("scrollY") == y and g.inner_text("main") != was, "a live update moved the page"

        # colours: whatever can still change is yellow, an over that is already in is settled, a match called off is grey
        g = phone(BOARD, "16:40"); tone = lambda id, bet: g.evaluate("([i, b]) => import('/js/ui.js').then((u) => { const s = u.stand({ id: i, kickoff: '" + DAY + "T16:00+01:00' }, b, null); return [s.tone, s.over]; })", [id, bet])
        g.click("nav a[href='#/card']"); g.wait_for_selector(".line.play"); four = next(p["id"] for p in BOARD["picks"] if p["kickoff"][11:16] == "16:00")
        assert tone(four, "home") == ["play", False] and tone(four, "away") == ["play", False] and tone(four, "cards_over25") == ["good", True] and tone(four, "h2_home") == ["play", False] and tone(four, "goals_under05") == ["bad", True]
        v = played(BOARD); g = phone(v, "23:30"); g.click("nav a[href='#/card']"); g.wait_for_selector(".line.off .ring_ > i:not(.crest)"); assert g.evaluate("getComputedStyle(document.querySelector('.line.off .ring_ > i:not(.crest)')).backgroundColor") == "rgb(125, 135, 142)"

        g = phone(awkward(BOARD)); assert "Only 4 today" in g.inner_text("main") and "It was 1.90" in g.inner_text(".hero") and "1.77" in g.inner_text(".hero")
        # one pick, one price: Today, the match and the Full Card agree
        g = phone(BOARD); x = BOARD["features"]["six"][0]; row = g.locator(f".line[href*='/{x['id']}/']").first; p = row.locator(".price").text_content(); row.click(); g.wait_for_selector(".pickbox"); assert g.inner_text(".pickbox .big") == p
        assert g.locator(".match .list a[href]").count() == 0, "the other picks in a match lead nowhere: you are already there"

        # Tailor: only the odds. Tap one, type one, save it, find it in History, share it, a friend opens it
        g = phone(BOARD); g.click("nav a[href='#/tailor']"); g.wait_for_selector("#cut .nothing"); assert g.locator(".quick [aria-pressed=true]").count() == 0 and g.input_value("#odds") == "", "nothing is chosen until you choose"; num = lambda: float(g.get_attribute("#total", "data-value")); assert g.locator("main input, main select, main textarea").count() == 1
        for n in (2, 10, 100, 500): g.click(f"[data-odds='{n}']"); assert n * .95 < num() < n * 1.2, (n, num())
        g.click(".ask label"); g.keyboard.type("7.5"); g.wait_for_timeout(400); assert 7.3 < num() < 9; g.keyboard.press("Enter"); g.wait_for_timeout(100); n = g.locator("#cut .line").count()
        g.click(".ask label"); g.keyboard.type("<b>"); g.keyboard.press("Enter"); assert g.input_value("#odds") == "7.5" and g.locator("#cut .line").count() == n
        g.click("[data-keep]"); assert g.inner_text("[data-keep]") == "Saved"; g.click("[data-do=share]"); g.wait_for_timeout(300); text = g.evaluate("navigator.clipboard.readText()"); assert "Total" in text, text
        g.click("nav a[href='#/history']"); g.wait_for_selector(".fold"); assert g.locator(".fold").count() == 1; g.click("summary"); assert g.locator(".fold .line").count() == n; g.click("[data-tab=nod]"); g.wait_for_selector(".tally")
        f = phone(BOARD); f.goto(text.split("\n")[-1]); f.reload(); f.wait_for_selector("#cut .line"); assert f.locator("#cut .line").count() == n and "Shared with you" in f.inner_text("main"); snap(f, "shared")
        g.click("[data-tab=mine]"); g.click("summary") if not g.locator(".fold[open]").count() else None; g.click("[data-do=forget]"); g.wait_for_selector("text=No slips yet"); g.click("#toast button"); g.wait_for_selector(".fold"); g.click("[data-do=forget]"); g.wait_for_selector("text=No slips yet"); g.reload(); g.wait_for_selector("[data-tab=mine]"); g.click("[data-tab=mine]"); g.wait_for_selector("text=No slips yet")

        # which sport: asked the first time, kept to, remembered, and the same answer serves Climb
        g = phone(BOARD, mix=False); g.click("nav a[href='#/tailor']"); g.click("[data-odds='5']"); assert "Which sport?" in g.inner_text("#cut") and not g.locator("#cut .line, .kinds [aria-pressed=true]").count(); snap(g, "sports-ask"); sport = {p["id"]: p["sport"] for p in BOARD["picks"]}
        ids = lambda s: {sport[h.split("/")[2]] for h in g.eval_on_selector_all(s, "(l) => l.map((a) => a.getAttribute('href'))")}
        g.click("[data-do=kind][data-v=football]"); g.wait_for_selector("#cut .line"); assert ids("#cut a.line") == {"football"}; g.wait_for_timeout(900); snap(g, "sports-football"); g.click("[data-odds='10']"); g.click("[data-do=kind][data-v=basketball]"); assert ids("#cut a.line") == {"football", "basketball"}; assert g.locator(".kinds [aria-pressed=true]").count() == 2; g.wait_for_timeout(900); snap(g, "sports-two"); g.click("[data-do=kind][data-v=football]"); assert ids("#cut a.line") == {"basketball"}; g.click("[data-do=kind][data-v=basketball]"); assert "Which sport?" in g.inner_text("#cut"); g.click("[data-do=kind][data-v=basketball]"); g.click("[data-odds='10']"); assert ids("#cut a.line") == {"basketball"}
        g.reload(); g.wait_for_selector(".kinds"); assert g.get_attribute("[data-do=kind][data-v=basketball]", "aria-pressed") == "true"
        g.evaluate("location.hash = '#/climb'"); g.fill("#c-stake", "1000"); g.click("[data-do=climb-odds][data-v='2']"); g.click("[data-do=climb-more]"); g.click("[data-do=climb-start]"); g.wait_for_selector("[data-do=climb-stake]"); assert ids(".step_ .what") == {"basketball"}; g.click("[data-do=kind][data-v=football]"); g.click("[data-do=kind][data-v=basketball]"); assert ids(".step_ .what") == {"football"}; g.click("[data-do=climb-another]"); assert ids(".step_ .what") == {"football"}; g.wait_for_timeout(600); snap(g, "sports-climb")
        # several climbs: each keeps its own place, and the second one stays off the first one's matches
        hrefs = lambda: set(g.eval_on_selector_all(".step_ .what, .list a.line", "(l) => l.map((a) => a.getAttribute('href').split('/')[2])")); g.click("[data-do=climb-stake]"); one_ = hrefs(); g.click("[data-do=climb-show][data-v=new]"); assert "Plan your climb" in g.inner_text("main"); g.fill("#c-stake", "500"); g.click("[data-do=climb-odds][data-v='2']"); [g.click("[data-do=climb-more]") for _ in range(3)]; g.click("[data-do=climb-start]"); g.wait_for_selector("[data-do=climb-stake]"); assert g.locator("[data-do=climb-show]").count() == 3; assert not hrefs() & one_, "one miss shouldn't end both"; snap(g, "climbs")
        g.click("[data-do=climb-show] >> nth=1"); assert hrefs() == one_ and "Playing now" in g.inner_text("main"); g.reload(); g.wait_for_selector(".climbs"); assert g.locator("[data-do=climb-show]").count() == 3; g.click("[data-do=climb-show] >> nth=0"); g.click("[data-do=climb-end]"); assert g.locator("[data-do=climb-show]").count() == 2 and "Earlier climbs" in g.inner_text("main") and hrefs() == one_
        one = {**BOARD, "picks": [p for p in BOARD["picks"] if p["sport"] != "football"], "features": {"six": [], "fifty": None}}; g = phone(one, mix=False); g.click("nav a[href='#/tailor']"); g.click("[data-do=kind][data-v=football]"); g.click("[data-odds='5']"); assert "No football left today" in g.inner_text("#cut"); [g.click(f"[data-do=kind][data-v={k}]") for k in ("basketball", "hockey")]; g.wait_for_selector("#cut .line")
        g = phone(BOARD, mix=False, size=(320, 568)); g.click("nav a[href='#/tailor']"); g.click("[data-odds='5']"); snap(g, "sports-small"); assert g.evaluate("[...document.querySelectorAll('.kinds button')].every((b) => b.scrollWidth <= b.clientWidth)"), "the names fit"

        # the website offers the app; the app doesn't, it shares
        for ua, word in (("Mozilla/5.0 (Linux; Android 14) Chrome/130 Mobile", "Download"), ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)", "Add to Home Screen"), ("Mozilla/5.0 (X11; Linux x86_64) Chrome/130", "Scan with your phone")):
            g = phone(BOARD, user_agent=ua); g.click("#getapp"); g.wait_for_selector("#sheet[open]"); assert word in g.inner_text("#sheet"); g.wait_for_timeout(300); snap(g, f"get-{word[:4]}"); g.keyboard.press("Escape"); assert not g.locator("#sheet[open]").count(); g.click(".getbox button"); g.wait_for_selector("#sheet[open]"); g.mouse.click(195, 20); assert not g.locator("#sheet[open]").count()
        g = phone(BOARD, app=True); assert not g.locator("a[href='/nod.apk'], .getbox").count(); g.click("#you"); assert "Get the app" not in g.inner_text("main"); g.click("#getapp"); g.wait_for_timeout(200); assert "One pick for every match" in g.evaluate("navigator.clipboard.readText()")

        # the tour: offered once, skipped with one tap anywhere, there again when asked for; never in front of a slip someone sent. It lights up the real thing each time
        g = phone(BOARD, new=True); g.wait_for_selector("#guide[open] >> text=Welcome to Nod"); g.click("#guide >> text=Skip"); assert not g.locator("#guide[open]").count(); g.wait_for_timeout(200); g.reload(); g.wait_for_selector(".hero"); g.wait_for_timeout(300); assert not g.locator("#guide[open]").count()
        g.click("#you"); g.click("[data-do=guide]"); g.click("[data-do=guide-next]"); g.wait_for_selector(".card_"); [g.click("[data-do=guide-next]") or g.wait_for_timeout(500) for _ in range(2)]; g.click("[data-do=guide-back]"); g.wait_for_timeout(400); assert g.inner_text(".far_ span").startswith("2 of"); g.click(".card_ [data-do=guide-end]"); assert not g.locator("#guide[open]").count(); g.wait_for_timeout(300); assert g.url.endswith("#/today")
        for size in ((390, 844), (320, 568), (844, 390), (1440, 900)):
            g = phone(BOARD, new=True, size=size); g.wait_for_selector("#guide[open]"); snap(g, f"tour-{size[0]}-0"); names = []
            for i in range(20):
                b = g.locator("[data-do=guide-next]"); 
                if not b.count(): break
                b.click(); g.wait_for_timeout(900); r = g.locator("#guide .foot .btn").last.bounding_box(); assert r["y"] >= 0 and r["y"] + r["height"] <= size[1] + 1, ("the button is on the screen", size, i, r); snap(g, f"tour-{size[0]}-{i + 1}")
                if g.locator(".spot").count(): z, c = g.locator(".spot").bounding_box(), g.locator(".card_").bounding_box(); names.append(g.inner_text(".card_ h1")); assert z["height"] > 8 and z["y"] < size[1] and z["x"] >= 0 and z["x"] + z["width"] <= size[0] + 1, (names[-1], size, z)
            assert len(names) >= 12 and len(set(names)) == len(names), names; g.click("[data-do=guide-join]"); g.wait_for_selector("#sheet[open] form")

        # what is new: once, to those who knew Nod before, never on top of the guide
        g = phone(BOARD); g.evaluate("localStorage.setItem('nod.news', '0')"); g.add_init_script("window.old = 1"); g.reload(); g.wait_for_selector("#sheet[open] >> text=New in Nod"); snap(g, "news"); g.click("#sheet [data-do=shut]"); assert not g.locator("#sheet[open]").count(); g.wait_for_timeout(200); assert g.locator("nav a[data-new]").count() == 1; g.click("nav a[data-place='2']"); g.wait_for_timeout(300); assert not g.locator("nav a[data-new]").count(); g.reload(); g.wait_for_timeout(1800); assert not g.locator("#sheet[open]").count()

        # the nudges. A profile: at the top, on a strip that can be put away, after a saved slip, and in a quiet moment, once a day. The app: only on the website, only on a phone, never again once downloaded
        droid, state = "Mozilla/5.0 (Linux; Android 14) Chrome/130 Mobile", lambda g: g.evaluate("JSON.parse(localStorage['nod.nudge'] || '{}')"); ago = lambda g, **k: (g.evaluate("(x) => localStorage.setItem('nod.nudge', JSON.stringify(x))", k), g.reload(), g.wait_for_selector(".hero"))
        g = phone(BOARD, user_agent=droid); today = g.evaluate("Math.floor((Date.now() + 36e5) / 864e5)"); assert g.inner_text("#you") == "Join" and "Get the Nod app" in g.inner_text("#getbar") and "Make your profile" in g.inner_text(".tip"); snap(g, "getbar"); g.click("nav a[href='#/card']"); assert g.is_visible("#getbar"); g.click("nav a[href='#/today']"); g.click("#getbar [data-do=tip-off]"); assert not g.is_visible("#getbar"); g.click(".tip [data-do=tip-off]"); assert not g.locator(".tip").count(); g.reload(); g.wait_for_selector(".hero"); assert not g.locator(".tip").count() and not g.is_visible("#getbar")
        ago(g, joinOff=today, appOff=today - 1); assert g.is_visible("#getbar"); g.click("#getbar [data-do=tip-off]"); ago(g, day=today - 1, join={"n": 1, "at": today - 1}, app={"n": 0, "at": 0}); g.wait_for_timeout(30000); assert not g.locator("#sheet[open]").count(), "not in the first half minute"
        g.wait_for_selector("#sheet[open] a[download]", timeout=25000); snap(g, "nudge-app"); assert state(g)["day"] == today; g.click("#sheet >> text=Not now"); g.wait_for_timeout(12000); assert not g.locator("#sheet[open]").count(), "once a day"
        g.click("#getapp"); g.evaluate("document.querySelector('#sheet a[download]').addEventListener('click', (e) => e.preventDefault())"); g.click("#sheet a[download]"); g.wait_for_selector("text=Now install it"); snap(g, "nudge-steps"); g.click("text=Got it"); assert state(g)["got"] == today; g.evaluate("(d) => { const n = JSON.parse(localStorage['nod.nudge']); n.joinOff = d; delete n.appOff; localStorage['nod.nudge'] = JSON.stringify(n); }", today); g.reload(); g.wait_for_selector(".hero"); assert not g.locator(".tip").count() and not g.is_visible("#getbar"), "downloaded: enough about the app"
        n = lambda x: g.evaluate("(x) => { localStorage['nod.nudge'] = JSON.stringify(x); return import('/js/nudge.js').then((m) => { const h = m.next(); return h && (h[0].includes('ask-join') ? 'join' : 'app'); }); }", x)
        ms = g.evaluate("Date.now()")
        for x, want in (({}, "app"), ({"day": today, "when": ms}, None), ({"day": today, "when": ms - 4 * 36 * 10**5}, "app"), ({"day": today, "two": today}, None), ({"app": {"n": 1, "at": today}}, "join"), ({"join": {"n": 2, "at": today}, "got": today}, None), ({"join": {"n": 2, "at": today - 1}, "got": today}, "join"), ({"join": {"n": 9, "at": today - 1}, "app": {"n": 9, "at": today - 1}}, None), ({"join": {"n": 9, "at": today - 2}, "got": today}, "join")): assert n(x) == want, (x, want)
        g.evaluate("localStorage.removeItem('nod.nudge')"); g.click("nav a[href='#/tailor']"); g.click("[data-odds='3']"); g.click("[data-keep]"); g.wait_for_selector("#sheet[open] [data-do=ask-join]"); assert "this phone only" in g.inner_text("#sheet"); g.click("#sheet >> text=Not now"); g.click("nav a[href='#/history']"); g.wait_for_selector(".tip [data-do=ask-join]"); snap(g, "nudge-keep"); g.click(".tip .mini"); g.wait_for_selector("#sheet[open] form")
        g = phone(BOARD, app=True, user_agent=droid); assert g.inner_text("#you") == "Join"; g.locator("[data-do=tip-off]").first.evaluate("(e) => e.click()"); assert not g.locator(".tip, a[download]").count() and "Nod has a new app" in g.inner_text("#getbar"), "the first app points to the new one"; g = phone(BOARD, app=True); assert not g.locator("a[download], #getbar:not([hidden])").count(), "inside the app nobody is told to get it"

        # Climb: his own example, typed goals, silly numbers, then up two steps, a void, and down
        won = lambda r: [{**p, "result": r, "final": "2-1", "claims": [{**c, "result": r} for c in p.get("claims") or []]} for p in BOARD["picks"]]
        g = phone(BOARD); g.evaluate("location.hash = '#/climb'"); g.wait_for_selector(".peak"); top = lambda: int(g.get_attribute("#total", "data-value")); vals = lambda: [g.input_value(f"#{i}") for i in ("c-stake", "c-odds", "c-goal")]
        # nothing is chosen until you choose
        assert vals() == ["", "", ""] and g.inner_text("#c-steps output") == "–" and not g.locator("[data-do=climb-start], #total, #c-quick [aria-pressed=true]").count() and "Plan your climb" in g.inner_text(".peak"); snap(g, "climb-blank"); g.fill("#c-goal", "5000"); g.press("#c-goal", "Enter"); g.wait_for_timeout(300); assert "stake and the odds" in g.inner_text("#toast") and vals() == ["", "", ""]
        g.click("[data-do=climb-odds][data-v='2']"); assert "a stake and the steps" in g.inner_text(".peak"); g.fill("#c-stake", "1000"); g.press("#c-stake", "Enter"); g.wait_for_timeout(300); [g.click("[data-do=climb-more]") for _ in range(10)]; g.wait_for_selector("#total"); assert top() == 1024000 and "512,000" in g.inner_text(".steps") and "in a row" in g.inner_text("#climb-rest")
        def put(id, v): g.fill(f"#{id}", v); g.keyboard.press("Enter"); g.wait_for_timeout(120)
        put("c-stake", "2k"); assert top() == 2048000 and g.input_value("#c-stake") == "2,000"; put("c-goal", "50000"); assert g.inner_text("#c-steps output") == "5" and top() == 64000; put("c-odds", "1.5"); assert g.inner_text("#c-steps output") == "5"
        for id, v in (("c-stake", "abc"), ("c-stake", "0"), ("c-odds", "1.1"), ("c-odds", "900"), ("c-goal", "1"), ("c-goal", "9b")): put(id, v); assert "NaN" not in g.inner_text("main") and g.locator("#toast.on").count(), (id, v)
        put("c-odds", "2"); put("c-stake", "1000"); [g.click("[data-do=climb-less]") for _ in range(25) if g.locator("[data-do=climb-less]:not(:disabled)").count()]; assert g.inner_text("#c-steps output") == "1"; [g.click("[data-do=climb-more]") for _ in range(2)]; g.click("#c-safe"); assert "back" in g.inner_text("#climb-rest"); assert top() == 5000; g.click("#c-safe"); snap(g, "climb-plan")
        g.click("[data-do=climb-start]"); g.wait_for_selector("[data-do=climb-stake]"); assert "Step 1 of 3" in g.inner_text(".peak"); a = g.inner_text(".step_"); g.click("[data-do=climb-another]"); g.wait_for_timeout(200); assert g.inner_text(".step_") != a
        def turn(result):                                              # the next day: yesterday's slip has its result
            g.context.unroute("**/board.json"); g.context.route("**/board.json", lambda r: r.fulfill(json={**BOARD, "picks": won(result)})); g.reload(); g.wait_for_selector(".peak"); g.wait_for_timeout(250)
        def back(): g.context.unroute("**/board.json"); g.context.route("**/board.json", lambda r: r.fulfill(json=BOARD))
        def keep(result): g.evaluate("(r) => { const b = JSON.parse(localStorage['nod.climbs']); b.list[0].rungs.at(-1).legs.forEach((l) => { l.result = r; l.final = '2-1'; }); localStorage['nod.climbs'] = JSON.stringify(b); }", result); back(); g.reload(); g.wait_for_selector(".peak"); g.wait_for_timeout(250)
        g.click("[data-do=climb-stake]"); g.wait_for_selector("[data-do=climb-undo]"); snap(g, "climb-on"); g.click("[data-do=climb-undo]"); g.wait_for_selector("[data-do=climb-stake]"); g.click("[data-do=climb-stake]"); turn("won"); assert "Step 2 of 3" in g.inner_text(".peak"); keep("won"); assert "Step 2 of 3" in g.inner_text(".peak"); have = g.inner_text(".peak .big"); snap(g, "climb-two")
        g.click("[data-do=climb-stake]"); keep("void"); assert "Step 2 of 3" in g.inner_text(".peak") and g.inner_text(".peak .big") == have and "Void" in g.inner_text(".steps"); g.click("[data-do=climb-stop]"); g.wait_for_selector("#sheet[open]"); g.click("[data-do=shut]"); g.click("[data-do=climb-stake]"); keep("lost"); assert "The climb is over" in g.inner_text(".peak"); snap(g, "climb-fell"); g.click("[data-do=climb-close]"); g.wait_for_selector(".peak.blank"); assert "fell at step 2" in g.inner_text("main")
        put("c-stake", "1000"); put("c-odds", "2"); g.click("[data-do=climb-more]"); g.click("[data-do=climb-start]"); g.click("[data-do=climb-stake]"); keep("won"); assert "You made it to the top" in g.inner_text(".peak"); snap(g, "climb-top"); g.click("[data-do=climb-close]"); g.wait_for_selector(".peak.blank"); assert "reached the top" in g.inner_text("main")
        # typing, then a tap straight on a button: the tap counts
        g = phone(BOARD); g.click("nav a[href='#/tailor']"); g.fill("#odds", "7"); g.click("[data-odds='20']"); g.wait_for_timeout(300); assert g.input_value("#odds") == "20" and g.locator("[data-odds='20'][aria-pressed=true]").count(); g.evaluate("location.hash = '#/climb'"); g.fill("#c-odds", "4"); g.click("[data-do=climb-odds][data-v='3']"); assert g.input_value("#c-odds") == "3.00"; g.fill("#c-stake", "500"); g.click("[data-do=climb-more]"); assert g.inner_text("#c-steps output") == "1" and g.input_value("#c-stake") == "500"; g.fill("#c-stake", "700"); g.wait_for_timeout(400); g.click("[data-do=climb-start]"); g.wait_for_selector("[data-do=climb-stake]"); g.context.close()
        g = phone(quiet_day(BOARD)); g.evaluate("location.hash = '#/climb'"); g.fill("#c-stake", "1k"); g.click("[data-do=climb-odds][data-v='2']"); g.click("[data-do=climb-more]"); g.click("[data-do=climb-start]"); g.wait_for_selector("text=No matches left"); g.click("[data-do=climb-end]"); g.wait_for_selector(".peak.blank")

        # Full Card: find a team, with or without its accents
        g = phone(awkward(BOARD)); g.click("nav a[href='#/card']"); g.fill("#seek", "monchen"); g.wait_for_timeout(300); assert g.locator(".line").count() == 1; g.fill("#seek", "zzzz"); g.wait_for_selector("text=Nothing found"); g.fill("#seek", ""); g.wait_for_timeout(300); assert g.locator(".line").count() == len(BOARD["picks"])

        # when the people server is down, the rest goes on, and it says so in words
        g = phone(BOARD); g.click("#you"); g.click("[data-do=ask-join]"); g.fill("#name", "tobi"); g.fill("#pass", "password"); g.click("form .btn"); assert "easy to guess" in g.inner_text(".wrong"); g.fill("#pass", "a long one here"); g.click("form .btn"); g.wait_for_function("0", timeout=1) if False else g.wait_for_selector(".wrong:has-text('Not now')", timeout=20000)
        g.goto(url + "#/s/0123456789"); g.reload(); g.wait_for_selector("text=Not now"); g.goto(url + "#/nonsense"); g.reload(); g.wait_for_selector(".hero"); g.goto(url + "#/match/nope/x"); g.reload(); g.wait_for_selector(".hero, .page")

        # your own slip: a price goes on, comes off, swaps within a match; it lasts, it saves to History, and a match that started leaves it
        g = phone(BOARD); g.click("nav a[href='#/card']"); g.wait_for_selector("button.add"); bar = lambda: g.locator("#mine").inner_text() if g.locator("#mine").is_visible() else ""; assert not bar(); y = g.evaluate("scrollY")
        g.evaluate("scrollTo(0, 300)"); y = g.evaluate("scrollY"); [g.locator("button.add").nth(i).evaluate("(e) => e.click()") for i in range(3)]
        assert g.evaluate("scrollY") == y and "#/card" in g.url and bar().startswith("3 picks") and g.locator("button.add[aria-pressed=true]").count() == 3; want = 1
        for i in range(3): want *= float(g.locator("button.add").nth(i).inner_text())
        assert abs(float(bar().split()[-1]) - want) < .011, (bar(), want); snap(g, "mine-card"); g.locator("button.add").nth(1).click(); assert bar().startswith("2 picks"); g.reload(); g.wait_for_selector("#mine:not([hidden])"); assert bar().startswith("2 picks"); g.evaluate("location.hash = '#/climb'"); g.wait_for_selector(".peak"); assert not bar(); g.go_back(); g.wait_for_selector("button.add")
        g.locator("a.line:has(+ [aria-pressed=true])").first.click(); g.wait_for_selector(".match"); assert g.inner_text(".btn[data-do=add]") == "On your slip"
        if g.locator(".still .add").count(): g.locator(".still .add").first.click(); assert "Swapped" in g.inner_text("#toast") and bar().startswith("2 picks") and g.inner_text(".btn[data-do=add]") == "Add to my slip"; snap(g, "mine-match")
        g.click("#mine"); g.wait_for_selector("#sheet[open] .mine"); assert g.locator(".mine li").count() == 2; g.wait_for_timeout(400); snap(g, "mine-sheet"); g.locator("[data-do=mine-off]").first.click(); assert g.locator(".mine li").count() == 1; g.click("[data-do=mine-save]"); assert "Saved" in g.inner_text("#toast") and not bar(), (g.inner_text("#toast"), bar()); g.click("#toast button"); g.wait_for_selector(".fold"); assert g.locator(".fold").count() == 1, g.inner_text("main")[:400]
        g.click("nav a[href='#/today']"); g.locator("button.add").first.click(); g.click("#mine"); g.click("[data-do=mine-clear]"); assert not bar() and not g.locator("button.add[aria-pressed=true]").count()
        g.evaluate("(p) => { localStorage['nod.build'] = JSON.stringify([[p.id, p.bet], ['gone', 'x']]); }", min(BOARD["picks"], key=lambda p: p["kickoff"])); g.context.close()
        g = phone(BOARD, "23:59"); g.evaluate("(l) => { localStorage['nod.build'] = JSON.stringify(l); }", [[p["id"], p["bet"]] for p in BOARD["picks"] if p["kickoff"] < f"{DAY}T23"][:4]); g.reload(); g.wait_for_selector("nav a"); g.wait_for_timeout(300); assert not bar(), "started matches leave the slip"; g.context.close()

        # every theme, light and dark: all words can be read (WCAG: 4.5 to 1, or 3 to 1 for the big ones), and what is tapped is big enough for a thumb
        for theme in ("space", "eclipse", "saturn", "aurora", "deep", "neon"):
            for mode in ("dark", "light"):
                g = phone(BOARD, "16:40", look={"mode": mode, "theme": theme}, reduced_motion="reduce"); assert g.evaluate("document.documentElement.dataset.mode") == mode
                for tab in ("today", "tailor", "climb", "card", "people", "history", "you"):
                    g.click("#you") if tab == "you" else g.evaluate("(t) => { location.hash = `#/${t}`; }", tab); g.wait_for_timeout(120)
                    if tab == "tailor": g.click("[data-odds='5']"); g.wait_for_timeout(80)
                    if tab == "history": g.locator("summary").first.click()
                    faint = g.evaluate(CONTRAST); faint and bad.append((theme, mode, tab, sorted(set(faint))[:6]))
                    if theme == "space" and mode == "dark": small = g.evaluate("[...document.querySelectorAll('button, main a[href], input, select, summary, nav a')].filter((e) => { const r = (e.closest('label') || e).getBoundingClientRect(); return r.width && (r.height < 32 || r.width < 32); }).map((e) => e.outerHTML.slice(0, 90))"); small and bad.append((tab, small))
                    if SHOTS and tab in ("today", "tailor", "climb"): g.screenshot(path=str(SHOTS / f"theme-{theme}-{mode}-{tab}.png"))
                g.context.close()
        g = phone(BOARD, look={"mode": "auto", "theme": "space"}, color_scheme="light"); assert g.evaluate("getComputedStyle(document.body).colorScheme + document.documentElement.dataset.mode").endswith("light"); assert "500-dark" not in g.evaluate("[...document.images].map((i) => i.src).join()"); g.bring_to_front(); g.emulate_media(color_scheme="dark"); g.wait_for_timeout(300); g.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); assert g.evaluate("document.documentElement.dataset.mode") == "dark"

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
