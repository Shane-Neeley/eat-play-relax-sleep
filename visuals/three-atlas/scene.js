import * as THREE from "three/webgpu";
import {validateThreeAtlasScore, resolveAtlasMoment} from "./contract.mjs";
import {validateControls, sampleControls, chapterMix} from "./signals.mjs";
import {LayerRegistry} from "./layer-registry.mjs";
import {createSignalRibbons} from "./layers/signal-ribbons.js";
import {createPollenDrift} from "./layers/pollen-drift.js";
import {createTidalVeil} from "./layers/tidal-veil.js";
import {MeshBasicNodeMaterial} from "three/webgpu";
import {cos, positionLocal, sin, uniform, vec3} from "three/tsl";

const params = new URLSearchParams(location.search);
const renderMode = params.has("render") && params.get("render") !== "0";
const stage = document.querySelector("#stage");
const canvas = document.querySelector("#atlas");
const rendererName = document.querySelector("#live-status");
const titleNode = document.querySelector("#animal-name");
const latinNode = document.querySelector("#scientific-name");
const creditNode = document.querySelector("#source-credit");
const roleNode = document.querySelector("#audio-role");
const noteNode = document.querySelector("#field-note");
const chapterNumber = document.querySelector("#chapter-number");
const chaptersNode = document.querySelector("#chapter-list");
const timeReadout = document.querySelector("#time-readout");
const seek = document.querySelector("#seek");
const playButton = document.querySelector("#play-toggle");
const liveStatus = document.querySelector("#live-status");

const readJson = async (url) => {
  const response = await fetch(url, {cache: "no-store"});
  if (!response.ok) throw new Error(`Could not load ${url} (${response.status})`);
  return response.json();
};
const asLocalUrl = (path) => new URL(path, document.baseURI).href;
const formatClock = (seconds) => {
  const whole = Math.floor(Math.max(0, seconds));
  return `${String(Math.floor(whole / 60)).padStart(2, "0")}:${String(whole % 60).padStart(2, "0")}`;
};

const defaultScore = "/visuals/three-atlas/examples/animal-atlas.json";
const scoreUrl = asLocalUrl(params.get("score") || defaultScore);
const score = await readJson(scoreUrl);
const atlas = validateThreeAtlasScore(score);
const controlsUrl = params.get("controls") ? asLocalUrl(params.get("controls")) : null;
const controls = controlsUrl ? validateControls(await readJson(controlsUrl)) : null;
if (controls && controls.duration_seconds + 0.05 < atlas.output.durationSeconds) {
  throw new Error("The vGPU controls end before this Three Atlas score");
}

stage.style.setProperty("--accent", atlas.palette?.accent || "#5de5b6");
stage.style.setProperty("--glow", atlas.palette?.glow || "#f2ba69");
stage.dataset.render = renderMode ? "true" : "false";
stage.style.aspectRatio = `${atlas.output.width} / ${atlas.output.height}`;
stage.querySelector(".edition-title").textContent = score.title;
stage.querySelector(".edition-subtitle").textContent = score.subtitle || "An EPRS field atlas";

const scene = new THREE.Scene();
const halfHeight = 5.0625;
const aspect = atlas.output.width / atlas.output.height;
const world = {width: 2 * halfHeight * aspect, height: 2 * halfHeight};
const camera = new THREE.OrthographicCamera(-world.width / 2, world.width / 2, world.height / 2, -world.height / 2, 0.1, 60);
camera.position.set(0, 0, 12);
const renderer = new THREE.WebGPURenderer({
  canvas,
  alpha: true,
  antialias: true,
  powerPreference: "high-performance",
  forceWebGL: params.get("backend") === "webgl2",
});
renderer.setPixelRatio(1);
renderer.setSize(atlas.output.width, atlas.output.height, false);
renderer.setClearColor(0x000000, 0);
renderer.outputColorSpace = THREE.SRGBColorSpace;

const ambient = new THREE.Group();
scene.add(ambient);
const lens = new THREE.Group();
ambient.add(lens);
const lensColors = ["#5de5b6", "#f2ba69", "#80c9d9", "#bfecd8"];
const lensTime = uniform(0);
for (let index = 0; index < 3; index += 1) {
  const points = [];
  for (let step = 0; step <= 360; step += 1) {
    const angle = (step / 360) * Math.PI * 2;
    const radius = 2.72 + index * 0.31 + Math.sin(angle * 3 + index * 0.8) * 0.47 + Math.cos(angle * 5 - index) * 0.18;
    points.push(new THREE.Vector3(Math.cos(angle) * radius, Math.sin(angle) * radius * 0.72, 0));
  }
  const curve = new THREE.CatmullRomCurve3(points, true, "centripetal");
  const geometry = new THREE.TubeGeometry(curve, 540, 0.012 + index * 0.003, 5, true);
  const material = new MeshBasicNodeMaterial({
    color: lensColors[index], transparent: true, opacity: 0.23 + index * 0.035,
    side: THREE.DoubleSide, depthWrite: false,
  });
  material.positionNode = positionLocal.add(vec3(
    sin(positionLocal.y.mul(1.8).add(lensTime.mul(0.3 + index * 0.04))).mul(0.07 + index * 0.02),
    cos(positionLocal.x.mul(1.2).sub(lensTime.mul(0.21))).mul(0.08),
    sin(positionLocal.x.mul(0.7).add(lensTime.mul(0.14))).mul(0.05),
  ));
  const orbit = new THREE.Mesh(geometry, material);
  orbit.rotation.set(0.24 + index * 0.21, -0.28 + index * 0.19, index * 0.24);
  orbit.position.set(-2.35, 0.42, -1.05 - index * 0.35);
  lens.add(orbit);
}
const lensScale = Math.min(1, world.width / 17.2);
lens.scale.setScalar(lensScale);

await renderer.init();
const webgpu = Boolean(renderer.backend?.isWebGPUBackend);

const signalBus = {bass: 0, mids: 0, highs: 0, energy: 0, onset: 0};
const registry = new LayerRegistry()
  .register("tidal-veil", createTidalVeil)
  .register("signal-ribbons", createSignalRibbons)
  .register("pollen-drift", createPollenDrift);
const layerInstances = [];
for (const config of atlas.layers) {
  if (config.enabled === false) continue;
  const layer = registry.create(config, {
    THREE,
    scene,
    camera,
    world,
    signal: (next) => Object.assign(signalBus, next),
    webgpu,
  });
  scene.add(layer.object);
  layerInstances.push(layer);
}

rendererName.textContent = webgpu ? "WebGPU · compute on" : "WebGL2 · TSL fallback";
liveStatus.textContent = `Three.js ${THREE.REVISION} · ${rendererName.textContent}`;

function buildChapterList() {
  chaptersNode.replaceChildren();
  for (const [index, chapter] of atlas.chapters.entries()) {
    const button = document.createElement("button");
    button.className = "chapter-link";
    button.type = "button";
    button.dataset.chapterId = chapter.id;
    button.setAttribute("aria-label", `Seek to ${chapter.label}`);
    const numeral = document.createElement("span");
    numeral.textContent = String(index + 1).padStart(2, "0");
    const label = document.createElement("span");
    label.textContent = chapter.label;
    button.append(numeral, label);
    button.addEventListener("click", () => {
      window.drawFrame(chapter.startSeconds).then(() => {
        seek.value = String(chapter.startSeconds);
        if (!paused) lastClock = performance.now();
      });
    });
    chaptersNode.append(button);
  }
}
buildChapterList();

function createCredit(chapter, finale = false) {
  if (finale) return "A shared listening portrait · chapter sources remain individually labeled";
  const image = chapter.image;
  if (image) return `${image.creator} · ${image.license} · ${image.sourceUrl}`;
  if (chapter.audioRole === "source-recording") return `Animal sound · ${chapter.audioSourceCredit || chapter.audioSourceUrl}`;
  if (chapter.audioRole === "photo-study-only") return "Image study only · no animal sound is attributed to this chapter";
  return "No animal image or sound asset attached";
}

async function updateChapterCard(moment) {
  let chapter = moment.chapter;
  let finale = moment.kind === "finale";
  let chapterIndex = chapter ? atlas.chapters.indexOf(chapter) : 0;
  if (finale) {
    const finaleChapters = atlas.finale.chapterIds.map((id) => atlas.chapters.find((item) => item.id === id)).filter(Boolean);
    chapter = finaleChapters[0] || atlas.chapters[0];
    chapterIndex = atlas.chapters.indexOf(chapter);
    const sourcedVoices = finaleChapters.filter((item) => item.audioRole === "source-recording").length;
    titleNode.textContent = atlas.finale.title || "A shared listening portrait";
    latinNode.textContent = finaleChapters.map((item) => item.scientificName || item.label).join(" · ");
    noteNode.textContent = finaleChapters.map((item) => item.label).join("  /  ");
    roleNode.textContent = sourcedVoices >= 2
      ? `${sourcedVoices} SOURCE RECORDINGS · PER-CHAPTER CREDIT`
      : `${finaleChapters.length} STUDIES · SOUND ROLE SHOWN PER CHAPTER`;
  } else {
    titleNode.textContent = chapter.label;
    latinNode.textContent = chapter.scientificName || "Species study";
    noteNode.textContent = chapter.fieldNote || "A named presence in this listening atlas";
    roleNode.textContent = chapter.audioRole === "source-recording"
      ? "SOURCE RECORDING · ANIMAL SOUND"
      : chapter.audioRole === "photo-study-only"
        ? "PHOTO STUDY · NO ANIMAL AUDIO"
        : "VISUAL STUDY · NO ANIMAL AUDIO ATTACHED";
  }
  chapterNumber.textContent = finale ? "∞" : String(chapterIndex + 1).padStart(2, "0");
  creditNode.textContent = createCredit(chapter, finale);
  if (chapter.image) {
    document.querySelector("#image-label").textContent = chapter.image.alt;
    document.querySelector("#image-credit").textContent = `${chapter.image.creator} · ${chapter.image.license}`;
    const image = document.querySelector("#specimen-image");
    const source = new URL(chapter.image.path, scoreUrl).href;
    image.alt = chapter.image.alt;
    if (image.src !== source) image.src = source;
    document.querySelector("#specimen-plate").hidden = false;
    document.querySelector("#glyph-plate").hidden = true;
    if (!image.complete) await image.decode();
  } else {
    document.querySelector("#specimen-plate").hidden = true;
    document.querySelector("#glyph-plate").hidden = false;
    document.querySelector("#glyph-label").textContent = chapter.imageNote || "Field plate awaiting a rights-cleared asset";
  }
  for (const button of chaptersNode.querySelectorAll("button")) {
    const active = button.dataset.chapterId === chapter.id;
    if (active) button.setAttribute("aria-current", "true");
    else button.removeAttribute("aria-current");
    button.classList.toggle("is-active", active);
  }
  stage.style.setProperty("--species-accent", chapter.accent || atlas.palette?.accent || "#5de5b6");
}

let lastChapterId = null;
let paused = params.has("render") ? true : !window.matchMedia("(prefers-reduced-motion: no-preference)").matches;
let lastClock = performance.now();

async function drawFrame(seconds) {
  const time = Math.max(0, Math.min(atlas.output.durationSeconds, Number(seconds) || 0));
  const signal = controls ? sampleControls(controls, time) : {time, energy: 0.12, onset: 0, bass: 0.12, mids: 0.16, highs: 0.12};
  Object.assign(signalBus, signal);
  const moment = resolveAtlasMoment(atlas, time);
  const currentId = moment.kind === "finale" ? "__finale" : moment.chapter.id;
  const firstCrossfade = moment.kind === "chapter" ? chapterMix(moment.progress) : 1;
  stage.style.setProperty("--chapter-blend", String(firstCrossfade));
  const pulse = Math.max(signal.onset, Math.max(0, signal.energy - 0.42) * 0.55);

  ambient.rotation.z = Math.sin(time * 0.12) * 0.022;
  ambient.position.x = Math.sin(time * 0.07) * 0.07;
  ambient.position.y = Math.sin(time * 0.23) * 0.055;
  lensTime.value = time;
  lens.rotation.z = time * 0.035;
  lens.rotation.y = Math.sin(time * 0.09) * 0.09;
  lens.scale.setScalar(1 + pulse * 0.045);

  for (const layer of layerInstances) {
    layer.update(time, signal, {moment, crossfade: firstCrossfade});
    if (webgpu && layer.computeNode) await renderer.computeAsync(layer.computeNode);
  }
  if (currentId !== lastChapterId || moment.progress === 0) {
    lastChapterId = currentId;
    await updateChapterCard(moment);
  }
  const active = moment.chapter || atlas.chapters.at(-1);
  const palette = active.accent || atlas.palette?.accent || "#5de5b6";
  stage.style.setProperty("--species-accent", palette);
  seek.max = String(atlas.output.durationSeconds);
  seek.value = String(time);
  timeReadout.textContent = `${formatClock(time)} / ${formatClock(atlas.output.durationSeconds)}`;
  await renderer.renderAsync(scene, camera);
}
window.drawFrame = drawFrame;
const rendererInfo = {renderer: webgpu ? "WebGPU" : "WebGL2 fallback", three: THREE.REVISION, chapters: atlas.chapters.length};

if (renderMode) {
  await drawFrame(Number(params.get("at") || 0));
  window.__rendererInfo = rendererInfo;
} else {
  playButton.setAttribute("aria-pressed", String(!paused));
  playButton.textContent = paused ? "Play" : "Pause";
  playButton.addEventListener("click", () => {
    paused = !paused;
    playButton.setAttribute("aria-pressed", String(!paused));
    playButton.textContent = paused ? "Play" : "Pause";
    lastClock = performance.now();
  });
  seek.addEventListener("input", () => { drawFrame(Number(seek.value)); lastClock = performance.now(); });
  window.addEventListener("keydown", (event) => {
    const target = event.target instanceof HTMLElement ? event.target : null;
    if (event.code === "Space" && !target?.closest("button,input,[role=slider]")) {
      event.preventDefault();
      playButton.click();
    }
  });
  await drawFrame(0);
  window.__rendererInfo = rendererInfo;
  const animate = (now) => {
    if (!paused) {
      const elapsed = Math.min(0.12, Math.max(0, (now - lastClock) / 1000));
      const next = Number(seek.value) + elapsed;
      if (next >= atlas.output.durationSeconds) {
        paused = true;
        playButton.textContent = "Play";
        playButton.setAttribute("aria-pressed", "false");
        drawFrame(atlas.output.durationSeconds);
      } else {
        drawFrame(next);
      }
    }
    lastClock = now;
    requestAnimationFrame(animate);
  };
  requestAnimationFrame(animate);
}
