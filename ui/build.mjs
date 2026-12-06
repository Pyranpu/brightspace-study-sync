import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import * as esbuild from "esbuild";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const srcDir = path.join(__dirname, "src");
const distDir = path.join(__dirname, "dist");

const jsResult = await esbuild.build({
  entryPoints: [path.join(srcDir, "panel.js")],
  bundle: true,
  minify: true,
  format: "iife",
  platform: "browser",
  target: ["es2022"],
  write: false,
});

const cssResult = await esbuild.build({
  entryPoints: [path.join(srcDir, "panel.css")],
  bundle: true,
  minify: true,
  write: false,
});

const jsCode = jsResult.outputFiles[0].text;
const cssCode = cssResult.outputFiles[0].text;
const template = fs.readFileSync(path.join(srcDir, "index.html"), "utf8");

const bundledHtml = template
  .replace("/*__INLINE_CSS__*/", () => cssCode)
  .replace("/*__INLINE_JS__*/", () => jsCode);

fs.mkdirSync(distDir, { recursive: true });
const outPath = path.join(distDir, "panel.html");
fs.writeFileSync(outPath, bundledHtml, "utf8");

const bytes = Buffer.byteLength(bundledHtml, "utf8");
console.log(`Built ${outPath} (${bytes} bytes)`);
if (bytes >= 1024 * 1024) {
  throw new Error(`Bundle exceeds 1 MiB limit: ${bytes} bytes`);
}
