// What goes out to phones: the same files, squeezed. Comments, spacing and local names are gone, so it loads faster and is no help to anyone who wants to copy it.
// node build.mjs <from> <to>. Cloudflare runs it before every release; nothing here needs it to work.
import { cpSync, rmSync, readdirSync, statSync, readFileSync, writeFileSync } from "node:fs"; import { join } from "node:path"; import { transform } from "esbuild"; import { createHash } from "node:crypto";
const [, , from, to] = process.argv, files = (d) => readdirSync(d).flatMap((f) => (statSync(join(d, f)).isDirectory() ? files(join(d, f)) : [join(d, f)]));
rmSync(to, { recursive: true, force: true }); cpSync(from, to, { recursive: true }); for (const mine of ["robot.json", "learned.json", "exams.json", "codes.json"]) rmSync(join(to, mine), { force: true });
// one mark for the whole release, so a phone that gets half of the old one and half of the new one notices (public/js/boot.js)
const mark = `n${createHash("sha256").update(files(to).filter((f) => /\.(js|css|html)$/.test(f)).map((f) => readFileSync(f)).join("")).digest("hex").slice(0, 8)}`, put = (f, a, b) => { const p = join(to, f); try { const s = readFileSync(p, "utf8"); if (a.test ? a.test(s) : s.includes(a)) writeFileSync(p, s.replace(a, b)); } catch { /* the owner's app has neither */ } };
put("js/app.js", 'MARK = "nod"', `MARK = "${mark}"`); put("app.css", "--mark: nod", `--mark: ${mark}`);
// the app as it is kept on the phone (public/sw.js): every file it is made of
put("sw.js", /const V = "nod-dev".*?;/, `const V = "nod-${mark}", SHELL = ${JSON.stringify(["/", ...files(to).map((f) => f.slice(join(to, "/").length - 1).replaceAll("\\", "/")).filter((f) => /^\/(app\.css|icon\.svg|manifest\.webmanifest|js\/.+\.js|world\/.+\.css|font\/(text|text-ext|wide)\.woff2)$/.test(f))])};`);
let was = 0, now = 0;
for (const f of files(to).filter((f) => /\.(js|css)$/.test(f))) { const s = readFileSync(f, "utf8"), { code } = await transform(s, { loader: f.endsWith("css") ? "css" : "js", minify: true, legalComments: "inline", target: ["chrome111", "safari16.4", "firefox113"], format: f.endsWith("js") && /^\s*(import|export)\b/m.test(s) ? "esm" : undefined }); was += s.length; now += code.length; writeFileSync(f, code); }
console.log(`${to}: ${was} to ${now}`);
