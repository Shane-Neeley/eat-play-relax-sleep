// The mouse as told to the police. The house, mouse and props come from the
// companion classic scene. The words, evidence tags and officer are the parody.
import {person, POSES, blend, cues} from './stage.mjs';
import {toon, inked, chevrons, along} from './toon.mjs';

const {sin, cos, PI, abs, min, max, floor, exp} = Math;
const clamp = v => max(0, min(1, v));
const smooth = v => { const u = clamp(v); return u * u * (3 - 2 * u); };

// Warm storybook cottage palette
const CREAM = 0xfaf0dd, SAGE = 0x90ba99, TILE_BLUE = 0xa2d4ee, OAK = 0xc98a55, BIRCH = 0xe1bc86;
const ROOF = 0xc65b3f, COBALT = 0x2f68bd, MUSTARD = 0xe9b43c, CORAL = 0xe86c5a, SCARF = 0xd93b3b;
const FUR = 0xb8b0a8, FUR_LIGHT = 0xefe6dc, PINK = 0xf4a5b3, METAL = 0xd4dde7;
const WOOD = 0x8c5633, COOKIE_TAN = 0xd4944c, CHOC = 0x472816, CARD = 0xc79963, RED = 0xe83b35;

export function create(T, renderer, plan) {
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFShadowMap;
  const paint = toon(T), page = inked(T, renderer), scene = new T.Scene();
  const glow = (color, opacity = 1) =>
    new T.MeshBasicMaterial({color, side: T.DoubleSide, transparent: opacity < 1, opacity});
  const glassMat = (color, opacity = 0.34) =>
    new T.MeshToonMaterial({color, transparent: true, opacity, side: T.DoubleSide});
  const camera = new T.PerspectiveCamera(25, 1080 / 1920, 1, 900);
  const v3 = (x, y, z = 0) => new T.Vector3(x, y, z);

  // ---- deterministic clock tied to spoken words ----
  const begin = plan.beats.reduce((a, b) => [...a, a.at(-1) + b.seconds], [0]);
  const index = Object.fromEntries(plan.beats.map((b, i) => [b.scene, i]));
  const heard = plan.beats.map(cues);
  const at = (name, word, nth = 0) => begin[index[name]] + (word ? heard[index[name]](word, nth) : 0);
  const after = (t, from, d = .3) => smooth((t - from) / d);
  const land = (t, from, dur = .48) => {
    const u = (t - from) / dur;
    return u <= 0 ? 0 : u >= 1 ? 1 : 1 - (1 - u) ** 3 * cos(u * 8.5);
  };
  const trackVec = keys => t => {
    let q = keys[0].slice(1, -1);
    for (const k of keys.slice(1)) {
      const u = smooth((t - k[0]) / (k[k.length - 1] ?? .45));
      q = q.map((v, i) => v + (k[i + 1] - v) * u);
    }
    return q;
  };

  // ---- geometry helpers ----
  const group = (parent, x = 0, y = 0, z = 0) => { const g = new T.Group(); g.position.set(x, y, z); parent.add(g); return g; };
  function put(parent, geometry, color, x = 0, y = 0, z = 0, options) {
    const m = new T.Mesh(geometry, color?.isMaterial ? color : paint(color, options));
    m.position.set(x, y, z);
    m.castShadow = m.receiveShadow = true;
    parent.add(m);
    return m;
  }
  const box = (p, c, x, y, z, w, h, d) => put(p, new T.BoxGeometry(w, h, d), c, x, y, z);
  const ball = (p, c, x, y, z, r) => put(p, new T.SphereGeometry(r, 22, 16), c, x, y, z);
  function rod(p, c, x, y, z, r, length, axis = 'y', r2 = r) {
    const m = put(p, new T.CylinderGeometry(r2, r, length, 24), c, x, y, z);
    if (axis === 'x') m.rotation.z = PI / 2;
    if (axis === 'z') m.rotation.x = PI / 2;
    return m;
  }
  let seed = 1985;
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  const plain = m => { m.userData.ink = 0; m.castShadow = m.receiveShadow = false; return m; };

  function puffs(parent, n, color, size, edge = 0x14131c) {
    const g = new T.SphereGeometry(1, 12, 10), items = [];
    for (let i = 0; i < n; i++) {
      const m = group(parent);
      const a = new T.Mesh(g, glow(color));
      const b = new T.Mesh(g, new T.MeshBasicMaterial({color: edge, side: T.BackSide}));
      b.scale.setScalar(1.16);
      m.add(b, a);
      m.traverse(o => o.layers.set(1));
      items.push([m, random(), random() - .5, random() - .5]);
    }
    return (on, t, from, to, {spread = 1, rate = 1, grow = 1} = {}) => items.forEach(([m, k, a, b], i) => {
      const u = (t * rate + i / n + k * .15) % 1;
      m.visible = on > .02;
      m.position.set(
        from[0] + (to[0] - from[0]) * u + a * spread * u * 2,
        from[1] + (to[1] - from[1]) * u + b * spread * u * 1.4,
        from[2] + (to[2] - from[2]) * u + a * spread * .6
      );
      m.scale.setScalar(max(.001, on * size * (.55 + k * .55) * (.45 + u * grow) * min(1, (1 - u) * 3.2)));
    });
  }

  function sparkle(parent, color, size) {
    const s = new T.Shape();
    for (let i = 0; i <= 8; i++) {
      const r = size * (i % 2 ? .32 : 1), a = i * PI / 4;
      s[i ? 'lineTo' : 'moveTo'](r * cos(a), r * sin(a));
    }
    const g = group(parent);
    const out = new T.Mesh(new T.ShapeGeometry(s), glow(0x14131c)); out.scale.setScalar(1.22); out.layers.set(1);
    const fill = new T.Mesh(new T.ShapeGeometry(s), glow(color)); fill.position.z = .04; fill.layers.set(1);
    g.add(out, fill);
    return g;
  }

  // ---- sunny storybook sky & yard ----
  const sky = document.createElement('canvas');
  sky.width = 4; sky.height = 512;
  const c2 = sky.getContext('2d'), fade = c2.createLinearGradient(0, 0, 0, 512);
  [[0, '#4ca2e6'], [.5, '#96d1f7'], [.8, '#edf6fc'], [1, '#fff5df']].forEach(q => fade.addColorStop(...q));
  c2.fillStyle = fade; c2.fillRect(0, 0, 4, 512);
  scene.background = new T.CanvasTexture(sky);
  scene.background.colorSpace = T.SRGBColorSpace;

  scene.add(new T.HemisphereLight(0xfffaf2, 0xcad4e4, 1.4));
  const sun = new T.DirectionalLight(0xfff3da, 1.55);
  sun.position.set(24, 48, 36);
  sun.target.position.set(0, 8, -2);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, {left: -26, right: 26, top: 28, bottom: -10, far: 140});
  sun.shadow.bias = -.0018; sun.shadow.normalBias = .07; sun.shadow.radius = 2;
  scene.add(sun, sun.target);

  const yard = group(scene);
  const lawn = put(yard, new T.CircleGeometry(280, 64), 0x82c26c, 0, -.05, 0);
  lawn.rotation.x = -PI / 2; lawn.castShadow = false;
  for (let i = 0; i < 9; i++) {
    const x = -90 + i * 24 + (random() - .5) * 10;
    const hill = plain(ball(yard, glow([0x78ba79, 0x69ab6f, 0x87c482][i % 3]), x, -14, -75 - random() * 25, 28 + random() * 14));
    hill.scale.set(1.6, .7, .7);
  }
  const clouds = [];
  for (let i = 0; i < 7; i++) {
    const g = group(yard, -55 + i * 20, 27 + (i % 3) * 6, -55 - (i % 2) * 14);
    for (let j = 0; j < 4; j++) plain(ball(g, glow(0xffffff), (j - 1.5) * 2.6, (j % 2) * 1.1, 0, 2.1 + random() * 1.1));
    clouds.push([g, g.position.x]);
  }
  for (const [tx, tz, s] of [[-19, -8, 1.1], [-22, 3, .85], [19.5, -7, 1.15], [22, 4, .8]]) {
    const tg = group(yard, tx, 0, tz);
    rod(tg, 0x7c4f31, 0, 2.6 * s, 0, .65 * s, 5.2 * s);
    ball(tg, 0x45995a, 0, 6.8 * s, 0, 3.1 * s).scale.set(1, 1.05, .9);
    ball(tg, 0x56af68, 1.5 * s, 5.6 * s, .8 * s, 2.1 * s);
    ball(tg, 0x3b874e, -1.4 * s, 5.8 * s, -.5 * s, 2.2 * s);
  }
  box(yard, 0xd8cfc2, 0, .06, 2.2, 29, .14, 13);

  // ---- TWO-STORY ARCHITECTURAL CUTAWAY HOUSE ----
  const house = group(scene);
  box(house, 0x8f877e, 0, .2, -2.5, 27.6, .45, 7.6);
  box(house, OAK, 0, .46, -2.5, 26.2, .16, 6.8);
  box(house, WOOD, 0, 8.5, -2.5, 26.6, .55, 7.0);
  box(house, WOOD, 0, 16.85, -2.5, 26.8, .5, 7.1);
  box(house, CREAM, -13.1, 8.6, -2.5, .6, 16.9, 7.0);
  box(house, CREAM, 13.1, 8.6, -2.5, .6, 16.9, 7.0);
  for (const x of [-13.1, 13.1]) box(house, 0x5e534b, x, 8.6, 1.03, .62, 16.92, .08);
  box(house, 0x5e534b, 0, 8.5, 1.03, 26.8, .57, .08);
  box(house, 0x5e534b, 0, 16.85, 1.03, 26.8, .52, .08);
  box(house, 0x5e534b, 0, .25, 1.03, 27.6, .52, .08);
  box(house, 0xf4f2e1, -6.5, 4.4, -5.8, 12.8, 7.9, .35);
  box(house, 0xfef3df, 6.5, 4.4, -5.8, 12.8, 7.9, .35);
  box(house, 0xe6f5fc, -6.5, 12.7, -5.8, 12.8, 7.9, .35);
  box(house, 0xf8eed9, 6.5, 12.7, -5.8, 12.8, 7.9, .35);
  box(house, CREAM, 0, 6.9, -2.5, .45, 2.7, 6.7);
  box(house, CREAM, 0, 2.7, -5.1, .45, 4.6, 1.4);
  box(house, CREAM, 0, 15.1, -2.5, .45, 2.9, 6.7);
  box(house, CREAM, 0, 11.2, -5.1, .45, 4.8, 1.4);

  // Terracotta roof + chimney
  const gable = new T.Shape([v3(-14.6, 17.0), v3(0, 23.6), v3(14.6, 17.0), v3(13.0, 17.0), v3(0, 22.4), v3(-13.0, 17.0)]);
  put(house, new T.ExtrudeGeometry(gable, {depth: 7.8, bevelEnabled: false}), ROOF, 0, 0, -6.4);
  const atticTri = new T.Shape([v3(-13.0, 17.05), v3(0, 22.4), v3(13.0, 17.05)]);
  put(house, new T.ExtrudeGeometry(atticTri, {depth: .4, bevelEnabled: false}), 0xeadcc6, 0, 0, -5.7);
  rod(house, 0x5c4333, 0, 19.4, -5.25, 1.25, .22, 'z');
  rod(house, 0x9cd6f7, 0, 19.4, -5.2, 1.0, .24, 'z');
  box(house, 0xa84532, 8.6, 21.8, -3.6, 2.2, 4.8, 2.2);
  box(house, 0x823426, 8.6, 24.3, -3.6, 2.55, .45, 2.55);

  for (let i = 0; i < 11; i++) {
    box(house, 0xb87a46, 1.6 - i * .34, .9 + i * .72, -4.4, 1.15, .36, 1.5);
  }
  for (let ix = 0; ix < 6; ix++) for (let iz = 0; iz < 3; iz++) {
    if ((ix + iz) % 2 === 0) box(house, SAGE, -11.5 + ix * 2.0, .56, -4.5 + iz * 2.0, 1.96, .04, 1.96);
  }
  box(house, TILE_BLUE, -6.5, 8.8, -2.5, 12.4, .08, 6.5);
  box(house, 0x7cb8db, -6.5, 10.3, -5.58, 12.4, 3.0, .06);
  box(house, BIRCH, 6.5, 8.8, -2.5, 12.4, .08, 6.5);

  // Subtle sunny gold sparkle highlights per room as the mouse sweeps through every room
  const roomShine = [
    [-6.5, 8.92, -2.4, 12.2, 6.2],
    [6.5, 8.92, -2.4, 12.2, 6.2],
    [6.5, .64, -2.4, 12.2, 6.2],
    [-6.5, .64, -2.4, 12.2, 6.2],
  ].map(([x, y, z, w, d]) => {
    const m = new T.Mesh(new T.PlaneGeometry(w, d), glow(0xffe178, 0.28));
    m.rotation.x = -PI / 2; m.position.set(x, y, z); m.layers.set(1); m.visible = false;
    house.add(m);
    return m;
  });

  // ---- ROOM 1: KITCHEN ----
  const fridge = group(house, -10.5, .55, -3.4);
  box(fridge, COBALT, 0, 3.2, 0, 3.2, 6.4, 2.8);
  box(fridge, 0x3b78cf, 0, 5.15, 1.44, 3.0, 2.05, .2);
  box(fridge, 0x3b78cf, 0, 2.0, 1.44, 3.0, 3.9, .2);
  rod(fridge, METAL, 1.15, 4.9, 1.68, .09, 1.1);
  rod(fridge, METAL, 1.15, 3.0, 1.68, .09, 1.6);

  box(house, 0x6ea07c, -4.6, 1.7, -4.6, 6.8, 2.3, 1.8);
  box(house, 0xf6ebd9, -4.6, 2.92, -4.55, 7.1, .22, 2.0);
  box(house, 0xffffff, -4.6, 5.4, -5.58, 3.4, 2.6, .16);
  box(house, 0x9fd8f9, -4.6, 5.4, -5.53, 3.0, 2.2, .12);
  box(house, 0xffffff, -4.6, 5.4, -5.45, .14, 2.3, .14);
  box(house, 0xffffff, -4.6, 5.4, -5.45, 3.1, .14, .14);
  const jar = group(house, -6.9, 3.05, -4.4);
  rod(jar, glassMat(0xeef8ff, .42), 0, .65, 0, .58, 1.25);
  rod(jar, CORAL, 0, 1.35, 0, .62, .22);
  ball(jar, CORAL, 0, 1.56, 0, .18);
  for (let i = 0; i < 4; i++) rod(jar, COOKIE_TAN, (i % 2 - .5) * .22, .26 + i * .22, 0, .32, .12);

  const table = group(house, -3.7, .55, -1.4);
  box(table, OAK, 0, 2.25, 0, 4.4, .24, 2.6);
  for (const sx of [-1.8, 1.8]) for (const sz of [-.95, .95]) box(table, WOOD, sx, 1.1, sz, .28, 2.2, .28);
  const stepBox = group(table, -.2, 2.38, .15);
  box(stepBox, 0xd8a86a, 0, .55, 0, 1.1, 1.1, 1.0);
  box(stepBox, 0xb8864c, 0, .55, .51, .92, .92, .04);

  function makeCookie(parent, x, y, z, scale = 1) {
    const g = group(parent, x, y, z);
    rod(g, COOKIE_TAN, 0, .1, 0, .56 * scale, .2 * scale);
    for (const [cx, cz] of [[-.22, .15], [.18, .2], [0, -.04], [-.18, -.22], [.25, -.14], [.05, .3]]) {
      ball(g, CHOC, cx * scale, .19 * scale, cz * scale, .085 * scale);
    }
    return g;
  }
  rod(table, 0xffffff, -.8, 2.4, .1, .86, .08);
  const cookie1 = makeCookie(table, -.8, 2.44, .1, 1.0);
  const milkGroup = group(table, .75, 2.38, -.15);
  const milkLiquid = rod(milkGroup, 0xfffdf8, 0, 1.02, 0, .56, 2.02);
  rod(milkGroup, glassMat(0xdaf1ff, .36), 0, 1.18, 0, .64, 2.36);
  rod(milkGroup, 0xffffff, 0, .06, 0, .64, .12);
  const strawGroup = group(milkGroup);
  const strawPath = along(T, [[0, .18, 0], [0, 1.4, 0], [0, 2.75, 0], [-.35, 3.05, .15], [-.95, 3.1, .35]]);
  put(strawGroup, new T.TubeGeometry(strawPath, 36, .095, 10), 0xfff7f4);
  for (let i = 0; i < 6; i++) {
    const pt = strawPath.getPointAt(.15 + i * .14);
    rod(strawGroup, RED, pt.x, pt.y, pt.z, .105, .14);
  }
  const sipFlow = chevrons(T, milkGroup, strawPath, 0x5ab8ff, {count: 5, size: .24, lift: .18});
  const napkin = group(table, -1.65, 2.42, .6);
  box(napkin, 0xfffaf2, 0, .04, 0, .95, .08, .95).rotation.y = .28;
  box(napkin, 0xded4c3, 0, .09, 0, .86, .03, .08).rotation.y = .28;

  const milk2 = group(table, .75, 2.38, -.15);
  rod(milk2, 0xfffdf8, 0, 1.02, 0, .56, 2.02);
  rod(milk2, glassMat(0xdaf1ff, .36), 0, 1.18, 0, .64, 2.36);
  rod(milk2, 0xffffff, 0, .06, 0, .64, .12);
  const cookie2 = makeCookie(table, -.8, 2.44, .1, 1.05);

  // ---- ROOM 2: BATHROOM ----
  const vanity = group(house, -6.2, 8.85, -3.9);
  box(vanity, 0xf2f4f7, 0, 1.25, 0, 3.8, 2.5, 1.8);
  box(vanity, 0xd8e6f0, 0, 2.56, .05, 4.0, .18, 2.0);
  rod(vanity, 0x8bb6d1, 0, 2.66, .1, .75, .05);
  rod(vanity, METAL, 0, 2.95, -.55, .1, .65);
  rod(vanity, METAL, 0, 3.22, -.32, .08, .48, 'z');
  const mirror = group(house, -6.2, 13.7, -5.42);
  box(mirror, MUSTARD, 0, 0, 0, 3.6, 3.3, .22);
  box(mirror, 0xbfe7fa, 0, 0, .08, 3.1, 2.8, .12);
  const mirrorFace = group(mirror, 0, -.25, .17);
  ball(mirrorFace, FUR, 0, 0, 0, .48).scale.set(1, .95, .2);
  for (const s of [-1, 1]) {
    rod(mirrorFace, FUR, s * .38, .36, -.01, .28, .08, 'z');
    rod(mirrorFace, PINK, s * .38, .36, .03, .18, .05, 'z');
    ball(mirrorFace, 0xffffff, s * .16, .1, .09, .1);
    ball(mirrorFace, 0x16151f, s * .16, .1, .14, .055);
  }
  ball(mirrorFace, PINK, 0, -.04, .12, .085);
  const mirrorMustache = group(mirrorFace, 0, -.18, .13);
  for (const s of [-1, 1]) ball(mirrorMustache, 0xffffff, s * .15, 0, 0, .1).scale.set(1.6, .75, .35);
  const mirrorHair = put(mirrorFace, new T.TubeGeometry(along(T, [[.04, .44, .02], [.14, .7, .02], [-.02, .94, .02], [.16, 1.1, .02]]), 12, .045, 8), 0x473f3a);
  box(mirror, 0xffffff, -.95, .65, .18, .18, 1.4, .04).rotation.z = -.45;
  box(mirror, 0xffffff, .9, -.45, .18, .12, 1.0, .04).rotation.z = -.45;
  // Clean storybook sparkles around the mirror (no sci-fi laser cone!)
  const mSpark1 = sparkle(mirror, 0xfff3a8, .32); mSpark1.position.set(-1.1, .95, .26);
  const mSpark2 = sparkle(mirror, 0xffffff, .26); mSpark2.position.set(1.05, .75, .26);

  const tub = group(house, -10.8, 8.85, -2.5);
  box(tub, 0xffffff, 0, 1.0, 0, 2.6, 1.5, 3.6);
  box(tub, 0xd4eaf7, 0, 1.65, 0, 2.2, .35, 3.1);

  // Articulated 3D Silver Nail Scissors + hair fuzz on bathroom tile
  const scissors = group(house, -5.3, 12.6, -2.9);
  const bladeA = group(scissors), bladeB = group(scissors);
  box(bladeA, METAL, .45, 0, .03, 1.15, .14, .05);
  put(bladeA, new T.TorusGeometry(.22, .055, 8, 18), METAL, -.34, .18, .03);
  box(bladeB, METAL, .45, 0, -.03, 1.15, .14, .05);
  put(bladeB, new T.TorusGeometry(.22, .055, 8, 18), METAL, -.34, -.18, -.03);
  rod(scissors, MUSTARD, 0, 0, 0, .07, .16, 'z');
  const hairPile = group(house, -6.2, 8.9, -2.2);
  const hairs = [];
  for (let i = 0; i < 18; i++) {
    const a = random() * 2 * PI, r = .4 + random() * 2.2;
    const h = box(hairPile, 0x7a736e, cos(a) * r, .06, sin(a) * r, .34, .07, .1);
    h.rotation.y = random() * PI;
    hairs.push(h);
  }

  // ---- ROOM 3: LIVING ROOM ----
  box(house, 0xd96b4e, 6.2, .57, -1.6, 8.4, .05, 4.4);
  box(house, MUSTARD, 6.2, .59, -1.6, 7.2, .05, 3.4);
  const chair = group(house, 9.6, .55, -2.5);
  box(chair, MUSTARD, 0, 1.0, 0, 3.4, 1.4, 3.0);
  box(chair, MUSTARD, 0, 2.5, -1.15, 3.4, 2.4, .75);
  for (const s of [-1, 1]) box(chair, 0xd49c26, 1.55 * s, 1.75, .1, .55, 1.3, 2.8);
  const lamp = group(house, 11.7, .55, -4.3);
  rod(lamp, WOOD, 0, 2.6, 0, .1, 5.2);
  rod(lamp, WOOD, 0, .1, 0, .6, .16);
  rod(lamp, 0xfff0be, 0, 5.4, 0, .95, 1.15, 'y', .55);
  const pot = group(house, 2.1, .55, -4.7);
  rod(pot, CORAL, 0, .55, 0, .45, 1.1, 'y', .6);
  for (let i = 0; i < 4; i++) ball(pot, 0x45995a, cos(i * 1.6) * .45, 1.45 + (i % 2) * .3, sin(i * 1.6) * .45, .52);

  const broom = group(house);
  rod(broom, 0xc7894c, 0, 1.7, 0, .1, 3.5);
  box(broom, 0xe8b948, 0, .18, 0, 1.15, .65, .34);
  box(broom, CORAL, 0, .48, 0, 1.0, .14, .36);
  const bucket = group(house, 2.5, .55, -4.2);
  rod(bucket, 0x3b8be8, 0, .68, 0, .58, 1.35, 'y', .76);
  rod(bucket, 0x8ed6ff, 0, 1.24, 0, .66, .08);
  const mop = group(house);
  rod(mop, 0xc7894c, 0, 1.7, 0, .09, 3.4);
  ball(mop, 0xf2f6fa, 0, .16, 0, .55).scale.set(1.3, .6, 1.1);
  const puddles = [
    [-6.0, .6, -.5, 2.4], [-2.5, .6, -2.0, 1.8], [3.6, .62, -.8, 2.1], [6.6, .62, -.6, 2.2], [-6.5, 8.86, -1.6, 1.9],
  ].map(([x, y, z, r]) => {
    const m = rod(house, glassMat(0x52b6ff, .62), x, y, z, r, .04);
    m.scale.set(1.2, 1, .72); m.visible = false;
    return m;
  });

  const napBox = group(house, 5.2, .55, -.4);
  box(napBox, CARD, 0, .62, 0, 2.7, 1.24, 2.1);
  box(napBox, 0x8a643d, 0, 1.08, 0, 2.42, .45, 1.82);
  const flapL = box(napBox, CARD, -1.6, 1.28, 0, .65, .08, 2.05); flapL.rotation.z = .35;
  const flapR = box(napBox, CARD, 1.6, 1.28, 0, .65, .08, 2.05); flapR.rotation.z = -.35;
  const pillow = ball(napBox, 0xfffdf8, -.68, 1.25, -.05, .56);
  pillow.scale.set(1.1, .6, 1.15);
  box(napBox, CORAL, .38, 1.26, .05, 1.45, .36, 1.65);
  box(napBox, 0xffd4c8, .38, 1.45, .05, 1.47, .07, .24);

  // ---- ROOM 4: STUDY / ART STUDIO ----
  const shelf = group(house, 10.2, 8.85, -4.5);
  box(shelf, WOOD, 0, 3.0, 0, 3.4, 6.0, 1.2);
  const bookColors = [CORAL, COBALT, MUSTARD, SAGE, 0x9b6bd6, 0xe87b35];
  for (let row = 0; row < 4; row++) {
    box(shelf, 0x693e23, 0, .9 + row * 1.35, .15, 3.1, .16, 1.0);
    for (let b = 0; b < 6; b++) {
      box(shelf, bookColors[(row * 3 + b) % bookColors.length], -1.2 + b * .48, 1.45 + row * 1.35, .15, .36, .92 + (b % 2) * .12, .75);
    }
  }
  const desk = group(house, 5.2, 8.85, -1.6);
  box(desk, OAK, 0, 2.25, 0, 4.8, .24, 2.8);
  for (const sx of [-2.0, 2.0]) for (const sz of [-1.05, 1.05]) box(desk, WOOD, sx, 1.1, sz, .28, 2.2, .28);
  const book = group(desk, -1.1, 2.42, .1);
  box(book, COBALT, 0, .06, 0, 1.9, .12, 1.4);
  const pageL = box(book, 0xfffdf5, -.46, .2, 0, .86, .1, 1.25); pageL.rotation.z = -.18;
  const pageR = box(book, 0xfffdf5, .46, .2, 0, .86, .1, 1.25); pageR.rotation.z = .18;
  box(book, MUSTARD, -.46, .27, -.15, .46, .04, .46).rotation.z = -.18;
  box(book, CORAL, .46, .27, .12, .48, .04, .42).rotation.z = .18;
  box(book, SAGE, .46, .27, -.26, .42, .04, .24).rotation.z = .18;

  function makeArtSheet(parent, scale = 1) {
    const g = group(parent);
    box(g, 0xfffef8, 0, 0, 0, 1.65 * scale, .04, 1.3 * scale);
    const strokes = [
      box(g, CORAL, -.22 * scale, .04, -.12 * scale, .56 * scale, .03, .42 * scale),
      box(g, MUSTARD, .28 * scale, .04, -.25 * scale, .34 * scale, .03, .34 * scale),
      box(g, 0x3b8be8, -.2 * scale, .04, .25 * scale, .95 * scale, .03, .14 * scale),
      box(g, SAGE, .28 * scale, .04, .12 * scale, .45 * scale, .03, .22 * scale),
      box(g, 0x1d2b64, .34 * scale, .05, .46 * scale, .55 * scale, .03, .08 * scale),
    ];
    return {g, strokes};
  }
  const easel = group(desk, 1.0, 2.4, -.18);
  box(easel, 0xb57a44, 0, .5, -.35, 1.85, 1.25, .12).rotation.x = -.48;
  const deskArt = makeArtSheet(easel, 1.02);
  deskArt.g.position.set(0, .54, -.23);
  deskArt.g.rotation.x = PI / 2 - .48;
  const crayons = [[CORAL, 1.95, -.5, .2], [MUSTARD, 2.15, -.1, .5], [0x3b8be8, 1.9, .35, -.3], [SAGE, 2.18, .65, .15]].map(([c, x, z, rot]) => {
    const g = group(desk, x, 2.46, z);
    rod(g, c, 0, 0, 0, .09, .78, 'x');
    put(g, new T.ConeGeometry(.09, .24, 10), c, .5, 0, 0).rotation.z = -PI / 2;
    g.rotation.y = rot;
    return g;
  });
  const pen = group(desk, 1.4, 2.9, .5);
  rod(pen, 0x2a5bc4, 0, .5, 0, .075, 1.05);
  put(pen, new T.ConeGeometry(.075, .28, 10), METAL, 0, -.15, 0).rotation.x = PI;
  rod(pen, METAL, 0, 1.08, 0, .05, .16);

  const fridgeArt = makeArtSheet(fridge, 1.08);
  fridgeArt.g.rotation.x = PI / 2;
  fridgeArt.g.position.set(-.1, 2.4, 1.59);
  const tape1 = box(fridge, glassMat(0xf5fbff, .6), -.72, 3.05, 1.66, .58, .22, .04); tape1.rotation.z = .55;
  const tape2 = box(fridge, glassMat(0xf5fbff, .6), .52, 3.05, 1.66, .58, .22, .04); tape2.rotation.z = -.52;

  // ---- ORIGINAL STORYBOOK 3D MOUSE (cozy red knit scarf — completely original, no overalls/vest!) ----
  const mouse = group(house);
  const mBody = group(mouse);
  ball(mBody, FUR, 0, .62, 0, .54).scale.set(.92, 1.05, .96);
  ball(mBody, FUR_LIGHT, 0, .58, .22, .38).scale.set(.86, .92, .72);
  // Cozy red knit scarf around neck with trailing scarf tail!
  put(mBody, new T.TorusGeometry(.36, .11, 10, 22), SCARF, 0, .96, .04).rotation.x = PI / 2;
  box(mBody, SCARF, .26, .74, .34, .18, .44, .12).rotation.z = -.18;
  box(mBody, 0xfff0d4, .27, .64, .35, .19, .08, .13).rotation.z = -.18;
  const mHead = group(mBody, 0, 1.24, .14);
  ball(mHead, FUR, 0, 0, 0, .44).scale.set(1, .94, 1.08);
  ball(mHead, FUR_LIGHT, 0, -.06, .38, .26).scale.set(.92, .8, 1.15);
  const mNose = ball(mHead, PINK, 0, -.02, .63, .1);
  for (const s of [-1, 1]) {
    const ear = group(mHead, s * .38, .36, -.04);
    rod(ear, FUR, 0, 0, 0, .3, .1, 'z');
    rod(ear, PINK, 0, 0, .03, .2, .08, 'z');
    ball(mHead, 0xffffff, s * .17, .1, .34, .12);
    ball(mHead, 0x16151f, s * .17, .1, .43, .062);
  }
  const mustache = group(mHead, 0, -.12, .56);
  for (const s of [-1, 1]) ball(mustache, 0xffffff, s * .13, 0, 0, .095).scale.set(1.5, .72, .6);
  const strayHair = group(mHead, .04, .44, .06);
  put(strayHair, new T.TubeGeometry(along(T, [[0, 0, 0], [.08, .25, .05], [-.06, .48, .1], [.14, .64, .14]]), 14, .04, 8), 0x473f3a);
  const pawL = ball(mBody, PINK, .44, .7, .32, .13);
  const pawR = ball(mBody, PINK, -.44, .7, .32, .13);
  const footL = ball(mouse, PINK, .22, .1, .1, .14); footL.scale.set(.9, .6, 1.5);
  const footR = ball(mouse, PINK, -.22, .1, .1, .14); footR.scale.set(.9, .6, 1.5);
  const tailPivot = group(mBody, 0, .36, -.45);
  put(tailPivot, new T.TubeGeometry(along(T, [[0, 0, 0], [0, -.1, -.4], [.35, .15, -.75], [.2, .65, -1.05]]), 20, .055, 8), PINK);

  // ---- SAM (exhausted host) ----
  const sam = person(T, {shirt: 0x2d8f8b, trousers: 0x3b4d6b, skin: 0xdca074, hair: 0x3c261c, shoes: 0xede5d4, paint});
  house.add(sam.root);
  sam.root.scale.setScalar(4.8);

  // ---- COZY STORYBOOK EFFECTS (crumbs, hair puffs, dust, bubbles, joy sparkles, milk thought bubble!) ----
  const crumbs = puffs(house, 10, COOKIE_TAN, .18);
  const hairPuffs = puffs(house, 12, 0x827972, .16);
  const dust = puffs(house, 14, 0xd9cbb8, .55);
  const splash = puffs(house, 14, 0x69c6ff, .42);
  const yawnCloud = puffs(house, 8, 0xe8f2ff, .24);
  const roofSmoke = puffs(house, 8, 0xf2f4f8, .65);
  // Happy picture-book inspiration sparkles!
  const joyStars = [
    sparkle(house, MUSTARD, .46),
    sparkle(house, CORAL, .34),
    sparkle(house, 0x5ec6ff, .36),
  ];

  // Classic cartoon 3D Thought Bubble over mouse showing an unmistakable Glass of Milk + Straw!
  const thought = group(house, -6.8, 4.15, .35);
  ball(thought, 0xffffff, -.05, -1.35, 0, .14);
  ball(thought, 0xffffff, .02, -.95, 0, .24);
  ball(thought, 0xffffff, 0, 0, -.12, 1.12).scale.set(1.18, .94, .42);
  ball(thought, 0xffffff, -.78, -.12, -.12, .72).scale.set(1, .86, .42);
  ball(thought, 0xffffff, .78, -.1, -.12, .7).scale.set(1, .86, .42);
  ball(thought, 0xffffff, .34, .58, -.12, .65).scale.set(1, .82, .42);
  ball(thought, 0xffffff, -.38, .55, -.12, .62).scale.set(1, .82, .42);
  // Crisp mini milk glass (sky-blue rim/base + bright cream-white milk + tiny red-and-white straw!)
  rod(thought, 0xfff8e6, 0, -.14, .42, .3, .64);
  rod(thought, glassMat(0x7ac7ff, .42), 0, -.04, .42, .36, .88);
  put(thought, new T.TorusGeometry(.36, .045, 8, 22), 0x3b8be8, 0, .4, .42).rotation.x = PI / 2;
  put(thought, new T.TorusGeometry(.36, .045, 8, 22), 0x3b8be8, 0, -.46, .42).rotation.x = PI / 2;
  const miniStraw = rod(thought, RED, .16, .42, .44, .05, .72);
  miniStraw.rotation.z = -.28;
  rod(thought, 0xffffff, .21, .6, .44, .054, .18).rotation.z = -.28;
  // Gentle curved story-loop arrow around the whole house at the end
  const loopPts = [];
  for (let i = 0; i <= 28; i++) {
    const a = i / 28 * 2 * PI;
    loopPts.push([cos(a) * 14.3, 10.2 + sin(a) * 10.6, 1.8]);
  }
  const loopCurve = new T.CatmullRomCurve3(loopPts.map(p => v3(...p)), true);
  const loopFlow = chevrons(T, house, loopCurve, 0xffd233, {count: 14, size: .76, lift: .38});

  // ---- KEY STORY TIMESTAMPS ----
  const K = {
    cookie: at('cookie', 'cookie', 0),
    milkGlass: at('milk', 'glass'),
    straw: at('milk', 'straw'),
    napkin: at('milk', 'napkin'),
    mirrorGo: at('milk', 'mirror') - .25,
    mustache: at('milk', 'mustache'),
    hairLong: at('trim', 'hair'),
    scissors: at('trim', 'scissors') - .15,
    snip1: at('trim', 'snip', 0),
    snip2: at('trim', 'snip', 1),
    snip3: at('trim', 'snip', 2),
    broom: at('sweep', 'broom') - .15,
    carried: at('sweep', 'carried') - .1,
    everyRoom: at('sweep', 'every'),
    wash: at('sweep', 'wash') - .2,
    wipedOut: at('nap', 'wiped'),
    box: at('nap', 'box') - .15,
    crawl: at('nap', 'crawls'),
    fluff1: at('nap', 'once'),
    fluff2: at('nap', 'twice'),
    fluff3: at('nap', 'three'),
    notSleepy: at('nap', 'isnt'),
    story: at('draw', 'story') - .2,
    pics: at('draw', 'pictures'),
    excited: at('draw', 'excited'),
    crayons: at('draw', 'crayons') - .15,
    draws: at('draw', 'draw'),
    pen: at('draw', 'pen') - .1,
    sign: at('draw', 'sign'),
    fridgeGo: at('fridge', 'refrigerator', 0) - .2,
    tape: at('fridge', 'tape') - .1,
    hangs: at('fridge', 'hangs'),
    stepBack: at('fridge', 'steps'),
    thirsty: at('fridge', 'reminds') - .1,
    milk2: at('loop', 'milk', 0) - .1,
    cookie2: at('loop', 'cookie') - .1,
    backStart: at('loop', 'back') - .25,
  };

  // ---- CAMERA SHOTS ----
  const shots = [
    [0, 0, 10.6, -1.8, 114, .05, .07, .1],
    [K.cookie - .1, -3.5, 3.6, -1.3, 21, .14, .12, 1.1],
    [K.milkGlass - .2, -3.3, 3.9, -1.3, 21, -.1, .12, .7],
    [K.mirrorGo - .1, -6.2, 12.8, -3.6, 18.5, .18, .08, .95],
    [K.hairLong - .15, -6.2, 12.9, -3.6, 16.5, -.14, .06, .7],
    [K.scissors - .15, -5.9, 12.4, -3.2, 16, .16, .1, .6],
    [K.broom - .1, -5.5, 11.2, -1.8, 25, .08, .1, .7],
    [K.carried - .2, 0, 9.8, -1.8, 106, -.04, .07, .95],
    [K.wash - .1, 6.2, 3.3, -1.5, 38, .1, .12, .75],
    [K.wipedOut - .2, 5.4, 2.5, -.6, 24, -.12, .14, .85],
    [K.notSleepy - .15, 5.4, 2.8, -.6, 23, .05, .1, .45],
    [K.story - .2, 4.4, 11.9, -1.5, 24, -.12, .16, .95],
    [K.crayons - .1, 5.7, 11.8, -1.4, 17.5, .14, .22, .65],
    [K.fridgeGo - .1, -9.4, 3.6, -1.6, 21, .16, .08, .95],
    [K.stepBack - .1, -8.3, 3.8, -.9, 26, .08, .09, .75],
    [K.milk2 - .1, -3.4, 3.8, -1.3, 21, .1, .12, .8],
    [K.backStart - .3, 0, 10.2, -1.8, 122, .04, .08, 1.2],
  ];
  for (let i = 1; i < shots.length; i++) if (shots[i][0] < shots[i - 1][0]) throw Error('Shot out of order: ' + i);

  function look(t) {
    let q = shots[0].slice(1, 7);
    for (const s of shots.slice(1)) {
      if (t < s[0]) break;
      const u = smooth((t - s[0]) / s[7]);
      q = q.map((v, i) => v + (s[i + 1] - v) * u);
    }
    let [x, y, z, d, yaw, tilt] = q;
    yaw += .03 * sin(t * .45);
    tilt += .01 * sin(t * .65);
    const jolt = [[K.snip3, .38], [K.notSleepy, .55], [K.excited, .45], [K.cookie2, .45]]
      .reduce((a, [w, k]) => a + (t > w ? k * exp(-(t - w) * 7) : 0), 0);
    const shake = jolt * .01 * d;
    y -= d * .042;
    const aim = v3(x + shake * sin(t * 73), y + shake * sin(t * 89), z);
    camera.position.set(
      aim.x - d * sin(yaw) * cos(tilt),
      aim.y + d * sin(tilt),
      aim.z + d * cos(yaw) * cos(tilt)
    );
    camera.near = max(.5, d * .12);
    camera.updateProjectionMatrix();
    camera.lookAt(aim);
  }

  // ---- MOUSE WAYPOINTS ----
  const mouseTrack = trackVec([
    [0, -4.5, 2.95, -1.2, .45, .1],
    [K.milkGlass, -3.9, 2.95, -1.2, .95, .35],
    [K.straw + .2, -3.9, 4.05, -1.25, .9, .45],
    [K.napkin, -4.7, 2.95, -.85, .2, .45],
    [K.mirrorGo, -6.2, 11.48, -3.5, PI - .35, .65],
    [K.scissors - .1, -6.2, 11.48, -3.4, PI - .45, .3],
    [K.broom, -6.0, 8.92, -1.3, .55, .45],
    [K.carried, -9.8, 8.92, -1.2, 1.3, .55],
    [K.carried + .9, 7.6, 8.92, -1.2, 1.4, .9],
    [K.carried + 1.9, 6.2, .62, -.9, -1.3, .9],
    [K.carried + 2.9, -7.2, .62, -.6, -.8, .85],
    [K.wash, 3.6, .62, -.9, 1.1, .65],
    [K.wash + 1.0, 6.4, .62, -.7, -.9, .85],
    [K.wipedOut, 3.9, .62, -.2, -.4, .6],
    [K.crawl, 5.1, 1.55, -.4, -.2, .5],
    [K.story, 3.05, 11.2, -1.3, 1.15, .7],
    [K.crayons, 4.85, 11.2, -.85, 1.85, .45],
    [K.pen, 5.05, 11.2, -.75, 2.0, .35],
    [K.fridgeGo, -9.1, .62, -.8, -1.1, .65],
    [K.stepBack, -6.8, .62, .2, -1.35, .55],
    [K.milk2, -4.5, 2.95, -1.2, .75, .55],
  ]);

  const spot = v3(0, 0);
  const project = (x, y, z, parent = house) => {
    spot.set(x, y, z);
    parent.localToWorld(spot);
    spot.project(camera);
    return [540 + spot.x * 540, 960 - spot.y * 960];
  };
  const showPop = (g, u, drop = 2.6) => {
    g.visible = u > .01;
    g.scale.setScalar(max(.001, u));
    g.position.y = (g.userData.y ??= g.position.y) + drop * (1 - u);
  };

  // Deadpan cutaway-explainer yellow callout labels on everyday storybook objects!
  const beat0 = [[0, 1.9, .55, -.6], [K.mirrorGo, -9.2, 8.85, -1.2], [K.everyRoom, 1.9, .55, -.6], [K.story, 9.3, 8.85, -1.6], [K.fridgeGo, -5.4, .55, -.6], [K.milk2, 1.9, .55, -.6]], officer = person(T, {shirt: 0x2b4a86, trousers: 0x26304a, skin: 0xd79a72, hair: 0x4a2f22, paint});
  house.add(officer.root); officer.root.scale.setScalar(5);
  const cap = new T.Group(); officer.root.add(cap); cap.position.set(0, 1.02, 0);
  const bit = (g, c, x, y, z) => { const m = new T.Mesh(g, paint(c)); m.position.set(x, y, z); m.castShadow = true; cap.add(m); return m; };
  bit(new T.CylinderGeometry(.16, .14, .08, 24), 0x26304a, 0, .03, 0);
  bit(new T.BoxGeometry(.2, .02, .12), 0x15192a, 0, -.01, .14);
  bit(new T.SphereGeometry(.03, 12, 8), 0xffc21a, 0, .04, .15);
  const lit = [glow(0xff3b3b), glow(0x3b7bff)], dim = [paint(0x7a2230), paint(0x24407c)];
  const lamps = [-1, 1].map(q => bit(new T.SphereGeometry(.045, 14, 10), 0xff3b3b, .06 * q, .1, 0));
  const pad = new T.Mesh(new T.BoxGeometry(.13, .17, .02), paint(0xfff6d8)); pad.position.set(.05, .6, .28); pad.rotation.x = -.6; officer.root.add(pad);

  const labels = [
    ['milk', 'straw', 'EXHIBIT A\nONE STRAW', [-3.0, 5.5, -1.4], '#ffc21a', K.napkin],
    ['milk', 'mirror', 'THE\nSUSPECT', [-6.2, 13.5, -5.2], '#ffc21a', begin[index.milk + 1]],
    ['trim', 'scissors', 'EXHIBIT B\nSCISSORS', [-5.3, 12.6, -2.9], '#ffc21a', begin[index.trim + 1]],
    ['sweep', 'every', 'HE DID\nTHE FLOORS', [0, 8.8, -1.5], '#ffc21a', begin[index.sweep + 1]],
    ['nap', 'isnt', 'NOT\nTIRED', [5.2, 2.1, -.4], '#ffc21a', begin[index.nap + 1]],
    ['draw', 'signature', 'HIS ACTUAL\nSIGNATURE', [6.2, 11.9, -1.3], '#ffc21a', begin[index.draw + 1]],
    ['fridge', 'tape', 'EXHIBIT C\nMY TAPE', [-10.5, 3.6, -1.8], '#ffc21a', K.thirsty],
    ['loop', 'cookie', 'REPEAT\nOFFENDER', [-3.7, 3.6, -1.2], '#ffc21a', begin.at(-1)],
  ];

  return function draw(step, p, t) {
    look(t);
    clouds.forEach(([g, x0], i) => { g.position.x = x0 + sin(t * .12 + i) * 3.5; });
    roofSmoke(.7, t, [8.6, 24.6, -3.6], [10.4, 28.5, -4.5], {rate: .35, spread: .9, grow: 1.5});

    // ---- MOUSE MOTION ----
    const [mx, my, mz, myaw] = mouseTrack(t);
    const sweeping = after(t, K.broom, .15) * (1 - after(t, K.wipedOut - .3, .2));
    const fluffing = [K.fluff1, K.fluff2, K.fluff3].reduce(
      (a, w) => max(a, t > w && t < w + .45 ? sin(PI * (t - w) / .45) : 0), 0
    );
    const popped = after(t, K.notSleepy, .12) * (1 - after(t, K.story - .2, .2));
    const drawing = after(t, K.draws, .1) * (1 - after(t, K.fridgeGo - .2, .2));
    const tired = after(t, K.wipedOut, .25) * (1 - after(t, K.notSleepy - .05, .12));
    const zipping = sweeping || drawing;
    const bounce = zipping ? abs(sin(t * 20)) * .28 : popped ? .6 * exp(-max(0, t - K.notSleepy) * 3.5) : abs(sin(t * 4.5)) * .05 * (1 - tired);

    mouse.position.set(mx, my + bounce, mz);
    mouse.rotation.y = myaw + (sweeping ? sin(t * 16) * .25 : 0);
    mBody.rotation.z = tired * .32 + (fluffing * .22 * sin(t * 32));
    mBody.rotation.x = tired * .25 - popped * .15;
    mHead.rotation.y = sin(t * 2.8) * .12 * (1 - tired);
    mHead.rotation.x = (t > K.stepBack && t < K.milk2) ? -.18 : (tired ? .3 : 0);
    mNose.scale.setScalar(1 + .14 * sin(t * 18));
    tailPivot.rotation.y = sin(t * (zipping ? 18 : 6)) * .45;
    pawL.position.set(.44, .7 + fluffing * .35 + drawing * .2 * sin(t * 22) + popped * .42, .32);
    pawR.position.set(-.44, .7 + fluffing * .35 + drawing * .2 * cos(t * 22) + popped * .42, .32);
    footL.position.z = .1 + (zipping ? sin(t * 24) * .22 : 0);
    footR.position.z = .1 - (zipping ? sin(t * 24) * .22 : 0);

    mustache.visible = t > K.straw + .8 && t < K.broom;
    strayHair.visible = t > K.hairLong - .1 && t < K.snip3 + .05;
    strayHair.scale.setScalar(max(.01, after(t, K.hairLong - .1, .2) * (1 - after(t, K.snip3, .12))));
    mirrorFace.visible = t > K.mirrorGo + .25 && t < K.broom;
    mirrorMustache.visible = mustache.visible;
    mirrorHair.visible = strayHair.visible;
    mirrorHair.scale.setScalar(strayHair.scale.x);
    const sparkleOn = t > K.mustache - .1 && t < K.scissors;
    mSpark1.visible = mSpark2.visible = sparkleOn;
    mSpark1.scale.setScalar(max(.01, .8 + .35 * sin(t * 10)));
    mSpark2.scale.setScalar(max(.01, .8 + .35 * cos(t * 12)));

    // ---- KITCHEN PROPS ----
    const bite = after(t, K.cookie + .4, .5);
    cookie1.visible = t < K.milkGlass + 1.5;
    cookie1.scale.setScalar(max(.01, 1 - .75 * bite));
    crumbs(after(t, K.cookie + .3, .15) * (1 - after(t, K.milkGlass + .2, .3)), t, [-4.5, 3.1, -1.2], [-4.1, 4.3, -.6], {rate: 2.2, spread: .7});

    const clearGlass1 = t >= K.milk2 - .3;
    showPop(milkGroup, clearGlass1 ? 0 : min(1, land(t, K.milkGlass - .1)), 3.2);
    const drunk = after(t, K.straw + .4, 2.0);
    milkLiquid.scale.y = max(.08, 1 - .82 * drunk);
    milkLiquid.position.y = 1.02 * milkLiquid.scale.y;
    showPop(strawGroup, clearGlass1 ? 0 : min(1, land(t, K.straw - .1)), 3.5);
    showPop(stepBox, (clearGlass1 || t >= K.napkin - .05) ? 0 : min(1, land(t, K.straw - .15)), 2.2);
    sipFlow(t * 1.4, after(t, K.straw + .2, .2) * (1 - after(t, K.napkin - .1, .25)));
    showPop(napkin, clearGlass1 ? 0 : min(1, land(t, K.napkin - .1)), 2.2);

    showPop(milk2, min(1, land(t, K.milk2)), 3.2);
    showPop(cookie2, min(1, land(t, K.cookie2)), 2.8);

    // ---- BATHROOM SCISSORS & FUZZ ----
    const scissIn = min(1, land(t, K.scissors)) * (1 - .15 * after(t, K.broom, .4));
    scissors.visible = scissIn > .01;
    scissors.scale.setScalar(max(.001, scissIn));
    const snipOpen = [K.snip1, K.snip2, K.snip3].reduce(
      (a, w) => max(a, t > w - .15 && t < w + .2 ? sin(PI * (t - (w - .15)) / .35) : 0), 0
    );
    bladeA.rotation.z = .08 + .42 * snipOpen;
    bladeB.rotation.z = -.08 - .42 * snipOpen;
    const scissRest = after(t, K.broom, .4);
    scissors.position.set(-5.3 - .6 * scissRest, 12.6 - 1.08 * scissRest, -2.9 - .2 * scissRest);
    scissors.rotation.set(scissRest * PI / 2, 0, -.35 + .2 * snipOpen);

    const fuzzAmt = after(t, K.snip1, .6);
    hairPile.visible = fuzzAmt > .01;
    hairs.forEach((h, i) => h.scale.setScalar(max(.001, clamp(fuzzAmt * 1.5 - i / 28))));
    hairPuffs(after(t, K.snip1, .1) * (1 - after(t, K.broom - .2, .25)), t, [-6.0, 12.5, -3.1], [-6.2, 9.2, -2.3], {rate: 2.0, spread: 1.1});

    // ---- BROOM, MOP, BUCKET, PUDDLES ----
    const broomIn = land(t, K.broom);
    broom.visible = broomIn > .01;
    const holdBroom = after(t, K.broom, .2) * (1 - after(t, K.wash - .1, .2));
    if (holdBroom > .5) {
      broom.position.set(mx + .7 * cos(myaw), my + .2, mz + .7 * sin(myaw));
      broom.rotation.set(0, 0, .35 * sin(t * 16));
    } else {
      broom.position.set(1.5, .6, -4.7);
      broom.rotation.set(.12, 0, -.22);
    }
    const mopIn = land(t, K.wash);
    mop.visible = bucket.visible = mopIn > .01;
    const holdMop = after(t, K.wash, .2) * (1 - after(t, K.wipedOut - .2, .2));
    if (holdMop > .5) {
      mop.position.set(mx + .7 * cos(myaw), my + .15, mz + .7 * sin(myaw));
      mop.rotation.set(0, 0, .4 * sin(t * 14));
    } else {
      mop.position.set(2.5, .7, -4.15);
      mop.rotation.set(.1, 0, .18);
    }
    dust(holdBroom, t, [mx, my + .3, mz], [mx + 1.4 * sin(t * 5), my + 2.2, mz + 1], {rate: 2.4, spread: 1.2});
    splash(holdMop, t, [mx, my + .3, mz], [mx + 1.2 * cos(t * 6), my + 1.9, mz + .8], {rate: 2.6, spread: 1.1});
    puddles.forEach((m, i) => {
      const pu = after(t, K.wash + i * .22, .45);
      m.visible = pu > .02;
      m.scale.set(1.2 * pu, 1, .72 * pu);
    });
    roomShine.forEach((m, i) => {
      const on = after(t, K.carried + i * .68, .25) * (1 - after(t, K.wipedOut - .2, .5));
      m.visible = on > .02;
      m.material.opacity = on * (.2 + .1 * sin(t * 8 + i));
    });

    // ---- NAP BOX & SLEEPY YAWN CLOUDS ----
    showPop(napBox, min(1, land(t, K.box)), 3.0);
    pillow.scale.set(1.1 + .32 * fluffing, .6 - .24 * fluffing, 1.15 + .22 * fluffing);
    yawnCloud(after(t, K.wipedOut, .2) * (1 - after(t, K.crawl, .3)), t, [mx, my + 1.5, mz], [mx, my + 3.2, mz + .4], {rate: 1.2, spread: .4});

    // ---- STUDY BOOK, JOY SPARKLES, EASEL, CRAYONS & PEN ----
    const bookOpen = after(t, K.story, .35);
    book.visible = bookOpen > .01;
    book.scale.setScalar(max(.001, bookOpen));
    const joy = t > K.excited && t < K.crayons + .6 ? sin(PI * clamp((t - K.excited) / 1.1)) : 0;
    joyStars.forEach((s, i) => {
      s.visible = joy > .05;
      s.position.set(mx + (i - 1) * .9, my + 2.0 + (i % 2) * .45 + .25 * sin(t * 10 + i), mz + .5);
      s.scale.setScalar(max(.01, joy * (1 + .2 * sin(t * 14 + i))));
      s.rotation.z = t * (i % 2 ? 2 : -2);
    });

    const artIn = after(t, K.crayons, .3);
    const artMoved = t > K.hangs;
    easel.visible = artIn > .01;
    deskArt.g.visible = artIn > .01 && !artMoved;
    crayons.forEach((c, i) => {
      c.visible = artIn > .01;
      const dance = drawing && t < K.pen ? sin(t * 22 + i * 1.7) * .25 : 0;
      c.position.y = 2.46 + max(0, dance);
    });
    const drawProg = after(t, K.draws, 1.6);
    const signProg = after(t, K.sign, .7);
    deskArt.strokes.forEach((s, i) => {
      const prog = i < 4 ? clamp(drawProg * 4 - i) : signProg;
      s.visible = prog > .02;
      s.scale.x = max(.01, prog);
    });
    pen.visible = after(t, K.pen, .2) > .01;
    if (t > K.sign && t < K.fridgeGo) {
      pen.position.set(1.0 + .35 * signProg, 2.78 + .08 * sin(t * 30), -.05);
      pen.rotation.z = -.28;
    } else {
      pen.position.set(1.9, 2.48, -.8);
      pen.rotation.z = PI / 2;
    }

    // ---- FRIDGE ART, CLEAR TAPE & THOUGHT BUBBLE OF MILK ----
    const taped = land(t, K.hangs);
    fridgeArt.g.visible = taped > .01;
    fridgeArt.g.scale.setScalar(max(.001, min(1, taped)));
    fridgeArt.strokes.forEach(s => { s.visible = true; s.scale.x = 1; });
    tape1.visible = tape2.visible = t > K.tape;

    const thinkU = min(1, land(t, K.thirsty, .42)) * (1 - after(t, K.milk2 - .1, .25));
    thought.visible = thinkU > .02;
    thought.scale.setScalar(max(.001, thinkU));
    thought.position.y = 4.1 + .12 * sin(t * 4);

    // ---- GENTLE STORY-LOOP CHEVRONS AROUND HOUSE ON ENDING ----
    const loopOn = after(t, K.backStart, .5);
    loopFlow(t * .26, loopOn);

    // ---- SAM: CHEERFUL HOST -> UTTERLY EXHAUSTED ----
    let sx = -1.2, sy = .55, sz = -2.2, sturn = -.65;
    let sp = {...POSES.rest, mouth: .85, brow: .4, left: [.12, .62, .28], right: [-.22, .45, .15], look: [-.5, .2]};
    if (t >= K.milkGlass && t < K.mirrorGo) {
      sp = blend(sp, {...POSES.think, mouth: .1, brow: .3, left: [.22, .72, .28], look: [-.6, .15]}, after(t, K.milkGlass, .4));
    } else if (t >= K.mirrorGo && t < K.carried) {
      sx = -2.4; sy = 8.85; sz = -2.6; sturn = -1.1;
      sp = {...POSES.shrug, mouth: -.25, brow: .8, look: [-.6, 0]};
    } else if (t >= K.carried && t < K.wipedOut) {
      sx = 9.5; sy = 2.0; sz = -2.2; sturn = -.65;
      sp = {...POSES.shrug, squat: .55, mouth: -.9, brow: 1.0, left: [.32, .92, .12], right: [-.32, .92, .12], look: [-.4, .35]};
    } else if (t >= K.wipedOut && t < K.story) {
      sx = 7.7; sy = .55; sz = -1.5; sturn = -.85;
      sp = blend({...POSES.rest, lean: .14, mouth: -.2, brow: -.3, look: [-.5, .35]}, {...POSES.shrug, mouth: -1, brow: 1}, popped);
    } else if (t >= K.story && t < K.fridgeGo) {
      sx = 2.6; sy = 8.85; sz = -3.4; sturn = .55;
      sp = {...POSES.slump, lean: .18, left: [.18, .62, .26], right: [-.18, .62, .26], mouth: -.3, brow: -.4, look: [.45, .25]};
    } else if (t >= K.fridgeGo && t < K.milk2) {
      sx = -1.2; sy = .55; sz = -2.2; sturn = -.9;
      sp = {...POSES.slump, lean: .26, mouth: -.75, brow: -.6, look: [-.6, .25]};
    } else if (t >= K.milk2) {
      sx = 9.4; sy = 1.65; sz = -2.1; sturn = -.45;
      sp = {...POSES.slump, squat: .5, lean: .34, tilt: .18, mouth: -.95, brow: -.85, look: [-.4, .45]};
    }
    sam.pose({...sp, x: sx, y: sy, z: sz, turn: sturn}, t);

    // The officer writes all of it down and is no help whatsoever.
    const COP = beat0.filter(q => t >= q[0]).at(-1).slice(1);
    const jot = sin(t * 13) * .03, doubt = after(t, at('sweep', 'officer'), .3) * (1 - after(t, at('nap'), .4)) + after(t, at('loop', 'record'), .3) * (1 - after(t, at('loop', 'cookie'), .3));
    officer.pose({...blend({...POSES.rest, left: [.12, .56, .24], right: [-.03 + jot, .62, .27], look: [-.1, .55], brow: -.2, mouth: -.1}, {...POSES.rest, left: [.12, .56, .24], right: [-.1, .56, .22], look: [-.6, -.1], brow: 1, mouth: -.35, tilt: .1}, doubt), x: COP[0], y: COP[1], z: COP[2], turn: COP[0] < -5 ? .5 : -.35}, t);
    lamps.forEach((m, i) => { m.material = floor(t * 4) % 2 === i ? lit[i] : dim[i]; });
    page(scene, camera);
    return labels.flatMap(([sceneName, word, text, [lx, ly, lz], color, endTime]) => {
      const from = at(sceneName, word);
      const u = t < from ? 0 : min(1, land(t, from, .42)) * (1 - after(t, endTime + .2, .18));
      return u > .02 ? [{text, x: 540, y: 315, to: project(lx, ly, lz), grow: u, size: 118, color}] : [];
    });
  };
}
