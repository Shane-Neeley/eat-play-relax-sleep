import {CONTROL_SCHEMA} from "./contract.mjs";

const clamp = (value, low = 0, high = 1) => Math.max(low, Math.min(high, value));
const smooth = (a, b, t) => {
  const x = clamp((t - a) / (b - a));
  return x * x * (3 - 2 * x);
};

export function validateControls(controls) {
  if (!controls || controls.schema !== CONTROL_SCHEMA) {
    throw new TypeError("Controls must use " + CONTROL_SCHEMA);
  }
  if (!Number.isFinite(controls.method?.fps) || controls.method.fps <= 0) {
    throw new TypeError("Controls require a positive method.fps");
  }
  if (!Number.isFinite(controls.duration_seconds) || controls.duration_seconds <= 0) {
    throw new TypeError("Controls require a positive duration_seconds");
  }
  if (!Array.isArray(controls.frames) || controls.frames.length === 0) {
    throw new TypeError("Controls require at least one frame");
  }
  let previousIndex = -1;
  let previousTime = -1;
  for (const frame of controls.frames) {
    if (!Number.isInteger(frame.index) || frame.index <= previousIndex) {
      throw new TypeError("Control frame indexes must be increasing integers");
    }
    if (!Number.isFinite(frame.time) || frame.time < 0) {
      throw new TypeError("Control frame times must be finite and non-negative");
    }
    if (frame.time <= previousTime) throw new TypeError("Control frame times must be increasing");
    for (const key of ["energy", "onset", "bass", "mids", "highs"]) {
      if (!Number.isFinite(frame[key])) throw new TypeError("Control frame requires finite " + key);
    }
    previousIndex = frame.index;
    previousTime = frame.time;
  }
  return controls;
}

export function sampleControls(controls, seconds) {
  const time = clamp(Number.isFinite(seconds) ? seconds : 0, 0, controls.duration_seconds);
  let low = 0;
  let high = controls.frames.length - 1;
  while (low < high) {
    const middle = Math.ceil((low + high) / 2);
    if (controls.frames[middle].time <= time) low = middle;
    else high = middle - 1;
  }
  const left = low;
  const a = controls.frames[left];
  const b = controls.frames[Math.min(left + 1, controls.frames.length - 1)];
  const blend = b === a ? 0 : clamp((time - a.time) / Math.max(1e-6, b.time - a.time));
  const output = {};
  for (const key of ["energy", "onset", "bass", "mids", "highs"]) {
    output[key] = clamp(a[key] + (b[key] - a[key]) * blend);
  }
  output.time = time;
  return output;
}

export function chapterMix(progress) {
  return smooth(0.035, 0.2, progress) * (1 - smooth(0.82, 0.99, progress));
}
