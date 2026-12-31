// One house, sawn open from the roof to a milk tank forty feet down. Every
// machine stays once it's built. Sizes are for reading, not for ordering parts.
// An unofficial parody. The mouse, the house and the escalation are our own.
import {person, POSES, blend, cues} from './stage.mjs';
import {toon, inked, trough, chevrons, along} from './toon.mjs';

const {sin, cos, PI, abs, min, max, floor, exp} = Math;
const clamp = v => max(0, min(1, v));
const smooth = v => { const u = clamp(v); return u * u * (3 - 2 * u); };
const STEEL = 0xb9c4d6, ALLOY = 0xd3deec, DARK = 0x3b4357, MILK = 0xffffff, WOOD = 0xb9764a, BRASS = 0xf0b13c;
const HOT = 0xff7a1f, COLD = 0x2f8fff, CRUMB = 0xc98848;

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
  const between = (t, a, b, d = .3) => after(t, a, d) * (1 - after(t, b, d));
  const land = (t, from) => { const u = (t - from) / .5; return u <= 0 ? 0 : u >= 1 ? 1 : 1 - (1 - u) ** 3 * cos(u * 9); };
  const track = keys => t => {
    let v = keys[0][1];
    for (const [when, value, d = .5] of keys.slice(1)) v += (value - v) * smooth((t - when) / d);
    return v;
  };
  const END = begin.at(-1);
  const T0 = {
    straw: at('cookie', 'very') - .1, suck: at('straw', 'gets'), stuck: at('straw', 'runs'), jet: at('straw', 'suck') - .1,
    pump: at('pump', 'put'), shove: at('pump', 'shove'), snap: at('hammer', 'snaps'), slam: at('hammer', 'slams'),
    arrest: at('arrestor', 'give'), hit: at('arrestor', 'trapped'), lumps: at('warm', 'thursday'), plates: at('chill', 'run'), ice: at('chill', 'ice'),
    crumbs: at('crumbs', 'cookies', 1) - .2, vac: at('crumbs', 'vacuum') - .3, clog: at('crumbs', 'clog'),
    cone: at('cyclone', 'spin'), haze: at('dust', 'finest'), spark: at('dust', 'spark'), boom: at('dust', 'spark') + .38,
    wall: at('vent', 'build'), blast: at('vent', 'blast') + .25, dark: at('steam', 'lights'), plant: at('steam', 'power') - .15, swell: at('steam', 'wants', 0),
    lid: at('valve', 'hold'), pop: at('valve', 'pops'), oven: at('heat', 'pipe'), smell: at('again', 'warm'), give: at('again', 'give') - .1,
  };
  const flow = track([[0, 0], [T0.shove, 1, .4], [T0.snap, 0, .06], [T0.arrest, 0, .1], [T0.arrest + .8, 1, .3], [T0.hit, 0, .06], [T0.hit + 1, 1, .4], [T0.dark, 0, .2], [at('steam', 'plant') + .6, .5, .4], [T0.swell, 1, .4]]);
  const total = Math.ceil(END * 30) + 2, summed = [0];
  for (let i = 1; i < total; i++) summed.push(summed[i - 1] + flow(i / 30) / 30);
  const pumped = t => { const x = max(0, min(total - 1.001, t * 30)), i = floor(x); return summed[i] + (summed[i + 1] - summed[i]) * (x - i); };

  // ---- helpers ----
  const group = (parent, x = 0, y = 0, z = 0) => { const g = new T.Group(); g.position.set(x, y, z); parent.add(g); return g; };
  function put(parent, geometry, color, x = 0, y = 0, z = 0) {
    const m = new T.Mesh(geometry, color?.isMaterial ? color : paint(color));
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
  const curve = (points, tension = .5) => along(T, points, tension);
  const pipe = (p, path, r, color, options) => put(p, trough(T, path.getPointAt ? path : curve(path), r, options), color);
  const hose = (p, points, r, color) => put(p, new T.TubeGeometry(curve(points), 50, r, 12), color);
  const plain = m => { m.userData.ink = 0; m.castShadow = m.receiveShadow = false; return m; };
  let seed = 11;
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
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
      const u = ((t * rate + i / n + k * .1) % 1 + 1) % 1;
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
      m.position.z = j * .05; m.layers.set(1);
      g.add(m);
    });
    return g;
  }
  // A small canvas you can rewrite, for signs.
  function sign(parent, w, h, x, y, z, draw, back = '#fff7e0') {
    const c = document.createElement('canvas');
    c.width = 512; c.height = Math.round(512 * h / w);
    const g = c.getContext('2d'), map = new T.CanvasTexture(c);
    map.colorSpace = T.SRGBColorSpace;
    let last;
    const m = put(parent, new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({map}), x, y, z);
    box(parent, DARK, x, y, z - .08, w + .2, h + .2, .1);
    return value => {
      if (value === last) return;
      last = value;
      g.fillStyle = back; g.fillRect(0, 0, c.width, c.height);
      g.textAlign = 'center'; g.textBaseline = 'middle';
      draw(g, value, c.width, c.height);
      map.needsUpdate = true;
    };
  }

  // ---- sky: dusk, night, dawn ----
  const canvas = document.createElement('canvas');
  canvas.width = 4; canvas.height = 512;
  const paper = canvas.getContext('2d');
  scene.background = new T.CanvasTexture(canvas);
  scene.background.colorSpace = T.SRGBColorSpace;
  const moods = [['#5566c9', '#f7a184', '#ffd9a0'], ['#141a4a', '#2c3b86', '#5b6fc0'], ['#5aa6ea', '#ffc7a8', '#fff0cf']].map(m => m.map(c => new T.Color(c)));
  function paintSky(k) {
    const i = min(1, floor(k)), f = k - i, grad = paper.createLinearGradient(0, 0, 0, 512);
    [0, .62, .95].forEach((stop, j) => grad.addColorStop(stop, '#' + moods[i][j].clone().lerp(moods[i + 1][j], f).getHexString()));
    paper.fillStyle = grad; paper.fillRect(0, 0, 4, 512);
    scene.background.needsUpdate = true;
  }
  scene.add(new T.HemisphereLight(0xffffff, 0xc3cbe0, 1.42));
  const sun = new T.DirectionalLight(0xfff0d8, 1.6);
  sun.castShadow = true;
  sun.shadow.mapSize.set(3072, 3072);
  Object.assign(sun.shadow.camera, {left: -34, right: 34, top: 42, bottom: -42, far: 190});
  sun.shadow.bias = -.002; sun.shadow.normalBias = .08; sun.shadow.radius = 2;
  scene.add(sun, sun.target);
  const moon = plain(ball(scene, glow(0xfff6d6), 26, 52, -150, 7));
  const stars = [];
  for (let i = 0; i < 60; i++) { const m = plain(put(scene, new T.CircleGeometry(.35 + random() * .4, 6), glow(0xffffff), random() * 150 - 75, 14 + random() * 80, -170)); m.castShadow = false; stars.push([m, random() * 6]); }
  const clouds = [];
  for (let i = 0; i < 6; i++) {
    const g = group(scene, -60 + i * 26, 30 + random() * 26, -120);
    for (let j = 0; j < 5; j++) plain(ball(g, glow(0xf3efff), (j - 2) * 3, (j % 2) * 1.4, 0, 2 + random() * 1.8));
    clouds.push(g);
  }
  for (let i = 0; i < 9; i++) plain(put(scene, new T.SphereGeometry(22 + random() * 10, 20, 12), glow([0x5c8f86, 0x4d7d7c, 0x6b9d8c][i % 3]), -88 + i * 22, -13, -100 - (i % 2) * 14));

  // ---- the ground, cut like cake ----
  const PX = -2.2, PZ = -1.6, SURFACE = -40;
  const world = group(scene);
  // Blocks around the openings. One ink number per layer hides the joins.
  const strata = [[0, -3, 0x8a5a3a], [-3, -14, 0xa56b42], [-14, -27, 0xb98253], [-27, -36, 0x93705c], [-36, -70, 0x77695f]];
  const rooms = [[-10.4, 10.4, -11.3, 0], [-7.5, 3.5, -49.8, -37], [-3.3, -1.1, -37, -11.3]];
  strata.forEach(([top, low, color], i) => {
    const cuts = [...new Set([top, low, ...rooms.flatMap(q => [q[2], q[3]])])].filter(y => y <= top && y >= low).sort((a, b) => b - a);
    for (let j = 1; j < cuts.length; j++) {
      const mid = (cuts[j - 1] + cuts[j]) / 2, room = rooms.find(q => mid > q[2] && mid < q[3]);
      for (const [x1, x2] of room ? [[-80, room[0]], [room[1], 80]] : [[-80, 80]]) {
        const m = box(world, color, (x1 + x2) / 2, mid, -4.6, x2 - x1, cuts[j - 1] - cuts[j], 9);
        m.userData.ink = 9000 + i; m.castShadow = false;
      }
    }
  });
  for (const [x, z, w, d] of [[-45.3, -4.6, 69.4, 9.2], [45.3, -4.6, 69.4, 9.2], [0, -70, 160, 121]]) { const m = box(world, 0x6fbf67, x, .02, z, w, .3, d); m.userData.ink = 9100; m.castShadow = false; }
  box(world, 0x5d4a44, PX, -24, -5, 2.4, 27, .3);
  box(world, 0x4f3d38, 0, -43, -9.2, 14, 16, .3);
  for (let i = 0; i < 80; i++) {
    const x = random() * 44 - 22, y = -3.5 - random() * 52;
    if ((x > -11 && x < 11 && y > -12.4) || (x > -9 && x < 5 && y < -36) || (x > -4.2 && x < -.2)) continue;
    const m = ball(world, [0xcaa98a, 0x6d5a50, 0xddc7a8][i % 3], x, y, .02, .22 + random() * .5); m.scale.z = .3; m.scale.y = .7;
  }
  // Something was already down here.
  const bones = group(world, 9.2, -24, .12);
  bones.rotation.z = -.35;
  for (let i = 0; i < 7; i++) { const r = put(bones, new T.TorusGeometry(1.25 - abs(i - 3) * .16, .13, 8, 20, PI), 0xf5ecd8, i * .62 - 1.8, 0, 0); r.rotation.z = PI; r.rotation.y = .5; r.position.y = -.05; }
  rod(bones, 0xf5ecd8, 0, .05, 0, .16, 6, 'x');
  const jaw = ball(bones, 0xf5ecd8, 3.9, .3, 0, .95); jaw.scale.set(1.35, .8, .4);
  ball(bones, DARK, 4.05, .5, .4, .2); box(bones, DARK, 4.5, -.02, .36, .9, .07, .05);
  const worms = [[-14, -6], [13.5, -13], [-12, -20]].map(([x, y]) => { const g = group(world, x, y, .1); for (let i = 0; i < 5; i++) ball(g, 0xf08f9d, i * .34, 0, 0, .25); return g; });

  // ---- the house ----
  const house = group(world);
  const wall = (c, x, y, w, h) => { const m = box(house, c, x, y, -8.3, w, h, .4); return m; };
  wall(0xffe9b8, -3.3, 4.5, 13.4, 9); wall(0xd7ecd9, 6.9, 4.5, 6.4, 9); wall(0xc9b8ea, -4.4, 13.6, 11.4, 8); wall(0xb9dff2, 5.7, 13.6, 8.6, 8); wall(0x8c93a8, 0, -5.8, 20, 10.6);
  for (let i = 0; i < 8; i++) for (const y of [2, 4.6, 7.2]) { const m = box(house, 0xffdc93, -9 + i * 1.7 + (y === 4.6 ? .85 : 0), y, -8.08, .34, .34, .02); m.rotation.z = PI / 4; m.userData.ink = 0; }
  for (const [y, c] of [[-.3, WOOD], [9.3, WOOD], [17.9, WOOD], [-11.1, 0x6e7488]]) box(house, c, 0, y, -4.2, 20.4, .6, 8.4);
  for (const [x, y, h] of [[-10.2, 8.8, 18.4], [-10.2, -5.8, 10.6], [10.2, -5.8, 10.6], [10.2, 13.6, 8.4]]) box(house, 0xe06a52, x, y, -4.2, .6, h, 8.4);
  const outer = box(house, 0xe06a52, 10.2, 4.5, -4.2, .6, 9.2, 8.4);
  box(house, 0xf4efe2, 3.6, 4.5, -4.2, .4, 9, 8.4); box(house, 0xf4efe2, 1.4, 13.6, -4.2, .4, 8, 8.4);
  const roof = new T.Shape([[-12, 18.2], [12, 18.2], [0, 25.6]].map(q => v3(...q))), loft = new T.Path([[-9.2, 18.9], [9.2, 18.9], [0, 24.6]].map(q => v3(...q)));
  roof.holes.push(loft);
  put(house, new T.ExtrudeGeometry(roof, {depth: 9, bevelEnabled: false}), 0x7a4a86, 0, 0, -8.6);
  const attic = new T.Shape([[-9.2, 18.4], [9.2, 18.4], [0, 24.6]].map(q => v3(...q)));
  put(house, new T.ShapeGeometry(attic), 0xcaa27a, 0, 0, -8.2);
  for (const [x, w, h, c] of [[-4, 2.2, 1.5, 0xd49b5a], [-1.6, 1.8, 2.2, 0xc58a4a], [3.6, 2.4, 1.6, 0xd49b5a]]) box(house, c, x, 18.2 + h / 2, -4, w, h, 2);
  // Kitchen.
  const pane = (x, y, z, w, h) => { box(house, 0xffffff, x, y, z, w + .5, h + .5, .12); const m = box(house, glow(0x9fc4ff), x, y, z + .1, w, h, .05); box(house, 0xffffff, x, y, z + .16, .14, h, .05); box(house, 0xffffff, x, y, z + .16, w, .14, .05); return m; };
  const panes = [pane(.4, 5.6, -8, 2.6, 2.6), pane(-4.6, 14, -8, 2.6, 2.8), pane(7.2, 14.4, -8, 2.2, 2.4)];
  box(house, 0x6fb7a8, 0.4, 1.3, -7.2, 5.6, 2.6, 1.6); box(house, 0xf4efe2, .4, 2.7, -7.1, 5.8, .24, 1.9);
  const fridge = group(house, 2.3, 0, -4.8);
  box(fridge, 0xf6f8fb, 0, 3, 0, 2, 6, 2); box(fridge, DARK, 0, 4, 1.02, 1.9, .07, .04); box(fridge, 0x9aa5b8, -.7, 4.7, 1.1, .12, .9, .12); box(fridge, 0x9aa5b8, -.7, 3, 1.1, .12, 1.3, .12);
  box(fridge, 0xffd23e, .3, 5.2, 1.04, .6, .6, .03); box(fridge, 0xff7f95, .45, 3.4, 1.04, .5, .7, .03);
  const clockFace = group(house, -2.2, 7.7, -7.9);
  rod(clockFace, 0xffffff, 0, 0, 0, .75, .12, 'z'); put(clockFace, new T.TorusGeometry(.75, .1, 8, 30), 0xd8544a, 0, 0, .05);
  const hands = [.6, .4].map((l, i) => { const g = group(clockFace, 0, 0, .12 + i * .04); box(g, 0x1b1a22, 0, l / 2, 0, .09, l, .03); return g; });
  // Table, and the reason we're all here.
  const table = group(house, -5.1, 0, -2.6);
  box(table, 0xd98f56, 0, 3.05, 0, 4.4, .3, 2.8);
  for (const x of [-1.9, 1.9]) for (const z of [-1.1, 1.1]) box(table, 0xc07a45, x, 1.45, z, .3, 2.9, .3);
  const plate = group(table, -.55, 3.3, .55); rod(plate, 0x8fd0ff, 0, 0, 0, .95, .12);
  const cookieShape = (p, r = .55) => { const g = group(p); rod(g, 0xdf9f55, 0, 0, 0, r, .22, 'z'); for (let i = 0; i < 6; i++) ball(g, 0x4a2c20, r * .62 * cos(i * 2.4) * (.4 + i * .1), r * .62 * sin(i * 2.4) * (.4 + i * .1), .11, .085); return g; };
  const heap = []; for (let i = 0; i < 9; i++) { const c = cookieShape(plate, .5); c.rotation.x = -PI / 2; c.position.set((i % 3 - 1) * .42, .17 + floor(i / 3) * .22, (i % 2) * .2 - .1); heap.push(c); }
  const glass = group(table, 1.25, 3.2, .6);
  const cup = put(glass, new T.CylinderGeometry(.48, .38, 1.1, 24, 1, true, PI / 2, PI), 0xbfe3ff, 0, .55); cup.material = paint(0xbfe3ff);
  put(glass, new T.CylinderGeometry(.48, .38, 1.1, 24, 1, true), new T.MeshBasicMaterial({color: 0xcfeaff, transparent: true, opacity: .28, side: T.DoubleSide}), 0, .55).layers.set(1);
  const drink = put(glass, new T.CylinderGeometry(.42, .35, 1, 24), glow(MILK), 0, .5);
  // Upstairs, two people who could sleep through anything, and do.
  const bed = group(house, -5.2, 9.6, -3.6);
  box(bed, 0x8a5a3a, 0, .9, 0, 7.4, .8, 3.6); box(bed, 0x8a5a3a, -3.6, 2, 0, .4, 3.6, 3.8); box(bed, 0xffffff, 0, 1.55, 0, 7, .6, 3.4);
  const sleepers = group(bed);
  const quilt = ball(sleepers, 0x4f7fd0, .9, 1.95, .2, 1); quilt.scale.set(2.7, .85, 1.7);
  for (let i = 0; i < 4; i++) { const q = ball(sleepers, 0xffd23e, -.6 + i, 2.75 - abs(i - 1.5) * .14, .9, .18); q.scale.z = .5; }
  for (const [z, hair, skin] of [[-.7, 0x5b3423, 0xe2a779], [.9, 0x2a1a16, 0xb97950]]) {
    const p = ball(sleepers, 0xf4efe2, -2.6, 2, z, .8); p.scale.set(.9, .55, 1);
    ball(sleepers, skin, -2.2, 2.45, z, .62); const h = ball(sleepers, hair, -2.42, 2.6, z - .04, .6); h.scale.y = .92;
    box(sleepers, 0x1b1a22, -1.72, 2.55, z + .3, .05, .05, .3);
  }
  const kidBed = group(house, 6.4, 9.6, -4.6);
  box(kidBed, 0xffffff, 0, .9, 0, 5.4, 1, 2.6); box(kidBed, 0x67c3b4, .6, 1.5, 0, 4.2, .4, 2.7); box(kidBed, 0xffd23e, -2.7, 1.6, 0, .3, 2.8, 2.8);
  const teddy = group(kidBed, -1.4, 2, .5); ball(teddy, 0xb97b4b, 0, 0, 0, .5); ball(teddy, 0xb97b4b, 0, .7, 0, .42); for (const s of [-1, 1]) ball(teddy, 0xb97b4b, .3 * s, 1.05, 0, .17);
  const lamps = [[-6.4, 8.6], [6.8, 8.6], [-4, 17.4], [5.6, 17.4], [-2, -1]].map(([x, y]) => { rod(house, DARK, x, y, -4, .05, 1.2); return ball(house, new T.MeshBasicMaterial({color: 0xfff2b0}), x, y - .8, -4, .42); });

  // The incident board is the mouse's idea.
  const board = sign(house, 3.6, 2.4, -7.6, 6.7, -7.7, (g, value, w, h) => {
    g.fillStyle = '#d8342c'; g.fillRect(0, 0, w, h * .36);
    g.fillStyle = 'white'; g.font = '900 47px Arial Rounded MT Bold, Arial'; g.fillText('MINUTES WITHOUT', w / 2, h * .11, w - 20); g.fillText('AN INCIDENT', w / 2, h * .26, w - 20);
    g.fillStyle = '#1b1a22'; g.font = '900 190px Arial Rounded MT Bold, Arial'; g.fillText(value, w / 2, h * .7);
  });

  // ---- pantry ----
  const pantry = group(house);
  const shelfStuff = group(pantry);
  for (const y of [2.6, 5, 7.2]) box(shelfStuff, 0xd98f56, 6.9, y, -7.4, 6, .2, 1.4);
  for (let i = 0; i < 15; i++) {
    const x = 4.4 + (i % 5) * 1.22, y = [2.7, 5.1, 7.3][floor(i / 5)], c = [0xe8574a, 0x66b85d, 0xffc93e, 0x6f8df0, 0xf08fb0][(i * 3) % 5];
    if (i % 3) { rod(shelfStuff, c, x, y + .55, -7.2, .4, 1.1); rod(shelfStuff, 0xf4efe2, x, y + 1.15, -7.2, .42, .14); } else box(shelfStuff, c, x, y + .65, -7.2, .8, 1.3, .6);
  }
  const soot = group(pantry), burnt = plain(box(soot, glow(0x2b2830), 6.9, 4.5, -8.04, 6.3, 8.9, .05)); burnt.userData.ink = 0;
  for (let i = 0; i < 9; i++) { const m = box(soot, 0x3a3640, 4.6 + random() * 4.6, .2 + random() * .4, -6.5 + random() * 3, 1.4, .24, .4); m.rotation.set(random(), random(), random()); }

  // ---- milk ----
  const tank = group(world);
  for (const [w, h, x, y] of [[.4, 12.4, -7.2, -43.4], [.4, 12.4, 3.2, -43.4], [10.8, .4, -2, -49.6]]) box(tank, STEEL, x, y, -4.4, w, h, 7.6);
  box(tank, 0x8f9cb3, -2, -43.4, -8.4, 10.8, 12.4, .3);
  box(tank, new T.MeshToonMaterial({color: 0xfdfdff}), -2, -44.7, -5.5, 10, 9.4, 5.2);
  // The near half of the milk is thin enough to see the pump through.
  const near = put(tank, new T.BoxGeometry(10, 9.4, 2.3), new T.MeshBasicMaterial({color: 0xf4f8ff, transparent: true, opacity: .34, depthWrite: false}), -2, -44.7, -1.75); near.layers.set(1); near.castShadow = false;
  const label = sign(tank, 4.2, 1.7, -5, -38.6, -8, (g, v, w, h) => { g.fillStyle = '#2f6fd6'; g.font = '900 120px Arial Rounded MT Bold, Arial'; g.fillText(v, w / 2, h / 2); });
  label('MILK');
  const ripple = [0, 1].map(() => { const m = put(tank, new T.TorusGeometry(1, .08, 8, 40), 0xcfe0f2, PX, SURFACE + .05, PZ); m.rotation.x = PI / 2; m.castShadow = false; return m; });
  // The straw. It's the correct length, which is the problem.
  const straw = group(world);
  const sip = curve([[PX, 3.4, PZ], [PX, 4.8, PZ], [PX - .5, 5.55, PZ], [-3.9, 5.75, -1.7], [-4.9, 5.35, -1.8]]);
  const SEG = 22, LOW = -43.4, STEP = (3.4 - LOW) / SEG;
  for (let i = 0; i < SEG; i++) pipe(straw, new T.LineCurve3(v3(PX, LOW + i * STEP, PZ), v3(PX, LOW + (i + 1) * STEP, PZ)), .44, i % 2 ? 0xffffff : 0xf0483e, {steps: 2, wall: .13});
  pipe(straw, sip, .3, 0xf0483e, {steps: 30, wall: .11});
  // Steel, once we know better.
  const steel = group(world);
  pipe(steel, new T.LineCurve3(v3(PX, -42.6, PZ), v3(PX, 6.1, PZ)), .46, ALLOY, {steps: 4, wall: .17});
  const spout = curve([[PX, 6.1, PZ], [PX - .1, 6.7, PZ], [PX - .7, 6.95, PZ], [-3.3, 6.9, -1.9], [-3.85, 6.5, -2], [-3.85, 6, -2]]);
  pipe(steel, spout, .34, ALLOY, {steps: 30, wall: .14});
  for (const y of [-36, -30, -24, -18, -12.4, -.3, 4]) box(steel, 0x8f9cb3, PX, y, PZ - .2, 1.7, .3, 1);
  const tap = group(steel, -3.1, 7.35, -1.9); rod(tap, DARK, 0, 0, 0, .1, .5); const lever = group(tap, 0, .3, 0); box(lever, 0xf0483e, .45, 0, 0, 1.1, .22, .3);
  const column = rod(world, new T.MeshBasicMaterial({color: 0xffffff}), PX, 0, PZ - .06, .4, 1);
  const pour = rod(world, glow(MILK), -3.85, 0, -2, .13, 1);
  // Pump.
  const pump = group(world, PX, -44.6, PZ);
  rod(pump, 0x2f8f5b, 0, -1.6, 0, .95, 2.4); rod(pump, 0x25744a, 0, -2.9, 0, 1.05, .3); rod(pump, 0x25744a, 0, -.3, 0, 1.05, .3);
  put(pump, new T.CylinderGeometry(1, 1, 1.7, 28, 1, true, PI / 2, PI), 0x3aa468, 0, .7); rod(pump, 0x25744a, 0, 1.6, 0, 1.05, .2);
  const impeller = group(pump, 0, .6, 0); rod(impeller, BRASS, 0, 0, 0, .2, 1.2); for (let i = 0; i < 6; i++) { const a = group(impeller); a.rotation.y = i * PI / 3; box(a, BRASS, .45, 0, 0, .75, .9, .08).rotation.x = .4; }
  hose(pump, [[.6, -2.6, .5], [1.8, -2.8, .4], [3, -1, .3], [3.6, 3, .2], [3.3, 7.4, .1]], .1, 0x1f2430);
  // Arrestor on top of the pipe: milk under the piston, trapped air over it.
  const arrestor = group(world, PX, 6.75, PZ);
  put(arrestor, new T.CylinderGeometry(.62, .62, 2.2, 28, 1, true, PI / 2, PI), 0xe0915a, 0, 1.45);
  for (const s of [-1, 1]) box(arrestor, 0xf2ab78, .66 * s, 1.45, 0, .14, 2.2, .3);
  rod(arrestor, 0xe0915a, 0, 2.62, 0, .72, .22);
  const airGap = rod(arrestor, 0x9fdcff, 0, 1.9, -.04, .56, 1), piston = group(arrestor, 0, 1.1, 0);
  rod(piston, 0x4a5266, 0, 0, 0, .58, .3); rod(piston, 0xff5a4a, 0, 0, 0, .61, .09);
  const under = rod(arrestor, new T.MeshBasicMaterial({color: 0xffffff}), 0, .4, -.04, .54, 1);

  // Plate heat exchanger, and the only employee who asked to work in the cold.
  const chiller = group(world, -6.4, -6.4, -2.4);
  box(chiller, 0x5f6b86, -1.75, 0, 0, .3, 5, 2.2); box(chiller, 0x5f6b86, 1.75, 0, 0, .3, 5, 2.2);
  for (let i = 0; i < 9; i++) box(chiller, i % 2 ? 0x7cc4ff : 0xffe2b8, -1.4 + i * .35, 0, .1, .2, 4.4, 2);
  for (const y of [-2.2, 2.2]) rod(chiller, DARK, 0, y, 1.15, .09, 4, 'x');
  const warmIn = curve([[PX, -9.4, PZ + .3], [-3, -9.4, PZ + .3], [-3.7, -8.6, PZ + .3], [-4.5, -8.2, PZ + .3]]), coldOut = curve([[-4.5, -4.6, PZ + .3], [-3.7, -4.4, PZ + .3], [-3, -3.5, PZ + .3], [PX, -3.4, PZ + .3]]);
  pipe(chiller, warmIn, .32, ALLOY, {steps: 20}).position.set(6.4, 6.4, 2.4); pipe(chiller, coldOut, .32, ALLOY, {steps: 20}).position.set(6.4, 6.4, 2.4);
  const blank = group(chiller, PX + 6.4, 0, -PZ * 0 + 1.25);
  box(blank, 0x5f6b86, 0, 0, 0, 1.5, 3.5, .7);
  for (const y of [-1.3, 1.3]) for (const x of [-.5, .5]) rod(blank, DARK, x, y, .38, .09, .1, 'z');
  box(blank, 0xe8433a, 0, 0, .38, .9, .22, .04);
  const tub = group(world, -8.6, -10.7, -1.6);
  box(tub, 0x2f8fff, 0, .9, 0, 2.6, 1.8, 2.4); box(tub, 0xbfe6ff, 0, 1.8, 0, 2.3, .2, 2.1);
  const cubes = []; for (let i = 0; i < 6; i++) { const c = box(tub, 0xe6f7ff, -.8 + (i % 3) * .75, 2, (i % 2) * .8 - .3, .55, .55, .55); c.rotation.set(i, i * 2, 0); cubes.push(c); }
  hose(tub, [[.9, 1.6, .2], [1.2, 3.4, .1], [.5, 5.6, 0]], .16, 0x2f8fff);
  const penguin = group(tub, -.35, 2, .5);
  ball(penguin, 0x262a3a, 0, .8, 0, .62).scale.y = 1.35; ball(penguin, 0xffffff, 0, .7, .24, .48).scale.y = 1.3; ball(penguin, 0x262a3a, 0, 1.75, 0, .45);
  for (const s of [-1, 1]) { ball(penguin, 0xffffff, .17 * s, 1.85, .36, .12); ball(penguin, 0x1b1a22, .17 * s, 1.85, .46, .055); }
  put(penguin, new T.ConeGeometry(.13, .4, 8), 0xffa51a, 0, 1.68, .55).rotation.x = PI / 2;
  const flippers = [-1, 1].map(s => { const g = group(penguin, .55 * s, 1.2, 0); box(g, 0x262a3a, .08 * s, -.4, 0, .14, .9, .35); return g; });

  // Vacuum, then the cone that replaces it.
  const vac = group(world, .7, 0, -1.6);
  const bag = ball(vac, 0xb07ad8, 0, 1.3, 0, 1); rod(vac, 0x6a4a94, 0, .35, 0, 1, .6); for (const s of [-1, 1]) rod(vac, DARK, .8 * s, .25, .5, .28, .2, 'z');
  const vacEyes = [-1, 1].map(s => { const g = group(vac, .32 * s, 1.65, .85); ball(g, 0xffffff, 0, 0, 0, .24); ball(g, 0x1b1a22, 0, 0, .2, .1); return g; });
  const suck1 = curve([[-3.6, 3.5, -1], [-2.9, 3.9, -.6], [-1.8, 2.6, -.3], [-.8, 1.4, -.6], [-.1, 1.3, -.8]]);
  const hose1 = put(world, new T.TubeGeometry(suck1, 50, .2, 12), 0x4a3a6a);
  const cyclone = group(world, 6.7, 0, -2.6);
  const profile = [[1.7, 7.2], [1.7, 5.2], [.45, 2]].map(q => new T.Vector2(...q));
  put(cyclone, new T.LatheGeometry(profile, 32, PI / 2, PI), 0x9fb0c8);
  for (const s of [-1, 1]) { const r = new T.Shape([[1.7 * s, 7.2], [1.88 * s, 7.2], [1.88 * s, 5.15], [.62 * s, 1.95], [.45 * s, 2], [1.7 * s, 5.2]].map(q => v3(...q))); put(cyclone, new T.ShapeGeometry(r), ALLOY, 0, 0, .01); }
  rod(cyclone, ALLOY, 0, 7.3, 0, 1.9, .22); rod(cyclone, STEEL, 0, 7, 0, .55, 1.7); rod(cyclone, STEEL, 0, 8, 0, .55, .9);
  const bin = group(cyclone); box(bin, 0xffc93e, 0, .8, 0, 2, 1.5, 1.8); box(bin, CRUMB, 0, 1.6, 0, 1.8, .16, 1.6);
  for (const s of [-1, 1]) box(cyclone, DARK, 1.65 * s, 2.6, -.5, .16, 5.2, .16);
  const suck2 = curve([[-3.6, 3.5, -1], [-2.6, 4.6, -.4], [-.6, 5.6, -.1], [1.6, 7, -.2], [3.6, 6.9, -.6], [4.9, 6.6, -1.2]]);
  const hose2 = put(world, new T.TubeGeometry(suck2, 60, .22, 12), 0x4a3a6a);
  const spinBits = []; for (let i = 0; i < 26; i++) { const m = put(cyclone, new T.DodecahedronGeometry(.1 + random() * .1), CRUMB); m.castShadow = false; spinBits.push([m, random()]); }
  const crumbs = []; for (let i = 0; i < 34; i++) { const m = put(table, new T.DodecahedronGeometry(.07 + random() * .09), i % 3 ? CRUMB : 0xdf9f55, random() * 3.6 - 1.9, 3.27, random() * 2.2 - 1); m.castShadow = false; crumbs.push(m); }

  // The wall that's allowed to lose.
  const vent = group(world, 10.2, 0, 0);
  for (const y of [.5, 8.6]) box(vent, 0x5f6b86, 0, y, -4.2, .8, 1, 8.4);
  box(vent, 0x5f6b86, 0, 4.5, -.4, .8, 8, .8);
  const flap = group(vent, .1, 8.1, 0); box(flap, 0xffc21a, 0, -3.55, -4.4, .3, 7, 7.2);
  for (let i = 0; i < 4; i++) box(flap, 0x1b1a22, .02, -1 - i * 1.7, -.78, .34, .55, .04);
  // Yard: a gnome with poor timing.
  const gnome = group(world, 16.5, 0, -2);
  put(gnome, new T.ConeGeometry(.9, 1.9, 16), 0x3f6fd1, 0, .95); ball(gnome, 0xf0b58f, 0, 2.05, 0, .62); put(gnome, new T.ConeGeometry(.6, 1.1, 12), 0xffffff, 0, 1.65, .3).rotation.x = PI; put(gnome, new T.ConeGeometry(.62, 1.6, 16), 0xe8433a, 0, 3.1);
  ball(gnome, 0xff9a8a, 0, 2.05, .62, .16); const gnomeEyes = [-1, 1].map(s => ball(gnome, 0x1b1a22, .22 * s, 2.25, .55, .08));
  const mail = group(world, -14.6, 0, -2); box(mail, WOOD, 0, 1.4, 0, .3, 2.8, .3); box(mail, 0x3f6fd1, 0, 3.1, 0, 1.1, .9, 1.6);
  for (const [x, z, s] of [[-17, -18, 1.2], [18, -22, 1.4], [-24, -30, 1.6], [25, -14, 1.1]]) { rod(world, 0x8a5a3a, x, 3 * s, z, .7, 6 * s); for (const [a, b] of [[0, 0], [-2, -1], [2, -.6]]) ball(world, 0x4f9f63, x + a * s, (7.6 + b) * s, z, 2.7 * s); }

  // Power plant.
  const plant = group(world);
  const boiler = group(plant, 6.7, -6.4, -2.8);
  const drum = put(boiler, new T.CylinderGeometry(2.1, 2.1, 4.6, 36, 1, true, PI / 2, PI), 0xd8544a); drum.geometry.rotateZ(PI / 2); drum.geometry.computeBoundingSphere();
  for (const s of [-1, 1]) { const m = put(boiler, new T.CircleGeometry(2.1, 36), 0xb8443c, 2.3 * s, 0, 0); m.rotation.y = PI / 2; box(boiler, 0xf0837a, 0, 2.1 * s, .02, 4.7, .22, .2); box(boiler, 0xf0837a, 2.32 * s, 0, .02, .22, 4.3, .2); }
  box(boiler, 0x3f8fe0, 0, -1.05, -.35, 4.4, 1.8, 1.1);
  box(boiler, 0x4a4552, 0, -3.3, -.3, 4.8, 2.1, 2.6); box(boiler, 0x1d1a22, 0, -3.2, 1.02, 3.8, 1.5, .06);
  const gauge = group(boiler, 1.35, .75, .9); rod(gauge, 0xffffff, 0, 0, 0, .55, .12, 'z'); put(gauge, new T.TorusGeometry(.55, .08, 8, 24), DARK, 0, 0, .06); const needle = group(gauge, 0, 0, .12); box(needle, 0xe8433a, 0, .2, 0, .09, .5, .04);
  const steamLine = curve([[4.6, -4.7, -2], [4, -3.4, -2], [3, -3.2, -2], [2.3, -4, -2], [2.2, -5.2, -2]]);
  pipe(plant, steamLine, .28, ALLOY, {steps: 24});
  const turbine = group(plant, 1.6, -6.6, -2.4);
  put(turbine, new T.CylinderGeometry(1.5, 1.05, 2.3, 30, 1, true, PI / 2, PI), 0x8fa6c9).geometry.rotateZ(PI / 2);
  box(turbine, 0x5f6b86, 0, -2.6, -.4, 2.6, 2.6, 1.6);
  const rotor = group(turbine); rod(rotor, 0xf5f7fb, 0, 0, 0, .14, 3, 'x');
  for (let j = 0; j < 3; j++) for (let i = 0; i < 10; i++) { const a = group(rotor, -.7 + j * .7); a.rotation.x = i * PI / 5; box(a, j % 2 ? 0xffb35a : 0xff8f4f, 0, .62, 0, .1, .8 + (2 - j) * .22, .3).rotation.y = .6; }
  const stack = group(world, 14.6, 0, -9);
  put(stack, new T.CylinderGeometry(1.5, 2.1, 27, 28), 0xc4604a, 0, 13.5); for (const y of [23, 25.4]) rod(stack, 0xf4efe2, 0, y, 0, 1.75, 1.2);
  const lidGroup = group(world, 6.2, -4.3, -2.2);
  rod(lidGroup, BRASS, 0, .3, 0, .38, .8); const disc = group(lidGroup, 0, .75, 0); rod(disc, 0xf5f7fb, 0, 0, 0, .52, .18);
  const coil = put(lidGroup, new T.TubeGeometry(new class extends T.Curve { getPoint(u) { return v3(.3 * cos(u * 38), u, .3 * sin(u * 38)); } }(), 120, .06, 6), 0xe8433a, 0, .85);
  for (const s of [-1, 1]) box(lidGroup, BRASS, .62 * s, 1.15, 0, .14, 1.9, .2); box(lidGroup, BRASS, 0, 2.1, 0, 1.5, .22, .5);
  // Leftover heat goes up to the oven.
  const duct = group(world), warmPath = curve([[.5, -6.6, -1], [-.3, -6.5, -1], [-.75, -5.8, -.9], [-.8, -3, -.8], [-1.4, -1.8, -.6], [-2.6, -1.6, -.5], [-7.4, -1.6, -.6], [-8.4, -1.2, -.9], [-8.5, .3, -.9]], .3);
  pipe(duct, warmPath, .34, 0xd8965f, {steps: 90});
  const oven = group(world, -8.5, 0, -3);
  box(oven, 0x3f7f86, 0, 1.75, 0, 2.7, 3.5, 2.6); box(oven, 0x2f646b, 0, 3.6, 0, 2.8, .2, 2.7); const fire = box(oven, new T.MeshBasicMaterial({color: 0x3a2b2b}), 0, 1.75, 1.32, 2.1, 1.7, .05); box(oven, STEEL, 0, 2.95, 1.4, 2, .14, .14);
  for (let i = 0; i < 4; i++) rod(oven, DARK, -.9 + i * .6, 3.32, 1.36, .13, .1, 'z');
  const baking = group(oven, 0, 1.45, 1.45); box(baking, 0x9aa5b8, 0, -.12, 0, 1.9, .08, .1); for (let i = 0; i < 3; i++) { const c = cookieShape(baking, .28); c.position.set(-.62 + i * .62, .16, 0); }

  // ---- the mouse ----
  const mouse = group(world), mBody = group(mouse), mHead = group(mBody, 0, 1.62, .05);
  const FUR = 0xa9927f, PINK = 0xf6a9ae;
  const belly = ball(mBody, FUR, 0, .72, 0, .62); belly.scale.set(.95, 1.2, .85);
  const vest = put(mBody, new T.CylinderGeometry(.5, .66, .82, 24, 1, true), 0xff7a1f, 0, .82); box(mBody, 0xf4ff6b, 0, .72, .62, 1, .13, .06); for (const s of [-1, 1]) box(mBody, 0xf4ff6b, .27 * s, .95, .57, .12, .6, .06);
  ball(mHead, FUR, 0, 0, 0, .58); const nose = group(mHead, 0, -.1, .45); const muzzle = ball(nose, 0xc7b3a2, 0, 0, 0, .3); muzzle.scale.z = 1.35; ball(nose, 0xf0707c, 0, .08, .4, .1);
  for (const s of [-1, 1]) for (const k of [-.05, .06]) { const w = rod(nose, 0x3a3238, .42 * s, k, .1, .012, .5, 'x'); w.rotation.z += k * 4 * s; }
  const mEyes = [-1, 1].map(s => { const g = group(mHead, .23 * s, .15, .47); ball(g, 0xffffff, 0, 0, 0, .15); const p = ball(g, 0x1b1a22, 0, 0, .11, .07); return [g, p]; });
  for (const s of [-1, 1]) put(mHead, new T.TorusGeometry(.19, .026, 8, 24), 0x1b1a22, .23 * s, .15, .6); box(mHead, 0x1b1a22, 0, .17, .62, .1, .035, .03);
  const cheeks = [-1, 1].map(s => ball(mHead, 0xf2a0a0, .36 * s, -.14, .3, .2));
  const mEars = [-1, 1].map(s => { const g = group(mHead, .44 * s, .42, -.05); const e = ball(g, FUR, .16 * s, .16, 0, .42); e.scale.z = .35; const i = ball(g, PINK, .16 * s, .16, .1, .28); i.scale.z = .3; return g; });
  const lidHat = group(mHead, 0, .43, 0); put(lidHat, new T.SphereGeometry(.44, 20, 10, 0, 2 * PI, 0, PI / 2), 0xffffff); rod(lidHat, 0xffffff, 0, 0, .1, .53, .06); box(lidHat, 0xff7a1f, 0, .3, .33, .22, .2, .1);
  const mArms = [-1, 1].map(s => { const b = rod(mouse, FUR, 0, 0, 0, .09, 1), h = ball(mouse, PINK, 0, 0, 0, .13); return [s, b, h]; });
  for (const s of [-1, 1]) { const f = ball(mouse, PINK, .3 * s, .07, .22, .2); f.scale.set(.9, .45, 1.5); }
  const tail = group(mouse, 0, .3, -.4), whip = put(tail, new T.TubeGeometry(curve([[0, 0, 0], [-.5, -.1, -.4], [-1.1, .3, -.5], [-1.3, 1, -.4], [-1.7, 1.2, -.3]]), 30, .06, 8), PINK);
  const clip = group(mouse); box(clip, 0x8a5a3a, 0, 0, 0, .62, .8, .06); box(clip, 0xffffff, 0, -.04, .04, .52, .64, .02); box(clip, STEEL, 0, .38, .05, .24, .1, .05); for (let i = 0; i < 4; i++) box(clip, 0x4a5266, 0, .15 - i * .13, .06, .36, .03, .01);
  const held = cookieShape(mouse, .42);

  // ---- the host and the cat ----
  const kid = person(T, {shirt: 0x5ec2b7, trousers: 0x5ec2b7, skin: 0xe2a779, hair: 0x6b3f25, shoes: 0xf08fb0, paint});
  world.add(kid.root); kid.root.scale.setScalar(5.3);
  const handed = cookieShape(world, .55);
  const cat = group(world, 2.3, 6, -4.6), catHead = group(cat, -.1, 1.55, .35);
  ball(cat, 0xf0933a, 0, .75, 0, .8).scale.set(.95, 1.1, .9); ball(cat, 0xfff1dc, 0, .62, .5, .42); box(cat, 0xd8f24a, 0, .8, .66, 1.05, .2, .2);
  ball(catHead, 0xf0933a, 0, 0, 0, .62).scale.x = 1.12; for (const s of [-1, 1]) { put(catHead, new T.ConeGeometry(.24, .5, 4), 0xf0933a, .38 * s, .55, 0); ball(catHead, 0xfff1dc, .15 * s, -.18, .52, .18); }
  const catEyes = [-1, 1].map(s => { const g = group(catHead, .25 * s, .1, .52); ball(g, 0xe9ff8a, 0, 0, 0, .15); const p = ball(g, 0x1b1a22, 0, 0, .1, .07); return [g, p]; });
  ball(catHead, 0xf0707c, 0, -.08, .68, .07);
  const catTail = group(cat, .7, .2, .2); put(catTail, new T.TubeGeometry(curve([[0, 0, 0], [.4, -.5, .5], [.3, -1.3, .7], [.6, -1.8, .7]]), 20, .13, 8), 0xf0933a);

  // ---- flows and fuss ----
  const lift = chevrons(T, world, new T.LineCurve3(v3(PX, -42, PZ), v3(PX, 5.9, PZ)), 0x8fb4e6, {count: 24, size: .36, lift: .45});
  const below = chevrons(T, world, new T.LineCurve3(v3(PX, -42, PZ), v3(PX, -9, PZ)), 0x8fb4e6, {count: 16, size: .36, lift: .45}), above = chevrons(T, world, new T.LineCurve3(v3(PX, -3.4, PZ), v3(PX, 5.9, PZ)), 0x8fb4e6, {count: 5, size: .36, lift: .45});
  const warmFlow = chevrons(T, world, warmIn, HOT, {count: 3, size: .3, lift: .45}), coldFlow = chevrons(T, world, coldOut, COLD, {count: 3, size: .3, lift: .45});
  const steamFlow = chevrons(T, world, steamLine, 0xffffff, {count: 4, size: .26, lift: .4}), heatFlow = chevrons(T, world, warmPath, HOT, {count: 18, size: .3, lift: .45});
  const airPush = [-5.2, .9].map(x => chevrons(T, world, new T.LineCurve3(v3(x, -36.4, -.8), v3(x, -39.4, -.8)), COLD, {count: 2, size: .6, lift: .3}));
  const slosh = puffs(world, 10, 0xffffff, .3), lumps = puffs(world, 12, 0xe9f0b8, .42), leakA = puffs(world, 9, 0xffffff, .26), leakB = puffs(world, 9, 0xffffff, .26), leakC = puffs(world, 9, 0xffffff, .26);
  const cough = puffs(world, 12, CRUMB, .34), haze = puffs(world, 90, 0xfff1d0, .1, 0xe3c79a), flames = puffs(world, 16, 0xff8a1f, 1.5), smoke = puffs(world, 14, 0x9b98a6, 1.5), chimney = puffs(world, 9, 0xd8dbe6, 1.8);
  const furnace = [5.3, 6.6, 7.9].map(() => puffs(world, 6, 0xff8a1f, .42)), relief = puffs(world, 16, 0xffffff, .62), aroma = puffs(world, 12, 0xffd9a0, .42, 0xc98848), glitch = puffs(world, 6, 0xffe066, .22);
  const boiling = [5.5, 6.7, 7.8].map(() => puffs(world, 9, 0xffffff, .34)), spray = puffs(world, 12, CRUMB, .15);
  const bang = star(world, 13, .55, [[0x14131c, 7.2], [0xff4a1f, 6.7], [0xffa51a, 5.1], [0xfff0a0, 3.1]]); bang.position.set(7, 4.5, .8);
  const knock = star(world, 10, .55, [[0x14131c, 1.5], [0xff4a1f, 1.35], [0xffe066, .85]]);
  const zap = star(world, 7, .4, [[0xffffff, .6], [0xffe066, .4]]); zap.position.set(6.3, 6.6, .4);
  const shock = [0, 1, 2].map(() => { const m = new T.Mesh(new T.TorusGeometry(1, .16, 8, 36), glow(0xff4a3a)); m.layers.set(1); m.rotation.x = PI / 2 - .35; world.add(m); return m; });

  // ---- camera: when, aim x y z, distance, turn, tilt, move ----
  const shots = [
    [0, -3.6, 4.4, -2, 31, .12, .05], [at('cookie', 'milk') - .3, -2.6, 5, -2, 44, -.1, .06, 1], [at('cookie', 'forty') - .4, -1.5, -14, -2, 168, .06, .03, 1.3], [T0.straw + .5, -3, 4.8, -2, 36, .14, .05, 1.1],
    [T0.suck, -2.2, -41, -2, 44, -.1, .06, .9], [at('straw', 'push') - .2, -2.2, -34, -2, 62, .06, .03, 1], [at('straw', 'thirtythree') - .75, -2.2, -5.5, -2, 58, -.06, .04, .95], [T0.jet, -4.4, 5, -2, 22, .16, .05, .8],
    [T0.pump - .1, -2.2, -42.5, -2, 40, .1, .05, .8], [T0.shove + .15, -2.2, -20, -2, 74, 0, .03, .6], [at('pump', 'thats') - .4, -2.2, -40.6, -2, 40, -.1, .05, .5],
    [at('hammer') + .1, -4, 5, -2, 29, .1, .05, .8], [at('hammer', 'moving') - .2, -2.2, -12, -2, 96, .04, .03, .8], [T0.slam - .15, -2.8, 5.6, -2, 30, -.08, .04, .35], [at('hammer', 'bangs') - .1, -1, 2.6, -3, 80, .06, .04, .7],
    [T0.arrest - .1, -2.6, 7.2, -2, 24, .1, .05, .8], [at('arrestor', 'piston') - .2, -2.2, 8, -2, 13, -.1, .04, .6], [at('arrestor', 'thats') - .1, -2.6, 7.4, -2, 21, .08, .05, .5],
    [at('warm') + .1, -4.5, 5, -2, 25, -.12, .05, .8], [at('warm', 'bacteria') - .2, -2.4, -4.6, -2, 24, .14, .04, .9], [T0.plates - .1, -5, -6.2, -2, 34, .16, .06, .7], [at('chill', 'heat') - .2, -6.2, -6.4, -2, 19, -.12, .05, .7], [at('chill', 'thats') - .1, -5.8, -6.4, -2, 32, .1, .05, .5],
    [at('crumbs') + .1, -5, 4.7, -2, 26, .1, .07, .9], [T0.vac, -2.4, 3.8, -2, 32, -.08, .06, .7], [T0.clog - .1, -.2, 3, -2, 24, .1, .05, .6],
    [T0.cone - .2, 5.6, 5, -2, 32, -.12, .05, .8], [at('cyclone', 'crumbs') - .2, 6.7, 4.6, -2, 22, .1, .05, .7], [at('cyclone', 'thats') - .1, 6.2, 4.9, -2, 30, -.06, .05, .5],
    [T0.haze - .2, 6.7, 7, -2, 21, .1, .04, .7], [at('dust', 'sugar') - .2, 6.5, 5, -2, 31, -.1, .05, .8], [T0.spark - .25, 6.4, 5.8, -2, 21, 0, .04, .5], [T0.boom - .06, 4, 6, -2, 82, .08, .05, .3], [at('dust', 'longer') - .1, 7.5, 5.4, -2, 44, -.08, .05, .8],
    [T0.wall - .1, 8.6, 5, -2, 42, -.3, .06, .7], [at('vent', 'next') - .1, 11.6, 5.4, -2, 54, -.18, .05, .7], [at('vent', 'thats') + .1, 9.8, 5.2, -2, 40, -.3, .05, .6],
    [at('steam') + .1, -1, 3.6, -2, 88, .06, .04, .8], [T0.dark - .1, -2.5, 4.8, -2, 48, .08, .04, .6], [T0.plant, 4, -4.6, -2, 48, .1, .05, .8], [T0.swell - .1, 6, -5.8, -2, 30, -.1, .05, .7],
    [T0.lid - .1, 6.1, -4.6, -2, 21, .12, .05, .7], [T0.pop + .4, 5.6, -4.8, -2, 27, -.08, .05, .7],
    [at('heat') + .1, 3, 3.4, -4, 96, -.08, .05, .9], [at('heat', 'raised') - .1, 1.4, 5, -2, 26, .1, .04, .8], [T0.oven, -3, -6.4, -2, 44, -.08, .05, .9], [at('heat', 'oven') + .1, -7.2, 1.4, -2, 32, .12, .05, .7], [at('heat', 'thats') + .3, -6.6, 1.2, -2, 36, .05, .05, .5],
    [at('again') + .1, -5.6, 3.6, -2, 38, .1, .05, .8], [at('again', 'looks') - .1, -5.8, 4.6, -2, 22, -.1, .04, .7], [at('again', 'you') - .15, -5.75, 5.3, -1.6, 11, 0, .02, .45], [at('again', 'so') - .1, -2.8, 4.8, -2, 33, .1, .05, .7], [at('again', 'know') - .1, -2, -13.5, -2, 176, .05, .03, 1.7],
  ].map(q => [...q.slice(0, 7), q[7] ?? .7]);
  for (let i = 1; i < shots.length; i++) if (shots[i][0] < shots[i - 1][0]) throw Error('Shot out of order: ' + i);
  const jolts = [[T0.slam, 1], [T0.slam + .35, .8], [T0.slam + .7, .7], [T0.slam + 1.05, .6], [T0.boom, 2.2], [T0.blast, .8], [T0.pop, .35], [T0.pump + .4, .3], [T0.plates + .4, .3], [T0.cone + .4, .3], [T0.plant + .4, .7], [T0.wall + .4, .3]];
  const shaken = t => jolts.reduce((a, [w, k]) => a + (t > w ? k * exp(-(t - w) * 5.5) : 0), 0);
  function look(t) {
    let q = shots[0].slice(1, 7);
    for (const s of shots.slice(1)) { if (t < s[0]) break; const u = smooth((t - s[0]) / s[7]); q = q.map((v, i) => v + (s[i + 1] - v) * u); }
    let [x, y, z, d, yaw, tilt] = q;
    yaw += .045 * sin(t * .5); tilt += .012 * sin(t * .7);
    const shake = shaken(t) * .008 * d, wide = clamp((d - 60) / 60);
    y -= d * .035 * (1 - wide);
    const aim = v3(x + shake * sin(t * 71), y + shake * sin(t * 93), z);
    camera.position.set(aim.x - d * sin(yaw) * cos(tilt), aim.y + d * sin(tilt), aim.z + d * cos(yaw) * cos(tilt));
    camera.near = max(.5, d * .12); camera.updateProjectionMatrix(); camera.lookAt(aim);
    return {d, wide};
  }
  const show = (g, u, drop = 5) => { g.visible = u > .001; g.scale.setScalar(max(.001, u)); g.position.y = (g.userData.y ??= g.position.y) + drop * (1 - u); };
  const drop = (g, u, height = 6) => { g.visible = u > .001; g.position.y = (g.userData.y ??= g.position.y) + height * (1 - u); };
  const spot = v3(0, 0), project = (x, y, z) => { spot.set(x, y, z).project(camera); return [540 + spot.x * 540, 960 - spot.y * 960]; };
  const names = [['pump', 'SUBMERSIBLE\nPUMP', PX + .4, -43.4, -.6], ['arrestor', 'WATER HAMMER\nARRESTOR', PX, 7.9, -1], ['chill', 'PLATE HEAT\nEXCHANGER', -6.4, -3.8, -1], ['cyclone', 'CYCLONE\nSEPARATOR', 6.7, 7.4, -.8], ['vent', 'EXPLOSION\nVENT', 10.4, 7.6, -.6], ['valve', 'SAFETY\nVALVE', 6.2, -2.1, -2], ['heat', 'COGENERATION', -8.5, 3.4, -1.6]];
  const incidents = [0, T0.slam, T0.lumps, T0.clog, T0.boom, T0.dark];

  return function draw(step, p, t) {
    const view = look(t), run = flow(t), moved = pumped(t);
    paintSky(track([[0, 0], [at('warm'), 1, 12], [at('heat'), 1.35, 6], [at('again'), 1.95, 5]])(t));
    const night = track([[0, .1], [at('hammer'), 1, 14], [at('heat'), .4, 8], [at('again'), 0, 5]])(t);
    moon.position.y = 30 + 26 * smooth(t / 70) - 30 * after(t, at('heat'), 12); moon.visible = night > .02;
    stars.forEach(([m, k]) => { m.visible = night > .15; m.scale.setScalar(max(.01, night * (.7 + .3 * sin(t * 2.4 + k)))); });
    clouds.forEach((g, i) => { g.position.x = ((-80 + i * 27 + t * 1.3 + 80) % 162) - 80; });
    sun.position.set(-26, 46 + view.wide * 0, 78); sun.target.position.set(0, -10, -4);
    const dead = between(t, T0.dark, at('steam', 'plant') + .5, .08), flick = t > T0.dark && t < T0.dark + .5 ? (sin(t * 60) > 0 ? 1 : 0) : dead;
    const lit = 1 - flick;
    lamps.forEach(m => m.material.color.setHex(lit > .5 ? 0xfff2b0 : 0x4a4a5e));
    panes.forEach(m => m.material.color.set(night > .5 ? 0x3c4f9c : 0x9fc4ff));
    renderer.toneMappingExposure = 1;
    scene.children.forEach(o => { if (o.isHemisphereLight) o.intensity = 1.42 - .85 * flick; }); sun.intensity = 1.6 - 1.1 * flick;
    hands[0].rotation.z = -t * 1.5; hands[1].rotation.z = -t * .125;
    const last = incidents.filter(w => w <= t).at(-1);
    board(String(last && t - last < 1.4 ? 0 : min(99, floor((t - (last || 0)) * 1.7))));
    const jump = shaken(t);

    // ---- straw, or steel ----
    const late = after(t, T0.pump + .1, .25);
    straw.visible = t > T0.straw && late < .99; straw.position.y = -52 * (1 - after(t, T0.straw, .8)) * 0 + 46 * (1 - after(t, T0.straw, .55)); if (late > 0) straw.position.x = -26 * late ** 2; else straw.position.x = 0;
    const isSteel = land(t, T0.pump + .25);
    steel.visible = isSteel > .01; steel.position.set(jump * .05 * sin(t * 80), 34 * (1 - after(t, T0.pump + .15, .45)), 0);
    show(pump, land(t, T0.pump + .1), 5); impeller.rotation.y = moved * 16;
    // Air holds up about thirty-three feet of milk and not an inch more.
    const sucking = after(t, T0.suck, 3.2), limit = SURFACE + 33 * sucking + (t > T0.jet ? .18 * sin(t * 23) : .1 * sin(t * 6)) * sucking;
    const top = t < T0.pump ? limit : t < T0.shove ? SURFACE : SURFACE + (6.95 - SURFACE) * after(t, T0.shove, .75);
    column.visible = top > SURFACE + .1 && (straw.visible || steel.visible); column.position.y = (top - 43.2) / 2; column.scale.y = max(.01, top + 43.2);
    const routed = t > T0.plates + .2, going = run * (t > T0.shove + .5 ? 1 : 0);
    lift(moved * .16 + .001, routed ? 0 : going); below(moved * .23, routed ? going : 0); above(moved * .8, routed ? going : 0);
    airPush.forEach(f => f(t * .7, between(t, at('straw', 'air', 1) - .2, T0.pump, .3)));
    ripple.forEach((m, i) => { const u = (t * .5 + i / 2) % 1; m.scale.set(1 + u * 2.6, 1 + u * 2.6, 1); m.visible = sucking > .02 || run > .05; });
    const pouring = t > T0.shove + .8 ? run : 0;
    pour.visible = pouring > .05; pour.position.y = (6 + 3.7) / 2; pour.scale.set(.5 + pouring * .5, 2.4, .5 + pouring * .5);
    const level = t < T0.shove + .8 ? .02 : .3 + .6 * abs(sin(moved * .7)); drink.visible = level > .03; drink.scale.y = max(.02, level); drink.position.y = .06 + level / 2;
    slosh(pouring, t, [-3.85, 3.9, -1.6], [-3.85, 4.8, -1.3], {rate: 1.8, spread: .9});
    lever.rotation.z = (t > T0.snap && t < T0.arrest + .8) || (t > T0.hit && t < T0.hit + .9) ? -.95 : .25;
    // ---- hammer ----
    const banging = between(t, T0.slam, T0.arrest + .2, .1);
    shock.forEach((m, i) => { const u = ((t - T0.slam) * 1.6 + i / 3) % 1; m.visible = banging > .1; m.position.set(PX, 6 - 46 * (u < .5 ? u * 2 : 2 - u * 2), PZ); m.scale.setScalar(1 + .3 * sin(t * 30)); });
    const pulse = t > T0.slam ? (t - T0.slam) % .35 : 9;
    knock.visible = banging > .1 && pulse < .2; knock.position.set(PX, 6.7, .4); knock.scale.setScalar(max(.01, (1 - pulse * 4) * 1.6));
    leakA(banging, t, [PX, 2, -.8], [2.6, 3.6, .4], {rate: 2.4, spread: 1}); leakB(banging, t, [PX, -6, -.8], [-7, -4.4, .4], {rate: 2.6, spread: 1}); leakC(banging, t, [PX, 12.6, -.8], [PX, 12, 0], {rate: 2.6, spread: .1}); 
    bed.position.y = 9.6; sleepers.position.y = min(1.6, jump * .8) * abs(sin(t * 13)); sleepers.scale.y = 1 + .04 * sin(t * 1.9);
    teddy.position.y = 2 + min(1.8, jump) * abs(sin(t * 12)); teddy.rotation.z = jump * sin(t * 9) * .4;
    fridge.rotation.z = min(.05, jump * .04) * sin(t * 50);
    // ---- arrestor ----
    drop(arrestor, land(t, T0.arrest + .15), 5);
    const press = (w, k = 1) => t > w ? k * exp(-(t - w) * 2.6) * abs(cos((t - w) * 8)) : 0, squeeze = max(press(T0.hit), press(at('arrestor', 'thats') + .4, .7));
    piston.position.y = 1.02 + .95 * squeeze; airGap.scale.y = 2.4 - piston.position.y - .1; airGap.position.y = (2.5 + piston.position.y) / 2; under.scale.y = max(.05, piston.position.y - .1); under.position.y = piston.position.y / 2;
    // ---- warm, then not ----
    const cooled = after(t, T0.ice, .6);
    column.material.color.set(0xffffff).lerp(heapsColor(0xfff3b8), between(t, at('warm', 'warm'), T0.ice, .6)); under.material.color.copy(column.material.color);
    lumps(between(t, T0.lumps, T0.plates + .2, .3), t, [PX, -18, -.7], [PX, 6, -.7], {rate: .5, spread: .35});
    show(chiller, land(t, T0.plates), 6); show(tub, land(t, T0.ice - .1), 6);
    warmFlow(t * .7, chiller.visible ? run : 0); coldFlow(t * .7, chiller.visible ? run * cooled : 0);
    cubes.forEach((c, i) => { c.position.y = 2 + .1 * sin(t * 2 + i); });
    penguin.rotation.z = .08 * sin(t * 3); flippers.forEach((g, i) => { const joy = between(t, at('chill', 'thats'), begin[index.crumbs], .2); g.rotation.z = (i ? 1 : -1) * (.25 + .2 * sin(t * 5) + 1.5 * joy + .3 * joy * sin(t * 22)); });
    // ---- crumbs ----
    const messy = after(t, T0.crumbs, .8); crumbs.forEach((m, i) => { const on = clamp(messy * 1.8 - i / 40) * (1 - .55 * after(t, T0.vac + .4, 1) * (i % 2)); m.visible = on > .05; m.scale.setScalar(max(.01, on)); });
    const gone = after(t, T0.cone - .1, .3); show(vac, t < T0.cone + .4 ? land(t, T0.vac) * (1 - gone) : 0, 5); hose1.visible = vac.visible && gone < .5 && t > T0.vac + .3;
    const stuffed = after(t, T0.vac + .5, max(.5, T0.clog - T0.vac)); bag.scale.set(1 + .55 * stuffed, 1 + .6 * stuffed, 1 + .4 * stuffed); if (t > T0.clog) bag.scale.multiplyScalar(1 + .05 * sin(t * 40));
    vacEyes.forEach(g => { g.position.y = 1.65 + .6 * stuffed; g.position.z = .85 + .45 * stuffed; g.scale.setScalar(1 + .5 * after(t, T0.clog, .15)); });
    cough(between(t, T0.clog + .1, T0.cone, .15), t, [.7, 3, -.6], [.9, 6.5, 1.6], {rate: 1.6, spread: 2.6});
    drop(cyclone, land(t, T0.cone), 0 + 9); hose2.visible = t > T0.cone + .4;
    const swirl = cyclone.visible ? after(t, T0.cone + .6, .4) * (dead ? .1 : 1) * (1 - between(t, T0.boom, T0.wall, .1)) : 0;
    spinBits.forEach(([m, k], i) => { const u = (t * .55 + i / 26 + k * .2) % 1, y = 6.7 - 4.9 * u, r = (y > 5.2 ? 1.5 : .32 + 1.18 * (y - 2) / 3.2), a = t * 11 + i * 2.4 + u * 6; m.visible = swirl > .1; m.position.set(r * cos(a), max(1.75, y), min(0, r * sin(a)) * .9); });
    bin.children[1].position.y = 1.6 + .02 * sin(t * 20);
    // ---- dust and what dust does ----
    haze(between(t, at('cyclone', 'thats'), T0.boom, .8) * (t > T0.haze ? 1 : .35), t, [6.7, 8.4, -1.4], [6.7, 3.4, .2], {rate: .13, spread: 3.2, grow: .8});
    zap.visible = t > T0.spark && t < T0.boom + .1; zap.scale.setScalar(.7 + .5 * abs(sin(t * 40))); zap.rotation.z = floor(t * 20);
    const burst = t > T0.boom ? exp(-(t - T0.boom) * 1.7) * min(1, (t - T0.boom) * 16) : 0; bang.visible = burst > .1; bang.scale.setScalar(max(.01, burst * 1.5)); bang.rotation.z = floor(t * 10) * .4;
    const ruined = t > T0.boom + .06, fly = max(0, t - T0.boom);
    shelfStuff.visible = !ruined; soot.visible = ruined && t < at('steam') + 90;
    outer.position.set(10.2 + (ruined ? 34 * fly : 0), 4.5 + (ruined ? 15 * fly - 9 * fly * fly : 0), -4.2); outer.rotation.z = ruined ? -4 * fly : 0; outer.visible = fly < 3 && t < T0.wall;
    smoke(max(between(t, T0.boom + .2, T0.wall + .5, .4), between(t, T0.blast, T0.blast + 1.6, .2) * .6), t, [8, 4, -1], [12, 13, 0], {rate: .5, spread: 5, grow: 1.6});
    drop(vent, land(t, T0.wall + .1), 12);
    const swing = t > T0.blast ? exp(-(t - T0.blast) * 1.1) * min(1, (t - T0.blast) * 12) : 0; flap.rotation.z = 1.9 * swing;
    flames(between(t, T0.blast, T0.blast + .75, .1), t, [9.5, 4.4, -2.6], [21, 5.6, -2.4], {rate: 2.6, spread: 2.4});
    const first = t > T0.boom + .12 ? t - T0.boom - .12 : -1, second = t > T0.blast + .18 ? t - T0.blast - .18 : -1, gt = second >= 0 ? second : first, air = gt >= 0 && gt < 1.5 ? gt : -1;
    gnome.position.set(16.5 + (air >= 0 ? 9 * air : gt >= 1.5 && t < T0.wall + .8 ? 0 : 0), air >= 0 ? 24 * air - 16 * air * air : 0, -2); gnome.rotation.z = air >= 0 ? -air * 12.57 / 1.5 * 1.5 : 0;
    gnomeEyes.forEach(m => m.scale.setScalar(first >= 0 ? 1.7 : 1));
    // ---- power ----
    show(plant, land(t, T0.plant), 8); drop(stack, after(t, T0.plant + .1, .6), -30);
    const swell = track([[0, 0], [T0.swell, 1, 1.6], [T0.pop, 0, .5], [at('valve', 'thats') + .5, .4, .4], [at('valve', 'thats') + .9, 0, .3]])(t);
    boiler.scale.setScalar(1 + swell * (.17 + .04 * sin(t * 34))); needle.rotation.z = 2 - 4 * clamp(swell * .9 + .15) + .1 * sin(t * 20);
    const on = after(t, at('steam', 'plant') + .4, .4); rotor.rotation.x = max(0, t - T0.plant) * 13; furnace.forEach((f, i) => f(on, t + i * .3, [5.4 + i * 1.25, -10.2, -1.2], [5.4 + i * 1.25, -9.1, -1.1], {rate: 1.7, spread: .5}));
    boiling.forEach((f, i) => f(on * (.45 + .6 * swell), t + i * .37, [5.5 + i * 1.15, -6.7, -1.5], [5.5 + i * 1.15, -5.3, -1.3], {rate: 1.3, spread: .55, grow: 1.2}));
    steamFlow(t * .9, on); chimney(on, t, [14.6, 26.4, -9], [22, 36, -9], {rate: .35, spread: 3, grow: 1.7});
    glitch(between(t, T0.dark, T0.dark + 1, .1), t, [-6.4, 7.8, -3], [-6, 5, -1], {rate: 2, spread: 3});
    // ---- the lid ----
    drop(lidGroup, land(t, T0.lid + .1), 3);
    const pops = [T0.pop, at('valve', 'thats') + .9].reduce((a, w, i) => max(a, t > w ? exp(-(t - w) * (i ? 3 : 1.8)) : 0), 0), jitter = t > T0.lid + .6 && t < T0.pop ? .05 * abs(sin(t * 44)) : 0;
    disc.position.y = .75 + .55 * pops + jitter; coil.position.y = .85 + .55 * pops + jitter; coil.scale.y = 1.12 - .55 * pops - jitter;
    relief(pops, t, [6.2, -3.3, -1.8], [6.4, -.9, .8], {rate: 1.9, spread: 4, grow: 1.5});
    // ---- leftovers ----
    drop(duct, after(t, T0.oven, .4), -14); drop(oven, land(t, at('heat', 'oven') - .25), 6); const hotOven = after(t, at('heat', 'oven') + .3, .5);
    heatFlow(t * .22, after(t, T0.oven + .5, .4)); fire.material.color.setHex(0x3a2b2b).lerp(heapsColor(0xffa53a), hotOven * (.85 + .15 * sin(t * 11)));
    baking.visible = hotOven > .3; aroma(between(t, T0.smell, at('again', 'you') - .3, .5), t, [-8.4, 3.9, -1.4], [-7.4, 8.4, -.6], {rate: .4, spread: 2, grow: 1.4});

    // ---- mouse ----
    const facing = track([[0, .5], [T0.straw + .5, .75, .4], [T0.pump, .3, .3], [T0.snap - .4, .8, .2], [T0.slam, 0, .15], [at('warm'), .7, .3], [T0.lumps, 0, .2], [at('crumbs'), .2, .3], [T0.cone, .9, .4], [T0.boom, .9, .1], [at('steam'), .2, .3], [at('again', 'looks'), -.75, .25], [at('again', 'looks', 1), -.02, .25], [at('again', 'so'), .8, .3]])(t);
    const hop = jump * .5 * abs(sin(t * 15)), sucks = between(t, T0.suck, T0.pump, .3), strain = between(t, T0.jet, T0.pump, .3), gulp = between(t, T0.shove + .9, T0.snap - .4, .2) + between(t, at('chill', 'ice') + 1, at('crumbs'), .3);
    mouse.position.set(-5.75 + (sucks ? .1 : 0), 3.2 + hop, -1.9 + .2); mouse.rotation.y = facing; mouse.scale.setScalar(1.12 + .08 * gulp * abs(sin(t * 8)));
    mBody.scale.set(1 + .12 * strain, 1 - .06 * strain + .015 * sin(t * 3), 1 + .12 * strain); mHead.rotation.set(.08 * sin(t * 1.7) + .3 * sucks * 0, .1 * sin(t * .9), strain * .06 * sin(t * 50));
    cheeks.forEach((m, i) => m.scale.setScalar(.55 + .5 * sucks + 1.1 * strain * (1 + .1 * sin(t * 40)) + .5 * gulp * abs(sin(t * 8 + i))));
    mEars.forEach((g, i) => { g.rotation.z = (i ? 1 : -1) * (-.1 + .12 * sin(t * 2.3 + i) + .5 * strain - .4 * min(1, jump)); });
    const shut = (t * .9 + .4) % 3.4 < .1 ? .1 : strain > .5 ? .35 : t > at('again', 'you') - .4 && t < T0.give ? 1.25 : 1 + .35 * min(1, jump); mEyes.forEach(([g, q]) => { g.scale.y = shut; q.position.x = .05 * sin(t * .8); });
    tail.rotation.y = .4 * sin(t * 2.1); tail.rotation.z = .2 * sin(t * 2.9);
    const cheer = names.reduce((a, [n]) => max(a, between(t, at(n, 'thats'), begin[index[n] + 1], .15)), 0), want = [at('cookie', 'want') - .1, at('cookie', 'want', 1), at('crumbs', 'want'), at('steam', 'want')].reduce((a, w) => max(a, between(t, w, w + 1, .15)), 0), nibble = max(between(t, 0, at('cookie', 'milk'), .2), between(t, at('crumbs'), T0.vac, .2), after(t, T0.give + .8, .3));
    const note = max(0, 1 - cheer - want - nibble - sucks);
    const stare = between(t, at('again', 'you') - .4, T0.give - .1, .25);
    const shoulder = s => v3(.5 * s, 1.15, .1), rest = s => v3(.62 * s, .62, .35);
    mArms.forEach(([s, b, h]) => {
      const goal = rest(s), mix = (q, k) => goal.lerp(q, clamp(k));
      if (s < 0) mix(v3(-.3, .95, .72), note * (1 - stare)); else mix(v3(.25 + .1 * sin(t * 13), 1, .85), note * (1 - stare));
      mix(v3(.2 * s, 1.25, .85), nibble); mix(s > 0 ? v3(1.15, 1.75 + .1 * sin(t * 14), .5) : rest(s), want); mix(v3(.95 * s, 2.1 + .12 * sin(t * 16), .2), cheer); mix(v3(.3 * s, 1.6, .85), sucks); mix(v3(.9 * s, 1.9, .3), min(1, jump));
      const a = shoulder(s); b.position.copy(a).lerp(goal, .5); b.scale.y = max(.05, a.distanceTo(goal)); b.quaternion.setFromUnitVectors(v3(0, 1), goal.clone().sub(a).normalize()); h.position.copy(goal);
      if (s < 0) { clip.position.copy(goal).add(v3(.1, .15, .08)); clip.rotation.set(-.35, .2, .1 + cheer); clip.visible = nibble < .5 && sucks < .5 && stare < .5; }
    });
    heap.forEach((c, i) => { c.visible = i < 1 + 8 * after(t, T0.crumbs - .4, .6); });
    spray(nibble * (t < at('crumbs') ? .6 : 1), t, [-5.3, 5.1, -.7], [-4.6, 3.5, .2], {rate: 1.5, spread: 1.8});
    held.visible = nibble > .5; held.position.set(0, 1.35, .98); held.scale.setScalar(max(.3, t < at('crumbs') ? 1 - .4 * smooth(t / 3) : 1)); lidHat.position.y = .43 + min(.9, jump * .6) * abs(sin(t * 12)); lidHat.rotation.z = .1 * sin(t * 2);

    // ---- kid ----
    const weary = clamp(t / (END * .8)), hand = max(between(t, -1, 1.4, .6), between(t, T0.give, END + 1, .4));
    let k = {...POSES.rest, turn: -.75, look: [.1, .35], mouth: .5 - 1.1 * weary, brow: .3 - .8 * weary, lean: .03 + .1 * weary, tilt: .05 * sin(t * 1.3) + .06 * weary};
    k = blend(k, {...k, left: [.05, .62, .42], right: [-.12, .66, .42], mouth: .9 - weary}, hand);
    k = blend(k, {...POSES.shrug, turn: -.4, look: [.3, .3], mouth: -.4, brow: .8}, max(between(t, T0.jet, T0.pump, .2), between(t, T0.lumps, T0.plates, .2)));
    k = blend(k, {...k, left: [.14, .95, .12], right: [-.14, .95, .12], look: [0, -.3], mouth: -1, brow: 1, turn: -.2}, max(min(1, jump), banging, between(t, T0.boom, at('vent'), .1)));
    k = blend(k, {...k, right: [-.2, .72 + .14 * sin(t * 15), .3], turn: .6, look: [.1, .1]}, [T0.pump, T0.arrest, T0.plates, T0.cone, T0.wall, T0.lid].reduce((a, w) => max(a, between(t, w - .1, w + 1.3, .15)), 0));
    k = blend(k, {...POSES.rest, right: [-.06, .82, .2], turn: 0, look: [0, 0], brow: .5, mouth: .4}, between(t, at('heat', 'raised') - .2, T0.oven, .2));
    k = blend(k, {...POSES.slump, turn: 0, look: [0, 0], brow: -.2, mouth: -.35, lean: .05}, between(t, at('again', 'looks'), at('again', 'so'), .3) + after(t, at('again', 'know'), .3) * .85);
    kid.pose({...k, x: .55, y: .02 + hop * .5, z: -2.4}, t);
    const palm = kid.hand('left', v3(0, 0)); handed.visible = hand > .5 && !(t > T0.give + .9) && t < at('cookie', 'hes') + .3; handed.position.copy(palm).add(v3(-.3, .3, .3));
    // ---- cat ----
    cat.position.y = 6 + min(1.4, jump * .7) * abs(sin(t * 14)); catHead.rotation.set(.25, -.75 + 1.4 * between(t, T0.cone, at('steam'), .4) + .1 * sin(t), .06 * sin(t * 1.1)); catTail.rotation.x = .3 * sin(t * 2.2); catTail.rotation.z = .25 * sin(t * 1.7);
    const alarm = min(1, jump) + between(t, T0.jet, T0.pump, .2) * .3; catEyes.forEach(([g, q]) => { g.scale.y = (t % 4.3 < .12 ? .1 : .55 + .75 * min(1, alarm)); q.scale.setScalar(1 + min(1, alarm)); });
    worms.forEach((g, i) => { g.position.x = [-14, 13.5, -12][i] + .6 * sin(t * .6 + i); g.children.forEach((m, j) => { m.position.y = .13 * sin(t * 4 + j * 1.3 + i); }); });
    jaw.rotation.z = between(t, T0.slam, T0.arrest, .1) * .25 * sin(t * 25);

    page(scene, camera);
    const tags = names.flatMap(([n, text, x, y, z]) => {
      const from = at(n, 'thats'), end = begin[index[n] + 1], u = t < from ? 0 : min(1, land(t, from)) * (1 - after(t, end + .2, .18));
      return u > .02 ? [{text, x: 540, y: 300, to: project(x, y, z), grow: u, size: text.includes('\n') ? 122 : 116}] : [];
    });
    const mark = between(t, at('straw', 'thirtythree') - .1, T0.jet, .2);
    if (mark > .02) { const [mx, my] = project(PX + 1.1, SURFACE + 33, -.8); tags.push({text: '33 FEET', x: 750, y: my - 170, to: [mx, my], grow: mark, size: 108, color: '#ffffff'}); }
    if (sleepers && view.d > 60 && !(jump > .2)) for (let i = 0; i < 3; i++) { const u = (t * .45 + i / 3) % 1, [zx, zy] = project(-7 + u * 1.2, 13 + u * 4, -2); tags.push({text: 'z', x: zx, y: zy, grow: .9 * sin(u * PI), size: 2600 / view.d + 18, color: '#ffffff'}); }
    return tags;
  };
  function heapsColor(hex) { return (heapsColor.c ??= new T.Color()).setHex(hex); }
}
