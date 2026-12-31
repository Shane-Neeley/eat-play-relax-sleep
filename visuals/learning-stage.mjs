// A small posable person and a shot list for learning videos. In a scene module:
//
//   import {person, POSES, blend, doubleTake, framing, cues} from './stage.mjs';
//   const sam = person(T, {shirt: 0xff6530});
//   land.add(sam.root);
//   // each frame, with an absolute clock so every render matches:
//   sam.pose({...POSES.shrug, x: 2, look: [0, -.4]}, seconds);
//
// One unit tall with feet at the origin, facing +z. Scale root to fit the set.
// Hand and foot targets are in the person's own units. Out-of-reach hands stop
// at arm's length. To hold a prop, pass sam.reach(prop, x, y, z).

export const POSES = {
  rest: {left: [.21, .38, .04], right: [-.21, .38, .04]},
  shrug: {left: [.33, .64, .13], right: [-.33, .64, .13], raise: .045, brow: .7, mouth: 0},
  cheer: {left: [.27, 1.08, .03], right: [-.27, 1.08, .03], brow: 1, mouth: 1},
  think: {left: [.05, .73, .2], right: [-.03, .5, .19], brow: -.4, mouth: 0},
  slump: {left: [.17, .31, .1], right: [-.17, .31, .1], lean: .16, look: [0, .3], brow: -.6, mouth: -.6},
};

const DEFAULT = {x: 0, y: 0, z: 0, turn: 0, lean: 0, tilt: 0, squat: 0, raise: 0,
  look: [0, 0], brow: 0, mouth: .25, ...POSES.rest,
  leftFoot: [.09, 0, .02], rightFoot: [-.09, 0, .02]};

// Move between two poses. Missing values fall back to the neutral pose.
export function blend(a, b, amount) {
  const f = Math.max(0, Math.min(1, amount));
  const mix = (p, q) => Array.isArray(p) ? p.map((v, i) => mix(v, q[i])) : p + (q - p) * f;
  return Object.fromEntries(Object.keys(DEFAULT).map(k => [k, mix(a[k] ?? DEFAULT[k], b[k] ?? DEFAULT[k])]));
}

// Look away, start to return, then snap back. Returns 0 (away) to 1 (staring).
export function doubleTake(seconds, at) {
  const s = seconds - at;
  if (s < 0) return 0;
  if (s < .28) return .3 * s / .28;
  if (s < .5) return .3 - .3 * (s - .28) / .22;
  return Math.min(1, (s - .5) / .1);
}

// Look up when the narrator says a word in this beat, so a new take moves the
// action with it. Throws when a rewrite drops the word a gesture depends on.
export function cues(beat) {
  const plain = w => w.toLowerCase().replace(/[^a-z0-9]/g, '');
  const words = beat.caption.split(/\s+/).map(plain);
  return (word, nth = 0) => {
    const i = words.flatMap((w, j) => w === plain(word) ? [j] : [])[nth];
    if (i === undefined) throw Error(`${beat.scene}: nobody says "${word}" (${nth})`);
    return beat.starts ? beat.starts[i] : beat.seconds * i / words.length;
  };
}

// Follow a shot list. Each shot is [seconds, x, y, z, zoom, move = .4], sorted by
// time, and eases in from wherever the camera was. Same clock, same frame.
// Action timed to one read, replayed at the pace of another. Marks are
// [word, nth, authored second, wait]. Wait is seconds after the word starts,
// so a bang can land once the line is out of its way. Returns film seconds -> authored seconds.
export function follow(beat, marks, authored) {
  const said = cues(beat);
  const knots = [[0, 0], ...marks.map(([word, nth, at, wait = 0]) => [said(word, nth) + wait, at]), [beat.seconds, authored]];
  if (knots.some((k, i) => i && (k[0] <= knots[i - 1][0] || k[1] <= knots[i - 1][1])))
    throw new Error(`Marks must be in spoken order: ${beat.scene}`);
  return seconds => {
    const i = Math.max(1, knots.findIndex(k => k[0] >= seconds)), [a, b] = [knots[i - 1], knots[i]];
    return seconds >= beat.seconds ? authored : a[1] + (b[1] - a[1]) * (seconds - a[0]) / (b[0] - a[0]);
  };
}

export function framing(shots, seconds) {
  let now = shots[0].slice(1, 5);
  for (const [at, x, y, z, zoom, move = .4] of shots.slice(1)) {
    const u = Math.max(0, Math.min(1, (seconds - at) / move)), f = u * u * (3 - 2 * u);
    now = [x, y, z, zoom].map((v, i) => now[i] + (v - now[i]) * f);
  }
  return now;
}

export function person(T, {shirt = 0xff6530, trousers = 0x2b4468, skin = 0xb97950,
  hair = 0x2a1a16, shoes = 0xfff3d7, paint = null} = {}) {
  const root = new T.Group(), hips = new T.Group(), chest = new T.Group(), head = new T.Group();
  const cloth = paint || (color => new T.MeshStandardMaterial({color, roughness: .8}));
  const mats = {shirt: cloth(shirt), trousers: cloth(trousers), skin: cloth(skin), hair: cloth(hair),
    shoes: cloth(shoes), white: new T.MeshBasicMaterial({color: 0xffffff}), ink: new T.MeshBasicMaterial({color: 0x1b1a22})};
  const ball = new T.SphereGeometry(1, 20, 14), stick = new T.CylinderGeometry(1, 1, 1, 12), cube = new T.BoxGeometry();
  function part(parent, geo, mat, [x, y, z], [w, h, d]) {
    const m = new T.Mesh(geo, mats[mat]);
    m.position.set(x, y, z);
    m.scale.set(w, h, d);
    parent.add(m);
    return m;
  }
  root.add(hips);
  hips.add(chest);
  chest.add(head);
  part(hips, ball, 'trousers', [0, 0, 0], [.112, .085, .085]);
  part(chest, ball, 'shirt', [0, .16, 0], [.128, .19, .095]);
  part(chest, stick, 'skin', [0, .335, 0], [.038, .07, .038]);
  head.position.y = .47;
  part(head, ball, 'skin', [0, 0, 0], [.135, .15, .135]);
  part(head, ball, 'hair', [0, .042, -.026], [.143, .13, .135]);
  part(head, ball, 'skin', [0, -.01, .137], [.02, .024, .024]);
  for (const s of [-1, 1]) part(head, ball, 'skin', [s * .135, -.01, 0], [.021, .034, .026]);
  const eyes = [-1, 1].map(s => {
    const eye = new T.Group();
    eye.position.set(s * .053, .022, .112);
    head.add(eye);
    part(eye, ball, 'white', [0, 0, 0], [.034, .04, .02]);
    const pupil = part(eye, ball, 'ink', [0, 0, .017], [.015, .019, .008]);
    const brow = part(head, cube, 'hair', [s * .055, .084, .132], [.056, .013, .016]);
    return {s, eye, pupil, brow};
  });
  // The mouth bends between a frown, a flat line and a smile.
  const lips = [-1, 0, 1].map(i => part(head, cube, 'ink', [i * .024, -.068, .125], [.027, .01, .012]));

  const up = new T.Vector3(0, 1, 0);
  function bone(mesh, a, b) {
    const axis = b.clone().sub(a);
    mesh.position.lerpVectors(a, b, .5);
    mesh.scale.y = Math.max(axis.length(), 1e-4);
    mesh.quaternion.setFromUnitVectors(up, axis.normalize());
  }
  // Two equal bones meeting at a joint that bends toward the hint.
  function limb(mat, end, width, length, endScale) {
    const [upper, lower] = [mat, end === 'skin' ? 'skin' : mat].map(m => part(root, stick, m, [0, 0, 0], [width, 1, width]));
    const joint = part(root, ball, mat, [0, 0, 0], [width * 1.04, width * 1.04, width * 1.04]);
    const tip = part(root, ball, end, [0, 0, 0], endScale);
    const place = (from, target, hint) => {
      const to = target.clone().sub(from);
      const d = Math.min(Math.max(to.length(), 1e-4), length * .995);
      to.normalize();
      const bend = hint.clone().addScaledVector(to, -hint.dot(to));
      if (bend.lengthSq() < 1e-6) bend.set(to.y, -to.x, 0.01);
      bend.normalize();
      const elbow = from.clone().addScaledVector(to, d / 2).addScaledVector(bend, Math.sqrt(length * length - d * d) / 2);
      const hand = from.clone().addScaledVector(to, d);
      bone(upper, from, elbow);
      bone(lower, elbow, hand);
      joint.position.copy(elbow);
      tip.position.copy(hand);
    };
    return Object.assign(place, {tip});
  }
  const arms = [1, -1].map(s => [s, limb('shirt', 'skin', .031, .39, [.042, .042, .042])]);
  const legs = [1, -1].map(s => [s, limb('trousers', 'shoes', .043, .43, [.05, .036, .085])]);

  function pose(values, seconds = 0) {
    const v = {...DEFAULT, ...values};
    root.position.set(v.x, v.y, v.z);
    root.rotation.y = v.turn;
    hips.position.set(0, .42 - v.squat * .2, -v.squat * .06);
    chest.rotation.set(v.lean + v.squat * .35, 0, v.tilt);
    chest.position.y = .03;
    head.rotation.set(v.look[1] * .7, v.look[0] * .7, 0, 'YXZ');
    head.position.y = .47 - v.raise * .5;
    const blink = (seconds + 1.9) % 3.7 < .12 ? .12 : 1;
    for (const {s, eye, pupil, brow} of eyes) {
      eye.scale.y = blink;
      pupil.position.x = .015 * Math.max(-1, Math.min(1, v.look[0]));
      pupil.position.y = -.017 * Math.max(-1, Math.min(1, v.look[1]));
      brow.position.y = .084 + .026 * Math.max(0, v.brow);
      brow.rotation.z = s * .5 * Math.min(0, v.brow) * -1;
    }
    lips.forEach((m, i) => {
      m.position.y = -.068 + (i === 1 ? -.5 : .5) * .022 * v.mouth;
      m.rotation.z = (i - 1) * .75 * v.mouth;
    });
    root.updateMatrixWorld(true);
    const local = (group, x, y, z) => root.worldToLocal(group.localToWorld(new T.Vector3(x, y, z)));
    for (const [s, arm] of arms) {
      arm(local(chest, s * .118, .275 + v.raise, 0), new T.Vector3(...(s > 0 ? v.left : v.right)), new T.Vector3(s * .7, -.6, -.5));
    }
    for (const [s, leg] of legs) {
      const f = s > 0 ? v.leftFoot : v.rightFoot;
      leg(hips.position.clone().add(new T.Vector3(s * .06, 0, 0)), new T.Vector3(f[0], f[1] + .036, f[2]), new T.Vector3(s * .15, 0, 1));
    }
  }
  // Where a point on a prop sits in this person's units. Pose the body first.
  function reach(object, x = 0, y = 0, z = 0) {
    object.updateWorldMatrix(true, false);
    root.updateWorldMatrix(true, false);
    return root.worldToLocal(object.localToWorld(new T.Vector3(x, y, z))).toArray();
  }
  // Where a hand ended up in the world, to tie a string to it. Pose first.
  function hand(side, target = new T.Vector3()) {
    root.updateWorldMatrix(true, true);
    return arms[side === 'left' ? 0 : 1][1].tip.getWorldPosition(target);
  }
  pose({});
  return {root, pose, reach, hand};
}
