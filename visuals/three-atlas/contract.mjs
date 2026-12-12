export const THREE_ATLAS_SCHEMA = "eprs.visual.three/v1";
export const CONTROL_SCHEMA = "eprs.vgpu-audio-controls/v1";

const AUDIO_ROLES = new Set(["source-recording", "photo-study-only", "none"]);

const fail = (message) => {
  throw new TypeError("Three Atlas: " + message);
};

const isRecord = (value) =>
  value !== null && typeof value === "object" && !Array.isArray(value);

const finitePositive = (value, label) => {
  if (typeof value !== "number" || !Number.isFinite(value) || value <= 0) {
    fail(label + " must be a positive finite number");
  }
};

const finiteNonNegative = (value, label) => {
  if (typeof value !== "number" || !Number.isFinite(value) || value < 0) {
    fail(label + " must be a finite non-negative number");
  }
};

const safeRelativePath = (value) => {
  if (typeof value !== "string" || !value.trim()) return false;
  if (/^(?:[a-z]+:|\/|\\\\)/i.test(value)) return false;
  return !value.split(/[\\/]+/).includes("..");
};

function validateImage(image, chapterId) {
  if (image == null) return;
  if (!isRecord(image)) fail("chapter " + chapterId + " image must be an object");
  if (!safeRelativePath(image.path)) {
    fail("chapter " + chapterId + " image path must stay inside the project");
  }
  for (const field of ["alt", "creator", "license", "sourceUrl", "sha256"]) {
    if (typeof image[field] !== "string" || !image[field].trim()) {
      fail("chapter " + chapterId + " image requires " + field);
    }
  }
  if (!/^https:\/\//i.test(image.sourceUrl)) {
    fail("chapter " + chapterId + " image sourceUrl must use HTTPS");
  }
  if (!/^[a-f0-9]{64}$/i.test(image.sha256)) {
    fail("chapter " + chapterId + " image sha256 must be a 64-character hex digest");
  }
}

export function validateThreeAtlasScore(score) {
  if (!isRecord(score) || score.schema !== "eprs.visual/v1") {
    fail("the host score must use eprs.visual/v1");
  }
  const atlas = score.threeAtlas;
  if (!isRecord(atlas) || atlas.schema !== THREE_ATLAS_SCHEMA) {
    fail("threeAtlas.schema must be " + THREE_ATLAS_SCHEMA);
  }
  const output = atlas.output || {};
  finitePositive(output.width, "output.width");
  finitePositive(output.height, "output.height");
  finitePositive(output.fps, "output.fps");
  finitePositive(output.durationSeconds, "output.durationSeconds");
  if (!Array.isArray(atlas.layers) || atlas.layers.length === 0) {
    fail("layers must be a non-empty array");
  }
  const layerIds = new Set();
  for (const layer of atlas.layers) {
    if (!isRecord(layer) || typeof layer.kind !== "string" || !/^[a-z][a-z0-9-]{1,47}$/.test(layer.kind)) {
      fail("each layer requires a valid kind name");
    }
    if (typeof layer.id !== "string" || !layer.id.trim() || layerIds.has(layer.id)) {
      fail("layer ids must be non-empty and unique");
    }
    layerIds.add(layer.id);
    if (layer.enabled !== undefined && typeof layer.enabled !== "boolean") {
      fail("layer " + layer.id + " enabled must be boolean");
    }
  }
  if (!Array.isArray(atlas.chapters) || atlas.chapters.length === 0) {
    fail("chapters must be a non-empty array");
  }
  if (atlas.chapters.length > 64) fail("chapters is limited to 64 entries");

  const chapterIds = new Set();
  let previousEnd = 0;
  for (const chapter of atlas.chapters) {
    if (!isRecord(chapter)) fail("chapters must contain objects");
    if (typeof chapter.id !== "string" || !chapter.id.trim() || chapterIds.has(chapter.id)) {
      fail("chapter ids must be non-empty and unique");
    }
    chapterIds.add(chapter.id);
    if (typeof chapter.label !== "string" || !chapter.label.trim()) {
      fail("chapter " + chapter.id + " requires a label");
    }
    finiteNonNegative(chapter.startSeconds, "chapter " + chapter.id + " startSeconds");
    if (chapter.startSeconds < previousEnd - 1e-6) {
      fail("chapters must be ordered and may not overlap");
    }
    finitePositive(chapter.durationSeconds, "chapter " + chapter.id + " durationSeconds");
    if (chapter.startSeconds + chapter.durationSeconds > output.durationSeconds + 0.05) {
      fail("chapter " + chapter.id + " extends past output.durationSeconds");
    }
    previousEnd = chapter.startSeconds + chapter.durationSeconds;
    if (!AUDIO_ROLES.has(chapter.audioRole)) {
      fail("chapter " + chapter.id + " audioRole is unsupported");
    }
    if (chapter.audioRole === "source-recording" && !chapter.audioSourceUrl) {
      fail("source-recording chapter " + chapter.id + " requires audioSourceUrl");
    }
    if (chapter.audioSourceUrl && !/^https:\/\//i.test(chapter.audioSourceUrl)) {
      fail("chapter " + chapter.id + " audioSourceUrl must use HTTPS");
    }
    if (chapter.scientificName !== undefined && typeof chapter.scientificName !== "string") {
      fail("chapter " + chapter.id + " scientificName must be a string");
    }
    validateImage(chapter.image, chapter.id);
  }

  if (atlas.finale !== undefined) {
    const finale = atlas.finale;
    if (!isRecord(finale)) fail("finale must be an object");
    finiteNonNegative(finale.startSeconds, "finale.startSeconds");
    if (finale.startSeconds > output.durationSeconds) {
      fail("finale.startSeconds may not exceed output.durationSeconds");
    }
    if (!Array.isArray(finale.chapterIds) || finale.chapterIds.length < 2) {
      fail("finale.chapterIds must identify at least two chapters");
    }
    if (finale.chapterIds.some((id) => !chapterIds.has(id))) {
      fail("finale.chapterIds must refer to declared chapters");
    }
  }

  return atlas;
}

export function resolveAtlasMoment(atlas, seconds) {
  const time = Math.max(0, Number.isFinite(seconds) ? seconds : 0);
  if (atlas.finale && time >= atlas.finale.startSeconds) {
    return {kind: "finale", time, chapter: null, progress: 1};
  }
  // Hold the preceding card through a gap, including any trailing rest.
  const chapter = atlas.chapters.findLast(item => time >= item.startSeconds) ?? atlas.chapters[0];
  const progress = Math.max(
    0,
    Math.min(1, (time - chapter.startSeconds) / chapter.durationSeconds),
  );
  return {kind: "chapter", time, chapter, progress};
}

export function createCredit(chapter, finale = false) {
  if (finale) return "A shared listening portrait · chapter sources remain individually labeled";
  const image = chapter.image;
  const credits = [];
  if (image) credits.push(`${image.creator} · ${image.license} · ${image.sourceUrl}`);
  if (chapter.audioRole === "source-recording") credits.push(`Animal sound · ${chapter.audioSourceCredit || chapter.audioSourceUrl}`);
  if (credits.length) return credits.join(" · ");
  if (chapter.audioRole === "photo-study-only") return "Image study only · no animal sound is attributed to this chapter";
  return "No animal image or sound asset attached";
}
