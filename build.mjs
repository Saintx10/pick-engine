// What goes out to phones: the same files, squeezed. Comments, spacing and local names are gone, so it loads faster and is no help to anyone who wants to copy it.
// node build.mjs <from> <to>. Cloudflare runs it before every release; nothing here needs it to work.
import { cpSync, rmSync, readdirSync, statSync, readFileSync, writeFileSync } from "node:fs"; import { join } from "node:path"; import { transform } from "esbuild";
const [, , from, to] = process.argv, files = (d) => readdirSync(d).flatMap((f) => (statSync(join(d, f)).isDirectory() ? files(join(d, f)) : [join(d, f)]));
rmSync(to, { recursive: true, force: true }); cpSync(from, to, { recursive: true }); for (const mine of ["robot.json", "learned.json"]) rmSync(join(to, mine), { force: true });
let was = 0, now = 0;
for (const f of files(to).filter((f) => /\.(js|css)$/.test(f))) { const s = readFileSync(f, "utf8"), { code } = await transform(s, { loader: f.endsWith("css") ? "css" : "js", minify: true, legalComments: "inline", target: ["chrome111", "safari16.4", "firefox113"], format: f.endsWith("js") && /^\s*(import|export)\b/m.test(s) ? "esm" : undefined }); was += s.length; now += code.length; writeFileSync(f, code); }
console.log(`${to}: ${was} to ${now}`);
