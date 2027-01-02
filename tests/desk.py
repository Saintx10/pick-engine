"""The owner's app on real screens: the first link, every page, every button, then signed out. python tests/desk.py [folder for pictures] (needs tests/people.sh running)"""
import datetime, hashlib, json, random, re, secrets, sqlite3, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

SHOTS, B, N = Path(sys.argv[1]) if len(sys.argv) > 1 else None, "http://localhost:8798/", "http://localhost:8799/"
DB = next(p for p in Path(Path("/tmp/nod-try").read_text().strip(), "v3/d1/miniflare-D1DatabaseObject").glob("*.sqlite") if re.fullmatch(r"[0-9a-f]+", p.stem))


def sql(q, *x):
    d = sqlite3.connect(DB, timeout=10); r = d.execute(q, x).fetchall(); d.commit(); d.close(); return r


def main():
    bad, t, tag = [], int(time.time() * 1000), secrets.token_hex(2); token = secrets.token_hex(32); random.seed(4)
    for q in ("DELETE FROM marks WHERE k NOT IN ('identity')", "DELETE FROM desk", "DELETE FROM tries", "DELETE FROM problems", "DELETE FROM counts", "DELETE FROM users", "DELETE FROM sessions", "DELETE FROM slips", "DELETE FROM follows", "DELETE FROM notes"): sql(q)
    sql("INSERT INTO marks VALUES ('claim', ?)", json.dumps({"h": hashlib.sha256(token.encode()).hexdigest(), "until": t + 10**7}, separators=(",", ":")))
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path="/usr/bin/google-chrome"); mk = lambda w=390, h=844, s="dark": b.new_context(viewport={"width": w, "height": h}, color_scheme=s, timezone_id="Africa/Lagos", device_scale_factor=2)
        def page(c):
            c.grant_permissions(["clipboard-read", "clipboard-write"]); g = c.new_page(); g.set_default_timeout(12000); g.on("pageerror", lambda e: bad.append(str(e))); g.on("console", lambda m: m.type == "error" and "8798" in m.location.get("url", "8798") and not re.search("INTERNET_DISCONNECTED|status of 4(00|01|03|04|09)", m.text) and bad.append(m.text)); return g
        def snap(g, n):
            assert g.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"{n}: wider than the screen"
            if SHOTS: g.wait_for_timeout(250); g.screenshot(path=str(SHOTS / f"d-{n}.png"), full_page="full" in n)
        go = lambda g, p: (g.evaluate(f"location.hash = '{p}'"), g.wait_for_timeout(350)); c = mk(); g = page(c)

        # no link, not set up; then the link: too short, not the same, then in
        g.goto(B); expect(g.locator("h1")).to_have_text("Nod desk"); expect(g.locator("main")).to_contain_text("isn't set up"); g.goto(f"{B}#claim={token}"); g.reload(); g.wait_for_selector("[name=again]"); snap(g, "claim")
        g.fill("[name=pass]", "short"); g.fill("[name=again]", "short"); g.click(".btn"); assert not g.evaluate("document.querySelector('form').checkValidity()"); g.fill("[name=pass]", "a long password"); g.fill("[name=again]", "a long passwort"); g.click(".btn"); expect(g.locator(".wrong")).to_contain_text("aren't the same"); g.fill("[name=again]", "a long password"); g.click(".btn"); g.wait_for_selector(".globe"); assert "claim" not in g.url; snap(g, "empty-full")
        for p in ("people", "picks", "health", "me"): go(g, p); snap(g, f"empty-{p}")

        # a busy fortnight
        for i in range(14):
            d = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=1, days=i - 13)).date().isoformat(); n = 6 + i * 4 + random.randint(0, 9)
            for k, v in dict(open=n, new=n // 5, app=n // 3, file=n // 7, slip=n // 2, climb=n // 9).items(): sql("INSERT INTO counts VALUES (?, ?, ?) ON CONFLICT DO UPDATE SET n = excluded.n", d, k, v) if v else None
        for i in range(60): sql("INSERT INTO users (name, key, salt, hash, made) VALUES (?, ?, 'x', 'x', ?) ON CONFLICT DO NOTHING", *([f"{['tobi', 'kemi', 'zee', 'dayo'][i % 4]}_{tag}{i}"] * 2), t - i * 9 * 36 * 10**5)
        sql("INSERT INTO problems (k, said, place, phone, n, first, last) VALUES ('k', ?, 'app.js:12', 'Android, Samsung', 3, ?, ?)", "<b onclick=x>Cannot read</b> properties of undefined (reading 'legs')", t, t)
        board = g.request.get(f"{N}board.json").json(); mate = page(mk()); mate.goto(N); mate.wait_for_selector("#guide[open]")
        for p in [p for p in board["picks"] if p.get("claims") and datetime.datetime.fromisoformat(p["kickoff"]).timestamp() * 1000 > t][:4]: mate.request.post(f"{N}api/share", data={"legs": [[p["id"], p["claims"][0]["bet"]]]})
        go(g, "now"); g.reload(); g.wait_for_selector(".globe"); g.wait_for_timeout(300); snap(g, "now"); snap(g, "now-full"); assert g.locator(".tile").count() == 7
        g.click("[data-k=open]"); g.wait_for_selector("#sheet .bars.tall"); g.click("#sheet .bars.tall button:nth-child(28)"); assert g.locator("#sheet [aria-pressed=true]").count() == 1; snap(g, "stat"); g.click("#sheet [data-do=shut]")

        # people: search, open one, a way back in, remove one (only with the name typed right), the door
        go(g, "people"); assert g.locator("#folk li").count() == 50; g.click("text=Show more"); expect(g.locator("#folk li")).to_have_count(sql("SELECT count(*) FROM users WHERE key != 'nod'")[0][0]); snap(g, "people"); name = f"kemi_{tag}1"; g.fill("#q", name.upper()); expect(g.locator("#folk li").first).to_contain_text(name); assert g.evaluate("document.activeElement.id") == "q"
        g.fill("#q", "nobody_here"); expect(g.locator("#folk")).to_contain_text("Nobody has that name"); g.fill("#q", name); expect(g.locator("#folk li").first).to_contain_text(name); g.locator("#folk a").first.click(); g.wait_for_selector("table"); snap(g, "person")
        g.click("[data-do=code]"); g.click("[data-do=code-now]"); code = g.inner_text(".code"); assert re.fullmatch(r"(\w{4}-){3}\w{4}", code); snap(g, "code"); g.click("[data-do=copy]"); expect(g.locator("#toast")).to_have_text("Copied"); assert g.evaluate("navigator.clipboard.readText()") == code; g.click("#sheet [data-do=shut]")
        g.click("[data-do=remove]"); g.fill("[name=sure]", "kemi"); g.click(".btn.bad"); expect(g.locator(".wrong")).to_contain_text("exactly"); snap(g, "remove"); g.fill("[name=sure]", name); g.click(".btn.bad"); g.wait_for_url("**#people"); expect(g.locator("#toast")).to_contain_text("is gone"); assert not sql("SELECT 1 FROM users WHERE name = ?", name)
        g.click("label:has(#doors)"); expect(g.locator("#toast")).to_contain_text("paused"); expect(g.locator("label:has(#doors)")).to_contain_text("Paused"); assert "closed" in sql("SELECT v FROM marks WHERE k = 'doors'")[0][0]; g.click("label:has(#doors)"); expect(g.locator("#toast")).to_contain_text("open")

        # picks, health, telling everyone, the lock
        go(g, "picks"); g.locator("details").nth(1).locator("summary").click(); snap(g, "picks-full"); sql("INSERT INTO chores VALUES ('2027-01-02', 'keeper', 'Prices were old. Read them again', 'look', 2, ?), ('2027-01-02', 'mender', 'Wrote a repair for it', 'fine', 1, ?)", t, t)
        go(g, "health"); g.reload(); g.wait_for_selector("text=The robot's last runs"); assert g.locator(".who_").count() == 9; g.click("a[href='#ask/keeper']"); g.click("summary:has-text('On duty')"); expect(g.locator("main")).to_contain_text("Prices were old"); g.click("label.row:has([data-helper])"); expect(g.locator("#toast")).to_have_text("Resting"); expect(g.locator("main")).to_contain_text("Resting"); snap(g, "ask-empty"); g.click("#back"); expect(g.locator("a[href='#ask/keeper']")).to_contain_text("Resting")
        # talking: a ready question, a typed one; each button does what it says, and a message is seen once more before it goes
        go(g, "ask/writer"); g.click(".first_ button >> nth=0"); expect(g.locator(".offer_")).to_have_count(5); snap(g, "ask"); g.fill("#askin", "another <b>one</b>"); g.keyboard.press("Enter"); expect(g.locator(".ask_talk .mine_")).to_have_count(2); expect(g.locator(".ask_talk .mine_").nth(1)).to_have_text("another <b>one</b>"); expect(g.locator(".offer_")).to_have_count(10); expect(g.locator("#askin")).to_have_value(""); snap(g, "ask-full")
        g.click(".offer_:nth-last-child(5) button"); expect(g.locator("#toast")).to_have_text("Copied"); g.click(".offer_:nth-last-child(3) button"); expect(g.locator("#toast")).to_contain_text("remember"); g.click(".offer_:nth-last-child(4) button"); expect(g.locator("#sheet textarea")).to_have_value(re.compile("been a while")); assert g.locator("#sheet select").input_value() == "quiet"; g.click("#sheet [data-do=shut]")
        g.click(".offer_:nth-last-child(2) button"); g.wait_for_url("**#ask/coach"); go(g, "ask/chief"); g.click("summary:has-text('What you taught them')"); g.click("[data-do=unteach]"); expect(g.locator("#toast")).to_have_text("Forgotten"); go(g, "ask/writer"); g.click("[data-do=hush]"); expect(g.locator(".first_")).to_be_visible(); go(g, "health")
        g.fill("#wr", "short"); g.click(".ask_ .btn"); expect(g.locator(".ask_ .wrong")).to_contain_text("A little more"); g.fill("#wr", "The plus button on the match page is hard to press"); g.click(".ask_ .btn"); expect(g.locator("#toast")).to_contain_text("Mender is on it"); expect(g.locator("main")).to_contain_text("Mender is working on it"); assert "plus button" in sql("SELECT v FROM marks WHERE k = 'order'")[0][0]
        expect(g.locator("main")).to_contain_text("No limit while the project is public"); expect(g.locator("main")).to_contain_text("Through the day"); assert not g.locator("main b b").count(); snap(g, "health-full")
        g.click("[data-do=wake]"); expect(g.locator("#toast")).to_contain_text("five minutes"); expect(g.locator("[data-do=wake]")).to_be_disabled(); g.click("[data-do=clear][data-k=k]"); expect(g.locator(".fault_")).to_have_count(1); g.click("[data-do=clear]"); expect(g.locator("main")).to_contain_text("No faults. When")
        go(g, "now"); g.click("[data-do=say]"); g.fill("[name=title]", "Tennis is <here>"); g.fill("[name=body]", "Every match, every day."); snap(g, "say"); g.click("#sheet .btn"); expect(g.locator("#sheet")).to_contain_text("Tennis is <here>"); snap(g, "say-sure"); g.click("#sheet [data-do=say]"); assert g.input_value("[name=title]") == "Tennis is <here>"; g.click("#sheet .btn"); g.click("[data-do=say-now]"); expect(g.locator("#toast")).to_contain_text("Sent to"); go(g, "me"); expect(g.locator("main")).to_contain_text("Tennis is <here>"); snap(g, "me")
        g.click("[data-do=contact]"); g.fill("[name=phone]", "08000000000"); g.fill("[name=email]", "dev@example.com"); snap(g, "contact"); g.click("#sheet .btn"); expect(g.locator("#toast")).to_contain_text("Saved"); expect(g.locator("main")).to_contain_text("08000000000, dev@example.com")
        for out in (True, False):                          # in Nod, without a profile and with one
            v = page(mk()); v.context.add_init_script("localStorage.setItem('nod.guided', '1')"); v.goto(N + "#/you")
            if not out: v.evaluate("fetch('/api/join', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({name: 'way_' + Date.now().toString(36).slice(-6), key: 'ab'.repeat(32)})}).then((r) => r.json()).then((r) => localStorage.setItem('nod.me', JSON.stringify(r.me)))"); v.wait_for_timeout(600); v.reload(); v.click("[data-do=you-tab][data-v=settings]")
            w = v.locator("a[href^='https://wa.me/']"); expect(w).to_have_attribute("href", "https://wa.me/2348000000000?text=Hi%2C%20about%20Nod%3A%20"); expect(v.locator("a[href^='mailto:']")).to_have_attribute("href", "mailto:dev@example.com?subject=Nod"); w.scroll_into_view_if_needed(); snap(v, f"contact-{'out' if out else 'in'}")
        # what people wrote to Nod: read, answered, and a word to everybody
        sql("INSERT OR IGNORE INTO users (name, key, salt, hash, made, hidden) VALUES ('nod', 'nod', '-', '-', 1, 1)"); nod, one_ = (sql("SELECT id FROM users WHERE key = 'nod'")[0][0], sql("SELECT id, name FROM users WHERE key != 'nod' ORDER BY id DESC LIMIT 1")[0]); sql("INSERT INTO msgs (a, b, text, made) VALUES (?, ?, 'Welcome to Nod', ?), (?, ?, 'love the climb thing', ?)", nod, one_[0], t - 9000, one_[0], nod, t - 5000)
        g.reload(); g.wait_for_selector("nav"); go(g, "people"); g.click("a[href='#mail']"); expect(g.locator("main")).to_contain_text("love the climb thing"); expect(g.locator("main")).to_contain_text("1 new"); snap(g, "mail"); g.click(f"a[href='#talk/{one_[1]}']"); g.wait_for_selector(".talk_"); g.fill("[name=text]", "thank you!"); g.click("form .btn"); expect(g.locator(".talk_")).to_contain_text("thank you!"); snap(g, "talk"); g.click("#back"); expect(g.locator("main")).to_contain_text("Not seen")
        go(g, "people"); g.click("[data-do=sift][data-v=slipless]"); expect(g.locator("[data-v=slipless]")).to_have_attribute("aria-pressed", "true"); expect(g.locator("#folk li").first).to_be_visible(); snap(g, "sift"); g.click("[data-who=slipless]"); assert g.locator("#sheet select").input_value() == "slipless"; g.fill("#sheet [name=text]", "Try one, {name}"); g.click("#sheet .btn"); expect(g.locator("#sheet")).to_contain_text("people without a slip"); g.click("[data-do=everyone-now]"); expect(g.locator("#toast")).to_contain_text("Sent to"); g.reload(); g.wait_for_selector("nav"); go(g, "now"); expect(g.locator("main")).to_contain_text("Message to people without a slip"); expect(g.locator("main")).to_contain_text("Worth doing"); snap(g, "todo-full");  go(g, f"person/{one_[1]}"); g.click(f"a[href='#talk/{one_[1]}']"); g.wait_for_selector(".talk_")
        go(g, "now"); g.click("main [data-do=everyone]:not([data-who])"); g.fill("#sheet [name=text]", "Happy new year, {name}"); g.click("#sheet .btn"); expect(g.locator("#sheet")).to_contain_text("Send this to everyone?"); snap(g, "everyone"); g.click("[data-do=everyone-now]"); expect(g.locator("#toast")).to_contain_text("Sent to"); assert sql("SELECT text FROM msgs WHERE b = ? ORDER BY id DESC LIMIT 1", one_[0])[0][0] == f"Happy new year, {one_[1]}"; go(g, "me")
        g.click("[data-do=install]"); expect(g.locator("#sheet")).to_contain_text("Add to Home screen"); g.click("#sheet [data-do=shut]"); g.click("[data-do=password]"); g.fill("[name=old]", "wrong one"); g.fill("[name=pass]", "another long one"); g.fill("[name=again]", "another long one"); g.click("#sheet .btn"); expect(g.locator("#sheet .wrong")).to_have_text("Wrong password"); g.fill("[name=old]", "a long password"); g.click("#sheet .btn"); expect(g.locator("#toast")).to_contain_text("Password changed")
        g.click("[data-do=out]"); g.wait_for_selector("[data-form=in]"); snap(g, "in"); g.fill("[name=pass]", "a long password"); g.click(".btn"); expect(g.locator(".wrong")).to_have_text("Wrong password"); g.fill("[name=pass]", "another long one"); g.click(".btn"); g.wait_for_selector(".globe, table, .panel"); go(g, "now"); g.wait_for_selector(".globe")

        # Nod itself: a phone is counted once a day; what breaks there arrives here; paused profiles say so
        was = lambda k: (sql("SELECT n FROM counts WHERE what = ? ORDER BY day DESC LIMIT 1", k) or [[0]])[0][0]; o, w, s = was("open"), was("new"), was("slip"); m = page(mk()); m.context.add_init_script("window.counted = 1"); m.goto(N); m.wait_for_selector("#guide[open]"); m.wait_for_timeout(700); m.click("text=Skip"); m.reload(); m.wait_for_timeout(1200); assert (was("open"), was("new")) == (o + 1, w + 1), (o, w, was("open"), was("new"))
        m.goto(N + "#/tailor"); m.click("[data-odds='3']"); m.click(f"[data-v={max((p['sport'] for p in board['picks']), key=[p['sport'] for p in board['picks']].count)}]") if not m.locator(".kinds [aria-pressed=true]").count() else None; m.click("[data-keep]"); m.wait_for_timeout(600); assert was("slip") == s + 1; boom = "import('/js/pulse.js').then(() => setTimeout(() => { const e = new Error('Made up fault'); e.stack = 'Error\\n at x (http://localhost:8799/js/tailor.js:7:1)'; throw e; }))"
        m.evaluate(boom); m.wait_for_timeout(700); assert sql("SELECT place, n FROM problems WHERE said = 'Made up fault'") == [("tailor.js:7", 1)], sql("SELECT * FROM problems"); bad[:] = [x for x in bad if "Made up" not in x]

        # the audience: totals by place, phone, hour; three spans. A report waits on People until it is dealt with
        day = sql("SELECT max(day) FROM counts")[0][0]; rows = [("place:NG|Lagos|Ikeja", 41), ("place:NG|Lagos|Lagos", 30), ("place:NG|Rivers State|Port Harcourt", 12), ("place:GB|England|London", 3), ("land:NG", 83), ("land:GB", 3), ("make:Tecno", 30), ("make:Samsung", 22), ("make:Infinix", 19), ("make:Apple", 9), ("model:TECNO KG5", 8), ("model:SM-A155F", 6), ("system:Android 13", 40), ("system:iOS 18", 9), ("browser:Chrome", 60), ("from:whatsapp", 44), ("from:other", 20), ("screen:today", 80), ("screen:people", 33)] + [(f"hour:{h:02d}", 1 + (h * 7) % 13) for h in range(6, 24)]
        for k, n in rows: sql("INSERT OR REPLACE INTO counts (day, what, n) VALUES (?, ?, ?)", day, k, n)
        go(g, "crowd"); expect(g.locator("main")).to_contain_text("Port Harcourt"); expect(g.locator("main")).to_contain_text("United Kingdom"); g.click("[data-do=span][data-n='1']"); expect(g.locator("[data-n='1']")).to_have_attribute("aria-pressed", "true"); expect(g.locator("main")).to_contain_text("Tecno"); g.click("text=Exact models"); expect(g.locator("main")).to_contain_text("SM-A155F"); snap(g, "crowd")
        ids = [r[0] for r in sql("SELECT id FROM users ORDER BY id LIMIT 2")]; sql("INSERT OR REPLACE INTO reports (a, b, why, said, made) VALUES (?, ?, 'Asking for money', '[{\"text\":\"<b>send 5k</b>\",\"made\":1}]', ?)", ids[0], ids[1], int(time.time() * 1000)); g.reload(); g.wait_for_selector(".spans"); go(g, "people"); expect(g.locator("main")).to_contain_text("Reported"); g.click("summary:has-text('Asking for money')"); expect(g.locator(".said")).to_have_text("<b>send 5k</b>"); snap(g, "reported"); n = g.locator("[data-do=settled]").count(); g.click("[data-do=settled] >> nth=0"); expect(g.locator("[data-do=settled]")).to_have_count(n - 1)

        # every page, light and dark, small and large
        cookies = [x for x in c.cookies() if "desk" in x["name"]]
        for w, h, s in [(320, 640, "light"), (390, 844, "light"), (820, 1180, "dark"), (1440, 900, "light")]:
            z = mk(w, h, s); z.add_cookies(cookies); g2 = page(z); g2.goto(B); g2.wait_for_selector(".globe")
            for p in ("now", "crowd", "people", "picks", "health", "ask/chief", "me"): go(g2, p); snap(g2, f"{w}{s}-{p.replace(chr(47), chr(95))}")
            z.close()
        go(g, "now"); c.set_offline(True); g.reload(); expect(g.locator("h1")).to_have_text("No connection"); c.set_offline(False); g.click("#retry"); g.wait_for_selector(".globe"); b.close()
    assert not bad, bad
    print("the owner's app works, and nothing broke")


main()
