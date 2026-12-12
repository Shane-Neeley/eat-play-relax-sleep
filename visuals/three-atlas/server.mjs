import http from "node:http";
import {readFile, realpath} from "node:fs/promises";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {parseArgs} from "node:util";
import {verifyLocalChapterImages} from "./assets.mjs";
import {validateThreeAtlasScore} from "./contract.mjs";
import {validateControls} from "./signals.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "../..");
const types = {
  ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript",
  ".json": "application/json", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
  ".webp": "image/webp", ".svg": "image/svg+xml", ".png": "image/png",
};

// Build a closed list at launch. A URL parameter must never grant file access.
export async function previewFiles(score, controls) {
  const files = new Map();
  async function allow(file) {
    const name = path.resolve(file);
    const relative = path.relative(root, name);
    if (relative.startsWith("..") || path.isAbsolute(relative) || await realpath(name) !== name) {
      throw new TypeError("Preview files must be inside the checkout and cannot be symlinks");
    }
    const route = "/" + relative.split(path.sep).join("/");
    files.set(route, name);
    return route;
  }
  for (const name of [
    "index.html", "scene.js", "contract.mjs", "signals.mjs", "layer-registry.mjs",
    "layers/signal-ribbons.js", "layers/pollen-drift.js", "layers/tidal-veil.js",
    "examples/animal-atlas.json", "examples/sample-controls.json",
    "../node_modules/three/build/three.webgpu.js", "../node_modules/three/build/three.core.js",
    "../node_modules/three/build/three.tsl.js",
  ]) await allow(path.join(here, name));
  const params = new URLSearchParams();
  if (score) {
    params.set("score", await allow(score));
    const atlas = validateThreeAtlasScore(JSON.parse(await readFile(score, "utf8")));
    const folder = path.dirname(score);
    await verifyLocalChapterImages(atlas, folder, root);
    for (const chapter of atlas.chapters) {
      if (chapter.image) await allow(path.resolve(folder, chapter.image.path));
    }
  }
  if (controls) {
    params.set("controls", await allow(controls));
    validateControls(JSON.parse(await readFile(controls, "utf8")));
  }
  return {files, params};
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const {values} = parseArgs({options: {score: {type: "string"}, controls: {type: "string"}}});
  const {files, params} = await previewFiles(values.score, values.controls);
  const server = http.createServer(async (req, res) => {
    if (req.headers.host !== "127.0.0.1:" + server.address().port) return res.writeHead(403).end();
    try {
      const route = decodeURIComponent(new URL(req.url, "http://127.0.0.1").pathname);
      const file = files.get(route);
      if (!file || await realpath(file) !== file) return res.writeHead(404).end();
      const bytes = await readFile(file);
      res.writeHead(200, {
        "content-type": types[path.extname(file).toLowerCase()] || "application/octet-stream",
        "cache-control": "no-store", "cross-origin-resource-policy": "same-origin",
        "x-content-type-options": "nosniff",
      }).end(bytes);
    } catch {
      res.writeHead(404).end();
    }
  });
  server.listen(0, "127.0.0.1", () => {
    const port = server.address().port;
    const url = new URL("/visuals/three-atlas/index.html", "http://127.0.0.1:" + port);
    url.search = params.toString();
    process.stdout.write(String(port) + "\n");
    process.stdout.write("Three Atlas preview: " + url + "\n");
  });
}
