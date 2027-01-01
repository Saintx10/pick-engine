"""Two mates and a stranger, on real screens, against a running copy of the profile server (tests/people.sh). python tests/friends.py [folder for pictures] [address]"""
import json, os, re, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None
URL = (sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8799").rstrip("/") + "/"
TAG = str(int(time.time()))[-5:]; ADA, BEN, WORD = f"ada_{TAG}", f"Ben_{TAG}", "plantain & 2 eggs"


def main():
    bad = []
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(executable_path="/usr/bin/google-chrome", **({"args": ["--no-proxy-server"]} if "localhost" in URL else {"proxy": {"server": os.environ["HTTPS_PROXY"]}} if os.environ.get("HTTPS_PROXY") else {}))

        def phone(size=(390, 844)):
            c = chrome.new_context(viewport={"width": size[0], "height": size[1]}, timezone_id="Africa/Lagos", permissions=["clipboard-read", "clipboard-write"], service_workers="block", ignore_https_errors="localhost" not in URL); c.add_init_script("localStorage.getItem('nod.kind')||localStorage.setItem('nod.kind','\"mix\"');delete Navigator.prototype.share;localStorage.setItem('nod.year','\"off\"');localStorage.setItem('nod.news','99');localStorage.setItem('nod.heard','1');const T=Math.floor((Date.now()+36e5)/864e5);localStorage.getItem('nod.nudge')||localStorage.setItem('nod.nudge',JSON.stringify({day:T,saved:{n:1,at:T}}));localStorage.getItem('nod.guided')||localStorage.setItem('nod.guided','1')")
            c.route("https://a.espncdn.com/**", lambda r: r.fulfill(status=404, body="")); c.route("https://site.api.espn.com/**", lambda r: r.fulfill(json={"events": []}))
            g = c.new_page(); g.set_default_timeout(15000); g.on("pageerror", lambda e: bad.append(str(e))); g.on("console", lambda m: m.type == "error" and "Failed to load" not in m.text and bad.append(m.text)); return g

        def to(g, at): g.goto(URL + at); g.wait_for_selector("#main > :not([aria-hidden])"); g.wait_for_timeout(500)
        def snap(g, name):
            assert g.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{name} spills sideways"; t = g.inner_text("body"); assert "undefined" not in t and "null" not in t and "NaN" not in t and "%" not in t, (name, t[:300])
            if SHOTS: g.wait_for_timeout(300); g.screenshot(path=str(SHOTS / f"f-{name}.png"))
        def fill(g, **k): [g.fill(f"#{a}", v) for a, v in k.items()]; g.click("#sheet form .btn")
        def said(g, words): expect(g.locator("#toast")).to_contain_text(words)

        # Ada saves a slip first, without a profile. Then makes one, clumsily; the slip comes along
        a = phone(); to(a, "#/tailor"); a.click("[data-odds='3']"); a.click("[data-keep]"); to(a, "#/you"); a.click("[data-do=ask-join]")
        for name, word, why in (("ada", "short", None), (ADA, "aaaaaaaaaa", "easy to guess"), (ADA, ADA, "easy to guess")):
            fill(a, name=name, **{"pass": word}); a.wait_for_timeout(200); assert a.locator("#sheet form").count(), "still asking"; why and expect(a.locator(".wrong")).to_contain_text(why)
        a.click("[data-do=peek]"); assert a.get_attribute("#pass", "type") == "text"; fill(a, name=ADA, **{"pass": WORD}); a.wait_for_selector(".who h1"); said(a, "Welcome"); a.wait_for_timeout(3000); snap(a, "you"); assert a.evaluate("JSON.parse(localStorage['nod.slips'])[0].mine") is True

        # Ben: the name is taken, whatever its capitals. Finds Ada, follows her, sees her slip
        b = phone((320, 568)); to(b, "#/you"); b.click("[data-do=ask-join]"); fill(b, name=ADA.upper(), **{"pass": WORD}); expect(b.locator(".wrong")).to_have_text("That name is taken"); fill(b, name=BEN, **{"pass": WORD}); b.wait_for_selector(".who h1"); b.wait_for_timeout(800); [g.evaluate("() => fetch('/api/chat/nod').then((r) => r.text())") for g in (a, b)]          # Nod's hello is read
        to(b, "#/people"); b.wait_for_selector(".slip"); assert ADA in b.inner_text("main"); b.click("[data-do=nod]"); b.wait_for_selector(".nod[aria-pressed=true]"); b.click("[data-do=seek-who]"); b.fill("#who", ADA[:6]); b.wait_for_selector(f"#folk a[href='#/u/{ADA}']"); b.click(f"#folk .mini[data-name='{ADA}']"); expect(b.locator(f"#folk .mini[data-name='{ADA}']")).to_have_text("Following"); b.fill("#who", ""); b.click("[data-do=people-tab][data-v=feed]"); b.wait_for_selector(".slip"); snap(b, "feed"); b.click(".slip"); b.wait_for_selector(".pickbox"); snap(b, "slip"); b.click("[data-do=keep-this]"); said(b, "Saved"); to(b, "#/history"); assert ADA in b.inner_text("summary")
        to(b, f"#/u/{ADA}"); b.wait_for_selector(".slip"); snap(b, "them"); b.click(".acts [data-do=follow]"); expect(b.locator(".acts [data-do=follow]")).to_have_text("Follow"); b.click(".acts [data-do=follow]"); expect(b.locator(".acts [data-do=follow]")).to_have_text("Following")

        # Ben sends one to Ada: a mark on her face, the slip in her list, marked new, then not
        to(b, "#/tailor"); b.click("[data-odds='2']"); b.click("[data-do=send]"); b.wait_for_selector("#people .row"); assert b.is_disabled("[data-do=send-now]"); b.click(f"#people .row:has-text('{ADA}')"); snap(b, "send"); b.click("[data-do=send-now]"); said(b, "Sent")
        to(a, "#/today"); a.reload(); a.wait_for_selector("#you[data-new]"); a.click("#you"); a.wait_for_selector(".fresh"); snap(a, "inbox"); a.wait_for_timeout(300); assert not a.locator("#you[data-new]").count(); a.click(".slip >> nth=0"); a.wait_for_selector(".pickbox"); assert BEN in a.inner_text("main")
        to(a, "#/circle"); a.wait_for_selector(".row"); snap(a, "circle"); assert BEN in a.inner_text("main")
        # they talk: a mark on the bubble, an answer that arrives by itself, Enter sends, nothing typed is code
        to(b, f"#/u/{ADA}"); b.click("[data-do=message]"); b.fill("#text", "<b>what do you like</b> tonight?"); b.press("#text", "Enter"); b.wait_for_selector("text=<b>what do you like</b> tonight?"); assert b.input_value("#text") == ""; to(a, "#/today"); a.reload(); a.wait_for_selector("nav a[data-place='3'][data-new]"); a.click("nav a[data-place='3']"); a.click(".orbit_ a[href='#/chats']"); a.wait_for_selector(".row .fresh"); snap(a, "chats"); a.click(".row"); a.fill("#text", "Celtic. Easy."); a.click(".compose [aria-label=Send]"); b.wait_for_selector("text=Celtic. Easy.", timeout=12000); snap(b, "chat"); assert not b.locator("nav").is_visible(); a.wait_for_timeout(300); assert not a.locator("nav a[data-place='3'][data-new]").count()
        b.fill("#text", "half a thought"); b.wait_for_timeout(6000); assert b.input_value("#text") == "half a thought", "looking for answers never touches what is being typed"; b.click(".chat-top [data-back]"); b.wait_for_selector("nav a")

        # a stranger opens the link from a message, then signs in as Ada on a second phone: everything is there
        to(a, "#/history"); a.click("summary"); a.click("[data-do=share]"); said(a, "Copied"); link = a.evaluate("navigator.clipboard.readText()").split("\n")[-1]; assert re.search(r"/s/[0-9a-f]{10}$", link), link
        s = phone(); s.goto(link); s.wait_for_selector(".pickbox"); assert ADA in s.inner_text("main") and "#/s/" in s.url; s.click("[data-do=send]"); s.wait_for_selector("#sheet form"); s.click("[data-do=ask-in]"); fill(s, name=ADA, **{"pass": "not this one"}); expect(s.locator(".wrong")).to_have_text("Wrong name or password")
        fill(s, name=ADA.upper(), **{"pass": WORD}); s.wait_for_selector("#to"); s.keyboard.press("Escape"); to(s, "#/history"); s.wait_for_selector("[data-tab=mine][aria-pressed=true]"); a.wait_for_selector(".fold"); assert s.locator(".fold").count() == a.locator(".fold").count() == 1
        # a climb started on one phone is on the other
        to(s, "#/climb"); s.fill("#c-stake", "1000"); s.click("[data-do=climb-odds][data-v='2']"); [s.click("[data-do=climb-more]") for _ in range(10)]; s.click("[data-do=climb-start]"); s.wait_for_timeout(3000); a.reload(); a.wait_for_timeout(3000); to(a, "#/climb"); assert "Step 1 of 10" in a.inner_text("main")
        # removed on one phone, gone on the other
        to(s, "#/history"); s.click("summary"); s.click("[data-do=forget]"); s.wait_for_timeout(7500); a.reload(); a.wait_for_timeout(3000); to(a, "#/history"); a.click("[data-tab=mine]"); assert "No slips yet" in a.inner_text("main"); to(b, link.split("/", 3)[3].replace("s/", "#/s/")); b.wait_for_selector("text=That slip is gone")

        # settings: hide, recovery code, new password, the other phone is signed out, forgotten password
        to(a, "#/you"); a.click("[data-v=settings]"); snap(a, "settings"); a.click("#shown"); a.wait_for_selector("text=Only you can see them"); to(b, f"#/u/{ADA}"); b.wait_for_selector("text=keeps their slips private"); snap(b, "private")
        a.click("[data-do=code]"); a.wait_for_selector("[data-do=copy]"); code = a.get_attribute("[data-do=copy]", "data-v"); snap(a, "code"); a.click("[data-do=copy]"); a.click("[data-do=ask-password]"); fill(a, old="wrong one", **{"pass": "yam and egg sauce"}); expect(a.locator(".wrong")).to_have_text("That's not your password"); fill(a, old=WORD, **{"pass": "yam and egg sauce"}); said(a, "Password changed")
        s.reload(); s.wait_for_timeout(1500); to(s, "#/you"); s.wait_for_selector(".pitch"); s.click("[data-do=ask-in]"); s.click("[data-do=ask-reset]"); snap(s, "reset"); fill(s, name=ADA, code=code.lower().replace("-", " "), **{"pass": "third time lucky"}); s.wait_for_selector(".who h1")
        # blocking, then leaving for good
        to(s, f"#/u/{BEN}"); s.click("[data-do=block]"); s.click("[data-do=block-now]"); s.wait_for_selector("text=You blocked them"); to(b, "#/today"); to(b, f"#/u/{ADA}"); b.wait_for_selector("text=Nobody has that name")
        to(s, "#/you"); s.click("[data-v=settings]"); s.click("[data-do=ask-leave]"); snap(s, "leave"); fill(s, **{"pass": "third time lucky"}); said(s, "deleted"); to(s, "#/you"); s.wait_for_selector(".pitch")
        to(b, "#/you"); b.click("[data-v=settings]"); b.click("[data-do=out]"); b.wait_for_selector(".pitch"); assert b.evaluate("JSON.parse(localStorage['nod.slips']).length") == 0; b.click("[data-do=ask-in]"); fill(b, name=BEN, **{"pass": WORD}); b.wait_for_selector(".who h1"); b.wait_for_timeout(3500); assert b.evaluate("JSON.parse(localStorage['nod.slips']).length") >= 1
        b.click("[data-v=settings]"); b.click("[data-do=ask-leave]"); fill(b, **{"pass": WORD}); said(b, "deleted")
        chrome.close()
    assert not bad, bad
    print("mates can find each other, and nothing broke")


main()
