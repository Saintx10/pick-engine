// Two things Nod tells its owner: how many (a phone opened it today, a slip was saved), and when something breaks. Never who: no name, no number, nothing that tells
// one phone from another leaves this phone. That it has been counted today is remembered here, not there.
const get = (k) => { try { return localStorage.getItem(`nod.${k}`); } catch { return "x"; } }, set = (k, v) => { try { localStorage.setItem(`nod.${k}`, v); } catch { /* then not counted */ } };
const post = (path, body) => (navigator.webdriver && !window.counted ? Promise.reject() : fetch(`/api/${path}`, { method: "POST", keepalive: true, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then((r) => { if (!r.ok) throw 0; }));
export const beat = (...what) => post("hello", { what }).catch(() => {});
let busy = false;
export async function opened(app) {
  const day = new Date(Date.now() + 36e5).toISOString().slice(0, 10), was = get("counted"); if (busy || was === day || was === "x") return; busy = true;
  try { await post("hello", { what: ["open", ...(was || get("guided") ? [] : ["new"]), ...(app ? ["app"] : [])] }); set("counted", day); } catch { /* the next time it opens */ } finally { busy = false; }
}
const told = new Set(), u = navigator.userAgent, phone = `${/iphone|ipad/i.test(u) ? "iPhone" : /android/i.test(u) ? "Android" : "Computer"}, ${/edg/i.test(u) ? "Edge" : /samsung/i.test(u) ? "Samsung" : /firefox|fxios/i.test(u) ? "Firefox" : /chrome|crios/i.test(u) ? "Chrome" : "Safari"}`;
function oops(e, place = "") {
  const said = String(e?.message || e || ""), at = /\/js\/[\w/.-]+:\d+/.exec(e?.stack || "")?.[0] || place; if (!said || !at || told.size > 4 || told.has(said) || /^Script error|abort|failed to fetch|load failed|networkerror|no connection|importing a module|ResizeObserver/i.test(said)) return;      // a lost connection isn't a fault; neither is somebody's browser add-on
  told.add(said); post("oops", { said, place: at.replace("/js/", ""), phone }).catch(() => {});
}
addEventListener("error", (e) => oops(e.error || e.message, e.filename?.startsWith(location.origin) ? `${new URL(e.filename).pathname}:${e.lineno}` : "")); addEventListener("unhandledrejection", (e) => oops(e.reason));
