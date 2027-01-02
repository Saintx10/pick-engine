"""Every world has a look of its own, in light and dark, on a small phone, a phone, a phone on its side, a tablet and a computer: nothing runs off the side, the bar is where it should be, and
changing from one to another leaves nothing of the last one behind. Needs tests/people.sh. Usage: tests/worlds.py [folder for screenshots]"""
import sys; from pathlib import Path; from playwright.sync_api import sync_playwright
URL, OUT, wrong = "http://localhost:8799/", Path(sys.argv[1]) if len(sys.argv) > 1 else None, []
WORLDS = ["space", "eclipse", "saturn", "aurora", "deep", "neon"]; KNOWN = "for (const [k, v] of Object.entries({ guided: '1', year: '\"off\"', heard: '1' })) localStorage.setItem('nod.' + k, v);"
LOOK = "() => { const s = (q, p, x) => { const e = document.querySelector(q); return e ? getComputedStyle(e, x)[p] : ''; }, n = document.querySelector('nav').getBoundingClientRect(); return { links: [...document.querySelectorAll('link[data-world]')].map((l) => l.dataset.world).join(), side: document.documentElement.scrollWidth - innerWidth, low: Math.round(innerHeight - n.bottom), places: [...document.querySelectorAll('nav a')].every((a) => { const r = a.getBoundingClientRect(); return r.width > 40 && r.left >= 0 && r.right <= innerWidth + 1; }), sign: [s('nav', 'backgroundImage', '::before'), s('nav', 'backgroundImage', '::after'), s('nav', 'width', '::after'), s('.hero', 'textAlign'), s('.list', 'display'), s('.ring_', 'borderRadius'), s('.btn', 'borderRadius'), s('.path_ a', 'position'), s('.path_ a:nth-of-type(3)', 'marginTop')].join('|') }; }"
with sync_playwright() as w:
    b = w.chromium.launch(executable_path="/usr/bin/google-chrome")
    def phone(W, H, theme, mode, news="99"):
        c = b.new_context(viewport={"width": W, "height": H}, service_workers="block", timezone_id="Africa/Lagos", reduced_motion="reduce"); g = c.new_page(); g.on("pageerror", lambda e: wrong.append(str(e)))
        g.add_init_script(KNOWN + f"localStorage.setItem('nod.news', '{news}'); localStorage.getItem('nod.look') || localStorage.setItem('nod.look', JSON.stringify({{ mode: '{mode}', theme: '{theme}' }}));"); g.goto(URL); g.wait_for_selector(".hero"); g.wait_for_selector("nav .here"); g.wait_for_timeout(300); return g
    signs = {}
    for t in WORLDS:
        for W, H in ((320, 640), (390, 844), (844, 390), (820, 1100), (1366, 768)):
            for mode in ("dark", "light") if W == 390 else ("dark",):
                g = phone(W, H, t, mode)
                for h in ("today", "card", "tailor", "climb", "feed", "history"):
                    g.evaluate("(h) => { location.hash = '#/' + h; }", h); g.wait_for_timeout(150); x = g.evaluate(LOOK); assert x["side"] <= 0 and x["places"] and x["low"] == 0, (t, W, mode, h, x); assert x["links"] == ("" if t == "space" else t), (t, x)
                    if h == "today" and W == 390 and mode == "dark": signs[t] = x["sign"]
                    if OUT and W == 390: g.screenshot(path=str(OUT / f"{t}-{mode}-{h}.png"))
                g.context.close()
    assert len(set(signs.values())) == 6, signs
    # from one to the next, and back to the first: as if it had been there from the start
    g = phone(390, 844, "space", "dark", "10"); g.wait_for_selector("#sheet[open]"); g.click("#sheet a[href='#/look']"); g.wait_for_selector(".pick_look"); assert not g.locator("#sheet[open]").count()
    for t in WORLDS[1:] + ["space"]:
        g.click(f"[data-do=theme][data-v={t}]"); g.wait_for_function("(t) => [...document.querySelectorAll('link[data-world]')].map((l) => l.dataset.world).join() === (t === 'space' ? '' : t) && document.querySelector(`[data-v=${t}]`).ariaPressed === 'true'", arg=t); g.evaluate("location.hash = '#/today'"); g.wait_for_selector(".hero"); g.wait_for_timeout(300); assert g.evaluate(LOOK)["sign"] == signs[t], t
        g.reload(); g.wait_for_selector(".hero"); g.wait_for_timeout(300); assert g.evaluate(LOOK)["sign"] == signs[t], (t, "after opening again"); g.evaluate("location.hash = '#/look'"); g.wait_for_selector(".pick_look")
    # a look a phone can't carry: dead twice right after opening (nothing was put away), so it opens as Space, says so, and stays Space
    g = phone(390, 844, "eclipse", "dark"); g.evaluate("localStorage.setItem('nod.tried', '2')"); g.evaluate("Object.defineProperty(document, 'hidden', { value: false })"); k = g.context; n = k.new_page(); n.goto(URL); n.wait_for_selector("text=too heavy"); assert n.evaluate("document.documentElement.dataset.theme + localStorage.getItem('nod.tried')") == "spacenull" and n.evaluate("JSON.parse(localStorage.getItem('nod.look')).theme") == "space"; k.close()
    g = phone(390, 844, "eclipse", "dark"); [(g.reload(), g.wait_for_selector(".hero")) for _ in range(4)]; assert g.evaluate("document.documentElement.dataset.theme") == "eclipse", "opening it again and again is not dying"; g.context.close()
    assert not wrong, wrong; print("six worlds, six looks")
