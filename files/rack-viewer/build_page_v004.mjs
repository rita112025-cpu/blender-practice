// Bundle web/v004/ + a rack .glb + three.js into one offline HTML file.
// Usage: node build_page_v004.mjs rack_v003.glb NEW.html   (refuses to overwrite)
import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { build } from "esbuild";

const web = path.join(import.meta.dirname, "web/v004");
const [model, out] = process.argv.slice(2);
if (!model || !out) throw new Error("usage: node build_page_v004.mjs MODEL.glb NEW.html");
const chosenModel = {
  name: "chosen-model",
  setup(bundle) {
    bundle.onResolve({ filter: /rack\.glb$/ }, () => ({ path: path.resolve(model) }));
  },
};

const result = await build({
  entryPoints: [path.join(web, "main.js")],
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
  ["page.html", "style.css"].map((name) => readFile(path.join(web, name), "utf8")),
);
// three.js reads embedded textures by fetching blob: URLs, which the page policy has to allow.
const policy = "img-src data: blob:";
if (!page.includes(policy)) throw new Error("page policy not found");
// Replacement functions keep "$" sequences in the bundle literal.
const html = page.replace(policy, `${policy}; connect-src blob:`).replace("/*__STYLE__*/", () => style).replace("/*__SCRIPT__*/", () => script);
await writeFile(out, html, { flag: "wx" });
process.stdout.write(`${path.resolve(out)} ${Buffer.byteLength(html)} bytes\n`);
