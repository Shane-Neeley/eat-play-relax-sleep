import {execFileSync} from "node:child_process";
import {createReadStream} from "node:fs";
import {mkdir, readFile, writeFile} from "node:fs/promises";
import {existsSync} from "node:fs";
import {createHash} from "node:crypto";
import path from "node:path";

const args = new Map();
for (let index = 2; index < process.argv.length; index += 1) {
  const key = process.argv[index];
  if (!key.startsWith("--")) throw new Error(`Unexpected argument: ${key}`);
  if (key === "--help") {
    console.log("Usage: node compose.mjs --base VIDEO.mp4 --frames DIR --out VIDEO.mp4 [--fps 24] [--start-number 0] [--force]");
    process.exit(0);
  }
  if (key === "--force") { args.set(key, "true"); continue; }
  args.set(key, process.argv[++index]);
}
const required = (key) => {
  const value = args.get(key);
  if (!value) throw new Error(`${key} is required`);
  return path.resolve(process.cwd(), value);
};
const basePath = required("--base");
const framesDir = required("--frames");
const outputPath = required("--out");
if (!existsSync(basePath)) throw new Error(`Base video not found: ${basePath}`);
const manifestPath = path.join(framesDir, "render.json");
const render = JSON.parse(await readFile(manifestPath, "utf8"));
if (render.schema !== "eprs.three-atlas-render/v1") throw new Error("Frames directory has no EPRS Three Atlas render manifest");
if (render.startFrame !== 0 || render.frameCount !== Math.ceil(render.scoreDurationSeconds * render.fps)) {
  throw new Error("Composition requires a complete render starting from frame zero; partial smoke renders cannot be composited");
}
const fps = Number(args.get("--fps") || render.fps);
if (!Number.isFinite(fps) || fps < 1 || fps > 60) throw new Error("--fps must be between 1 and 60");
if (fps !== render.fps) throw new Error("Composition --fps must match the PNG sequence frame rate in render.json");
const startNumber = Math.max(0, Math.floor(Number(args.get("--start-number") || render.startFrame || 0)));
if (existsSync(outputPath) && !args.has("--force")) throw new Error(`Output exists; use --force to replace it: ${outputPath}`);

const ffprobe = process.env.FFPROBE_BIN || "ffprobe";
const probe = JSON.parse(execFileSync(ffprobe, [
  "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
  "-of", "json", basePath,
], {encoding: "utf8"}));
const baseDuration = Number(probe.format?.duration);
const baseVideo = probe.streams?.find((stream) => stream.codec_type === "video");
const hasAudio = probe.streams?.some((stream) => stream.codec_type === "audio");
const tolerance = 1.5 / fps + 0.025;
if (!baseVideo || !hasAudio) throw new Error("Base video must contain both a video stream and its original audio stream");
if (baseVideo.width !== render.width || baseVideo.height !== render.height) {
  throw new Error(`Base video is ${baseVideo.width}×${baseVideo.height}; score frames are ${render.width}×${render.height}`);
}
if (!Number.isFinite(baseDuration) || Math.abs(baseDuration - render.durationSeconds) > tolerance) {
  throw new Error(`Base video duration (${baseDuration}s) and Three Atlas sequence (${render.durationSeconds}s) must match within ${tolerance.toFixed(3)}s`);
}
await mkdir(path.dirname(outputPath), {recursive: true});

const ffmpeg = process.env.FFMPEG_BIN || "ffmpeg";
const videoFilter = `[0:v]scale=${render.width}:${render.height}:flags=lanczos[atlas];[1:v][atlas]overlay=0:0:format=auto:shortest=1[video]`;
const ffmpegArgs = [
  "-hide_banner", "-loglevel", "warning", args.has("--force") ? "-y" : "-n",
  "-framerate", String(fps), "-start_number", String(startNumber), "-i", path.join(framesDir, "frame_%05d.png"),
  "-i", basePath, "-filter_complex", videoFilter, "-map", "[video]", "-map", "1:a?",
  "-map_metadata", "1", "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
  "-fps_mode", "cfr", "-r", String(fps), "-c:a", "copy", "-shortest", "-movflags", "+faststart", outputPath,
];
execFileSync(ffmpeg, ffmpegArgs, {stdio: "inherit"});

const sha256 = (file) => new Promise((resolve, reject) => {
  const hash = createHash("sha256");
  const stream = createReadStream(file);
  stream.on("data", (chunk) => hash.update(chunk));
  stream.once("error", reject);
  stream.once("end", () => resolve(hash.digest("hex")));
});
const provenance = {
  schema: "eprs.three-atlas-compose/v1",
  output: path.basename(outputPath),
  baseVideo: path.basename(basePath),
  baseVideoSha256: await sha256(basePath),
  outputSha256: await sha256(outputPath),
  score: render.score,
  scoreSha256: render.scoreSha256,
  controls: render.controls,
  controlsSha256: render.controlsSha256,
  media: render.media || [],
  renderer: render.renderer,
  threeRevision: render.threeRevision,
  fps,
  overlay: "EPRS Three Atlas transparent visual layer; original base-video audio stream copied",
};
await writeFile(`${outputPath}.eprs.json`, JSON.stringify(provenance, null, 2) + "\n");
console.log(`Composited Three Atlas into ${outputPath}; original audio was copied unchanged.`);
