import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {fileURLToPath} from "node:url";
import path from "node:path";
import {validateThreeAtlasScore, resolveAtlasMoment, createCredit} from "../contract.mjs";
import {validateControls, sampleControls, chapterMix} from "../signals.mjs";
import {LayerRegistry} from "../layer-registry.mjs";
import {verifyLocalChapterImages} from "../assets.mjs";
import {mkdtemp, mkdir, rm, writeFile} from "node:fs/promises";
import {createHash} from "node:crypto";
import os from "node:os";

const here = path.dirname(fileURLToPath(import.meta.url));
const scoreExample = JSON.parse(await readFile(path.resolve(here, "../examples/animal-atlas.json"), "utf8"));
const controlsExample = JSON.parse(await readFile(path.resolve(here, "../examples/sample-controls.json"), "utf8"));

test("public example score validates and starts at time zero", () => {
  const atlas = validateThreeAtlasScore(scoreExample);
  assert.equal(atlas.chapters.length, 8);
  assert.equal(resolveAtlasMoment(atlas, 0).chapter.id, "manakin");
  assert.equal(resolveAtlasMoment(atlas, 56).kind, "finale");
});

test("chapters reject overlap, out-of-bounds times, and unsafe image references", () => {
  const overlap = structuredClone(scoreExample);
  overlap.threeAtlas.chapters[1].startSeconds = 6;
  assert.throws(() => validateThreeAtlasScore(overlap), /ordered and may not overlap/);

  const outside = structuredClone(scoreExample);
  outside.threeAtlas.chapters[0].startSeconds = 65;
  assert.throws(() => validateThreeAtlasScore(outside), /extends past/);

  const unsafeImage = structuredClone(scoreExample);
  unsafeImage.threeAtlas.chapters[0].image = {path: "../../private.jpg"};
  assert.throws(() => validateThreeAtlasScore(unsafeImage), /stay inside the project/);
});

test("animal images need alt text, rights, attribution, source, and a content digest", () => {
  const score = structuredClone(scoreExample);
  score.threeAtlas.chapters[0].image = {
    path: "assets/field-study.webp",
    alt: "An animal at rest in its habitat",
    creator: "Photographer",
    license: "CC BY 4.0",
    sourceUrl: "https://example.org/observation/1",
    sha256: "a".repeat(64),
  };
  assert.doesNotThrow(() => validateThreeAtlasScore(score));
  delete score.threeAtlas.chapters[0].image.license;
  assert.throws(() => validateThreeAtlasScore(score), /requires license/);
});

test("render verifies image bytes against the score and records source credit", async () => {
  const root = await mkdtemp(path.join(os.tmpdir(), "eprs-atlas-assets-"));
  try {
    const scoreDirectory = path.join(root, "release");
    await mkdir(scoreDirectory);
    const media = Buffer.from("rights-cleared sample image bytes");
    await writeFile(path.join(scoreDirectory, "field.jpg"), media);
    const score = structuredClone(scoreExample);
    const image = {
      path: "field.jpg",
      alt: "Field animal study",
      creator: "Observer",
      license: "CC BY 4.0",
      sourceUrl: "https://example.org/observation/1",
      sha256: createHash("sha256").update(media).digest("hex"),
    };
    score.threeAtlas.chapters[0].image = image;
    const atlas = validateThreeAtlasScore(score);
    const verified = await verifyLocalChapterImages(atlas, scoreDirectory, root);
    assert.equal(verified[0].creator, "Observer");
    assert.equal(verified[0].sha256, image.sha256);

    score.threeAtlas.chapters[0].image.sha256 = "0".repeat(64);
    await assert.rejects(
      () => verifyLocalChapterImages(validateThreeAtlasScore(score), scoreDirectory, root),
      /SHA-256 does not match/,
    );
  } finally {
    await rm(root, {recursive: true, force: true});
  }
});

test("EPRS vGPU controls interpolate bands and keep onset metadata", () => {
  const controls = validateControls(controlsExample);
  const signal = sampleControls(controls, 4);
  assert.equal(signal.time, 4);
  assert.ok(Math.abs(signal.bass - 0.53) < 1e-9);
  assert.ok(Math.abs(signal.energy - 0.42) < 1e-9);
  assert.equal(sampleControls(controls, -2).bass, 0.24);
  assert.equal(sampleControls(controls, 64).highs, 0.21);
});

test("control samples must have ordered time and all audio bands", () => {
  const controls = structuredClone(controlsExample);
  controls.frames[1].time = controls.frames[0].time;
  assert.throws(() => validateControls(controls), /times must be increasing/);
  const missingBand = structuredClone(controlsExample);
  delete missingBand.frames[0].mids;
  assert.throws(() => validateControls(missingBand), /finite mids/);
});

test("crossfade envelope stays bounded and attenuates chapter edges", () => {
  assert.equal(chapterMix(0), 0);
  assert.equal(chapterMix(0.5), 1);
  assert.equal(chapterMix(1), 0);
});

test("layer registry supports future plugin kinds and rejects duplicate names", () => {
  const registry = new LayerRegistry();
  const factory = () => ({object: {}, update() {}});
  registry.register("canopy-scan", factory);
  assert.deepEqual(registry.kinds(), ["canopy-scan"]);
  assert.equal(registry.create({kind: "canopy-scan"}, {}).object.constructor, Object);
  assert.throws(() => registry.register("canopy-scan", factory), /already registered/);
  assert.throws(() => registry.create({kind: "unregistered"}, {}), /No Three Atlas layer factory/);
});

test("a gap holds the previous chapter instead of jumping to the last one", () => {
  const score = structuredClone(scoreExample);
  score.threeAtlas.chapters[0].durationSeconds = 3.5;
  const atlas = validateThreeAtlasScore(score);
  assert.equal(resolveAtlasMoment(atlas, 3.6).chapter.id, "manakin");
  assert.equal(resolveAtlasMoment(atlas, 3.6).progress, 1);
});

test("photo and sound credits coexist", () => {
  const credit = createCredit({
    image: {creator: "Photographer", license: "CC BY", sourceUrl: "https://example.org/photo"},
    audioRole: "source-recording", audioSourceCredit: "Recordist CC BY",
  });
  assert.match(credit, /Photographer/);
  assert.match(credit, /Recordist/);
});

test("preview exposes a bounded asset set", async () => {
  const {previewFiles} = await import("../server.mjs");
  const {files, params} = await previewFiles(
    path.resolve(here, "../examples/animal-atlas.json"),
    path.resolve(here, "../examples/sample-controls.json"),
  );
  assert.equal(files.has(params.get("score")), true);
  assert.equal(files.has(params.get("controls")), true);
  assert.equal(files.has("/visuals/three-atlas/scene.js"), true);
  assert.equal(files.has("/visuals/package.json"), false);
  assert.equal(files.has("/README.md"), false);
});
