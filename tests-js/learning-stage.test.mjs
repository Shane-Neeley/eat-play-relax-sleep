import assert from 'node:assert/strict';
import test from 'node:test';
import {cues, follow, framing} from '../visuals/learning-stage.mjs';

const beat = {scene: 'pressure', caption: 'Pressure builds, and the shell can burst.', seconds: 4,
  starts: [.2, .6, 1, 1.2, 1.4, 1.8, 2]};

test('a cue finds the spoken word and refuses one nobody says', () => {
  assert.equal(cues(beat)('burst'), 2);
  assert.throws(() => cues(beat)('steam'), /nobody says "steam"/);
});

test('blocked action lands on the same word in a slower or faster read', () => {
  const at = follow(beat, [['pressure', 0, 1], ['burst', 0, 6]], 7);
  assert.equal(at(0), 0);
  assert.ok(Math.abs(at(.2) - 1) < 1e-9);
  assert.ok(Math.abs(at(2) - 6) < 1e-9);
  assert.equal(at(4), 7);
  let last = -1;
  for (let s = 0; s <= 4; s += 1 / 30) { assert.ok(at(s) > last); last = at(s); }
});

test('a mark can wait for the word to finish', () => {
  const at = follow(beat, [['burst', 0, 6, .5]], 7);
  assert.ok(Math.abs(at(2.5) - 6) < 1e-9);
});

test('marks out of spoken order are an error', () => {
  assert.throws(() => follow(beat, [['burst', 0, 2], ['pressure', 0, 3]], 7), /spoken order/);
});

test('framing holds each shot after its move', () => {
  const shots = [[0, 0, 0, 0, 1], [1, 2, 0, 0, 2, .5]];
  assert.deepEqual(framing(shots, .9), [0, 0, 0, 1]);
  assert.deepEqual(framing(shots, 3), [2, 0, 0, 2]);
});
