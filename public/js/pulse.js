// Two things Nod tells its owner: how many (a phone opened it today, on what make of phone, a slip was saved), and when something breaks. Never who: no name, no
// number, nothing that tells one person from another leaves this phone. That it has been counted today is remembered here, not there.
const get = (k) => { try { return localStorage.getItem(`nod.${k}`); } catch { return "x"; } }, set = (k, v) => { try { localStorage.setItem(`nod.${k}`, v); } catch { /* then not counted */ } };
const post = (path, body) => ((navigator.webdriver || /sdk_gphone/.test(navigator.userAgent)) && !window.counted ? Promise.reject() : fetch(`/api/${path}`, { method: "POST", keepalive: true, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then((r) => { if (!r.ok) throw 0; }));
// what kind of phone this is, and where the link was: added to the day's totals, never kept with anything else
const MAKES = [[/^(SM|SC|GT)-|galaxy|samsung/i, "Samsung"], [/infinix/i, "Infinix"], [/tecno/i, "Tecno"], [/itel/i, "itel"], [/redmi|poco|xiaomi|^mi |^M?2[0-9]{3,}[A-Z]/i, "Xiaomi"], [/pixel/i, "Google"], [/^CPH|oppo/i, "Oppo"], [/^RMX|realme/i, "Realme"], [/^V2\d{3}|vivo/i, "Vivo"], [/huawei|honor/i, "Huawei"], [/nokia/i, "Nokia"], [/oneplus/i, "OnePlus"], [/motorola|^moto/i, "Motorola"]];
const browser = (u) => (/NodApp/.test(u) ? "Nod app" : /edg/i.test(u) ? "Edge" : /samsungbrowser/i.test(u) ? "Samsung" : /opr|opera|opx/i.test(u) ? "Opera" : /firefox|fxios/i.test(u) ? "Firefox" : /phoenix/i.test(u) ? "Phoenix" : /chrome|crios/i.test(u) ? "Chrome" : "Safari");
export async function kind(u = navigator.userAgent, d = navigator.userAgentData) {
  let model = "", v = ""; try { const h = await d?.getHighEntropyValues?.(["model", "platformVersion"]); model = h?.model || ""; v = h?.platformVersion?.split(".")[0] || ""; } catch { /* then from the old name */ }
  const droid = /Android (\d+)[^;)]*;\s*([^;)]+?)(?: Build[^;)]*)?[;)]/.exec(u), ios = /(iPhone|iPad).*? OS (\d+)/.exec(u), android = /android/i.test(u); model ||= droid && droid[2] !== "K" ? droid[2] : "";
  const make = ios || /Macintosh/.test(u) ? "Apple" : android ? MAKES.find(([r]) => r.test(model))?.[1] || "Other Android" : "Computer";
  return { make, model: ios ? ios[1] : android ? model : "", system: ios ? `iOS ${ios[2]}` : android ? `Android ${v && v !== "0" ? v : droid?.[1] || ""}`.trim() : /Windows/.test(u) ? "Windows" : /Macintosh/.test(u) ? "Mac" : "Linux", browser: browser(u) };
}
const FROM = [[/whatsapp|wa\.me/, "whatsapp"], [/instagram/, "instagram"], [/\/\/t\.co\b|twitter|\/\/x\.com/, "x"], [/facebook|fb\./, "facebook"], [/tiktok|musically/, "tiktok"], [/t\.me|telegram/, "telegram"], [/snapchat/, "snapchat"], [/google\.|bing\.|duckduckgo/, "search"]], came = document.referrer, link = location.pathname;
export const from = (r = came, path = link) => FROM.find(([x]) => x.test(r.startsWith(location.origin) ? "" : r))?.[1] || (/^\/[su]\//.test(path) ? "nod" : "other");
export const beat = (...what) => post("hello", { what }).catch(() => {});
let busy = false;
export async function opened(app) {
  const day = new Date(Date.now() + 36e5).toISOString().slice(0, 10), was = get("counted"); if (busy || was === day || was === "x") return; busy = true;
  try { const fresh = !was && !get("guided"), first = get("first"), since = first ? Math.round((Date.parse(day) - Date.parse(first)) / 864e5) : 0; await post("hello", { what: ["open", ...(fresh ? ["new"] : []), ...(app ? ["app"] : []), ...(since === 1 ? ["next"] : since === 7 ? ["week"] : [])], phone: { ...await kind(), from: from() } }); set("counted", day); if (!first) set("first", fresh ? day : "2026-12-01"); } catch { /* the next time it opens */ } finally { busy = false; }
}
// which screens are used: each once a day from each phone
export function visited(screen) { const day = new Date(Date.now() + 36e5).toISOString().slice(0, 10), l = (get("screens") || "").split(" "), seen = l[0] === day ? l.slice(1) : []; if (l[0] === "x" || seen.includes(screen)) return; set("screens", [day, ...seen, screen].join(" ")); post("hello", { screen }).catch(() => {}); }
const told = new Set(), u = navigator.userAgent, phone = `${/iphone|ipad/i.test(u) ? "iPhone" : /android/i.test(u) ? "Android" : "Computer"}, ${/edg/i.test(u) ? "Edge" : /samsung/i.test(u) ? "Samsung" : /firefox|fxios/i.test(u) ? "Firefox" : /chrome|crios/i.test(u) ? "Chrome" : "Safari"}`;
export function oops(e, place = "") {
  const said = String(e?.message || e || ""), at = /\/js\/[\w/.-]+:\d+/.exec(e?.stack || "")?.[0] || place; if (!said || !at || told.size > 4 || told.has(said) || /^Script error|abort|failed to fetch|load failed|networkerror|no connection|importing a module|ResizeObserver/i.test(said)) return;      // a lost connection isn't a fault; neither is somebody's browser add-on
  told.add(said); post("oops", { said, place: at.replace("/js/", ""), phone, mark: getComputedStyle(document.documentElement).getPropertyValue("--mark").trim() }).catch(() => {});
}
addEventListener("error", (e) => oops(e.error || e.message, e.filename?.startsWith(location.origin) ? `${new URL(e.filename).pathname}:${e.lineno}` : "")); addEventListener("unhandledrejection", (e) => oops(e.reason));
