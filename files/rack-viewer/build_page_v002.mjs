// Bundle a page from web/ + a rack .glb + three.js into one offline HTML file.
// Usage: node build_page_v002.mjs MODEL.glb NEW.html [main|check]   (refuses to overwrite)
// "main" is the interactive viewer, "check" shows fixed views with a scale for verification.
import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { build } from "esbuild";

const here = import.meta.dirname;
const [model, out, entry = "main"] = process.argv.slice(2);
if (!model || !out || !["main", "check"].includes(entry)) {
  throw new Error("usage: node build_page_v002.mjs MODEL.glb NEW.html [main|check]");
}
const chosenModel = {
  name: "chosen-model",
  setup(bundle) {
    bundle.onResolve({ filter: /rack\.glb$/ }, () => ({ path: path.resolve(model) }));
  },
};

const result = await build({
  entryPoints: [path.join(here, `web/${entry}.js`)],
  bundle: true,
  minify: true,
  format: "iife",
  target: "es2022",
  charset: "utf8",
  loader: { ".glb": "binary" },
  plugins: [chosenModel],
  write: false,
});
const script = result.outputFiles[0].text;
if (/<\/script/i.test(script)) throw new Error("bundle contains a closing script tag");

const [page, style] = await Promise.all(
  [entry === "main" ? "page.html" : "check.html", "style.css"].map((name) => readFile(path.join(here, "web", name), "utf8")),
);
// three.js reads embedded textures by fetching blob: URLs, which the page policy has to allow.
const policy = "img-src data: blob:";
if (!page.includes(policy)) throw new Error("page policy not found");
// Replacement functions keep "$" sequences in the bundle literal.
const html = page.replace(policy, `${policy}; connect-src blob:`).replace("/*__STYLE__*/", () => style).replace("/*__SCRIPT__*/", () => script);
await writeFile(out, html, { flag: "wx" });
process.stdout.write(`${path.resolve(out)} ${Buffer.byteLength(html)} bytes\n`);
