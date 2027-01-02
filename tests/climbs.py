"""Two friends on one climb, in two browsers: one is already on the second step and asks; the other says yes, and stakes it; both see it. Needs tests/people.sh.
Usage: tests/climbs.py [folder for screenshots]"""
import sys, time; from pathlib import Path; from playwright.sync_api import sync_playwright
URL, OUT, T = "http://localhost:8799/", Path(sys.argv[1]) if len(sys.argv) > 1 else None, format(int(time.time()), "x")[-5:]
A, B, C = f"amy{T}", f"ben{T}", f"cat{T}"; wrong = []
if OUT: OUT.mkdir(parents=True, exist_ok=True)
with sync_playwright() as w:
    b = w.chromium.launch(executable_path="/usr/bin/google-chrome")
    def phone():
        g = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, service_workers="block", timezone_id="Africa/Lagos").new_page(); g.on("pageerror", lambda e: wrong.append(str(e)))
        g.add_init_script("for (const [k, v] of Object.entries({ guided: '1', year: '\"off\"', news: '99', heard: '1', alertsAsked: '1', hailed: String(Date.now() + 1e9) })) localStorage.setItem('nod.' + k, v); const d = Math.floor((Date.now() + 36e5) / 864e5), x = { n: 9, at: d }; localStorage.setItem('nod.nudge', JSON.stringify({ day: d, two: d, bell: x, app: x, join: x, saved: x }))"); return g
    def join(g, n): g.fill("#name", n); g.fill("#pass", "plantain & 2 eggs"); g.click("#sheet form .btn"); g.wait_for_selector("#sheet form", state="detached", timeout=20000); g.wait_for_timeout(1500); quiet(g)
    def quiet(g): g.evaluate("() => { const s = document.querySelector('#sheet'); if (s.open) s.close(); }"); g.wait_for_timeout(200)
    def to(g, h): g.evaluate("(h) => { location.hash = h; }", h); g.wait_for_timeout(900)
    def snap(g, n): OUT and g.screenshot(path=str(OUT / f"{n}.png"))
    def cut(g):                                                    # the sports are tapped until there is a slip
        for k in ("football", "basketball", "tennis", "hockey", "gridiron"):
            if g.locator("[data-do=climb-stake]").count(): return
            e = g.locator(f"[data-do=kind][data-v={k}]"); e.count() and e.get_attribute("aria-pressed") != "true" and (e.click(), g.wait_for_timeout(250))
    a, z = phone(), phone(); z.goto(URL + "#/you"); z.click("[data-do=ask-join]"); join(z, B)
    a.goto(URL + "#/climb"); a.fill("#c-stake", "5000"); a.click("[data-do=climb-odds][data-v='2']"); [a.click("[data-do=climb-more]") for _ in range(4)]; a.click("[data-do=climb-start]"); cut(a); snap(a, "zero"); a.click("[data-do=climb-stake]"); a.wait_for_timeout(700)
    a.evaluate("() => { const b = JSON.parse(localStorage['nod.climbs']), r = b.list[0].rungs[0]; r.day = '2026-12-30'; r.legs.forEach((l) => { l.result = 'won'; l.final = '2-0'; l.kickoff = '2026-12-30T20:00+01:00'; }); localStorage['nod.climbs'] = JSON.stringify(b); }"); a.reload(); a.wait_for_selector("[data-do=climb-with]"); assert "Step 2 of 4" in a.inner_text(".peak")
    # no profile yet: asked to make one, and then right on with it
    a.click("[data-do=climb-with]"); a.wait_for_selector("#sheet form"); a.click("#sheet [data-do=ask-join]") if a.locator("#sheet [data-do=ask-join]").count() else None; a.fill("#name", A); a.fill("#pass", "plantain & 2 eggs"); a.click("#sheet form .btn"); a.wait_for_selector("#to", timeout=20000)
    a.fill("#to", B); a.wait_for_selector(f"[data-to={B}]"); a.click(f"[data-to={B}]"); assert a.inner_text("[data-do=send-now]") == f"Ask {B}"; snap(a, "ask"); a.click("[data-do=send-now]"); a.wait_for_selector("section.rope_"); a.wait_for_timeout(1000); quiet(a); assert "hasn't answered" in a.inner_text("section.rope_") and "Step 2 of 4" in a.inner_text(".peak") and a.locator(".climbs button").count() == 2; snap(a, "asked")
    z.reload(); z.wait_for_selector(".hello, .who"); z.wait_for_timeout(1500); to(z, "#/today"); assert A in z.inner_text(".invite_") and z.locator("nav [data-place='2'][data-new]").count(); snap(z, "today-invite"); to(z, "#/climb"); snap(z, "invite"); z.click("[data-do=climb-yes]"); z.wait_for_selector("section.rope_"); z.wait_for_timeout(1100); quiet(z); assert not z.locator(".invite_").count() and f"With {A}" in z.inner_text("section.rope_") and z.locator(".crew_ .face").count() == 2
    # whoever started it picks; the other waits, sees it, plays it, and both know who has
    assert f"{A} picks step 2" in z.inner_text(".wait_") and not z.locator("[data-do=climb-stake]").count(); snap(z, "waiting"); z.click("[data-do=climb-poke]"); z.wait_for_selector("#toast >> text=Reminded")
    a.reload(); a.wait_for_selector("section.rope_"); a.wait_for_timeout(1500); quiet(a); cut(a); assert a.inner_text("[data-do=climb-stake]") == "This is our step"; snap(a, "pick"); a.click("[data-do=climb-stake]"); a.wait_for_selector("text=Step 2, picked by you"); assert "0 of 2" in a.inner_text("main") and f"Remind {B}" in a.inner_text("main")
    z.wait_for_selector(f"text=Step 2, picked by {A}", timeout=25000); assert z.locator("nav [data-place='2'][data-new]").count(); snap(z, "picked"); z.click("[data-do=climb-played]"); z.wait_for_selector(".who_ >> text=Played it at"); assert "1 of 2" in z.inner_text("main"); snap(z, "played")
    a.wait_for_selector(f".who_ li:has-text('{B}') >> text=Played it at", timeout=25000); snap(a, "theirs"); a.click("[data-do=climb-played]"); a.wait_for_selector("text=Everybody has played it"); assert f"With {B}" in a.inner_text("section.rope_") and a.locator(".steps li").count() == 4; snap(a, "both")
    to(a, "#/today"); assert a.locator(".mounts a").count() == 1 and a.locator(".mounts .crew_ .face").count() == 2; snap(a, "today"); to(a, "#/climb"); a.click("[data-do=climb-undo]"); a.wait_for_selector("[data-do=climb-stake], .chips, [data-do=kind]")
    # a third one comes by the link, without a profile at first; and the second one leaves
    link = a.evaluate("() => JSON.parse(localStorage['nod.together']).climbs[0].link"); c = phone(); c.goto(URL + f"c/{link}"); c.wait_for_selector(".big__"); assert A in c.inner_text("main") and B not in c.inner_text("main"); snap(c, "link"); c.click("[data-do=climb-come]"); c.wait_for_selector("#sheet form"); c.fill("#name", C); c.fill("#pass", "plantain & 2 eggs"); c.click("#sheet form .btn"); c.wait_for_selector("section.rope_", timeout=20000); assert f"With {A} and {B}" in c.inner_text("section.rope_"); quiet(c)
    z.reload(); z.wait_for_selector("section.rope_"); z.wait_for_timeout(800); z.click("[data-do=climb-ask-leave]"); z.click("[data-do=climb-leave]"); z.wait_for_selector(".peak.blank"); assert not z.locator("section.rope_").count()
    to(a, "#/today"); to(a, "#/climb"); a.click("[data-do=climb-stop]"); a.click("[data-do=climb-stop-now]"); a.wait_for_selector(".peak.blank"); a.wait_for_timeout(600); assert "Earlier climbs" in a.inner_text("main") and f"With {C}" in a.inner_text("main"); c.reload(); c.wait_for_selector(".peak.blank", timeout=15000)
    # Nod's own words, and an answer to them
    to(c, "#/u/nod"); c.wait_for_selector(".say"); assert f"Welcome to Nod, {C}" in c.inner_text("#said") and "reaches the person" in c.inner_text("main"); c.fill("#text", "this is good"); c.keyboard.press("Enter"); c.wait_for_timeout(900); assert "this is good" in c.inner_text("#said"); snap(c, "nod")
    assert not wrong, wrong; b.close()
print("two friends, one climb: asked, accepted, staked, seen by both, left and stopped")
