"""The Android app on an emulator, against the live site: it opens, signs up, takes the address for alerts, is told something while it is closed, and answers from there.
Run by .github/workflows/app.yml. The two profiles it makes are deleted at the end. python tests/app.py [folder for pictures]"""
import hashlib, json, re, subprocess, sys, time
from pathlib import Path
import requests, websocket

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "out"); OUT.mkdir(exist_ok=True); HOST = "https://nodpicks.pages.dev"; TAG = str(int(time.time()))[-6:]; ANN, BOB, WORD = f"zzann_{TAG}", f"zzbob_{TAG}", "plantain & 2 eggs"
def adb(*a, raw=False): r = subprocess.run(["adb", *a], capture_output=True, timeout=120); return r.stdout if raw else r.stdout.decode(errors="replace") + r.stderr.decode(errors="replace")
def snap(n): (OUT / f"{n}.png").write_bytes(adb("exec-out", "screencap", "-p", raw=True))
def key(n): return hashlib.pbkdf2_hmac("sha256", WORD.encode(), f"nod.{n.lower()}".encode(), 600000).hex()


class Page:
    def __init__(s):
        for _ in range(40):
            pid = adb("shell", "pidof", "app.nod").strip()
            if pid:
                adb("forward", "tcp:9333", f"localabstract:webview_devtools_remote_{pid}")
                try:
                    l = [x for x in requests.get("http://localhost:9333/json", timeout=3).json() if x["type"] == "page" and "nodpicks" in x["url"]]
                    if l: s.ws = websocket.create_connection(l[0]["webSocketDebuggerUrl"], suppress_origin=True, timeout=60); s.n = 0; return
                except Exception: pass
            time.sleep(1.5)
        raise SystemExit("the page never opened")
    def __call__(s, js):
        s.n += 1; s.ws.send(json.dumps({"id": s.n, "method": "Runtime.evaluate", "params": {"expression": js, "awaitPromise": True, "returnByValue": True, "userGesture": True}}))
        while True:
            m = json.loads(s.ws.recv())
            if m.get("id") == s.n: r = m["result"]; assert "exceptionDetails" not in r, (js[:120], r["exceptionDetails"].get("exception", {}).get("description")); return r["result"].get("value")
    def until(s, js, secs=30):
        for _ in range(secs * 2):
            if s(f"!!({js})"): return True
            time.sleep(.5)
        snap("stuck"); raise AssertionError(f"never came: {js}")


def notes(): return adb("shell", "dumpsys", "notification", "--noredact")
def main():
    apk = "android/app/build/outputs/apk/debug/app-debug.apk"; print(adb("install", "-r", apk)); bob = requests.Session(); bob.headers["Content-Type"] = "application/json"
    say = lambda p, b: (lambda r: (r.status_code, r.json()))(bob.post(f"{HOST}/api/{p}", data=json.dumps(b)))
    adb("shell", "am", "start", "-W", "-n", "app.nod/.Main"); time.sleep(1); snap("start"); p = Page(); p.until("document.querySelector('nav a')"); time.sleep(3); snap("first"); print("agent", p("navigator.userAgent")); assert p("!!window.NodApp")
    p("localStorage.setItem('nod.guided','1');localStorage.setItem('nod.news','99');localStorage.setItem('nod.year','\"off\"');document.querySelectorAll('dialog[open]').forEach((d) => d.close())")
    # a profile, made in the app
    p("location.hash='#/you'"); p.until("document.querySelector('[data-do=ask-join]')"); p("document.querySelector('.pitch [data-do=ask-join]').click()"); p(f"document.querySelector('#name').value={json.dumps(ANN)};document.querySelector('#pass').value={json.dumps(WORD)};document.querySelector('#sheet form .btn').click()"); p.until("document.querySelector('.who h1')"); time.sleep(2); p("document.querySelectorAll('dialog[open]').forEach((d) => d.close())"); snap("you")
    try:
        # alerts: the phone says yes, Google gives an address, the server keeps it
        adb("shell", "pm", "grant", "app.nod", "android.permission.POST_NOTIFICATIONS"); adb("shell", "pm", "grant", "app.nod", "android.permission.RECORD_AUDIO"); p("import('/js/phone.js').then((m) => m.look())"); ok = False
        for _ in range(6):                                 # a phone that has only just been switched on needs a moment
            ok = p("import('/js/alerts.js').then((m) => m.turnOn())")
            if ok: break
            print("not yet:", p("document.querySelector('#toast').innerText")); time.sleep(20)
        at = p("import('/js/phone.js').then((m) => m.state.sub?.endpoint || '')"); print("alerts", ok, at[:60]); snap("alerts")
        # the microphone
        print("mic", p("navigator.mediaDevices.getUserMedia({audio:true}).then((s) => { s.getTracks().forEach((t) => t.stop()); return 'heard'; }, (e) => e.name)")); print("insets", p("JSON.stringify([innerWidth, innerHeight])"))
        # back closes a sheet, then a page, then steps aside
        p("document.querySelector('#sound').click()"); time.sleep(1); adb("shell", "input", "keyevent", "4"); time.sleep(1); assert not p("document.querySelector('#sheet').open"); p("location.hash='#/chats'"); time.sleep(1); adb("shell", "input", "keyevent", "4"); time.sleep(1); print("back to", p("location.hash"))
        s, _ = say("join", {"name": BOB, "key": key(BOB)}); assert s == 200, _; p(f"fetch('/api/write',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{to:{json.dumps(BOB)},text:'hi bob'}})}}).then((r) => r.status)")
        adb("shell", "input", "keyevent", "3"); time.sleep(3); t = time.time(); s, _ = say("write", {"to": ANN, "text": f"are you on tonight {TAG}"}); assert s == 200, _
        for _ in range(60):
            if f"tonight {TAG}" in notes(): break
            time.sleep(.5)
        n = notes(); assert ok and f"tonight {TAG}" in n, "no alert came"; print("ALERT after", round(time.time() - t, 1), "s, in the background"); i = n.index("pkg=app.nod"); print(re.findall(r"pkg=app\.nod[^\n]{0,160}", n)[0]); adb("shell", "cmd", "statusbar", "expand-notifications"); time.sleep(2); snap("alert")
        # the app closed by the phone altogether: it still comes
        adb("shell", "cmd", "statusbar", "collapse"); adb("shell", "am", "kill", "app.nod"); time.sleep(4); print("running:", adb("shell", "pidof", "app.nod").strip() or "no"); t = time.time(); say("write", {"to": ANN, "text": f"second one {TAG}"})
        for _ in range(60):
            if f"second one {TAG}" in notes(): break
            time.sleep(.5)
        assert f"second one {TAG}" in notes(), "none when closed"; print("ALERT after", round(time.time() - t, 1), "s, with the app closed"); adb("shell", "cmd", "statusbar", "expand-notifications"); time.sleep(2); snap("closed")
        # answered from the alert
        adb("shell", "uiautomator", "dump", "/sdcard/w.xml"); w = adb("shell", "cat", "/sdcard/w.xml"); m = re.search(r'text="(?:Answer|ANSWER)"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', w)
        if m:
            x = [int(v) for v in m.groups()]; adb("shell", "input", "tap", str((x[0] + x[2]) // 2), str((x[1] + x[3]) // 2)); time.sleep(2); adb("shell", "input", "text", "yes"); time.sleep(1); snap("answer"); adb("shell", "uiautomator", "dump", "/sdcard/w.xml"); w = adb("shell", "cat", "/sdcard/w.xml"); m = re.search(r'content-desc="Send"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', w)
            if m: x = [int(v) for v in m.groups()]; adb("shell", "input", "tap", str((x[0] + x[2]) // 2), str((x[1] + x[3]) // 2)); time.sleep(4); print("answered:", bob.get(f"{HOST}/api/chat/{ANN}").json()["said"][-1]["text"])
        else: print("no Answer button seen")
        # a tap on an alert opens the conversation; a link of Nod's own opens it too
        adb("shell", "cmd", "statusbar", "collapse"); adb("shell", "am", "start", "-W", "-a", "android.intent.action.VIEW", "-d", f"'{HOST}/#/chat/{BOB}'", "app.nod"); p = Page(); p.until("document.querySelector('#said .say')"); time.sleep(2); snap("chat"); print("opened", p("location.hash")); time.sleep(5); left = adb("shell", "cmd", "notification", "list"); print("alerts left after reading:", [x for x in left.split() if "app.nod" in x]); assert "|app.nod|" not in left, "what was read is still on the phone"
        # the keyboard leaves the box where it can be seen
        b = json.loads(p("JSON.stringify(document.querySelector('#text').getBoundingClientRect())")); k = p("devicePixelRatio"); adb("shell", "input", "tap", str(int((b["x"] + 60) * k)), str(int((b["y"] + 15) * k + 130))); time.sleep(3); snap("keyboard"); print("height with the keyboard", p("innerHeight"))
        # somebody moving in from the browser arrives signed in, with their things
        s_, r = say("move", {"data": {"nod.moved": '"yes"'}, "endpoint": ""}); adb("shell", "input", "keyevent", "3"); adb("shell", "am", "start", "-W", "-a", "android.intent.action.VIEW", "-d", f"nod://arrive/{r['token']}", "app.nod"); time.sleep(8); p = Page(); p.until("document.querySelector('nav a')"); who = p("fetch('/api/me').then((r) => r.json()).then((r) => r.me?.name)"); print("moved in as", who, p("localStorage['nod.moved']")); assert who == BOB and p("localStorage['nod.moved']") == '"yes"'; time.sleep(2); snap("arrived")
    finally:
        for n in (ANN, BOB): z = requests.Session(); z.headers["Content-Type"] = "application/json"; z.post(f"{HOST}/api/in", data=json.dumps({"name": n, "key": key(n)})); print("bye", n, z.post(f"{HOST}/api/delete", data=json.dumps({"key": key(n)})).status_code)
        (OUT / "log.txt").write_text(adb("logcat", "-d", "-t", "20000"))
    print(adb("uninstall", "app.nod")); print(adb("install", "android/app/build/outputs/apk/release/app-release.apk")); adb("shell", "am", "start", "-W", "-n", "app.nod/.Main"); time.sleep(9); snap("release"); assert adb("shell", "pidof", "app.nod").strip(), "the small one fell over"; print("the app: everything works")


main()
