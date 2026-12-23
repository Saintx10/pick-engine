// The app's shell, checked offline: node shell.mjs <app folder>
import fs from "fs";
import vm from "vm";
const app = process.argv[2], out = {};
// 1. the service worker leaves another site's pictures to the browser and still answers for its own files
const on = {}, scope = {location: {origin: "https://blackbox.test"}, addEventListener: (k, f) => on[k] = f, skipWaiting() {}, clients: {}, registration: {}};
const caches = {open: async () => ({put: async () => {}}), match: async () => undefined};
vm.runInNewContext(fs.readFileSync(app + "/sw.js", "utf8"), {self: scope, caches, URL, Response, fetch: async () => new Response("ok"), Promise});
const answers = url => { let took = false; on.fetch({request: {method: "GET", url, mode: "cors"}, respondWith: p => { took = true; p.catch(() => {}); }}); return took; };
out.crest = answers("https://a.espncdn.com/i/teamlogos/soccer/500/359.png");
out.own = answers("https://blackbox.test/api/tickets");
// 2. every file the service worker stores exists, or none of them are stored
const list = JSON.parse("[" + /const SHELL = \[(.*?)\];/s.exec(fs.readFileSync(app + "/sw.js", "utf8"))[1] + "]");
out.missing = list.filter(f => f !== "./" && !fs.existsSync(app + "/" + f));
console.log(JSON.stringify(out));
