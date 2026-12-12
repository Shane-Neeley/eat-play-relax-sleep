import test from "node:test";
import assert from "node:assert/strict";

test("Stop disconnects queued notes, including in kids mode and while starting", async (t) => {
  // No browser or sound device. Track every connection to the mock destination.
  const controls = new Map();
  const element = () => ({
    dataset: {}, classList: {toggle() {}}, append() {}, replaceChildren() {},
    addEventListener(event, callback) { this[event] = callback; },
  });
  globalThis.document = {
    body: element(), createElement: element, querySelectorAll: () => [],
    querySelector(selector) {
      if (!controls.has(selector)) controls.set(selector, element());
      return controls.get(selector);
    },
  };
  const output = new Set();
  const destination = {};
  const param = () => ({setValueAtTime() {}, exponentialRampToValueAtTime() {}});
  let started = 0;
  const node = () => ({
    gain: param(), frequency: param(), start() { started++; }, stop() {},
    connect(target) { if (target === destination) output.add(this); return target; },
    disconnect() { output.delete(this); },
  });
  globalThis.AudioContext = class {
    destination = destination;
    currentTime = 0;
    sampleRate = 48000;
    createGain = node;
    createOscillator = node;
    createBiquadFilter = node;
    createBufferSource = node;
    createBuffer() { return {getChannelData: () => []}; }
    async resume() {}
  };
  t.after(() => { delete globalThis.document; delete globalThis.AudioContext; });
  await import("../studio/app.mjs");
  const play = controls.get("#play");
  t.after(() => { if (play.textContent === "Stop") return play.click(); });
  assert.equal(started, 0);
  const pending = play.click();
  await play.click();
  await pending;
  assert.equal(started, 0);
  assert.equal(output.size, 0);
  let earlier;
  for (const kids of [false, true]) {
    if (kids) controls.get("#mode-toggle").click();
    const before = started;
    await play.click();
    assert.ok(started > before);
    assert.equal(output.size, 1);
    const [current] = output;
    assert.notEqual(current, earlier);
    earlier = current;
    await play.click();
    assert.equal(output.size, 0);
    assert.equal(play.textContent, "Play loop");
  }
});
