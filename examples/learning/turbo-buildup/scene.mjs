// One car, one road, one engine bay. Every part stays once it's bolted on.
// Pipes are laid out flat so you can read them. This is typical turbo hardware,
// not a parts diagram for the 1994 Legacy.
import {person, POSES, blend, cues} from './stage.mjs';
import {toon, inked, trough, chevrons, along} from './toon.mjs';

const {sin, cos, PI, abs, min, max, floor, exp} = Math;
const clamp = v => max(0, min(1, v));
const smooth = v => { const u = clamp(v); return u * u * (3 - 2 * u); };
const RED = 0xe23b34, STEEL = 0xb9c4d6, IRON = 0xb98a6b, DARK = 0x3b4357, ALLOY = 0xd3deec;
const HOT = 0xff7a1f, COLD = 0x2f8fff, WARM = 0xff5a4a;

export function create(T, renderer, plan) {
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFShadowMap;
  const paint = toon(T), page = inked(T, renderer), scene = new T.Scene();
  const glow = (color, opacity = 1) => new T.MeshBasicMaterial({color, side: T.DoubleSide, transparent: opacity < 1, opacity});
  const camera = new T.PerspectiveCamera(24, 1080 / 1920, 1, 900);
  const v3 = (x, y, z = 0) => new T.Vector3(x, y, z);

  // ---- the clock ----
  const begin = plan.beats.reduce((a, b) => [...a, a.at(-1) + b.seconds], [0]);
  const index = Object.fromEntries(plan.beats.map((b, i) => [b.scene, i]));
  const heard = plan.beats.map(cues);
  const at = (name, word, nth = 0) => begin[index[name]] + (word ? heard[index[name]](word, nth) : 0);
  const after = (t, from, d = .3) => smooth((t - from) / d);
  // Drops in, overshoots, settles.
  const land = (t, from) => { const u = (t - from) / .5; return u <= 0 ? 0 : u >= 1 ? 1 : 1 - (1 - u) ** 3 * cos(u * 9); };
  const track = keys => t => {
    let v = keys[0][1];
    for (const [when, value, d = .5] of keys.slice(1)) v += (value - v) * smooth((t - when) / d);
    return v;
  };
  const total = Math.ceil(begin.at(-1) * 30) + 2;
  const integral = f => {
    const sum = [0];
    for (let i = 1; i < total; i++) sum.push(sum[i - 1] + f(i / 30) / 30);
    return t => { const x = max(0, min(total - 1.001, t * 30)), i = floor(x); return sum[i] + (sum[i + 1] - sum[i]) * (x - i); };
  };
  const drive = track([[0, 1], [at('second', 'needs'), .12, .8], [at('turbo'), .7, .5], [at('turbo', 'crams'), 1.5, .6],
    [at('crust', 'park'), 0, .5], [at('runaway', 'floor'), 1, .3], [at('runaway', 'more'), 2.6, 3], [at('runaway', 'pops'), 0, .3],
    [at('wastegate'), 1.4, .6], [at('slam', 'lift'), .5, .4], [at('valve'), 1.2, .5], [at('lag', 'stomp'), .25, .3], [at('lag', 'everything'), 4, .5], [at('home'), 1.5, .8]]);
  const spool = track([[0, 0], [at('turbo', 'wheel'), .5, .8], [at('turbo', 'crams'), 1.2, .8], [at('grind', 'spins'), 2, .5], [at('grind', 'chews'), .5, .5], [at('oil', 'floats'), 2, .5],
    [at('crust', 'park'), 0, 1.4], [at('jacket'), 0, .1], [at('runaway', 'floor'), 1, .6], [at('runaway', 'more'), 4, 3.2], [at('runaway', 'pops'), 0, .4],
    [at('wastegate'), 1.5, .5], [at('wastegate', 'shoves'), 2.6, .5], [at('wastegate', 'skips'), 1.7, .6], [at('slam', 'bounces'), -.8, .15], [at('valve'), 1.3, .5],
    [at('lag'), .8, .4], [at('lag', 'stomp'), .1, .2], [at('lag', 'everything'), 3.4, .4], [at('home'), 1.6, .8]]);
  const miles = integral(t => drive(t) * 34), crank = integral(t => 2 * min(1, drive(t) * 8) + drive(t) * 9), whirl = integral(t => spool(t) * 9);
  const slope = track([[0, 0], [at('second', 'dragging'), .16, .6], [at('turbo'), 0, .4], [at('runaway', 'floor'), .16, .8], [at('wastegate'), 0, .5], [at('lag', 'everything'), .12, .4], [at('home'), .16, .8]]);

  // ---- helpers ----
  const group = (parent, x = 0, y = 0, z = 0) => { const g = new T.Group(); g.position.set(x, y, z); parent.add(g); return g; };
  function put(parent, geometry, color, x = 0, y = 0, z = 0, options) {
    const m = new T.Mesh(geometry, color?.isMaterial ? color : paint(color, options));
    m.position.set(x, y, z);
    m.castShadow = m.receiveShadow = true;
    parent.add(m);
    return m;
  }
  const box = (p, c, x, y, z, w, h, d) => put(p, new T.BoxGeometry(w, h, d), c, x, y, z);
  const ball = (p, c, x, y, z, r) => put(p, new T.SphereGeometry(r, 24, 16), c, x, y, z);
  function rod(p, c, x, y, z, r, length, axis = 'y', r2 = r) {
    const m = put(p, new T.CylinderGeometry(r2, r, length, 28), c, x, y, z);
    if (axis === 'x') m.rotation.z = PI / 2;
    if (axis === 'z') m.rotation.x = PI / 2;
    return m;
  }
  const pipe = (p, points, r, color, options) => put(p, trough(T, points.getPointAt ? points : along(T, points), r, options), color);
  const hose = (p, points, r, color) => put(p, new T.TubeGeometry(along(T, points), 50, r, 12), color);
  function sawn(p, color, x, y, z, big, small, wall = .13) {
    // The far half of a doughnut housing around the shaft, with its cut faces showing.
    const g = group(p, x, y, z);
    for (const [r, c] of [[small + wall, color], [small, 0x5a6275]]) {
      const m = put(g, new T.TorusGeometry(big, r, 18, 40, PI), c);
      m.geometry.rotateX(-PI / 2);
      m.geometry.rotateZ(PI / 2);
    }
    for (const s of [-1, 1]) {
      put(g, new T.RingGeometry(small, small + wall, 32), color, 0, s * big, .02);
    }
    return g;
  }
  let seed = 4;
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  // Cartoon puffs: outlined balls that drift, swell and vanish on a loop.
  function puffs(parent, n, color, size, edge = 0x14131c) {
    const g = new T.SphereGeometry(1, 14, 10), items = [];
    for (let i = 0; i < n; i++) {
      const m = group(parent), a = new T.Mesh(g, glow(color)), b = new T.Mesh(g, new T.MeshBasicMaterial({color: edge, side: T.BackSide}));
      b.scale.setScalar(1.13);
      m.add(b, a);
      m.traverse(o => o.layers.set(1));
      items.push([m, random(), random() - .5, random() - .5]);
    }
    return (on, t, from, to, {spread = 1, rate = 1, grow = 1} = {}) => items.forEach(([m, k, a, b], i) => {
      const u = (t * rate + i / n + k * .1) % 1;
      m.visible = on > .02;
      m.position.set(from[0] + (to[0] - from[0]) * u + a * spread * u * 2, from[1] + (to[1] - from[1]) * u + b * spread * u * 2, from[2] + (to[2] - from[2]) * u);
      m.scale.setScalar(max(.001, on * size * (.5 + k * .6) * (.4 + u * grow) * min(1, (1 - u) * 3)));
    });
  }
  function star(parent, points, inner, colors) {
    const g = group(parent);
    colors.forEach(([color, size], j) => {
      const s = new T.Shape();
      for (let i = 0; i <= points * 2; i++) {
        const r = size * (i % 2 ? inner : 1 + .16 * sin(i * 7)), a = i * PI / points;
        s[i ? 'lineTo' : 'moveTo'](r * cos(a), r * sin(a));
      }
      const m = new T.Mesh(new T.ShapeGeometry(s), glow(color));
      m.position.z = j * .05;
      m.layers.set(1);
      g.add(m);
    });
    return g;
  }

  // ---- sky and road ----
  const sky = document.createElement('canvas');
  sky.width = 4; sky.height = 512;
  const c2 = sky.getContext('2d'), fade = c2.createLinearGradient(0, 0, 0, 512);
  [[0, '#2f86de'], [.55, '#7cc0f4'], [.8, '#d5eefb'], [1, '#eef8fb']].forEach(q => fade.addColorStop(...q));
  c2.fillStyle = fade; c2.fillRect(0, 0, 4, 512);
  scene.background = new T.CanvasTexture(sky);
  scene.background.colorSpace = T.SRGBColorSpace;
  scene.add(new T.HemisphereLight(0xffffff, 0xc3cbe0, 1.32));
  const sun = new T.DirectionalLight(0xfff4e0, 1.75);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, {left: -34, right: 34, top: 34, bottom: -34, far: 160});
  sun.shadow.bias = -.002; sun.shadow.normalBias = .08; sun.shadow.radius = 2;
  scene.add(sun, sun.target);
  const far = group(scene);
  const plain = m => { m.userData.ink = 0; m.castShadow = m.receiveShadow = false; return m; };
  for (let i = 0; i < 26; i++) {
    const a = i / 26 * 2 * PI, g = group(far, 330 * sin(a), 60 + random() * 95, 330 * cos(a));
    for (let j = 0; j < 5; j++) plain(ball(g, glow(0xffffff), 0, (j % 2) * 3, 0, 5 + random() * 5)).position.set((j - 2) * 7 * cos(a), (j % 2) * 3, -(j - 2) * 7 * sin(a));
  }
  for (const a of [PI + .16, 1.97]) {
    const hood = group(far, 300 * sin(a), -8, 300 * cos(a));
    plain(put(hood, new T.ConeGeometry(95, 92, 9), glow(0x86a5cc), 0, 40));
    plain(put(hood, new T.ConeGeometry(42, 41, 9), glow(0xffffff), 0, 66.5));
  }
  for (let i = 0; i < 40; i++) {
    const a = i / 40 * 2 * PI;
    plain(put(far, new T.ConeGeometry(34, 30 + 16 * random(), 5), glow([0x6fae8f, 0x86bf9b, 0x5f9f88][i % 3]), 250 * sin(a), 2, 250 * cos(a)));
  }
  const world = group(scene);
  const lawn = put(world, new T.CircleGeometry(620, 80), 0x7cc46a, 0, -.12);
  lawn.rotation.x = -PI / 2;
  lawn.castShadow = false;
  const road = box(world, 0x6d7487, 0, -.08, -20, 34, .12, 420);
  road.castShadow = false;
  const dashes = [], trees = [];
  for (let i = 0; i < 26; i++) dashes.push(box(world, 0xffd23e, 13.5, 0, 0, .8, .06, 6), box(world, 0xffffff, -14.5, 0, 0, .7, .06, 12));
  for (let i = 0; i < 44; i++) {
    const g = group(world), tall = 13 + random() * 12, green = [0x2f8f5b, 0x3aa468, 0x267d57][i % 3];
    rod(g, 0x8b5a3a, 0, 1.4, 0, .9, 3);
    for (let j = 0; j < 3; j++) put(g, new T.ConeGeometry(5 - j * 1.2, tall * .48, 9), green, 0, 3 + tall * (.2 + j * .24));
    const near = i % 2;
    if (near) { g.clear(); for (let j = 0; j < 3; j++) ball(g, green, j * 2.4 - 2.4, .8, (j % 2) * 2, 1.5 + random()).scale.y = .75; }
    trees.push([g, near ? -24 - random() * 60 : 24 + random() * 46, i * 9]);
  }

  // ---- the car ----
  const car = group(world), shell = group(car), front = group(car), cabin = group(car);
  const side = new T.Shape([[-27.4, 1.6], [-27.7, 6.7], [-24.2, 7], [-6, 6.9], [2.6, 6.1], [2.6, 1.5], [2.3, 1.4], [-16, 1.4], [-22.2, 1.4]].map(q => v3(...q)));
  const slab = (shape, w, color, x, parent = shell) => {
    const m = put(parent, new T.ExtrudeGeometry(shape, {depth: w, bevelEnabled: false}), color);
    m.geometry.rotateY(-PI / 2);
    m.position.x = x;
    return m;
  };
  for (const x of [-5.4, 6.2]) slab(side, .8, RED, x);
  box(shell, RED, 0, 6.6, -25.6, 11, .7, 3.6);
  box(shell, RED, 0, 4, -27.3, 11, 5.2, .5);
  box(shell, DARK, 0, 1.7, -14, 10.8, .4, 26);
  box(shell, 0x4b5470, 0, 4.2, -5.6, 10.8, 5.4, .5);
  const roof = new T.Shape([[-20.8, 10.2], [-19, 10.75], [-12.5, 10.75], [-11, 10.35]].map(q => v3(...q)));
  slab(roof, 9.8, RED, 4.9);
  for (const s of [-1, 1]) {
    const post = (a, b, w = .5) => { const m = rod(shell, RED, 0, 0, 0, w / 2, a.distanceTo(b)); m.position.copy(a).lerp(b, .5); m.quaternion.setFromUnitVectors(v3(0, 1), b.clone().sub(a).normalize()); };
    post(v3(5.5 * s, 6.9, -6.2), v3(4.7 * s, 10.4, -11.2), .55);
    post(v3(5.7 * s, 6.9, -15.2), v3(4.8 * s, 10.6, -15.4), .6);
    post(v3(5.6 * s, 6.95, -21.6), v3(4.75 * s, 10.4, -19.6), .35);
    box(shell, 0x23262f, 5.95 * s, 7.02, -14.8, .5, .16, 17.4);
    post(v3(5.5 * s, 7, -24), v3(4.7 * s, 10.4, -20.4), .8);
    box(shell, 0xffd35a, 5.2 * s, 5.3, -27.62, 1.7, 1, .2);
    box(shell, 0xc5262b, 3.6 * s, 5.3, -27.62, 1.5, 1, .2);
    box(shell, 0x2a2f3d, 6.25 * s, 5.1, -13.4, .06, .4, 1.6);
    box(shell, RED, 6.9 * s, 7.4, -7.6, 1.3, .9, .7);
  }
  // Doors, trim and a little nineties cladding.
  for (const s of [-1, 1]) {
    const x = 6.22 * s;
    box(shell, 0xb9bfcc, x, 2.4, -9.6, .12, 1.3, 12.6);
    for (const z of [-5.2, -14.9, -20.6]) box(shell, 0x8e2320, x, 4.6, z, .06, 4, .12);
    box(shell, 0x8e2320, x, 5.75, -11, .06, .1, 27);
    box(shell, 0xf4efe2, x, 4.3, -10, .05, .5, 4.6);
    for (const z of [0, -19]) rod(shell, 0x23262f, x, 2.35, z, 2.55, .05, 'x');
  }
  const wheels = [];
  for (const z of [-19, 0]) for (const s of [-1, 1]) {
    const g = group(car, 5.95 * s, 2.15, z);
    rod(g, 0x2a2d39, 0, 0, 0, 2.15, 1.5, 'x');
    rod(g, ALLOY, .06 * s, 0, 0, 1.3, 1.55, 'x');
    for (let j = 0; j < 5; j++) { const q = box(g, 0x9aa5b8, .1 * s, 0, 0, 1.56, 2.3, .34); q.rotation.x = j * PI / 5; }
    wheels.push(g);
  }
  // Nose and hood. They fly off when we want to see inside.
  const hood = group(front), nose = group(front);
  const lid = new T.Shape([[-6.2, 6.7], [-6.2, 7.1], [2, 6.45], [5.6, 5.7], [5.7, 5.3]].map(q => v3(...q)));
  slab(lid, 11, RED, 5.5, hood);
  box(nose, RED, 0, 3.4, 5.2, 12.3, 4, .9);
  box(nose, 0x23262f, 0, 4.6, 5.7, 5.4, .95, .1);
  for (let i = 0; i < 3; i++) box(nose, 0x9aa5b8, 0, 4.32 + i * .28, 5.78, 5.2, .07, .06);
  const badge = rod(nose, 0x2f62c4, 0, 4.6, 5.84, .36, .08, 'z'); badge.scale.x = 1.5;
  box(nose, 0x23262f, 0, 3.72, 5.72, 11.9, .22, .12);
  box(nose, 0xb9bfcc, 0, 1.75, 5.5, 12.1, .9, .6);
  box(nose, 0x23262f, 0, 2.5, 5.72, 6.4, .7, .1);
  for (const s of [-1, 1]) rod(nose, 0xfff3b0, 4.4 * s, 2.5, 5.74, .36, .12, 'z');
  for (const s of [-1, 1]) {
    box(nose, 0xfff6cf, 4.3 * s, 4.6, 5.72, 2.9, 1.1, .2);
    box(nose, 0xffa63d, 5.95 * s, 4.6, 5.6, .45, 1.1, .4);
    box(nose, RED, 5.8 * s, 3.7, 3.7, .8, 4.6, 3);
  }
  // Two seats, one driver, one dog who has never been happier.
  for (const s of [-1, 1]) { box(cabin, 0x7a86a8, 2.7 * s, 6, -16, 3.6, 7, 1); box(cabin, 0x7a86a8, 2.7 * s, 9.6, -16, 1.8, 1.2, .8); }
  box(cabin, 0x343b50, 0, 6.6, -8.4, 10.6, 1.2, 3.4);
  const helm = put(cabin, new T.TorusGeometry(1.05, .16, 10, 30), 0x23283a, 2.7, 7.9, -10.4);
  helm.rotation.x = -.35;
  const sam = person(T, {shirt: 0xff8a2b, trousers: 0x35598c, paint});
  cabin.add(sam.root);
  const dog = group(cabin, -2.7, 8, -13.4), snout = group(dog, 0, 1.1, 0);
  ball(dog, 0xc98848, 0, -.4, -.4, 1.05).scale.y = 1.5;
  ball(snout, 0xc98848, 0, 0, 0, .95);
  ball(snout, 0xf6e2c3, 0, -.25, .75, .5);
  ball(snout, 0x23202b, 0, -.02, 1.22, .19);
  const tongue = box(snout, 0xff7f95, .12, -.75, 1, .34, .75, .1);
  for (const s of [-1, 1]) { ball(snout, 0xffffff, .34 * s, .3, .72, .22); ball(snout, 0x1b1a22, .34 * s, .3, .9, .11); }
  const ears = [-1, 1].map(s => { const g = group(snout, .75 * s, .55, 0), m = ball(g, 0x8f5a2c, .35 * s, -.35, 0, .5); m.scale.set(.6, 1.2, .4); return g; });

  // ---- the engine bay, laid flat ----
  const bay = group(car, 0, 0, 3);
  box(bay, 0x59627f, 0, 4.2, -2.6, 11, 5.6, .3);
  // Flat four: two of its pistons punch away from each other.
  box(bay, STEEL, 0, 3.2, -1.15, 6.4, 2.5, 1.5);
  box(bay, 0x7e889d, 0, 3.2, -.38, 2.1, 2.1, .1);
  const pistons = [], rods = [], fires = [];
  for (const s of [-1, 1]) {
    pipe(bay, [[1.05 * s, 3.2, 0], [2 * s, 3.2, 0], [3.35 * s, 3.2, 0]], .78, ALLOY, {steps: 8});
    box(bay, 0xaab4c6, 3.95 * s, 3.2, -.7, 1, 2.5, 1.7);
    box(bay, 0x353b4c, 3.5 * s, 3.2, .17, .12, 1.56, .08);
    rod(bay, 0xf4f4f0, 4.5 * s, 3.2, .1, .13, .7, 'x');
    const g = group(bay, 0, 3.2, 0);
    rod(g, 0xdfe5ee, 0, 0, 0, .72, .8, 'x');
    for (const q of [.16, .3]) rod(g, 0x555d70, q * s, 0, 0, .745, .06, 'x');
    pistons.push(g);
    rods.push(rod(bay, 0x8893a8, 0, 3.2, .5, .15, 1));
    const f = star(bay, 9, .55, [[0xff5a1f, .85], [0xffc21a, .6], [0xffffff, .3]]);
    f.position.set(3.05 * s, 3.2, .85);
    fires.push(f);
  }
  const wheel = group(bay, 0, 3.2, .3);
  rod(wheel, 0x9aa5ba, 0, 0, 0, .85, .3, 'z');
  const pins = [rod(wheel, 0x4a5266, .48, 0, .25, .2, .3, 'z'), rod(wheel, 0x4a5266, -.48, 0, .25, .2, .3, 'z')];
  // Air in from the top, exhaust out the bottom.
  const plenum = [[-2.6, 5.35, 0], [-1.4, 5.35, 0], [0, 5.35, 0], [1.8, 5.35, 0], [2.9, 5.3, 0], [3.7, 4.95, 0], [3.95, 4.3, 0]];
  pipe(bay, plenum, u => .42 - .1 * smooth((u - .7) / .2), ALLOY, {steps: 90});
  pipe(bay, [[-1.7, 5.3, -.25], [-2.9, 5.25, -.2], [-3.7, 4.95, -.1], [-3.95, 4.3, 0]], .32, ALLOY, {steps: 20});
  const exhaustPath = along(T, [[-3.95, 2, 0], [-3.95, 1.3, 0], [-3.2, .95, 0], [0, .95, 0], [3.4, .95, 0], [4.7, 1.0, 0]]);
  pipe(bay, exhaustPath, .4, IRON);
  pipe(bay, [[3.95, 2.1, .02], [3.95, 1.75, .02], [3.95, 1.32, .02]], .34, IRON, {steps: 6});
  // Flanges, so every pipe is bolted to something.
  for (const x of [-3.95, 3.95]) {
    box(bay, 0x8d98b0, x, 4.45, -.1, 1.15, .16, 1);
    box(bay, 0x94694f, x, 1.98, -.1, 1.15, .16, 1);
    for (const q of [-.46, .46]) { rod(bay, DARK, x + q, 4.45, .42, .07, .08, 'z'); rod(bay, DARK, x + q, 1.98, .42, .07, .08, 'z'); }
  }
  const tail = group(bay);
  pipe(tail, [[4.6, 1.0, 0], [5.8, 1.0, 0], [7, 1.0, 0]], .4, IRON, {steps: 10});
  const horn = group(bay);
  pipe(horn, [[-2.5, 5.35, 0], [-3.2, 5.6, 0], [-3.4, 6.3, 0], [-3.4, 7, 0]], u => .42 + .5 * max(0, u - .75) * 4, ALLOY);
  const throttle = rod(bay, 0xffb000, -2.3, 5.35, 0, .4, .09, 'x');

  // The turbo and its plumbing.
  const turbo = group(bay), core = v3(3.3, 6.9);
  const riserPath = along(T, [[4.6, .99, 0], [5.15, 1.25, 0], [5.45, 2.1, 0], [5.45, 4.2, 0], [5.1, 5.1, 0], [4.55, 5.55, 0]]);
  pipe(turbo, riserPath, .42, IRON);
  const downPath = along(T, [[4.9, 6.9, 0], [5.8, 6.9, 0], [6.7, 6.6, 0], [6.95, 5.4, 0], [6.95, 1.5, 0]]);
  pipe(turbo, downPath, .42, IRON);
  sawn(turbo, 0xc4744f, 4.5, 6.9, 0, 1.2, .42);
  sawn(turbo, 0xbfd0e4, 2.15, 6.9, 0, 1.2, .42);
  const inletPath = along(T, [[-.9, 6.9, 0], [.3, 6.9, 0], [1.6, 6.9, 0]]);
  pipe(turbo, inletPath, .5, 0x4a5268, {steps: 12});
  const airbox = group(turbo, -1.5, 6.95, -.2);
  box(airbox, 0x39415a, 0, 0, 0, 1.5, 1.6, 1.4);
  for (let i = 0; i < 5; i++) box(airbox, 0xf2d27a, -.5 + i * .25, 0, .72, .12, 1.2, .08);
  const chargePath = along(T, [[2.15, 8.1, 0], [2.1, 8.8, 0], [1.3, 9.3, 0], [-2.6, 9.3, 0], [-3.5, 8.7, 0], [-3.6, 6.4, 0], [-3.3, 5.6, 0], [-2.5, 5.35, 0]]);
  pipe(turbo, chargePath, .42, ALLOY);
  function fan(x, color, shade, dir) {
    const g = group(turbo, x, 6.9, 0);
    rod(g, color, .1 * dir, 0, 0, dir > 0 ? .5 : .16, .75, 'x', dir > 0 ? .16 : .5);
    // Thin blades that sweep from the shaft out to the rim.
    const blade = new T.PlaneGeometry(1, 1, 8, 6), a = blade.attributes.position;
    for (let i = 0; i < a.count; i++) {
      const u = a.getX(i) + .5, k = a.getY(i) + .5, bend = .75 * (u - .5) * dir + .35 * k, reach = .16 + k * (.5 + .27 * (dir > 0 ? 1 - u : u));
      a.setXYZ(i, (u - .5) * .74, reach * cos(bend), reach * sin(bend));
    }
    blade.computeVertexNormals();
    for (let i = 0; i < 12; i++) put(g, blade, i % 2 ? color : shade).rotation.x = i * PI / 6;
    return g;
  }
  const spin = [fan(4.4, 0xff8f4f, 0xe96a2c, 1), fan(2.25, 0x8fd0ff, 0x4fa3ec, -1)];
  const shaft = rod(turbo, 0xf5f7fb, core.x, 6.9, 0, .13, 1.6, 'x');
  const stripe = box(turbo, 0xe23b34, core.x, 6.9, 0, 1.2, .1, .27);
  const rough = group(turbo), bearing = group(turbo), crust = group(turbo), jacket = group(turbo);
  const halves = [-1, 1].map(s => {
    const g = group(rough);
    box(g, 0x76809a, core.x, 6.9 + .42 * s, -.2, 1.06, .56, 1);
    box(g, 0x8d98b3, core.x, 6.9 + .42 * s, .31, .92, .42, .02);
    for (const x of [-.44, .44]) rod(g, 0x4a5266, core.x + x, 6.9 + .6 * s, .33, .04, .05, 'z');
    return g;
  });
  for (const x of [-.31, .31]) for (const s of [-1, 1]) box(bearing, 0xf0a24a, core.x + x, 6.9 + .285 * s, .05, .32, .11, .7);
  const film = rod(bearing, 0xffcf33, core.x, 6.9, -.02, .23, 1.02, 'x');
  box(bearing, 0xffcf33, core.x, 7.42, .36, .12, .62, .04);
  const drips = puffs(bearing, 8, 0xffcf33, .07);
  hose(bearing, [[3.3, 7.3, -.1], [3.3, 7.8, -.1], [3.35, 9.8, -.4]], .1, 0xe0a020);
  hose(bearing, [[3.3, 6.5, -.15], [3.3, 6.1, -.5], [3.2, 5.5, -1], [3, 4.4, -1.3]], .13, 0xe0a020);
  for (let i = 0; i < 26; i++) { const a = random() * 2 * PI; ball(crust, i % 3 ? 0x2b2623 : 0x4b3a30, core.x - .5 + random(), 6.9 + .24 * sin(a), .24 * cos(a) + .05, .06 + random() * .07); }
  for (const s of [-1, 1]) { box(jacket, 0x2f8fff, core.x - .28, 6.9 + .68 * s, .2, .34, .26, .4); box(jacket, 0x2f8fff, core.x + .28, 6.9 + .68 * s, .2, .34, .26, .4); }
  hose(jacket, [[3, 7.5, .1], [2.95, 8.3, .3], [3.8, 9, .3], [5.9, 9.2, 0], [7.2, 8.8, -1]], .13, 0x2f8fff);
  hose(jacket, [[3.5, 6.3, .1], [3.6, 5.6, .3], [3.1, 5.9, .3], [.9, 5.95, .3]], .13, 0x2f8fff);
  // Wastegate: a side door between the riser and the downpipe.
  const gate = group(bay), flap = group(gate, 5.86, 4.05, .1);
  pipe(gate, [[5.6, 3.6, .02], [6.2, 3.6, .02], [6.9, 3.6, .02]], .36, 0xd8965f, {steps: 6});
  box(flap, 0xffc21a, 0, -.42, .1, .14, .86, .8);
  ball(flap, DARK, 0, .05, .5, .14);
  rod(gate, 0x4f6df5, 4.25, 4.75, .8, .42, .8, 'x');
  const spring = put(gate, new T.TubeGeometry(new class extends T.Curve { getPoint(u) { return v3(u * .95, .17 * cos(u * 38), .17 * sin(u * 38)); } }(), 120, .045, 6), 0xf5f7fb, 4.65, 4.75, .8);
  const push = rod(gate, 0xf5f7fb, 5.35, 4.75, .8, .06, 1.3, 'x');
  hose(gate, [[2.15, 8, .5], [1.35, 7.4, .9], [1.9, 6.05, .9], [3, 5.6, .95], [3.5, 5, .9], [3.85, 4.75, .8]], .08, 0x4f6df5);
  // Intercooler: a radiator for air.
  const cooler = group(bay, -.7, 9.3, .1);
  box(cooler, 0xd9e6f3, 0, 0, -.25, 2.9, 1.7, .9);
  for (let i = 0; i < 9; i++) box(cooler, 0x58a6e8, -1.2 + i * .3, 0, .24, .13, 1.4, .1);
  for (const s of [-1, 1]) box(cooler, 0x9db4cc, 1.5 * s, 0, -.1, .25, 1.9, 1.1);
  // Blow-off valve on the charge pipe.
  const vent = group(bay, -4.05, 7.5, .1), poppet = group(vent);
  rod(vent, 0x8f5cf0, -.35, 0, 0, .42, .8, 'x');
  rod(vent, 0xf5f7fb, -1.05, 0, 0, .34, .6, 'x', .62);
  rod(poppet, 0xffc21a, .1, 0, .1, .34, .14, 'x');
  // The engine that the leaf blower turned out to need.
  const spare = group(car, 0, 11, -15.5);
  box(spare, 0x5d8f57, 0, 1.9, 0, 8, 3.8, 7);
  box(spare, 0x47724a, 0, 4.3, 0, 5.4, 1.2, 5);
  for (let i = 0; i < 4; i++) rod(spare, 0x8893a8, -2.4 + i * 1.6, 5.2, 2.6, .35, 2.4);
  rod(spare, STEEL, 0, 1.9, 3.9, 1.5, .5, 'z');
  for (const x of [-3, 3]) box(spare, 0xf2c230, x, 1.9, 0, .4, 4, 7.2);

  // Dinner.
  const house = group(world, 27, 0, -31);
  box(house, 0xffe3b0, 0, 7, 0, 22, 14, 12);
  const gable = put(house, new T.ConeGeometry(17.5, 9, 4), 0x9a4a3c, 0, 18.4, 0);
  gable.rotation.y = PI / 4; gable.scale.set(1, 1, .72);
  box(house, 0x5a3a2c, 0, 7.6, 6.1, 13, 8.6, .4);
  box(house, 0xffd98a, 0, 7.6, 6.35, 12, 7.6, .1);
  box(house, 0xb9764a, 0, 4.6, 8.2, 11, .6, 3.2);
  box(house, 0x5d9c68, -8.7, 3.6, 6.2, 3, 7, .3);
  const eater = person(T, {shirt: 0xff8a2b, trousers: 0x35598c, paint});
  house.add(eater.root); eater.root.scale.setScalar(5.6);
  rod(house, 0xffffff, -2.4, 5, 8.6, 1.5, .15);
  ball(house, 0xe8a03c, -2.4, 5.3, 8.6, .9).scale.y = .6;
  const beggar = dog.clone(); house.add(beggar); beggar.position.set(2.9, 6.3, 7.4);

  // A cow with somewhere to be.
  const cow = group(world), torso = group(cow, 0, 5, 0), skull = group(torso, 0, 1.6, 4.2);
  const hide = 0xf7f3ea, patch = 0x3a3340;
  ball(torso, hide, 0, 0, 0, 2.2).scale.set(.95, .95, 1.75);
  for (const [x, y, z, k] of [[-1.75, .5, .8, 1], [-1.5, .7, -2, 1.1], [1.6, .4, -.6, 1.2]]) ball(torso, patch, x, y, z, .95 * k).scale.set(.5, .9, 1.1);
  ball(skull, hide, 0, 0, 0, 1.1).scale.set(.85, 1.05, 1);
  ball(skull, 0xf4a9a8, 0, -.5, .85, .75).scale.set(1, .7, .8);
  for (const e of [-1, 1]) {
    ball(skull, 0xffffff, .62 * e, .3, .72, .3); ball(skull, 0x1b1a22, .72 * e, .3, .95, .14);
    ball(skull, patch, 1.15 * e, .55, -.1, .5).scale.set(1, .5, .3);
    put(skull, new T.ConeGeometry(.18, .7, 8), 0xe8d9b0, .5 * e, 1.25, -.1);
  }
  const hoofs = [[-1, 2.4], [1, 2.4], [-1, -2.4], [1, -2.4]].map(([x, z]) => { const g = group(cow, x, 4, z); rod(g, hide, 0, -1.7, 0, .42, 3.4); rod(g, patch, 0, -3.55, 0, .45, .7); return g; });

  // Leaf blower, one careful owner.
  const blower = group(car, -4.6, 9.2, 4.6);
  box(blower, 0xff8a2b, 0, 0, 0, 1.3, 1.1, 1);
  rod(blower, DARK, .9, -.55, 0, .3, 1.7, 'x', .3).rotation.z = -2.12;
  // Pip, the mechanic, lives in here and takes everything personally.
  const pip = person(T, {shirt: 0xf6c945, trousers: 0x3f6fd1, skin: 0xe2a779, hair: 0x5b3423, paint});
  bay.add(pip.root);
  const hat = group(bay);
  put(hat, new T.SphereGeometry(.17, 20, 10, 0, 2 * PI, 0, PI / 2), 0xffc21a);
  rod(hat, 0xffc21a, 0, .01, .03, .215, .03);
  const wrench = group(bay);
  box(wrench, STEEL, 0, .22, 0, .07, .5, .05);
  put(wrench, new T.TorusGeometry(.09, .035, 8, 18, 4.6), STEEL, 0, .52);

  // ---- things that flow ----
  const pushAir = chevrons(T, bay, chargePath, COLD, {count: 11, size: .36, lift: .3});
  const pushHot = chevrons(T, bay, chargePath, WARM, {count: 11, size: .36, lift: .3});
  const hotEnd = chevrons(T, bay, chargePath, WARM, {count: 2, size: .36, lift: .3});
  const breathe = chevrons(T, bay, along(T, plenum), COLD, {count: 6, size: .3, lift: .3});
  const intake = chevrons(T, bay, inletPath, COLD, {count: 3, size: .36, lift: .3});
  const burnt = chevrons(T, bay, exhaustPath, HOT, {count: 7, size: .32, lift: .3});
  const rise = chevrons(T, bay, riserPath, HOT, {count: 6, size: .34, lift: .3});
  const leave = chevrons(T, bay, downPath, HOT, {count: 6, size: .34, lift: .3});
  const skip = chevrons(T, bay, along(T, [[5.3, 3.6, .2], [6.1, 3.6, .2], [7, 3.6, .2]]), 0xffd23e, {count: 3, size: .34, lift: .5});
  const smoke = puffs(bay, 9, 0xb9bfca, .8), soot = puffs(car, 14, 0x6b6f7c, 2.2), sparks = puffs(bay, 16, 0xffe066, .13);
  const heat = puffs(bay, 8, 0xff9a3c, .3), gust = puffs(bay, 10, 0xe6f5ff, .42), steam = puffs(bay, 14, 0xffffff, .75), blast = puffs(car, 9, 0xe6f5ff, .5);
  const flames = puffs(car, 14, 0xff8a1f, 2);
  const boom = star(bay, 13, .55, [[0x14131c, 6.4], [0xff4a1f, 6], [0xffa51a, 4.6], [0xfff0a0, 2.9]]);
  boom.position.set(0, 3.6, 2.4);
  const pow = star(bay, 10, .55, [[0x14131c, 1.45], [0xff4a1f, 1.3], [0xffe066, .85]]);

  // ---- when things happen ----
  const T0 = {
    spare: at('second', 'engine') - .25, gone: at('turbo') - .05, wheel1: at('turbo', 'wheel') - .1, wheel2: at('turbo', 'second') - .1,
    oil: at('oil', 'pump'), crust: at('crust', 'bakes'), jacket: at('jacket', 'wrap'), pop: at('runaway', 'pops'), gate: at('wastegate', 'cut'),
    open: at('wastegate', 'shoves'), knock: at('knock', 'set'), cooler: at('cooler', 'send'), shut: at('slam', 'slams'), punch: at('slam', 'punches'),
    vent: at('valve', 'little'), hiss: at('valve', 'pops'), big: at('lag', 'gigantic'), small: at('lag', 'stomp') - .2, go: at('lag', 'everything'), home: at('home'),
  };
  const boost = track([[0, 0], [at('turbo', 'crams'), .6, .5], [at('crust', 'park'), 0, .5], [at('runaway', 'floor'), .5, .5], [at('runaway', 'more'), 1.6, 3], [T0.pop, 0, .1],
    [at('wastegate'), .7, .6], [T0.open, 1.1, .3], [at('wastegate', 'skips'), .75, .5], [at('valve'), .9, .4], [T0.hiss, .3, .3], [at('lag'), .5, .3], [at('lag', 'stomp'), .05, .2], [T0.go, 1.3, .4], [T0.home, .9, .5]]);

  // ---- camera: [when, aim x y z, distance, turn, tilt, move time] ----
  const machine = 3;
  const shots = [
    [0, 0, 7, -6, 150, 1.02, .1], [at('blower', 'cram') - .2, 0, 6.6, 0, 66, .42, .22, 1.3], [at('blower', 'leaf') - .3, -2.4, 7, 3, 36, -.16, .2, .9],
    [at('second') + .1, 0, 9.5, -6, 78, .5, .16, .8], [at('second', 'dragging') - .3, 0, 8, -11, 150, 1.25, .06, .8],
    [T0.gone, -4, 4, -24, 60, 2.35, .16, 1], [at('turbo', 'nothing') + .1, 4, 5.6, machine, 34, .12, .1, .9], [T0.wheel2 - .4, 2.6, 6.4, machine, 31, -.06, .12, .7],
    [at('turbo', 'engines') - .2, 0, 5.4, machine, 44, .1, .14, .9], [at('turbo', 'thats') - .1, 1.2, 6.2, machine, 36, .05, .12, .5],
    [at('grind') + .1, 3.3, 6.7, machine, 11.5, .1, .08, .9], [at('oil', 'skin') - .4, 3.3, 6.8, machine, 9, -.12, .08, .8], [at('oil', 'thats') - .1, 3.3, 6.3, machine, 15, .06, .1, .5],
    [at('crust', 'park') - .1, 0, 8, -8, 122, .8, .13, .8], [at('crust', 'metal') - .2, 3.4, 6.7, machine, 13, .1, .08, .9], [T0.jacket + .5, 3.4, 6.5, machine, 16, -.12, .1, .7],
    [at('jacket', 'gone') - .3, 24, 9, -24, 74, -.1, .1, .7], [at('jacket', 'thats') - .42, 3.3, 6.4, machine, 16, .06, .1, .4],
    [at('runaway') + .05, 0, 8, -11, 150, 1.1, .08, .7], [at('runaway', 'exhaust') - .3, 1.4, 5.4, machine, 40, .08, .12, .8], [at('runaway', 'until'), 0, 5.2, machine, 48, -.05, .14, 1.4],
    [T0.gate - .3, 5.4, 4.6, machine, 19, -.18, .1, .8], [at('wastegate', 'skips') - .1, 5, 5, machine, 26, .08, .1, .6],
    [at('knock') + .05, -.4, 7.4, machine, 34, .1, .12, .7], [T0.knock - .3, 0, 3.6, machine, 27, 0, .1, .7], [T0.cooler - .1, -.8, 7.8, machine, 29, .12, .1, .8], [at('cooler', 'thats') - .1, -.6, 8, machine, 26, -.05, .1, .5],
    [at('slam') + .05, 1.6, 9, -11, 38, .28, .12, .6], [at('slam', 'throttle') - .3, -2.6, 6, machine, 17, .1, .1, .7], [at('slam', 'bounces') - .3, -.2, 7.4, machine, 32, 0, .1, .7],
    [T0.vent - .1, -4, 7.3, machine, 18, .16, .1, .6], [at('valve', 'thats') + .9, -1.6, 7.6, machine, 34, .1, .13, .8],
    [at('lag') + .1, 2, 6.8, machine, 42, .06, .12, .8], [T0.small, 2.4, 9.2, -11, 34, .25, .1, .7], [at('lag', 'nothing', 1) - .3, 2.2, 9.3, -13.2, 21, -1.02, .07, .35], [T0.go - .05, 0, 8, -9, 158, 1.15, .07, .35],
    [T0.home + .1, 0, 8, -10, 152, 1.2, .08, 1], [at('home', 'shoved') - .3, 0, 6, 0, 52, .3, .16, 1.2], [at('home', 'keeping') - .3, 0, 5.8, machine, 47, .04, .13, .9], [begin.at(-1) - 1.9, 0, 9, -9, 168, .95, .1, 1.7],
  ].map(q => [...q.slice(0, 7), q[7] ?? .7]);
  for (let i = 1; i < shots.length; i++) if (shots[i][0] < shots[i - 1][0]) throw Error('Shot out of order: ' + i);
  function look(t) {
    let q = shots[0].slice(1, 7);
    for (const s of shots.slice(1)) { if (t < s[0]) break; const u = smooth((t - s[0]) / s[7]); q = q.map((v, i) => v + (s[i + 1] - v) * u); }
    let [x, y, z, d, yaw, tilt] = q;
    const wide = clamp((d - 14) / 40), jolt = [[T0.spare + .3, 1.2], [T0.pop, 1.6], [T0.punch, .6], [T0.go, 1], [T0.knock + .25, .35], [T0.knock + .6, .35]].reduce((a, [w, k]) => a + (t > w ? k * exp(-(t - w) * 6) : 0), 0);
    yaw += .05 * sin(t * .5); tilt += .015 * sin(t * .7);
    const shake = jolt * .012 * d;
    // Aim a little low so the subject clears the captions.
    y += d * (.02 * wide - .035 * (1 - wide));
    const aim = v3(x + shake * sin(t * 71), y + shake * sin(t * 93), z);
    camera.position.set(aim.x - d * sin(yaw) * cos(tilt), aim.y + d * sin(tilt), aim.z + d * cos(yaw) * cos(tilt));
    camera.near = max(.5, d * .15); camera.updateProjectionMatrix();
    camera.lookAt(aim);
    return {d, yaw, wide};
  }

  const spot = v3(0, 0), show = (g, u, drop = 5) => { g.visible = u > .001; g.scale.setScalar(max(.001, u)); g.position.y = (g.userData.y ??= g.position.y) + drop * (1 - u); };
  const project = (x, y, z, parent = bay) => { spot.set(x, y, z); parent.localToWorld(spot); spot.project(camera); return [540 + spot.x * 540, 960 - spot.y * 960]; };
  const names = [['turbo', 'TURBOCHARGER', 3.3, 7.6], ['oil', 'JOURNAL\nBEARING', 3.62, 7.2], ['jacket', 'WATER\nJACKET', 3.3, 7.5], ['wastegate', 'WASTEGATE', 5.9, 3.9], ['cooler', 'INTERCOOLER', -.7, 10], ['valve', 'BLOW-OFF\nVALVE', -4.7, 7.9]];

  return function draw(step, p, t) {
    const v = drive(t), roll = miles(t), press = boost(t), view = look(t);
    // The road runs under a car that never leaves its mark.
    world.rotation.x = -slope(t);
    far.position.set(camera.position.x * .0, 0, 0);
    dashes.forEach((m, i) => { m.position.z = 120 - ((floor(i / 2) * 20 + roll) % 520 + 520) % 520; });
    trees.forEach(([g, x, z]) => g.position.set(x, -.2, 130 - ((z + roll) % 396 + 396) % 396));
    wheels.forEach(g => { g.rotation.x = roll / 2.15; });
    sun.position.set(-34, 60, 46); sun.target.position.set(0, 4, -6);
    const sag = after(t, T0.spare + .25, .12) * (1 - after(t, T0.gone, .3));
    car.position.y = .07 * sin(t * 21) * min(1, v) - .75 * sag;
    car.rotation.x = -.05 * after(t, T0.go, .2) * (1 - after(t, T0.go + 1.2, .8)) + .03 * after(t, at('slam', 'lift'), .2) * (1 - after(t, at('slam', 'bounces'), .3));
    car.position.z = 26 * after(t, T0.go, 1.1) * (1 - after(t, T0.home, .8));
    // Closed for the wide road shots, open whenever we're looking in.
    const lookIn = track([[0, 0], [at('blower', 'cram'), 1, .7], [at('second', 'dragging') - .3, 0, .5], [at('turbo', 'nothing'), 1, .5], [at('crust', 'park') - .1, 0, .5], [at('crust', 'metal') - .3, 1, .6],
      [at('jacket', 'gone') - .2, 0, .4], [at('jacket', 'thats') - .5, 1, .3], [at('runaway') + .05, 0, .4], [at('runaway', 'exhaust') - .4, 1, .5], [T0.go - .1, 0, .25], [at('home', 'shoved') - .4, 1, .7], [begin.at(-1) - 1.7, 0, .8]])(t);
    front.visible = lookIn < .98;
    hood.position.set(0, 26 * lookIn ** 2, -4 * lookIn); hood.rotation.x = -.9 * lookIn;
    nose.position.set(0, -.2 * lookIn, 0); nose.position.x = -34 * lookIn ** 2;
    bay.visible = lookIn > .02;

    const out = (1 - after(t, at('blower', 'aim') - .6, .1)) ? 0 : 1 - after(t, T0.spare - .5, .1);
    // ---- engine ----
    const angle = crank(t), dead = after(t, T0.pop, .1) * (1 - after(t, at('wastegate'), .3));
    wheel.rotation.z = angle;
    pistons.forEach((g, i) => {
      const s = i ? 1 : -1, px = .48 * cos(angle) * 1, x = s * (2.15 + abs(0) + .48 * cos(angle)), pinX = s * .48 * cos(angle), pinY = s * .48 * sin(angle);
      const rattle = after(t, T0.knock, .1) * (1 - after(t, at('cooler'), .2)) * .07 * sin(t * 90);
      g.position.set(x + rattle, 3.2 + rattle * .6, 0);
      const a = v3(pinX, 3.2 + pinY, .5), b = v3(x, 3.2, .5), m = rods[i];
      m.position.copy(a).lerp(b, .5); m.scale.y = a.distanceTo(b);
      m.quaternion.setFromUnitVectors(v3(0, 1), b.sub(a).normalize());
      const bang = max(0, cos(angle)) ** 14 * (floor((angle + PI) / (2 * PI)) % 2 === i ? 1 : 0), early = after(t, T0.knock, .1) * (1 - after(t, at('cooler'), .2)) * (sin(t * 26 + i * 2) > .55 ? 1.35 : 0);
      const size = max(v > .02 ? bang * (.75 + press * .4) : 0, early) * (1 - dead);
      fires[i].visible = size > .05; fires[i].scale.setScalar(max(.01, size)); fires[i].rotation.z = floor(t * 14);
    });
    // ---- before the turbo ----
    const has = after(t, T0.wheel1 - .3, .2);
    tail.visible = !has; horn.visible = has < .5;
    const old = t < T0.gone + 8 ? 1 - after(t, T0.gone, .4) : 0;
    show(spare, t < T0.gone + 1 ? min(land(t, T0.spare), 1.2) * (1 - after(t, T0.gone, .35)) : 0, 26);
    blower.visible = !(1 - out);
    blower.position.set(-4.75, 9.1 + .06 * sin(t * 40), 5);
    blast(blower.visible && t > at('blower', 'leaf') ? 1 : 0, t, [-4.1, 8.5, 5.2], [-3.3, 6.8, 4], {rate: 2.6, spread: .5});
    // ---- turbo ----
    show(turbo, land(t, T0.wheel1 - .3), 6);
    const big = after(t, T0.big, .35) * (1 - after(t, T0.small, .3));
    spin.forEach((g, i) => { g.rotation.x = whirl(t) * (1 - .8 * big); g.scale.setScalar(max(.01, (i ? after(t, T0.wheel2, .3) : after(t, T0.wheel1, .3)) * (1 + 1.15 * big))); });
    const wobble = after(t, at('grind', 'rest'), .2) * (1 - after(t, T0.oil, .3)) * .07;
    shaft.scale.set(1, max(.01, after(t, at('turbo', 'shaft') - .1, .3)), 1);
    shaft.position.set(core.x, 6.9 + wobble * sin(t * 83), wobble * cos(t * 67));
    stripe.position.copy(shaft.position); stripe.rotation.x = spin[0].rotation.x; stripe.visible = t > at('turbo', 'shaft') + .1;
    const oiled = land(t, T0.oil), baked = after(t, T0.crust, .8) * (1 - after(t, at('jacket', 'keeps'), .5));
    halves.forEach((g, i) => { g.position.y = (i ? 1 : -1) * .2 * after(t, T0.oil - .1, .4); });
    drips(film.visible ? 1 : 0, t, [3.3, 7.6, .42], [3.3, 7.1, .42], {rate: 1.6, spread: .05});
    bearing.visible = oiled > .01; bearing.position.y = 2.2 * (1 - oiled);
    film.visible = t > T0.oil + .6 && !(t > at('crust', 'stops') && t < at('jacket', 'coolant'));
    film.scale.set(1 + .05 * sin(t * 17), 1, 1 + .05 * sin(t * 17));
    crust.visible = baked > .02; crust.scale.setScalar(1);
    crust.children.forEach((m, i) => m.scale.setScalar(max(.01, clamp(baked * 1.6 - i / 40))));
    const wet = land(t, T0.jacket + .2); jacket.visible = wet > .01; jacket.position.y = 2.6 * (1 - wet);
    sparks(after(t, at('grind', 'metal') - .1, .15) * (1 - after(t, T0.oil, .3)), t, [3.3, 6.8, .4], [2.4 + 2 * sin(t * 9), 4.6, 2.2], {rate: 3, spread: 2.4});
    heat(after(t, at('crust', 'metal'), .3) * (1 - after(t, at('jacket', 'soaking'), .8)), t, [4.5, 7.1, .6], [4.2, 9.4, .8], {rate: .8, spread: .8});
    // ---- wastegate ----
    const cut = land(t, T0.gate + .1), ajar = track([[0, 0], [T0.open, 1, .2], [at('knock'), .55, .4], [T0.shut, 0, .3], [T0.home, .7, .5]])(t);
    show(gate, cut, -5);
    flap.rotation.z = 1.25 * ajar; spring.scale.x = 1 - .45 * ajar; push.position.x = 5.35 + .28 * ajar;
    // ---- intercooler and blow-off valve ----
    show(cooler, land(t, T0.cooler + .15), 6);
    const pshh = [T0.hiss, at('valve', 'thats') + 1.25, at('valve', 'thats') + 1.75].reduce((a, w, i) => max(a, t > w ? exp(-(t - w) * (i ? 5 : 2.2)) : 0), 0);
    show(vent, land(t, T0.vent), 5); poppet.position.x = -.4 * pshh;
    steam(pshh, t, [-5.3, 7.5, .3], [-8.4, 8.3, 1.4], {rate: 1.9, spread: 1.8, grow: 1.7});
    const shut = after(t, T0.shut, .1) * (1 - after(t, at('valve', 'thats') + 2.2, .3));
    throttle.rotation.set(0, 0, PI / 2); throttle.rotation.z = PI / 2 + (1 - shut) * 1.35;
    // ---- flow ----
    const live = v > .02 ? 1 - dead : 0, tf = has * (t > T0.wheel1 ? 1 : 0);
    burnt(t * (.5 + v * .5), live * (.75 + .3 * press));
    rise(t * (.5 + press), live * tf * (.7 + .4 * press));
    leave(t * (.5 + press), live * tf * (.7 + .4 * press));
    skip(t * 1.6, live * ajar * (t > T0.gate ? 1 : 0) * 1.1);
    const flowing = live * (t > T0.wheel2 ? 1 : 0), bounce = after(t, at('slam', 'bounces') - .1, .1) * (1 - after(t, T0.hiss, .1));
    const cooled = after(t, T0.cooler + .5, .4), phase = bounce ? -t * 1.5 : t * (.35 + press * .5);
    const hotAir = after(t, at('knock'), .4) || 0, bend = .46;
    hotEnd(0, 0);
    if (t < at('knock')) { pushAir(phase, flowing * (.7 + press * .35)); pushHot(0, 0); }
    else if (!cooled) { pushAir(0, 0); pushHot(phase, flowing); }
    else { pushHot(0, 0); hotEnd(phase * 2.2, flowing, .02, .21); pushAir(phase, flowing, bend, 1); }
    breathe(t * (.4 + press * .5), live * (1 - shut) * (.6 + press * .5));
    intake(t * (.4 + press * .5), flowing * (bounce ? 0 : 1));
    // ---- disasters ----
    const burst = t > T0.pop ? exp(-(t - T0.pop) * 1.5) * min(1, (t - T0.pop) * 14) : 0;
    boom.visible = burst > .12; boom.scale.setScalar(max(.01, burst * 1.25)); boom.rotation.z = floor(t * 10) * .4;
    smoke(max(dead, after(t, T0.pop, .2) * (1 - after(t, T0.gate, .6))), t, [0, 4, 1.5], [1, 11, 2], {rate: .7, spread: 4, grow: 1.6});
    const hit = t > T0.punch ? exp(-(t - T0.punch) * 3.2) * min(1, (t - T0.punch) * 16) : 0;
    pow.visible = hit > .1; pow.position.set(2.2, 7, 1.6); pow.scale.setScalar(max(.01, hit * 1.3));
    gust(bounce, t, [-2.8, 5.8, .8], [-3.8, 9.8, 1.2], {rate: 2.4, spread: 1.6});
    soot(max(.55 * after(t, at('turbo', 'out'), .2) * (1 - after(t, at('turbo', 'nothing'), .3)), sag * .9, .3 * min(1, v) * (view.wide > .7 ? 1 : 0)), t, [-3.8, 1.5, -28], [-4.2, 3.6 + 4 * sag, -44], {rate: 1.1, spread: 2.5, grow: 1.4});
    flames(max(.4 * after(t, at('turbo', 'scorching'), .2) * (1 - after(t, at('turbo', 'nothing') + .2, .3)), after(t, T0.go, .1) * (1 - after(t, T0.home, .3))), t, [-3.8, 1.6, -28], [-3.8, 2, -46], {rate: 2.6, spread: 1.6});

    // ---- cow ----
    const passing = t > at('second', 'dragging') - .8 && t < T0.gone + .3, zoomed = t > T0.go - .4 && t < T0.home, last = t > at('home') - .1;
    cow.visible = passing || zoomed || last;
    if (passing) cow.position.set(-27, 0, -30 + 15 * (t - at('second', 'dragging') + .8));
    else if (zoomed) cow.position.set(-27, 0, 14 - (miles(t) - miles(T0.go - .4)) * .35);
    else if (last) cow.position.set(-27, 0, 34 - (miles(t) - miles(at('home') - .1)) * .4);
    const stroll = passing ? 1 : 0;
    hoofs.forEach((g, i) => { g.rotation.x = .5 * stroll * sin(t * 9 + (i % 3 ? PI : 0)); });
    torso.position.y = 5 + .2 * stroll * abs(sin(t * 9));
    skull.rotation.set(.1 * sin(t * 2), passing ? 1.1 * after(t, at('second', 'two'), .3) : zoomed ? 1.4 - 2.4 * after(t, T0.go + .3, .4) : 1.2 - 2 * after(t, at('home') + 1.6, 1.2), 0);

    // ---- people ----
    const camera0 = [.05, -.05];
    let s = {...POSES.rest, left: [.13, .72, .32], right: [-.13, .72, .32], look: [0, 0], mouth: .5, brow: .2, tilt: .03 * sin(t * 2)};
    const sit = [2.7, 5.05, -13.6], stand = [-5.6, 6.1, 4.2];
    if (out) s = {...s, ...POSES.rest, left: [.2, .62, .24], right: [.08, .56, .28], turn: .55, look: [.3, .3], mouth: 1, brow: .8, lean: .1};
    s = blend(s, {...s, look: [0, -.9], brow: 1, mouth: -1, raise: .05}, after(t, T0.spare + .1, .15) * (1 - after(t, T0.gone, .3)) * (1 - out));
    s = blend(s, {...s, left: [.2, 1.1, .1], right: [-.2, 1.1, .1], mouth: 1, brow: 1}, after(t, at('turbo', 'crams') + .1, .2) * (1 - after(t, at('grind'), .3)));
    const dinner = t > at('crust', 'park') + .5 && t < at('runaway') - .1;
    s = blend(s, {...s, mouth: 1, brow: -.7, lean: .12}, after(t, at('runaway', 'floor'), .2) * (1 - after(t, at('runaway', 'until'), .3)));
    s = blend(s, {...s, left: [.25, 1, .15], right: [-.25, 1, .15], mouth: -1, brow: 1}, after(t, at('runaway', 'until'), .2) * (1 - after(t, at('wastegate'), .3)));
    s = blend(s, {...s, look: [.7, 0], mouth: .7, tilt: -.12}, after(t, at('slam', 'lift') - .1, .2) * (1 - after(t, T0.shut, .3)));
    const wait = after(t, at('lag', 'stomp'), .15) * (1 - after(t, T0.go, .05));
    s = blend(s, {...s, look: [0, .5], mouth: -.1, brow: -.5, lean: .1}, wait);
    s = blend(s, {...s, look: [.75, -.05], turn: .55, mouth: -.35, brow: -.2, lean: 0, tilt: 0}, wait * after(t, at('lag', 'nothing', 1) - .15, .12));
    s = blend(s, {...s, lean: -.3, look: [0, -.6], mouth: -1, brow: 1, left: [.17, .85, .35], right: [-.17, .85, .35]}, after(t, T0.go, .06) * (1 - after(t, T0.home, .4)));
    sam.root.scale.setScalar(5.1);
    const [sx, sy, sz] = out ? stand : sit;
    sam.pose({...s, x: sx, y: sy + (out ? 0 : .5 * sag), z: sz}, t);
    sam.root.visible = dog.visible = !dinner;
    house.visible = t > at('crust', 'park') - .3 && t < at('runaway') + .2;
    const chew = .5 + .5 * sin(t * 7);
    eater.pose({...POSES.rest, x: -2.4, y: 2.9, z: 7, left: [.08, .5 + .22 * chew, .32], right: [-.18, .45, .3], look: [.2, .5 - .3 * chew], mouth: .8 * chew, brow: .3}, t);
    if (out) blower.position.set(sx + 1.6, sy + 3.2 + .05 * sin(t * 40), sz + 1.5);
    const wind = min(1.3, v) * .8;
    ears.forEach((g, i) => { g.rotation.z = (i ? 1 : -1) * (.2 + wind * (.8 + .35 * sin(t * 19 + i))); });
    snout.rotation.set(-.15 * wind + .1 * wait, .35 * sin(t * .9) - (wait ? .7 * after(t, at('lag', 'nothing', 1), .2) * -1 : 0), .1 * sin(t * 1.3));
    tongue.visible = v > .2; tongue.rotation.x = .3 + .3 * sin(t * 15) * wind;
    helm.rotation.z = .5 * after(t, at('slam', 'corner') - .3, .3) * (1 - after(t, T0.shut, .3));

    // Pip stands near whatever is about to go wrong.
    const post = track3(t);
    let q = {...POSES.rest, look: [.3, -.1], mouth: .3, tilt: .05 * sin(t * 2.2), right: [-.24, .66, .14]};
    const scare = [[T0.pop, 1.6], [T0.punch, 1], [T0.knock, 1.4], [at('grind', 'chews') - .3, 1.4]].reduce((a, [w, d]) => max(a, after(t, w, .1) * (1 - after(t, w + d, .3))), 0);
    const proud = names.reduce((a, [n]) => max(a, after(t, at(n, 'thats'), .15) * (1 - after(t, begin[index[n] + 1], .2))), 0);
    const work = max(...[T0.wheel1, T0.oil, T0.jacket, T0.gate, T0.cooler, T0.vent].map(w => after(t, w, .1) * (1 - after(t, w + 1.5, .2))));
    q = blend(q, {...q, right: [-.2, .72 + .16 * sin(t * 16), .26], look: [.1, .1], brow: -.6, mouth: 0}, work);
    q = blend(q, {...POSES.cheer, look: camera0, turn: q.turn ?? 0}, proud);
    q = blend(q, {...POSES.shrug, left: [.3, .95, .1], right: [-.3, .95, .1], mouth: -1, brow: 1, lean: -.2, look: [.2, -.4]}, scare);
    const flat = after(t, T0.pop + .05, .35) * (1 - after(t, T0.gate - .1, .4));
    pip.root.scale.setScalar(post[4]);
    pip.pose({...q, x: post[0], y: post[1] + .25 * scare * abs(sin(t * 14)) + 2.5 * sin(PI * clamp((t - T0.pop) / .6)), z: post[2] + flat, turn: (post[3] || 0) + flat * 0}, t);
    pip.root.rotation.z = 12.566 * smooth((t - T0.pop) / .6) * (t < T0.gate ? 1 : 0);
    pip.root.updateMatrixWorld(true);
    // Hat and wrench ride along.
    bay.updateMatrixWorld(true);
    const head = pip.root.localToWorld(v3(0, 1.0 + (q.raise || 0) * .3, .02)); bay.worldToLocal(head);
    hat.position.copy(head); hat.scale.setScalar(post[4] * 1.02); hat.rotation.set(0, post[3] || 0, pip.root.rotation.z + .05);
    const hand = pip.hand('right', v3(0, 0)); bay.worldToLocal(hand);
    wrench.position.copy(hand); wrench.scale.setScalar(post[4]); wrench.rotation.z = -.3 + pip.root.rotation.z + work * .5 * sin(t * 16);

    page(scene, camera);
    return names.flatMap(([n, text, x, y]) => {
      const from = at(n, 'thats'), end = begin[index[n] + 1];
      const u = t < from ? 0 : min(1, land(t, from)) * (1 - after(t, end + .25, .18));
      return u > .02 ? [{text, x: 540, y: 330, to: project(x, y, .6), grow: u, size: text.length > 11 && !text.includes('\n') ? 118 : 132}] : [];
    }).concat(names.flatMap((_, i) => {
      // All six, ticked off in the order they saved the car.
      const from = at('home', 'six') + i * .3, u = min(1, land(t, from)) * (1 - after(t, begin.at(-1) - 1.8, .2)), [px, py] = project(...[[1.9, 8.6], [3.3, 6.6], [4.9, 8.5], [5.9, 3.5], [-.7, 9.4], [-4.7, 7.4]][i], .9);
      return u > .02 ? [{text: '✓', x: px, y: py, grow: u, size: 120, color: '#58d66a'}] : [];
    }));
  };

  // Where Pip stands: x y z turn size.
  function track3(t) {
    const keys = [[0, 1.1, 5.75, 1.2, -.6, 1.9], [T0.wheel1 - .5, .6, 4.5, 1.2, .8, 1.9], [at('grind') + .2, 1.75, 5.72, 1.6, .7, .95], [at('crust', 'metal') - .3, 1.8, 5.72, 1.6, .7, .95], [at('runaway', 'exhaust') - .4, .2, 5.8, .9, .3, 1.9],
      [T0.gate - .2, 3.6, 1.9, 1.7, .9, 1.7], [at('knock') + .1, 1.2, 5.75, 1, -.3, 1.8], [T0.cooler - .1, .9, 5.8, 1.2, -.7, 1.8], [at('slam', 'throttle') - .3, -.9, 5.8, 1.1, -.7, 1.7], [T0.vent - .2, -2.4, 5.85, 1.3, -.8, 1.7], [at('lag') + .1, -.2, 5.8, 1.2, .7, 1.9]];
    let q = keys[0].slice(1);
    for (const k of keys.slice(1)) if (t >= k[0]) q = k.slice(1);
    return q;
  }
}
