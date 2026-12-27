// Bundle web/ + rack.glb + three.js into one offline HTML file.
// Usage: node build_page.mjs NEW.html   (refuses to overwrite)
import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { build } from "esbuild";

const here = import.meta.dirname;
const out = process.argv[2];
if (!out) throw new Error("usage: node build_page.mjs NEW.html");

const result = await build({
  entryPoints: [path.join(here, "web/main.js")],
  bundle: true,
  minify: true,
  format: "iife",
  target: "es2022",
  charset: "utf8",
  loader: { ".glb": "binary" },
  write: false,
});
const script = result.outputFiles[0].text;
if (/<\/script/i.test(script)) throw new Error("bundle contains a closing script tag");

const [page, style] = await Promise.all(
  ["page.html", "style.css"].map((name) => readFile(path.join(here, "web", name), "utf8")),
);
// Replacement functions keep "$" sequences in the bundle literal.
const html = page.replace("/*__STYLE__*/", () => style).replace("/*__SCRIPT__*/", () => script);
await writeFile(out, html, { flag: "wx" });
process.stdout.write(`${path.resolve(out)} ${Buffer.byteLength(html)} bytes\n`);
