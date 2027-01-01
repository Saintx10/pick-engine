"""What came with the new match page, on real screens: scores, players and every market, one pick to a friend, how a slip is cut, the five calls, the words.
python tests/extras.py [folder for pictures] (needs tests/people.sh running, and something in public/more)"""
import json, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

SHOTS, URL, ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else None, "http://localhost:8799/", Path(__file__).parent.parent
TAG = str(int(time.time()))[-5:]; ADA, BEN, WORD = f"ada_{TAG}", f"ben_{TAG}", "plantain & 2 eggs"
board = json.loads((ROOT / "public/board.json").read_text()); L = {p["id"]: p for p in board["picks"]}
more = {i: x for f in (ROOT / "public/more").glob("*.json") for i, x in json.loads(f.read_text()).items() if i in L}
soon = lambda p: time.mktime(time.strptime(p["kickoff"][:16], "%Y-%m-%dT%H:%M")) - 3600 > time.time() + 900 - time.timezone * 0


def main():
    bad = []
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-proxy-server"])

        def phone(size=(390, 844)):
            c = chrome.new_context(viewport={"width": size[0], "height": size[1]}, timezone_id="Africa/Lagos", permissions=["clipboard-read", "clipboard-write"], service_workers="block", has_touch=True, device_scale_factor=2)
            c.add_init_script("delete Navigator.prototype.share;localStorage.setItem('nod.year','\"off\"');localStorage.setItem('nod.news','99');localStorage.setItem('nod.heard','1');localStorage.setItem('nod.guided','1');localStorage.setItem('nod.nudge',JSON.stringify({day:99999,joinOff:99999,appOff:99999,saved:{n:9,at:99999}}))")
            c.route("https://a.espncdn.com/**", lambda r: r.fulfill(status=404, body="")); c.route("https://site.api.espn.com/**", lambda r: r.fulfill(json={"events": []}))
            g = c.new_page(); g.set_default_timeout(12000); g.on("pageerror", lambda e: bad.append(str(e))); g.on("console", lambda m: m.type == "error" and "Failed to load" not in m.text and bad.append(m.text)); return g

        def to(g, at): g.goto(URL + at); g.wait_for_selector("#main > :not([aria-hidden])"); g.wait_for_timeout(500)
        def snap(g, name, full=False):
            assert g.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{name} spills sideways"; t = g.inner_text("body"); assert "undefined" not in t and "null" not in t and "NaN" not in t and "%" not in t, (name, t[:300])
            if SHOTS: g.wait_for_timeout(300); g.screenshot(path=str(SHOTS / f"x-{name}.png"), full_page=full)
        def said(g, words): expect(g.locator("#toast")).to_contain_text(words)
        def join(g, name): to(g, "#/you"); g.click("[data-do=ask-join]"); g.fill("#name", name); g.fill("#pass", WORD); g.click("#sheet form .btn"); g.wait_for_selector(".who h1"); g.wait_for_timeout(900); g.evaluate("() => fetch('/api/chat/nod').then((r) => r.text())")
        a, b = phone(), phone((320, 640)); join(a, ADA); join(b, BEN)

        # a match: the score, the reasons in sentences, everything else on sale. Three things of it on one slip: only the last one stays, one bet a match
        i = max((i for i, x in more.items() if x.get("p") and soon(L[i])), key=lambda i: len(more[i]["m"])); x = more[i]; to(a, f"#/match/{i}"); expect(a.locator(".duel .mid b")).to_contain_text(L[i]["score"].split("-")[0]); a.wait_for_selector(".cast article"); tale = a.inner_text(".tale"); assert len(tale.split()) > 20, tale; snap(a, "match", True)
        a.locator(".asks button.price").first.scroll_into_view_if_needed(); k = 0
        while not a.locator("[data-do=shelf-more]").count(): k += 1; a.click(f"[data-do=shelf] >> nth={k}")          # the first shelf that has more than it shows
        n = a.locator(".asks li").count(); a.click("[data-do=shelf-more]"); assert a.locator(".asks li").count() > n; a.locator(".asks button.price").first.click(); expect(a.locator(".asks button.price[aria-pressed=true]")).to_have_count(1)
        a.locator(".cast button").first.click(); expect(a.locator(".cast button[aria-pressed=true]")).to_have_count(1); snap(a, "added"); to(b, f"#/match/{i}"); b.wait_for_selector(".cast article"); snap(b, "match-small", True)

        # one pick to a friend: what do you think? The answer is one tap
        a.click(".pickbox [data-do=ask-pick]"); a.fill("#to", BEN) if a.locator("#to").count() else a.fill("#sheet input[type=search]", BEN); a.click(f"#people .row:has-text('{BEN}')"); a.click(".asks__ button >> nth=1"); w = a.input_value("#ask-text"); snap(a, "ask"); a.click("[data-do=send-now]"); said(a, f"Asked {BEN}")
        to(b, f"#/chat/{ADA}"); b.wait_for_selector(".ask-say"); expect(b.locator(".ask-say")).to_contain_text(w); snap(b, "asked"); b.click("[data-do=verdict] >> nth=0"); expect(b.locator(".said .mine_, #said .mine_").last).to_be_visible(); b.locator(".ask-say > a").click(); b.wait_for_selector(".pickbox"); to(a, f"#/chat/{BEN}"); a.wait_for_selector(".ask-say"); snap(a, "answered"); to(a, "#/chats"); snap(a, "chats")
        # held in a list: the same, from anywhere
        to(a, "#/card"); r = a.locator("#main a[href^='#/match/']").first; r.scroll_into_view_if_needed(); q = r.bounding_box(); a.mouse.move(q["x"] + 60, q["y"] + 20); a.mouse.down(); a.wait_for_timeout(700); a.wait_for_selector("#sheet[open] [data-do=ask-pick]"); a.mouse.up(); snap(a, "held"); a.click("#sheet .shut"); assert "#/card" in a.url

        # how a slip is cut
        to(a, "#/tailor"); a.click("[data-do=kind][data-v=mix], .mix_"); assert a.locator(".kinds [aria-pressed=true]").count() >= 1; a.click("[data-do=fine-legs][data-v='1']"); a.click("[data-do=fine-each][data-v='1']"); expect(a.locator("#fine > p")).to_contain_text("each"); snap(a, "cut", True)
        got = a.evaluate("[...document.querySelectorAll('#cut .list .price, #cut .list output')].map((e) => +e.textContent)"); assert got and all(1.2 <= v <= 1.75 for v in got), got
        a.click("text=Type any odds"); a.wait_for_timeout(200); z = a.locator("#dial input, .globe_ input, #odds").first; z.fill("10 x 1.30") if z.count() else None; a.keyboard.press("Enter"); a.wait_for_timeout(400); snap(a, "ten")

        # five scores a day: Nod's own is shown after yours
        to(a, "#/today"); a.click(".duel_"); a.wait_for_selector(".call__"); k = a.locator(".five_ button").count(); assert 3 <= k <= 5; assert "Nod says" not in a.inner_text("main")
        # the last one of the five stays where it is while its score is being set
        a.locator(".five_ button").last.click(); expect(a.locator(".five_ button").last).to_have_attribute("aria-pressed", "true"); f = a.locator(".call__ input")
        if f.count(): f.nth(0).fill("101"); f.nth(1).fill("99")
        else: a.locator(".call__ [data-v='0+']").click(); a.locator(".call__ [data-v='0+']").click(); assert a.locator(".call__ output").first.inner_text() == "2"
        expect(a.locator(".five_ button").last).to_have_attribute("aria-pressed", "true"); a.click("[data-do=call]"); expect(a.locator(".call__")).to_contain_text("Nod says"); snap(a, "called", True); a.click("[data-do=call-again]"); expect(a.locator("[data-do=call-again]")).to_have_count(0)
        a.click("[data-do=call]"); a.click(".call__ [data-do=call-see]"); expect(a.locator("[data-do=call]")).to_have_count(1); to(a, "#/today"); expect(a.locator(".duel_")).to_contain_text("left to call"); snap(a, "today", True)

        # a word, and another one; pages turned with a finger's width of the switch
        t = a.inner_text(".word_"); a.click(".word_"); a.wait_for_timeout(400); assert a.inner_text(".word_") != t; to(a, "#/history"); a.click(".orbit_ [data-tab=nod]"); expect(a.locator(".orbit_ [aria-pressed=true]")).to_have_text("Nod's picks"); snap(a, "turned"); to(a, "#/people"); a.click(".orbit_ a[href='#/chats'], .orbit_ :text('Chats')"); a.wait_for_timeout(400); snap(a, "orbit"); chrome.close()
    assert not bad, bad
    print("the new parts work, and nothing broke")


main()
