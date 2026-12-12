import {spawn, execFileSync} from "node:child_process";
import {mkdtemp, readFile, mkdir, writeFile, rm} from "node:fs/promises";
import {existsSync} from "node:fs";
import {createHash} from "node:crypto";
import os from "node:os";
import path from "node:path";
import {fileURLToPath} from "node:url";
import {setTimeout as delay} from "node:timers/promises";
import {WebSocket} from "ws";
import {validateThreeAtlasScore} from "./contract.mjs";
import {verifyLocalChapterImages} from "./assets.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const project = path.resolve(here, "../..");
const args = new Map();
for (let index = 2; index < process.argv.length; index += 1) {
  const key = process.argv[index];
  if (!key.startsWith("--")) throw new Error(`Unexpected argument: ${key}`);
  if (key === "--help") {
    console.log("Usage: node render.mjs --score FILE --controls FILE --out DIR [--fps 24] [--from FRAME] [--frames COUNT] [--backend webgpu|webgl2] [--chrome PATH]");
    process.exit(0);
  }
  args.set(key, process.argv[++index]);
}
const get = (key, fallback) => args.has(key) ? args.get(key) : fallback;
const asNumber = (key, fallback, {min = 0.001, max = 1000000} = {}) => {
  const value = Number(get(key, fallback));
  if (!Number.isFinite(value) || value < min || value > max) throw new Error(`${key} must be between ${min} and ${max}`);
  return value;
};
const resolvePath = (value) => path.resolve(process.cwd(), value);
const scorePath = resolvePath(get("--score", path.join(here, "examples/animal-atlas.json")));
const controlsPath = get("--controls", null) ? resolvePath(get("--controls", null)) : null;
const outputDir = resolvePath(get("--out", path.join(here, "build/rendered-frames")));
const score = JSON.parse(await readFile(scorePath, "utf8"));
const atlas = validateThreeAtlasScore(score);
const verifiedMedia = await verifyLocalChapterImages(atlas, path.dirname(scorePath), project);
const fps = asNumber("--fps", atlas?.output?.fps || 24, {min: 1, max: 60});
const startFrame = Math.floor(asNumber("--from", 0, {min: 0}));
const frameCount = args.has("--frames")
  ? Math.floor(asNumber("--frames", undefined, {min: 1, max: 100000}))
  : Math.ceil((Number(atlas?.output?.durationSeconds) || 0) * fps) - startFrame;
if (!Number.isInteger(atlas?.output?.width) || !Number.isInteger(atlas?.output?.height) || !Number.isFinite(atlas?.output?.durationSeconds)) {
  throw new Error("Score requires threeAtlas.output width, height, and durationSeconds");
}
if (startFrame + frameCount > Math.ceil(atlas.output.durationSeconds * fps) + 1) {
  throw new Error("Requested frame range extends past score duration");
}
const backend = get("--backend", "webgpu");
if (!["webgpu", "webgl2"].includes(backend)) throw new Error("--backend must be webgpu or webgl2");
const localAssetPath = (file) => {
  const relative = path.relative(project, file);
  if (relative.startsWith("..") || path.isAbsolute(relative)) throw new Error(`${file} must be inside the EPRS repository for the local renderer`);
  return `/${relative.split(path.sep).map(encodeURIComponent).join("/")}`;
};
const digest = (buffer) => createHash("sha256").update(buffer).digest("hex");
const scoreBytes = await readFile(scorePath);
const controlsBytes = controlsPath ? await readFile(controlsPath) : null;
const url = new URL("/visuals/three-atlas/index.html", "http://127.0.0.1");
url.searchParams.set("render", "1");
url.searchParams.set("score", localAssetPath(scorePath));
url.searchParams.set("backend", backend);
if (controlsPath) url.searchParams.set("controls", localAssetPath(controlsPath));

const chromeCandidates = [
  get("--chrome", ""), process.env.CHROME_BIN, process.env.CHROMIUM_BIN,
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  "/Applications/Chromium.app/Contents/MacOS/Chromium",
  "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
].filter(Boolean);
let chrome = chromeCandidates.find((candidate) => existsSync(candidate));
if (!chrome) {
  for (const candidate of ["google-chrome", "chromium", "chromium-browser", "chrome"]) {
    try { chrome = execFileSync("which", [candidate], {encoding: "utf8"}).trim(); break; } catch {}
  }
}
if (!chrome) throw new Error("Chrome/Chromium was not found. Set CHROME_BIN or pass --chrome PATH.");

await mkdir(outputDir, {recursive: true});
const server = spawn(process.execPath, [path.join(here, "server.mjs"),
  "--score", scorePath, ...(controlsPath ? ["--controls", controlsPath] : [])], {stdio: ["ignore", "pipe", "inherit"]});
let ws;
let browser;
const profile = await mkdtemp(path.join(os.tmpdir(), "eprs-three-atlas-chrome-"));
try {
  const port = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error("Local asset server did not start")), 10000);
    server.stdout.on("data", (chunk) => {
      const match = chunk.toString().match(/(\d+)\n/);
      if (match) { clearTimeout(timer); resolve(Number(match[1])); }
    });
    server.once("error", reject);
    server.once("exit", (code) => reject(new Error(`Local asset server exited (${code})`)));
  });

  browser = spawn(chrome, [
    "--headless=new", "--mute-audio", "--disable-dev-shm-usage", "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows", "--enable-unsafe-webgpu",
    "--enable-webgpu-developer-features", "--ignore-gpu-blocklist", "--remote-debugging-port=0",
    `--user-data-dir=${profile}`, `--window-size=${atlas.output.width},${atlas.output.height}`, "about:blank",
  ], {stdio: "ignore", detached: process.platform !== "win32"});
  let endpoint;
  for (let attempt = 0; attempt < 160; attempt += 1) {
    try {
      const active = await readFile(path.join(profile, "DevToolsActivePort"), "utf8");
      endpoint = `ws://127.0.0.1:${active.split("\n")[0]}${active.split("\n")[1]}`;
      break;
    } catch { await delay(100); }
  }
  if (!endpoint) throw new Error("Chrome DevTools endpoint did not appear");
  ws = new WebSocket(endpoint);
  await new Promise((resolve, reject) => { ws.once("open", resolve); ws.once("error", reject); });

  class CDP {
    constructor(socket) {
      this.socket = socket; this.id = 0; this.pending = new Map();
      socket.on("message", (raw) => {
        const message = JSON.parse(raw.toString());
        const pending = this.pending.get(message.id);
        if (!pending) return;
        this.pending.delete(message.id);
        message.error ? pending.reject(new Error(message.error.message)) : pending.resolve(message.result);
      });
    }
    send(method, params = {}, sessionId) {
      const id = ++this.id;
      const message = {id, method, params};
      if (sessionId) message.sessionId = sessionId;
      return new Promise((resolve, reject) => {
        this.pending.set(id, {resolve, reject});
        this.socket.send(JSON.stringify(message));
      });
    }
    async evaluate(expression, sessionId) {
      const result = await this.send("Runtime.evaluate", {expression, awaitPromise: true, returnByValue: true}, sessionId);
      if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text || "Page evaluation failed");
      return result.result?.value;
    }
  }

  const cdp = new CDP(ws);
  const {targetId} = await cdp.send("Target.createTarget", {url: "about:blank"});
  const {sessionId} = await cdp.send("Target.attachToTarget", {targetId, flatten: true});
  await cdp.send("Page.enable", {}, sessionId);
  await cdp.send("Runtime.enable", {}, sessionId);
  await cdp.send("Emulation.setDeviceMetricsOverride", {width: atlas.output.width, height: atlas.output.height, deviceScaleFactor: 1, mobile: false}, sessionId);
  await cdp.send("Emulation.setDefaultBackgroundColorOverride", {color: {r: 0, g: 0, b: 0, a: 0}}, sessionId);
  const pageUrl = new URL(url.pathname + url.search, `http://127.0.0.1:${port}`);
  await cdp.send("Page.navigate", {url: pageUrl.href}, sessionId);
  let info;
  for (let attempt = 0; attempt < 240; attempt += 1) {
    try {
      info = await cdp.evaluate("window.__rendererInfo || (document.body.classList.contains('has-error') ? {error:document.querySelector('#error').textContent} : null)", sessionId);
      if (info) break;
    } catch {}
    await delay(250);
  }
  if (!info) throw new Error("Three Atlas did not initialize within 60 seconds");
  if (info.error) throw new Error(info.error);
  console.log(`Renderer: ${JSON.stringify(info)}; capturing ${frameCount} frames at ${fps} fps`);

  for (let offset = 0; offset < frameCount; offset += 1) {
    const frame = startFrame + offset;
    const seconds = Math.min(atlas.output.durationSeconds, frame / fps);
    await cdp.evaluate(`window.drawFrame(${seconds.toFixed(6)})`, sessionId);
    const shot = await cdp.send("Page.captureScreenshot", {format: "png", fromSurface: true, captureBeyondViewport: false, omitBackground: true}, sessionId);
    const file = path.join(outputDir, `frame_${String(frame).padStart(5, "0")}.png`);
    await writeFile(file, Buffer.from(shot.data, "base64"));
    if (offset % Math.max(1, Math.floor(fps * 5)) === 0) console.log(`captured ${offset + 1}/${frameCount} · frame ${frame}`);
  }

  const manifest = {
    schema: "eprs.three-atlas-render/v1",
    renderer: info.renderer,
    threeRevision: info.three,
    chapters: info.chapters,
    backendRequested: backend,
    fps,
    startFrame,
    frameCount,
    width: atlas.output.width,
    height: atlas.output.height,
    durationSeconds: frameCount / fps,
    scoreDurationSeconds: atlas.output.durationSeconds,
    score: path.relative(project, scorePath),
    scoreSha256: digest(scoreBytes),
    controls: controlsPath ? path.relative(project, controlsPath) : null,
    controlsSha256: controlsBytes ? digest(controlsBytes) : null,
    media: verifiedMedia,
    createdAt: new Date().toISOString(),
  };
  await writeFile(path.join(outputDir, "render.json"), JSON.stringify(manifest, null, 2) + "\n");
  console.log(`Rendered ${frameCount} frames to ${outputDir}`);
} finally {
  try { ws?.close(); } catch {}
  const stop = async (child, processGroup = false) => {
    if (!child || child.exitCode !== null) return;
    const exited = new Promise((resolve) => child.once("exit", resolve));
    try {
      if (processGroup && process.platform !== "win32") process.kill(-child.pid, "SIGTERM");
      else child.kill("SIGTERM");
    } catch {}
    await Promise.race([exited, delay(2500)]);
    if (child.exitCode === null) {
      try {
        if (processGroup && process.platform !== "win32") process.kill(-child.pid, "SIGKILL");
        else child.kill("SIGKILL");
      } catch {}
      await Promise.race([exited, delay(2500)]);
    }
  };
  await stop(browser, true);
  await stop(server);
  await rm(profile, {recursive: true, force: true, maxRetries: 5, retryDelay: 100});
}
