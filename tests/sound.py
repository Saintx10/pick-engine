"""The music and the small sounds: every mood quiet enough and without a join, changing by itself, off when told, resting when Nod is out of sight. python tests/sound.py [address]"""
import math, sys
from playwright.sync_api import sync_playwright
URL = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8799").rstrip("/") + "/"
with sync_playwright() as w:
    b = w.chromium.launch(executable_path="/usr/bin/google-chrome"); bad = []
    def page(b, trusted=False):
        g = b.new_context(viewport={"width": 390, "height": 844}, service_workers="block").new_page(); g.on("pageerror", lambda e: bad.append(str(e)))
        g.add_init_script("localStorage.setItem('nod.guided','1');localStorage.setItem('nod.year','\"off\"');localStorage.setItem('nod.news','99');localStorage.setItem('nod.hailed',String(Date.now()));localStorage.setItem('nod.nudge',JSON.stringify({day:99999}));const s=AudioBufferSourceNode.prototype.start;window.tunes=0;AudioBufferSourceNode.prototype.start=function(...a){if(this.loop&&this.context instanceof AudioContext){window.tune=this.buffer;window.tunes++}return s.apply(this,a)};const o=OscillatorNode.prototype.start;window.blips=0;OscillatorNode.prototype.start=function(...a){if(this.context instanceof AudioContext)window.blips++;return o.apply(this,a)}")
        trusted or g.add_init_script("navigator.getAutoplayPolicy=()=>'disallowed'"); g.goto(URL); g.wait_for_selector("#main > :not([aria-hidden])"); return g
    st = lambda: g.evaluate("import('/js/sound.js').then(m=>m.state())")
    def until(f, ms=70000):
        for _ in range(ms // 50):
            if f(): return
            g.wait_for_timeout(50)
        raise AssertionError("waited too long")
    def listen(name, t):
        m = g.evaluate("(()=>{const b=window.tune,d=b.getChannelData(0);let q=0,p=0,n=0;for(const x of d){q+=x*x;p=Math.max(p,Math.abs(x));if(x!==x)n++}let j=0;for(let i=1;i<d.length;i+=1)j=Math.max(j,Math.abs(d[i]-d[i-1]));return{sec:b.duration,rms:Math.sqrt(q/d.length),peak:p,nan:n,seam:Math.abs(d[0]-d[d.length-1]),step:j}})()"); loud = 20 * math.log10(m["rms"] * st()["bed"])
        print(f"{name}: made in {t:.0f} ms, {m['sec']:.0f} s, {loud:.0f} dB, join {m['seam']:.3f}"); assert not m["nan"] and -43 < loud < -30 and m["peak"] <= 1 and m["seam"] <= m["step"] + .02 and m["seam"] < .08, (name, m)
    g = page(b); g.wait_for_timeout(1200); s = st(); assert not s["on"] and s["bed"] == 0 and s["playing"] == -1, "silent until touched"
    t = g.evaluate("performance.now()"); g.click("nav a >> nth=1"); until(lambda: g.evaluate("window.tunes")); made = g.evaluate("performance.now()") - t; g.wait_for_selector("#toast.on >> text=Quiet music is on"); until(lambda: st()["bed"] > .13); s = st(); assert s["on"] and s["playing"] == 0, s; listen("The first one", made)
    n = g.evaluate("window.blips"); g.click("nav a >> nth=2"); g.wait_for_timeout(200); assert g.evaluate("window.blips") > n, "a tap has a sound"
    g.click("#sound"); heard = {0}
    for k in ("drift", "keys", "rain", "thumb", "sea", "orbit", "dusk", "porch", "all"):
        for i in range(2 if k in ('drift', 'keys') else 1):
            c = g.evaluate("window.tunes"); t = g.evaluate("performance.now()"); g.click(f"#sheet [data-do=mood][data-v={k}]" if not i else "#sheet [data-do=skip]"); until(lambda: g.evaluate("window.tunes") > c); made = g.evaluate("performance.now()") - t; g.wait_for_timeout(500); p = st()["playing"]
            m = g.evaluate("n => import('/js/tunes.js').then(m => [m.moodOf(n), m.nameOf(n)])", p); assert k in ("all", m[0]) and p not in heard, (k, p, m); heard.add(p); listen(f"{k}, {m[1]}", made); assert m[1] in g.inner_text("#sheet .tune_")
    # loved: kept, and asked for
    g.click("#sheet [data-do=love]"); g.wait_for_selector("#sheet [data-do=love][aria-pressed=true]"); g.wait_for_selector("#sheet [data-v=loved]"); g.click("#sheet [data-do=love]"); assert not g.locator("#sheet [data-v=loved]").count()
    # by itself: when its time is up the next one comes, written beforehand, and the one before it fades away
    g.evaluate("import('/js/sound.js').then(m=>m.hurry(8))"); c, was = g.evaluate("window.tunes"), st()["playing"]; until(lambda: g.evaluate("window.tunes") > c); assert st()["playing"] != was and st()["left"] > 100; g.wait_for_timeout(300); assert g.evaluate("window.tunes") == c + 1; print("changes by itself")
    [g.click(f"#sheet [data-sound={k}]") or g.wait_for_timeout(600) for k in ("music", "taps")]; g.wait_for_timeout(900); assert not st()["on"]; g.click("#sheet .shut"); assert g.get_attribute("#sound", "aria-pressed") == "false"; n = g.evaluate("window.blips"); g.click("nav a >> nth=0"); g.wait_for_timeout(200); assert g.evaluate("window.blips") == n
    g.reload(); g.wait_for_timeout(1000); g.click("nav a >> nth=1"); g.wait_for_timeout(800); assert not st()["on"], "stays off"; g.click("#sound"); g.click("#sheet [data-do=skip]"); g.click("#sheet .shut"); until(lambda: st()["bed"] > .13)
    g.goto(URL + "#/you"); g.wait_for_selector("[data-sound=music]"); g.click("[data-sound=music]"); g.click("[data-sound=taps]"); g.wait_for_timeout(900); assert st()["bed"] < .01; b.close()
    # where the phone trusts Nod (installed), it needs no touch at all
    b = w.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--autoplay-policy=no-user-gesture-required"]); g = page(b, True); until(lambda: st()["bed"] > .1); print("plays without a touch where the phone allows it")
    assert not bad, bad; print("the sound works")
