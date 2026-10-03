// Copies MathLive's math fonts into public/mathlive/fonts so the editor
// renders with them from this app's own origin (no CDN fetch from a
// child's device). Runs before dev and build; output is gitignored.
import { cpSync, existsSync, mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const source = resolve(root, "node_modules/mathlive/fonts");
const target = resolve(root, "public/mathlive/fonts");
if (!existsSync(source)) {
  console.warn("mathlive fonts not found; run npm install first");
  process.exit(0);
}
mkdirSync(target, { recursive: true });
cpSync(source, target, { recursive: true });
console.log("mathlive fonts -> public/mathlive/fonts");
