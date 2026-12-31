// An operating manual for a dad, in a house with the front wall missing.
// Watch the kitchen: the ending is being set up from the first shot.
import {person, POSES, blend, cues} from './stage.mjs';
import {toon, inked} from './toon.mjs';

const {sin, cos, PI, abs, min, max, floor, exp, hypot} = Math;
const clamp = v => max(0, min(1, v)), smooth = v => { const u = clamp(v); return u * u * (3 - 2 * u); };
const F1 = 12, DAD = 7.3, KID = 4.1;

export function create(T, renderer, plan) {
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFShadowMap;
  const paint = toon(T), page = inked(T, renderer), scene = new T.Scene();
  const flat = color => new T.MeshBasicMaterial({color, side: T.DoubleSide});
  const camera = new T.PerspectiveCamera(24, 1080 / 1920, 1, 1200), v3 = (x, y, z = 0) => new T.Vector3(x, y, z);

  // ---- clock ----
  const begin = plan.beats.reduce((a, b) => [...a, a.at(-1) + b.seconds], [0]), finish = begin.at(-1);
  const index = Object.fromEntries(plan.beats.map((b, i) => [b.scene, i])), heard = plan.beats.map(cues);
  const at = (name, word, nth = 0) => begin[index[name]] + (word ? heard[index[name]](word, nth) : 0);
  const after = (t, from, d = .3) => smooth((t - from) / d);
  const during = (t, a, b, d = .2) => after(t, a, d) * (1 - after(t, b, d));
  const land = (t, from) => { const u = (t - from) / .5; return u <= 0 ? 0 : u >= 1 ? 1 : 1 - (1 - u) ** 3 * cos(u * 9); };
  const hop = (t, from, d) => { const u = (t - from) / d; return u <= 0 || u >= 1 ? 0 : 4 * u * (1 - u); };
  const mix = (a, b, u) => a.map((v, i) => v + (b[i] - v) * u);
  // Straight lines between [time, ...values]. Late keys that a fast read overtakes are dropped.
  const line = raw => {
    const keys = [];
    for (const k of raw) if (!keys.length || k[0] > keys.at(-1)[0]) keys.push(k);
    return t => {
      if (t <= keys[0][0]) return keys[0].slice(1);
      for (let i = 1; i < keys.length; i++) if (t < keys[i][0]) return mix(keys[i - 1].slice(1), keys[i].slice(1), (t - keys[i - 1][0]) / (keys[i][0] - keys[i - 1][0]));
      return keys.at(-1).slice(1);
    };
  };

  // ---- builders ----
  const group = (parent, x = 0, y = 0, z = 0) => { const g = new T.Group(); g.position.set(x, y, z); parent.add(g); return g; };
  function put(parent, geometry, color, x = 0, y = 0, z = 0) {
    const m = new T.Mesh(geometry, color?.isMaterial ? color : paint(color));
    m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; parent.add(m);
    return m;
  }
  const box = (p, c, x, y, z, w, h, d) => put(p, new T.BoxGeometry(w, h, d), c, x, y, z);
  const ball = (p, c, x, y, z, r) => put(p, new T.SphereGeometry(r, 22, 15), c, x, y, z);
  const rod = (p, c, x, y, z, r, h, axis = 'y', r2 = r) => { const m = put(p, new T.CylinderGeometry(r2, r, h, 24), c, x, y, z); if (axis === 'x') m.rotation.z = PI / 2; if (axis === 'z') m.rotation.x = PI / 2; return m; };
  const plain = m => { m.userData.ink = 0; m.castShadow = m.receiveShadow = false; return m; };
  let seed = 9;
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  // One burst: thrown up from a point at a moment, pulled back down.
  function puffs(parent, n, color, size) {
    const g = new T.SphereGeometry(1, 14, 10), items = [];
    for (let i = 0; i < n; i++) {
      const m = group(parent), a = new T.Mesh(g, flat(color)), b = new T.Mesh(g, new T.MeshBasicMaterial({color: 0x14131c, side: T.BackSide}));
      b.scale.setScalar(1.13); m.add(b, a); m.traverse(o => o.layers.set(1));
      items.push([m, random(), random() - .5, random()]);
    }
    return (t, from, [x, y, z], spread = 6, lift = 9, life = 1) => items.forEach(([m, k, a, b]) => {
      const s = t - from, u = s / (life * (.6 + k * .5));
      m.visible = u > 0 && u < 1;
      m.position.set(x + a * spread * 2 * s, y + (.4 + b) * lift * s - 11 * s * s, z + (k - .3) * 3 * s);
      m.scale.setScalar(max(.001, size * (.5 + k) * min(1, (1 - u) * 3)));
    });
  }
  function star(points, inner, colors) {
    const g = group(scene);
    colors.forEach(([color, size], j) => {
      const s = new T.Shape();
      for (let i = 0; i <= points * 2; i++) { const r = size * (i % 2 ? inner : 1), a = i * PI / points; s[i ? 'lineTo' : 'moveTo'](r * cos(a), r * sin(a)); }
      const m = new T.Mesh(new T.ShapeGeometry(s), flat(color)); m.position.z = j * .05; m.layers.set(1); g.add(m);
    });
    return g;
  }

  // ---- outside ----
  const sky = document.createElement('canvas'); sky.width = 4; sky.height = 512;
  const c2 = sky.getContext('2d'), fade = c2.createLinearGradient(0, 0, 0, 512);
  [[0, '#3a93e4'], [.6, '#8accf6'], [1, '#e6f5fb']].forEach(q => fade.addColorStop(...q));
  c2.fillStyle = fade; c2.fillRect(0, 0, 4, 512);
  scene.background = new T.CanvasTexture(sky); scene.background.colorSpace = T.SRGBColorSpace;
  scene.add(new T.HemisphereLight(0xffffff, 0xd6d0e4, 1.65));
  const sun = new T.DirectionalLight(0xfff2dc, 1.5);
  sun.position.set(-16, 30, 66); sun.target.position.set(0, 9, -4); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, {left: -34, right: 34, top: 34, bottom: -34, far: 160});
  sun.shadow.bias = -.002; sun.shadow.normalBias = .08;
  scene.add(sun, sun.target);
  const clouds = [];
  for (let i = 0; i < 9; i++) { const g = group(scene, -170 + i * 42, 62 + random() * 60, -190); for (let j = 0; j < 5; j++) plain(ball(g, flat(0xffffff), (j - 2) * 6, (j % 2) * 3, 0, 5 + random() * 4)); clouds.push(g); }
  for (let i = 0; i < 16; i++) plain(put(scene, new T.ConeGeometry(26, 24 + 22 * random(), 6), flat([0x86bf9b, 0x74b18e, 0x97caa6][i % 3]), -170 + i * 23, 4, -150));
  box(scene, 0x7cc46a, 0, -.65, -98, 500, .3, 203).castShadow = false;
  box(scene, 0x9a6b44, 0, -30.8, -98, 500, 60, 202.6).castShadow = false;
  for (let i = 0; i < 26; i++) put(scene, new T.IcosahedronGeometry(.4 + random() * .8, 0), [0xb98a5e, 0x7d5434, 0xc9c0b2][i % 3], random() * 90 - 45, -3 - random() * 20, 3.4).scale.y = .7;
  for (const [x, z, k, c] of [[-33, -8, 1.25, 0x3aa468], [32, -14, 1.5, 0x2f8f5b], [42, -34, 1.7, 0x3aa468], [-47, -30, 1.7, 0x2f8f5b], [30, 0, .6, 0x4db877]]) {
    rod(scene, 0x8b5a3a, x, 5 * k, z, 1.1 * k, 10 * k);
    for (const [a, b, r] of [[0, 13, 5.4], [-3.4, 11, 4], [3.6, 11.4, 4.2], [0, 17, 4]]) ball(scene, c, x + a * k, b * k, z, r * k);
  }
  for (const [x, c, r] of [[-62, 0xf2c98b, 0x6f8fc0], [60, 0xe9a7a0, 0x7a6a9c]]) { box(scene, c, x, 9, -48, 24, 18, 16); put(scene, new T.ConeGeometry(19, 11, 4), r, x, 23.4, -48).rotation.y = PI / 4; }

  // ---- the house ----
  function room(x1, x2, y, wall, floorColor, deck = x2) {
    const w = x2 - x1, x = (x1 + x2) / 2;
    box(scene, wall, x, y + 5.5, -10.2, w, 11, .4);
    box(scene, 0xffffff, x, y + .5, -9.95, w, .9, .16);
    box(scene, floorColor, (x1 + deck) / 2, y - .1, -3, deck - x1, .26, 14);
  }
  room(-22, -10, 0, 0x9fdcd8, 0xf3f6fa);
  room(-10, 0, 0, 0xffd98c, 0xe2925a);
  room(0, 22, 0, 0xf6b7a4, 0xb9764a);
  room(-22, -12, F1, 0xcdb4f0, 0xf08fb0);
  room(-12, 22, F1, 0xb7e0b0, 0xc98a56, 8); // the upstairs floor stops where the stairs begin
  const slab = 0xe9e2d4;
  // Ceilings let the sun through, or every room would be a cave.
  box(scene, slab, -7, 11.35, -3, 30, 1.1, 14.4).castShadow = false;
  box(scene, slab, 0, 23.5, -3, 45.6, 1, 14.4).castShadow = false;
  box(scene, 0xffffff, 15, 11.5, -10.1, 14.4, 1.3, .5);
  box(scene, 0xcbbfae, 0, -.55, -3, 46, .9, 14.4);
  for (const s of [-1, 1]) box(scene, 0xf4ead6, 22.5 * s, 11.5, -3, .9, 24, 14.4);
  box(scene, slab, -10, 5.4, -7, .7, 11, 6.4); box(scene, slab, -10, 10.4, -.2, .7, 1.4, 8);
  const lintel = F1 + 6.55;
  box(scene, slab, -12, F1 + 5.5, -7.4, .8, 11, 5.4); box(scene, slab, -12, (lintel + 23) / 2, -.3, .8, 23 - lintel, 8.8);
  box(scene, 0xe23b34, -12, lintel + .16, -.3, 1.15, .34, 9);
  for (const s of [-1, 1]) box(scene, 0xb5483c, 11.7 * s, 29.4, -3, 28, .9, 17).rotation.z = -.46 * s;
  for (const m of scene.children.slice(-2)) m.castShadow = false;
  put(scene, new T.ShapeGeometry(new T.Shape([[-22, 24], [22, 24], [0, 34.8]].map(q => v3(...q)))), 0x8a6a55, 0, 0, -9.6);
  box(scene, 0xa65a48, 13.5, 33, -7, 3.4, 9, 3.4); box(scene, 0x7d3f33, 13.5, 37.6, -7, 4, .8, 4);
  for (const [x, y, w, h, d, c] of [[-9, 25.4, 4, 2.8, 3, 0xc99a5b], [-5.4, 25, 3, 2, 3, 0xb98549], [-8, 27.6, 2.6, 1.8, 2, 0xd8b06f], [8, 25.2, 4.4, 2.4, 3, 0x6f8fc0]]) box(scene, c, x, y, -5, w, h, d);
  const raccoon = group(scene, 1.5, 25.9, -4);
  ball(raccoon, 0x7d8494, 0, 0, 0, 1.7).scale.y = .85; ball(raccoon, 0x2a2d39, 0, .1, .9, 1.05).scale.set(1.3, .55, .8);
  for (const s of [-1, 1]) { ball(raccoon, 0xffffff, .55 * s, .15, 1.6, .28); ball(raccoon, 0x14131c, .55 * s, .15, 1.84, .13); ball(raccoon, 0x7d8494, 1.1 * s, 1.35, 0, .55); }
  const windowAt = (x, y, w = 4, h = 4.6) => { box(scene, 0xffffff, x, y, -9.9, w + .7, h + .7, .3); box(scene, flat(0xaee0fb), x, y, -9.7, w, h, .1); box(scene, 0xffffff, x, y, -9.6, .25, h, .14); box(scene, 0xffffff, x, y, -9.6, w, .25, .14); };
  const picture = (x, y, w, h, a, b) => { box(scene, 0x8b5a3a, x, y, -9.85, w + .5, h + .5, .3); box(scene, a, x, y, -9.65, w, h, .1); ball(scene, b, x, y - h * .1, -9.6, h * .27).scale.z = .1; };
  // Stairs, down to the right.
  for (let i = 0; i < 11; i++) { box(scene, 0xc98a56, 8.5 + i, F1 - (i + 1) * 1.09 + .35, -5.2, 1.12, .5, 5.4); box(scene, 0xfff3df, 8.05 + i, F1 - (i + .5) * 1.09 + .2, -5.2, .14, 1.1, 5.3); }
  box(scene, 0xffffff, 13.6, 5.75, -2.35, 16.4, 1, .3).rotation.z = -.832;
  for (let i = 0; i < 5; i++) rod(scene, 0xffffff, 9.5 + i * 2.3, F1 - 1.09 * (1.5 + i * 2.3) + 2, -7.9, .12, 4);
  rod(scene, 0xc0563f, 8.2, F1 + 2, -7.9, .32, 4.4); ball(scene, 0xffd23e, 8.2, F1 + 4.5, -7.9, .5);
  windowAt(16, 17.5, 5, 6); picture(3.6, 18.6, 2.6, 3.2, 0xfff3df, 0xe23b34); picture(-8.6, 18.4, 3, 2.4, 0xbfe3ff, 0xffc21a); picture(11.4, 14.6, 2, 2.4, 0xffe0ef, 0x7a5cf0);
  const lamp = group(scene, 1, 23, -4); rod(lamp, 0x3b4357, 0, -.9, 0, .06, 1.8); put(lamp, new T.ConeGeometry(1.5, 1.4, 20, 1, true), 0xffc21a, 0, -2.2, 0); ball(lamp, flat(0xfff6c9), 0, -2.8, 0, .5);
  // Landing furniture. The ant farm has been there the whole time.
  box(scene, 0x8b5a3a, -1.4, F1 + 3.1, -7.6, 5, .4, 2.6); for (const x of [-3.5, .7]) box(scene, 0x8b5a3a, x, F1 + 1.5, -7.6, .4, 3, 2.2);
  rod(scene, 0x5cc8c0, .2, F1 + 4.1, -7.6, .5, 1.6); for (let i = 0; i < 5; i++) ball(scene, [0xff6f91, 0xffc21a][i % 2], .2 + .6 * sin(i * 1.3), F1 + 5.6 + (i % 3) * .4, -7.6, .42);
  const farm = group(scene); box(farm, 0xe0b36c, 0, -.35, 0, 2.2, 1, .8); box(farm, 0x3a2f2a, 0, -.98, 0, 2.6, .3, 1.2);
  const label = document.createElement('canvas'); label.width = 520; label.height = 120;
  const pen = label.getContext('2d'); pen.fillStyle = '#ffc21a'; pen.fillRect(0, 0, 520, 120); pen.fillStyle = '#14131c'; pen.font = "900 82px 'Arial Rounded MT Bold', Arial"; pen.textAlign = 'center'; pen.fillText('FIRE ANTS', 260, 90);
  const print = new T.CanvasTexture(label); print.colorSpace = T.SRGBColorSpace;
  put(farm, new T.PlaneGeometry(2.3, .53), new T.MeshBasicMaterial({map: print}), 0, -.78, .9);
  const glass = box(farm, new T.MeshBasicMaterial({color: 0xcdefff, transparent: true, opacity: .4}), 0, .2, .1, 2.5, 2.2, 1.1); glass.layers.set(1); glass.castShadow = false;
  for (const x of [-1.25, 1.25]) box(farm, 0x3a2f2a, x, .1, 0, .14, 2.2, 1.2);
  // Sister's room: drums, always.
  windowAt(-19.2, 18.6, 3, 4); picture(-15, 19.6, 2, 2, 0xffe08a, 0x2f8fff);
  rod(scene, 0xe23b34, -17, F1 + 2, -3.2, 1.9, 2.4, 'z'); rod(scene, 0xfff6e6, -17, F1 + 2, -1.9, 1.7, .2, 'z');
  for (const x of [-19, -15]) rod(scene, 0x2f8fff, x, F1 + 3.4, -3, .9, 1);
  const cymbals = [-20.4, -13.6].map(x => { rod(scene, 0x8893a8, x, F1 + 2.5, -3.4, .08, 5); return rod(scene, 0xffd23e, x, F1 + 5, -3.4, 1.2, .1); });
  // Kitchen.
  box(scene, 0xe8eef5, -2, 4.4, -7.8, 3.4, 8.8, 3.6); const fridge = group(scene, -3.7, 4.4, -6);
  box(fridge, 0xf5f8fc, 1.7, 0, 0, 3.4, 8.7, .3); box(fridge, 0x8893a8, .5, .6, .25, .2, 2, .2); box(fridge, 0xff6f91, 2, 2, .2, .8, .9, .05); box(fridge, 0x58d66a, 2.8, .8, .2, .6, .6, .05);
  box(scene, 0x4fa3a0, -7, 1.9, -7.8, 5.4, 3.8, 3.4); box(scene, 0xfff3df, -7, 3.95, -7.8, 5.8, .35, 3.8); box(scene, 0x4fa3a0, -7, 8.6, -8.8, 5.4, 3, 2);
  rod(scene, 0xe23b34, -6, 4.7, -7.6, .8, 1.1);
  // Living room, with a grandfather who can't be woken by anything.
  windowAt(4.2, 6.6, 5, 4.4); box(scene, 0x5a7fd6, 4.4, 1.5, -5.6, 8.4, 2.2, 3.4); box(scene, 0x6d91e6, 4.4, 3.6, -6.9, 8.4, 3.4, 1.2);
  for (const x of [.4, 8.4]) box(scene, 0x4a6cc0, x, 2.3, -5.4, .9, 3, 3.6);
  rod(scene, 0xffc857, 3.5, .08, -.6, 5.4, .12).scale.z = .5;
  const tv = group(scene, 20.4, 3, -5.5); box(tv, 0x2a2d39, 0, 0, 0, 1, 4, 5); box(tv, 0x8b5a3a, 0, -2.5, 0, 1.6, 1, 5); const screen = box(tv, flat(0x9fe8ff), -.55, 0, 0, .1, 3.2, 4.3);
  // Bathroom.
  windowAt(-15.4, 7.6, 3.4, 3.4); box(scene, 0xffffff, -11.9, 1.4, -8, 1.8, 2, 2.6); box(scene, 0xffffff, -11.9, 3.4, -9.2, 2, 2.6, 1.2);
  for (let i = 0; i < 6; i++) for (let j = 0; j < 3; j++) box(scene, (i + j) % 2 ? 0xffffff : 0x7fcac6, -21.2 + i * 1.02, 4.4 + j * 1.02, -9.9, .98, .98, .12);
  const TX = -15.6, tub = group(scene, TX, 0, .4);
  box(tub, 0xffffff, 0, 2, 2.2, 7.4, 3, .5); box(tub, 0xffffff, 0, 2, -2.4, 7.4, 3, .5); for (const s of [-1, 1]) box(tub, 0xffffff, 3.6 * s, 2, -.1, .5, 3, 4.6);
  box(tub, 0xf3f6fa, 0, 3.55, 2.25, 7.9, .3, .8); for (const s of [-1, 1]) rod(tub, 0xffc21a, 2.8 * s, .3, 2, .35, .7);
  const water = box(tub, 0x4fb4f5, 0, 2.6, -.1, 6.9, .2, 4.2);
  rod(tub, 0x8893a8, 3.3, 4.6, -.6, .16, 2.4); rod(tub, 0x8893a8, 2.8, 5.7, -.6, .16, 1.2, 'x');
  const duck = group(tub, 1.8, 3, 1.2); ball(duck, 0xffd23e, 0, 0, 0, .55); ball(duck, 0xffd23e, .3, .6, 0, .36); ball(duck, 0xff8a2b, .66, .56, 0, .15);
  const shelf = v3(-20.7, 3.9, .6); box(scene, 0x4fa3a0, shelf.x, 1.8, shelf.z, 2.6, 3.6, 2.8); box(scene, 0xfff3df, shelf.x, 3.72, shelf.z, 2.9, .3, 3.1);
  const rolls = [[-.85, .5], [0, .5], [.85, .5], [-.43, 1.35], [.43, 1.35], [0, 2.2]].map(([x, y]) => { const g = group(scene, shelf.x + x, shelf.y + y, shelf.z + 1); rod(g, 0xffffff, 0, 0, 0, .43, .8, 'z'); rod(g, 0xc99a5b, 0, 0, .02, .16, .82, 'z'); return [g, g.position.clone()]; });
  function iceCream(parent) {
    const g = group(parent); put(g, new T.SphereGeometry(1, 24, 12, 0, 2 * PI, PI / 2, PI / 2), 0x2f8fff, 0, .9, 0);
    for (const [x, z, c] of [[-.4, .1, 0xff9ec4], [.42, .1, 0xfff3d0], [0, -.35, 0x8a5535]]) ball(g, c, x, 1.15, z, .56);
    ball(g, 0xe23b34, 0, 1.85, 0, .2); return g;
  }
  const hidden = iceCream(scene), rays = star(12, .62, [[0xffe27a, 3.6], [0xfff6c9, 2.6]]);

  // ---- people and animals ----
  const make = (options, scale) => {
    const p = person(T, {...options, paint}), chest = p.root.children[0].children.find(o => o.isGroup), head = chest.children.find(o => o.isGroup);
    // One curved mouth, because these faces fill the frame.
    head.children.filter(o => o.isMesh && abs(o.scale.x - .027) < 1e-6).forEach(o => { o.visible = false; });
    const ink = flat(0x1b1a22), beads = Array.from({length: 11}, () => { const m = ball(head, ink, 0, 0, 0, .0085); m.castShadow = false; m.userData.ink = 7e5 + scale; return m; }), pose = p.pose;
    p.pose = (v, seconds) => { pose(v, seconds); const bend = v.mouth ?? .25; beads.forEach((m, k) => { const u = k / 5 - 1; m.position.set(.046 * u, -.07 + .026 * bend * (u * u - .5), .128 - .014 * u * u); }); };
    p.root.scale.setScalar(scale); return Object.assign(p, {chest, head, eyes: head.children.filter(o => o.isGroup)});
  };
  const pivot = group(scene), dad = make({shirt: 0x2bb3a8, trousers: 0xcaa46a, skin: 0xd99a6c, hair: 0x3a2a22, shoes: 0x7a4bd0}, DAD);
  pivot.add(dad.root);
  for (const s of [-1, 1]) ball(dad.head, 0x3a2a22, .034 * s, -.047, .135, .04).scale.set(1.1, .5, .5);
  const saddle = group(scene), kid = make({shirt: 0xffc21a, trousers: 0xe23b34, skin: 0xd99a6c, hair: 0x5b3423, shoes: 0xffffff}, KID);
  saddle.add(kid.root);
  for (const [x, y, z] of [[0, .19, .03], [-.07, .16, .07], [.08, .16, .05], [0, .15, -.1]]) ball(kid.head, 0x5b3423, x, y, z, .06);
  const mom = make({shirt: 0xe0559a, trousers: 0x4b3f8f, skin: 0xc98a62, hair: 0x7a2f1c, shoes: 0xffffff}, 7);
  scene.add(mom.root); ball(mom.head, 0x7a2f1c, 0, .13, -.11, .085); for (const s of [-1, 1]) ball(mom.head, 0x7a2f1c, .12 * s, -.06, -.05, .06).scale.y = 1.9;
  const carried = iceCream(scene), spoon = group(scene); rod(spoon, 0xc9d3e0, 0, .5, 0, .07, 1.2); ball(spoon, 0xc9d3e0, 0, 1.25, 0, .24).scale.z = .4;
  const sister = make({shirt: 0x7a5cf0, trousers: 0x23283a, skin: 0xd99a6c, hair: 0x14131c}, 6); scene.add(sister.root);
  for (const s of [-1, 1]) ball(sister.head, 0x14131c, .17 * s, .07, -.04, .07).scale.y = 1.6;
  const sticks = [0, 1].map(() => rod(scene, 0xe8c48a, 0, 0, 0, .07, 1.6));
  const gramps = make({shirt: 0x9aa36a, trousers: 0x5a5148, skin: 0xe2ab84, hair: 0xe6e6ea, shoes: 0x7a5a3a}, 6.6); scene.add(gramps.root);
  const news = box(scene, 0xf4f1e6, 0, 0, 0, 2.9, 2, .1); for (let i = 0; i < 4; i++) box(news, 0x8d8f9c, 0, .6 - i * .38, .08, 2.3, .14, .03);
  function pet(coat, muzzle, ear, k) {
    const g = group(scene), body = group(g, 0, 1.5, 0), head = group(body, 1.7, 1.1, 0); g.scale.setScalar(k);
    ball(body, coat, 0, 0, 0, 1).scale.set(1.6, .85, .8); ball(head, coat, 0, 0, 0, .85); ball(head, muzzle, .7, -.25, 0, .42); ball(head, 0x14131c, 1.08, -.12, 0, .15);
    const eyes = [-1, 1].map(s => { const e = group(head, .55, .28, .42 * s); ball(e, 0xffffff, 0, 0, 0, .2); ball(e, 0x14131c, .12, 0, .06 * s, .11); return e; });
    for (const s of [-1, 1]) if (ear) ball(head, ear, -.1, .35, .75 * s, .36).scale.set(.8, 1.4, .5); else put(head, new T.ConeGeometry(.3, .7, 4), coat, 0, .95, .42 * s);
    const legs = [[1, .4], [1, -.4], [-1, .4], [-1, -.4]].map(([x, z]) => { const l = group(g, x, 1.2, z); rod(l, coat, 0, -.6, 0, .2, 1.2); return l; });
    const tail = group(body, -1.5, .3, 0); rod(tail, coat, -.4, .4, 0, .14, 1.2).rotation.z = .8;
    return {g, body, head, eyes, legs, tail};
  }
  const dog = pet(0xc98848, 0xf6e2c3, 0x8f5a2c, 1.05), cat = pet(0x4a5068, 0xe6e9f0, 0, .95);
  // Fire ants, big enough to have opinions.
  const ants = Array.from({length: 17}, () => {
    const g = group(scene);
    for (const [x, r, c] of [[-.3, .24, 0xb81f14], [.02, .14, 0xe0321f], [.3, .2, 0xe0321f]]) ball(g, c, x, 0, 0, r).scale.y = .85;
    for (const s of [-1, 1]) { for (const q of [-.16, 0, .16]) { const l = rod(g, 0x5a130c, .02 + q * 1.3, .22 * s, 0, .03, .34); l.rotation.z = -q * 3 * s; } ball(g, 0xffffff, .36, .08 * s, .16, .07); }
    const l = rod(g, 0x5a130c, .5, .2, 0, .025, .3); l.rotation.z = -.7; g.userData.k = [random(), random(), random()]; return g;
  });

  // ---- moments ----
  const M = {
    jump: at('climb', 'climb') - .15, crack: at('crack', 'crack') + .42, sleep: at('crack', 'falls') - .1, taps: ['once', 'twice', 'times'].map(w => at('button', w) + .34), wake: at('button', 'pop'),
    walk: at('button', 'walking') - .2, top: at('stairs', 'starts'), tip: at('stairs', 'tips') - .1, front: at('stairs', 'front'), grab: at('steer', 'grab'), turn: at('steer', 'turn') + .05,
    bonk: at('bonk', 'door') + .36, nap: at('bonk', 'falls') - .1, tapsB: ['once', 'twice', 'times'].map(w => at('worn', w) + .34), nothing: at('worn', 'nothing'),
    pour: at('ants', 'fire') - .1, up: at('ants', 'now') - .25, down: at('run') - .35, couch: at('run', 'over') + .25, cat: at('run', 'around') - .05, mom: at('run', 'past') + .15, splash: at('run', 'bathtub') + .45,
    topple: at('bowl', 'paper') + .1, reveal: at('bowl', 'whole') - .1, wow: at('found'),
  };
  // Dad's feet: time, x, z, turn. Height follows the floor.
  const S = M.down, zig = (S - M.up - .5) / 3;
  const feet = line([[0, -7.5, -1, .95], [M.walk, -7.5, -1, 1.15], [M.top - 1, 5, -1.4, 1.15], [M.top, 8, -5.1, 1.2], [M.front, 11.1, -5.1, 1.2], [M.turn, 11.6, -5.1, 1.2], [M.turn + .5, 11.4, -5.1, -1.1], [M.turn + 2.1, 8, -5.1, -1.2], [M.turn + 3, 4.6, -1.2, -1.15], [M.bonk, -10.2, -1, -1.15],
    [M.bonk + .3, -9.6, -1, -1], [M.nap, -9.4, -1, -1], [M.up, -9.4, -1, -1], [M.up + .5, -9, -1, 1.1], [M.up + .5 + zig * .8, 5.2, -1, 1.2], [M.up + .5 + zig, 5.2, -1, -1.2], [M.up + .5 + zig * 1.8, -9.6, -1, -1.2], [M.up + .5 + zig * 2, -9.6, -1, 1.2], [S - .15, 6, -2, 1.2], [S, 8, -5.1, 1.2],
    [S + .75, 19, -5.1, 1.2], [S + .9, 19.4, -2, 0], [S + 1.05, 18.6, .4, -1.2], [M.couch, 9.5, -2, -1.2], [M.couch + .55, -.6, -.2, -1.2]]);
  const lap0 = M.couch + .55, lap1 = max(lap0 + .5, M.mom - .15), CAT = v3(-2.6, 0, .2);
  const exit = line([[lap1, -.6, -.2, -1.2], [M.mom + .25, -7.5, 1.2, -1.2], [M.splash - .35, -10.8, .6, -1.2], [M.splash, TX, .3, -.5], [M.splash + .3, TX, .3, .12], [finish, TX, .3, .12]]);
  function place(t) {
    if (t < lap0) { const [x, z, turn] = feet(t); return [x, t > S + .76 ? 0 : x > 8 ? max(0, F1 - (x - 8) * 1.09) : F1, z, turn]; }
    if (t < lap1) { const a = (t - lap0) / (lap1 - lap0) * 2 * PI; return [CAT.x + 2 * cos(a), 0, CAT.z - .4 - 2.4 * sin(a), -1.2 - a]; }
    const [x, z, turn] = exit(t); return [x, 0, z, turn];
  }
  const N = Math.ceil(finish * 30) + 3, gait = [0];
  for (let i = 1; i < N; i++) { const a = place((i - 1) / 30), b = place(i / 30), s = i / 30; gait.push(gait[i - 1] + min(1.35, hypot(b[0] - a[0], b[2] - a[2]) * 1.5 + (s > M.up && s < M.splash - .3 ? .7 : 0))); }
  const stepAt = t => { const x = clamp(t * 30 / (N - 1)) * (N - 1), i = min(N - 2, floor(x)); return gait[i] + (gait[i + 1] - gait[i]) * (x - i); };
  // Kid, off the horse: time, x, y, z, turn.
  const A0 = at('worn', 'wore') - .1;
  const off = line([[0, 6.5, F1, -.8, -1.2], [M.jump - .05, -3.6, F1, -.8, -1.2], [M.jump + .4, -7, F1 + 4, -1.4, -.4],
    [M.sleep, -7, F1 + 4, -1.4, .9], [M.sleep + .5, -3.6, F1 + .5, -.9, 1.05], [M.wake, -3.6, F1 + .5, -.9, 1.05],
    [M.bonk + .3, -8.6, F1 + 5, -1, -1], [M.nap + .1, -8.2, F1 + 4.5, -1, .4], [M.nap + .55, -5.2, F1 + .55, -.8, .9], [A0 + .2, -5.2, F1 + .55, -.8, .9], [A0 + .7, -2.2, F1, -5.6, 2.7], [A0 + 1.1, -2.2, F1, -5.6, 2.7], [M.pour - .15, -6.8, F1 + .55, -.9, -.7], [finish, -6.8, F1 + .55, -.9, -.7]]);
  const riding = t => t < M.jump + .1 ? 0 : t < M.sleep ? after(t, M.jump + .1, .35) : t < M.walk - .2 ? max(1 - after(t, M.sleep, .25), after(t, M.wake + .3, .4)) : t < M.bonk + .05 ? 1 : t < M.up ? 1 - after(t, M.bonk + .05, .25) : after(t, M.up, .3);
  const sneak = line([[0, -4.6, -4.4, .3], [1.6, -4.6, -4.4, -1.2], [M.crack, -8.4, -1.6, -1.2], [M.taps[0] - .6, -8.4, -1.6, -1.2], [M.walk + .4, -18.6, 2.6, -1.3], [M.top, -18.6, 2.6, -1.3], [M.top + .4, -18.4, 2.6, 1.2], [M.turn + 1, -6, 0, 1.2], [M.turn + 1.6, -6.4, -3.4, .4],
    [M.mom - .4, -6.4, -3.6, .6], [M.mom + .5, -6.4, -3.6, -1], [M.wow, -6.4, -3.6, -1.1], [at('found', 'cream') + .6, -10.2, 1.4, -1.15], [finish, -10.2, 1.4, -1.15]]);

  // ---- camera: when, aim, distance, turn, tilt, move ----
  const shots = [
    [0, 0, 11, 0, 176, .08, .05, .1], [at('climb', 'want'), -2, 17.6, 0, 74, -.12, .06, 1.5], [at('climb', 'tall') - .2, -5, 17.4, 0, 50, .1, .05, 1.2],
    [M.crack - .15, -4, 15.6, 0, 88, .06, .06, .3], [at('crack', 'asleep') - .2, -3.4, 13.8, 0, 46, -.08, .1, .8], [M.taps[0] - .5, -1.2, 14.2, 0, 34, .1, .1, .6], [M.walk - .1, -3, 16.6, 0, 58, -.1, .06, .9], [at('button', 'thats') - .2, 0, 17, 0, 52, .06, .06, .8],
    [at('stairs', 'straight', 1) - .2, 7, 14, -2, 76, -.12, .07, 1], [M.top + .2, 10.5, 15, -5, 52, .2, .1, .9], [M.tip + .2, 11.6, 14.4, -5, 42, .1, .1, .7],
    [M.grab + .1, 11, 15.6, -5, 38, -.06, .07, .6], [M.turn + .6, 6, 16.4, -3, 56, .08, .06, 1], [at('steer', 'thats') - .1, 1, 17, -1, 50, -.08, .06, 1],
    [at('bonk', 'forgot') - .1, -6.4, 17, -1, 58, .1, .05, 1], [M.bonk + .35, -8, 16.8, -1, 48, -.06, .05, .5], [at('bonk', 'asleep') - .3, -6, 14.8, -1, 52, .05, .08, .8],
    [M.tapsB[0] - .3, -3.6, 14.2, -1, 34, -.1, .1, .6], [M.nothing + .1, -4.4, 14.2, 0, 30, .06, .08, .8], [A0 + .1, -3.8, 15.2, -2, 46, .12, .08, .7], [M.pour - .3, -6.4, 14.6, -1, 33, -.08, .09, .7],
    [M.up - .1, -2, 17, -1, 74, .06, .06, .5], [at('ants', 'thats') - .2, -1, 16.6, -1, 82, -.05, .05, .7],
    [S - .1, 13, 11, -3, 74, -.14, .07, .5], [M.couch - .4, 5, 5.6, 0, 60, .1, .07, .6], [M.cat, -2.4, 5, 0, 52, -.06, .1, .5], [M.mom - .2, -8, 5.4, 0, 56, .08, .06, .5], [M.splash - .5, -15.6, 5.6, 0, 48, -.05, .08, .5],
    [at('bowl', 'hidden') - .3, -18.1, 4.6, 0, 35, .1, .06, .8], [M.reveal + 1.1, -17.6, 5, 0, 34, -.05, .07, .8], [M.wow + .1, -16, 6, 0, 38, .05, .05, .7], [at('found', 'cream') + .75, -13.2, 6, 0, 46, -.08, .05, .9], [finish - 1.2, -8, 8, 0, 92, .04, .05, 1.4],
  ].sort((a, b) => a[0] - b[0]);
  const jolts = [[M.crack, 1], [M.sleep + .45, .8], [M.bonk, 1.1], [M.nap + .45, .8], [M.splash, 1]];
  function look(t) {
    let q = shots[0].slice(1, 7);
    for (const s of shots.slice(1)) { if (t < s[0]) break; const u = smooth((t - s[0]) / s[7]); q = q.map((v, i) => v + (s[i + 1] - v) * u); }
    let [x, y, z, d, yaw, tilt] = q;
    const jolt = jolts.reduce((a, [w, k]) => a + (t > w ? k * exp(-(t - w) * 7) : 0), 0);
    yaw += .03 * sin(t * .6); tilt += .01 * sin(t * .8); y -= d * .03;
    const aim = v3(x + jolt * .009 * d * sin(t * 71), y + jolt * .009 * d * sin(t * 93), z);
    camera.position.set(aim.x - d * sin(yaw) * cos(tilt), aim.y + d * sin(tilt), aim.z + d * cos(yaw) * cos(tilt));
    camera.near = max(.5, d * .1); camera.updateProjectionMatrix(); camera.lookAt(aim); camera.updateMatrixWorld();
  }
  const spot = v3(0, 0), px = p => { spot.copy(p).project(camera); return [540 + spot.x * 540, 960 - spot.y * 960]; };
  const dust = puffs(scene, 12, 0xf4ead6, .5), splash = puffs(scene, 34, 0x6cc4fa, .55), confetti = [0xffc21a, 0xff6f91, 0x58d66a, 0x2f8fff].map(c => puffs(scene, 9, c, .16));
  const pow = star(11, .55, [[0x14131c, 3.4], [0xff4a1f, 3.1], [0xffe066, 2]]);
  const dizzy = [0, 1, 2, 3].map(() => star(5, .45, [[0x14131c, .52], [0xffd23e, .4]]));
  const Q = new T.Quaternion(), Q2 = new T.Quaternion(), E = new T.Euler(), P1 = v3(0, 0), P2 = v3(0, 0);

  return function draw(beat, p, t) {
    look(t);
    clouds.forEach((g, i) => { g.position.x = -170 + (i * 42 + t * 2.2) % 378; });
    const [x, y, z, turn] = place(t), f = stepAt(t), frantic = t > M.up && t < M.splash;
    const asleep = max(during(t, M.sleep, M.wake + .25, .5), during(t, M.nap, M.up, .5));
    const shut = t > M.sleep + .15 && t < M.wake || t > M.nap + .15 && t < M.up;
    const a0 = place(max(0, t - .03)), a1 = place(t + .03), go = frantic || hypot(a1[0] - a0[0], a1[2] - a0[2]) > .01 ? 1 : 0;

    // ---- dad ----
    const stride = frantic ? .3 : .17, foot = q => [max(0, sin(q)) * (frantic ? .16 : .07) * go, cos(q) * stride * go];
    const [ay, az] = foot(f), [by, bz] = foot(f + PI), tip = during(t, M.tip, M.turn, .5), mug = 1 - after(t, M.jump + .3, .2);
    let d = {...POSES.rest, left: [.2, .5, .1], right: [-.2, .5, .1], look: [.1, 0], mouth: .1, brow: 0, leftFoot: [.09, ay, az], rightFoot: [-.09, by, bz], lean: .1 * riding(t) + .42 * tip, raise: .008 * abs(sin(f)) * go};
    if (go && !frantic) { d.left = [.2, .46, .1 + .1 * cos(f + PI)]; d.right = [-.2, .46, .1 + .1 * cos(f)]; }
    d = blend(d, {...d, left: [.15, .68, .25], look: [.1, .25]}, mug);
    d = blend(d, {...d, look: [0, -.4], brow: 1, mouth: -1, left: [.3, .7, .1], right: [-.3, .7, .1], squat: .35}, during(t, M.crack, M.sleep, .12));
    d = blend(d, {...d, brow: 1, mouth: 0, look: [0, 0]}, during(t, M.wake, M.walk, .1));
    d = blend(d, {...d, look: [.2, .6], brow: .8, mouth: -.5}, tip);
    d = blend(d, {...d, tilt: .14, look: [-.7, 0], brow: .7, mouth: -.2}, during(t, M.grab + .2, M.turn + .7, .25));
    d = blend(d, {...d, left: [.3, .75, .05], right: [-.3, .75, .05], brow: 1, mouth: -.6, tilt: .12 * sin(t * 9), look: [.6 * sin(t * 9), .3 * cos(t * 9)]}, during(t, M.bonk, M.nap + .3, .1));
    if (frantic) d = {...d, left: [.27, .85 + .2 * sin(t * 25), .1 + .1 * cos(t * 25)], right: [-.27, .85 + .2 * sin(t * 25 + 2), .1 + .1 * cos(t * 25 + 2)], brow: 1, mouth: -1, look: [.3 * sin(t * 13), -.3], lean: .16, tilt: .1 * sin(t * 21)};
    const bathing = after(t, M.splash - .15, .25), found = after(t, M.reveal + .5, .25);
    d = blend(d, {...d, left: [.33, .72, .12], right: [-.33, .72, .12], lean: -.08, tilt: 0, squat: 0, mouth: .8, brow: .4, look: [0, -.3], leftFoot: [.09, 0, 0], rightFoot: [-.09, 0, 0]}, bathing);
    d = blend(d, {...d, look: [-1, .1], brow: 1, mouth: -.3}, during(t, at('bowl', 'hidden') - .2, M.wow, .2));
    const bite = .5 + .5 * sin(t * 6.5), caught = after(t, at('found', 'cream') + .9, .2);
    d = blend(d, {...d, left: [.12, .7, .3], right: [-.1, .74 + .12 * bite, .3], look: [.1, .4 - .35 * bite], mouth: 1, brow: .4}, found * after(t, M.reveal + .7, .3));
    d = blend(d, {...d, look: [1, 0], mouth: -.3, brow: 1, right: [-.1, .7, .3]}, caught);
    pivot.position.set(x, y + .75 * asleep - .95 * bathing + 5.6 * hop(t, M.couch - .05, .65) + 4.6 * hop(t, M.splash - .42, .45), z);
    const fall = max(land(t, M.sleep) * (1 - after(t, M.wake + .25, .5)), land(t, M.nap) * (1 - after(t, M.up - .05, .3)));
    pivot.rotation.z = -PI / 2 * min(1.02, fall) - .12 * during(t, M.bonk, M.nap, .1);
    dad.pose({...d, turn: t > M.sleep && t < M.wake + .7 ? 1.25 : turn}, t);
    dad.eyes.forEach(e => { e.scale.x = e.scale.z = 1; if (shut) e.scale.y = .07; else if (frantic || t > M.wake && t < M.wake + .8) e.scale.setScalar(1.25); });
    pivot.updateMatrixWorld(true);
    const headAt = dad.chest.localToWorld(v3(0, .5, .02)), hipAt = dad.root.localToWorld(v3(0, .42, 0));

    // ---- kid ----
    const ride = riding(t), over = during(t, M.tip + .2, M.turn, .6), [kx, ky, kz, kt] = off(t);
    dad.chest.localToWorld(P1.set(0, .13 + .16 * over + .13 * bathing, -.19 + .3 * over));
    dad.chest.getWorldQuaternion(Q);
    P2.set(kx, ky + 3.6 * hop(t, M.jump - .1, .55) + 2.4 * hop(t, M.nap + .05, .5) + 1.4 * hop(t, A0 + .2, .5) + 2.4 * hop(t, A0 + 1.1, max(.1, M.pour - 1.25 - A0)), kz);
    Q2.setFromEuler(E.set(0, kt, 0)); saddle.position.lerpVectors(P2, P1, ride); saddle.quaternion.slerpQuaternions(Q2, Q, ride);
    const ear = {left: [.25, .6, .34], right: [-.25, .6, .34], leftFoot: [.2, .2, .3], rightFoot: [-.2, .2, .3]}, trot = t * 15;
    let k = {...POSES.rest, look: [.15, .1], mouth: 1, brow: .4};
    if (t < M.jump) k = {...k, leftFoot: [.09, max(0, sin(trot)) * .14, cos(trot) * .26], rightFoot: [-.09, max(0, -sin(trot)) * .14, -cos(trot) * .26], left: [.18, .6, .2 * cos(trot)], right: [-.18, .6, -.2 * cos(trot)]};
    k = blend(k, {...k, ...ear}, ride);
    const perched = max(during(t, M.sleep + .2, M.wake + .3, .2), during(t, M.nap + .4, A0 + .2, .2));
    k = blend(k, {...k, squat: 1.5, leftFoot: [.12, .06, .24], rightFoot: [-.12, .06, .24], look: [.1, .5], mouth: -.1, brow: .5}, perched);
    k = blend(k, {...k, look: [0, -.05], mouth: -.4, brow: .8, left: [.3, .65, .1], right: [-.3, .65, .1]}, during(t, M.sleep + .6, begin[2] - .1, .2));
    const knock = [...M.taps, ...M.tapsB].reduce((a, w) => max(a, hop(t, w - .16, .3)), 0), tapping = max(during(t, M.taps[0] - .4, M.taps[2] + .3), during(t, M.tapsB[0] - .4, M.tapsB[2] + .3));
    k = blend(k, {...k, right: [-.05, .62 - .34 * knock, .34], look: [.1, .7], mouth: 0, brow: -.3}, tapping);
    k = blend(k, {...k, look: [0, -.05], mouth: -.5, brow: -.4, left: [.2, .38, .1], right: [-.2, .38, .1]}, during(t, M.nothing - .1, A0 + .1));
    k = blend(k, {...k, mouth: -1, brow: 1, look: [0, .8], leftFoot: [.24, .5, -.2], rightFoot: [-.24, .5, -.2]}, over);
    k = blend(k, {...k, mouth: .1, brow: -.9, look: [0, .3]}, during(t, M.grab, M.turn + .6));
    k = blend(k, {...k, left: [.32, .95, .1], right: [-.3, .85, .2], leftFoot: [.26, .22, .2], rightFoot: [-.24, .1, -.2], look: [0, .7], mouth: -1, brow: 1, tilt: .2 * sin(t * 14)}, during(t, M.bonk + .05, M.nap + .4, .1));
    const tilt = after(t, M.pour - .1, .3) * (1 - after(t, M.up - .1, .2));
    k = blend(k, {...k, squat: .2, left: [.12, .82, .3], right: [-.12, .82, .3], look: [0, .5], mouth: .7, brow: -.6, leftFoot: [.12, 0, .05], rightFoot: [-.12, 0, .05]}, during(t, A0 + .75, M.up, .15));
    if (frantic) k = {...k, mouth: 1, brow: 1, look: [.1, 0], lean: -.25, leftFoot: [.12 + .05 * sin(t * 30), .5, -.45], rightFoot: [-.12 - .05 * sin(t * 30), .58, -.4]};
    k = blend(k, {...k, left: [.25, 1.05, .05], right: [-.25, 1.05, .05], mouth: 1, brow: .8, look: [0, 0]}, during(t, M.splash + .2, at('bowl', 'hidden')));
    k = blend(k, {...k, right: [-.3, .66, .4], look: [-.9, .3], mouth: -.2, brow: 1}, during(t, at('bowl', 'hidden') - .1, M.wow));
    k = blend(k, {...k, ...ear, look: [0, .7], mouth: 1, brow: .8}, after(t, M.wow, .2));
    k = blend(k, {...k, look: [1, 0], mouth: -.2, brow: 1}, caught);
    kid.pose({...k, x: 0, y: 0, z: 0}, t + 1.3);

    // ---- ants ----
    const pouring = v3(-6.8 + (hipAt.x + .6 + 6.8) * .75, F1 + 5.5, .2);
    farm.position.set(-2.2, F1 + 4.45, -7.2).lerp(pouring, after(t, A0 + .85, .5)); farm.rotation.z = 2.1 * tilt; farm.visible = t < M.up + .1;
    const lip = farm.position.clone().add(v3(-1, -.3, .2));
    ants.forEach((g, i) => {
      const [a, b, c] = g.userData.k, wig = t * (4 + 5 * a) + i, from = M.pour + .15 + i * .045, dry = M.splash + .1;
      if (t < from) g.position.set(farm.position.x + .95 * sin(wig * .3 + i), farm.position.y - .1 + .7 * sin(wig * .23 + b * 6), farm.position.z + .62);
      else if (t < from + .35) { const u = (t - from) / .35; g.position.copy(lip).lerp(hipAt, u); g.position.x += .3 * sin(i * 3); g.position.z += .9; g.position.y -= 1.4 * u * (1 - u); }
      else if (t < dry) g.position.set(hipAt.x + (1.25 - .3 * b) * sin(wig * 1.4), hipAt.y - .2 - 1.7 * c + .3 * sin(wig * 3), hipAt.z + (.75 + .3 * a) * (sin(wig * 1.9) > -.4 ? 1 : -1));
      else { const u = clamp((t - dry) / (.6 + a * .4)); g.position.set(TX, 4, .5).lerp(P2.set(TX - 3.6 + 7.2 * (i + .5) / ants.length, 3.95, 2.85), u); g.position.y += 14 * u * (1 - u) * (.6 + b) + (u === 1 ? .35 * abs(sin(t * 9 + i)) : 0); }
      g.rotation.z = sin(wig * 2) * .5; g.scale.setScalar(t > M.splash ? .95 : t > M.pour ? 1.15 : .72);
    });

    // ---- mom, and what she's up to ----
    const [mx, mz, mt] = sneak(t), pace = abs(sneak(t + .05)[0] - sneak(max(0, t - .05))[0]) > .02 ? 1 : 0, holds = t < M.top - .5;
    let m = {...POSES.rest, look: [.1, 0], mouth: .5, brow: .3, leftFoot: [.09, pace * max(0, sin(t * 8)) * .1, pace * cos(t * 8) * .16], rightFoot: [-.09, pace * max(0, -sin(t * 8)) * .1, -pace * cos(t * 8) * .16]};
    if (holds) m = {...m, left: [.1, .62, .27], right: [-.1, .62, .27], look: [.4 * sin(t * 1.7), 0], squat: .25 * pace, brow: -.4};
    m = blend(m, {...m, look: [.3, -1], brow: 1, mouth: -.6, raise: .04}, during(t, M.crack + .05, at('button', 'once') - .5, .08));
    m = blend(m, {...m, left: [.24, .46, .15], right: [-.2, .95, .12], mouth: 1}, during(t, M.turn + 1.6, M.mom, .3));
    m = blend(m, {...m, look: [-.4, 0], brow: 1, mouth: -.8, left: [.3, .8, .1], right: [-.3, .8, .1]}, during(t, M.mom, M.wow, .15));
    const spooned = after(t, M.wow - .1, .2);
    m = blend(m, {...m, right: [-.12, .78, .28], left: [.2, .47, -.02], look: [0, .05], brow: -1, mouth: -.7}, spooned);
    mom.pose({...m, x: mx, y: 0, z: mz, turn: mt}, t + .7);
    carried.visible = holds; carried.position.copy(mom.hand('left')).add(mom.hand('right')).multiplyScalar(.5).add(P1.set(0, -.45, .1));
    spoon.visible = spooned > .5; spoon.position.copy(mom.hand('right')); spoon.rotation.z = -.15;
    fridge.rotation.y = -1.5 * (1 - after(t, 1.7, .5));

    // ---- everything else that lives here ----
    rolls.forEach(([g, o], i) => {
      const s = max(0, t - M.topple - .05 * (5 - i)), go_ = min(s, .8), teeter = during(t, M.splash + .1, M.topple, .15) * .09 * sin(t * 11) * (o.y - shelf.y);
      g.visible = t > M.top - .4 || i < 3;
      g.position.set(o.x + teeter + (i % 2 ? 1 : -1.1) * go_ * (1.5 + i * .35), max(.45, o.y + 5 * s - 15 * s * s), o.z + go_ * 2.2); g.rotation.z = -go_ * 5;
    });
    const carry = after(t, M.reveal + .75, .4), lap = dad.hand('left').add(v3(-.25, -.5, .5));
    hidden.visible = t > M.top - .5; hidden.position.set(shelf.x, shelf.y - .05 + 1.2 * hop(t, M.reveal, .5), shelf.z - .2).lerp(lap, carry); hidden.scale.setScalar(1 + .25 * during(t, M.reveal, M.reveal + .8));
    rays.visible = t > M.reveal && carry < .9; rays.position.set(shelf.x, shelf.y + 1, shelf.z - .95); rays.rotation.z = t * .7; rays.scale.setScalar(max(.01, land(t, M.reveal) * (1 - carry)));
    water.position.y = 2.6 + .12 * sin(t * 3) + (t > M.splash ? .5 * exp(-(t - M.splash) * 2) * sin(t * 22) : 0);
    duck.position.y = water.position.y + .4 + 6 * hop(t, M.splash + .05, .9); duck.rotation.set(0, .4 * sin(t * .8), .15 * sin(t * 2.7));
    const hitting = t * 13, quiet = t > M.bonk && t < M.nap + 1 ? 0 : 1;
    sister.pose({...POSES.rest, x: -17, y: F1 + .9, z: -5.4, left: [.18, .62 + .13 * quiet * max(0, sin(hitting)), .3], right: [-.18, .62 + .13 * quiet * max(0, -sin(hitting)), .3], look: quiet ? [.2 * sin(t * 6), .25 * sin(hitting / 2)] : [1, 0], brow: quiet ? -.4 : 1, mouth: quiet ? .9 : -.4, tilt: .06 * quiet * sin(hitting / 2)}, t + 2);
    sticks.forEach((q, i) => { q.position.copy(sister.hand(i ? 'right' : 'left')).add(P1.set(i ? .3 : -.3, .1, .6)); q.rotation.set(1.1 + .4 * quiet * (i ? -1 : 1) * sin(hitting), 0, i ? -.4 : .4); });
    cymbals.forEach((q, i) => { q.rotation.x = .2 * quiet * sin(hitting + i); });
    const gust = during(t, M.couch, M.couch + 1.2, .15);
    gramps.pose({...POSES.rest, x: 4.4, y: .7, z: -5.6, turn: .1, left: [.2, .56, .3], right: [-.2, .56, .3], leftFoot: [.1, .02, .42], rightFoot: [-.1, .02, .42], look: [.25, .55 + .05 * sin(t * 1.6)], mouth: -.1, raise: .012 * sin(t * 1.6)}, 0);
    gramps.eyes.forEach(e => { e.scale.y = .07; });
    news.position.set(4.4, 4.1 + 3.4 * gust, -3.2 + gust); news.rotation.set(-.25 + 3 * gust, 1.4 * gust, 2 * gust);
    screen.material.color.setHSL((floor(t * 2.5) * .19) % 1, .7, .75);
    lamp.rotation.z = .1 * sin(t * 1.3) + (t > M.crack ? .35 * exp(-(t - M.crack) * .9) * sin(t * 7) : 0);
    raccoon.position.y = 25.9 + .25 * sin(t * 1.9); raccoon.rotation.y = .7 * sin(t * .7);

    // The dog does whatever dad does.
    const chase = t > M.up + .3, w = place(max(0, t - .5));
    const [dx, dy, dz, dt] = chase ? (t < M.splash + .4 ? w : [-20.2, 0, 4.2, 1.2]) : t > M.walk && t < M.top ? [min(5.6, x + 7), F1, 1.6, 1.2] : [5.4, F1, 1.6, x < 5 ? -1 : 1];
    const doze = chase ? 0 : asleep, trotting = chase && t < M.splash + .4 || t > M.walk && t < M.top - 1.2 ? 1 : 0;
    dog.g.position.set(dx, dy + (chase ? 4 * hop(t, M.couch + .45, .65) : 0), dz + (chase && t < M.splash ? .8 : 0)); dog.g.rotation.y = dt < 0 ? PI + .35 : -.35;
    dog.legs.forEach((l, i) => { l.rotation.z = .8 * trotting * sin(t * (chase ? 26 : 11) + (i % 3 ? PI : 0)); l.scale.y = 1 - .75 * doze; });
    dog.body.position.y = 1.5 - .85 * doze + .12 * trotting * abs(sin(t * 13)); dog.head.rotation.z = -.35 * doze + .1 * sin(t * 2); dog.tail.rotation.x = .8 * (1 - doze) * sin(t * 14); dog.eyes.forEach(e => { e.scale.y = doze > .6 ? .1 : 1; });
    // The cat has seen worse.
    cat.g.position.copy(CAT); cat.g.rotation.y = -.5; cat.head.rotation.y = t > lap0 && t < lap1 ? ((t - lap0) / (lap1 - lap0) * 2 * PI + PI) % (2 * PI) - PI : .4 * sin(t * .7);
    cat.legs.forEach((l, i) => { l.scale.y = i > 1 ? .4 : 1; }); cat.body.rotation.z = .45; cat.body.position.y = 1.55; cat.tail.rotation.x = .9 * sin(t * 2.2); cat.eyes.forEach(e => { e.scale.y = .55; });

    // ---- effects ----
    const hit = [[M.crack, v3(x - 1, y + 4.6, 1.5)], [M.bonk, v3(-11.3, lintel + .3, 3)]].map(([w_, q]) => [t > w_ ? exp(-(t - w_) * 3) * min(1, (t - w_) * 18) : 0, q]).sort((a, b) => b[0] - a[0])[0];
    pow.visible = hit[0] > .1; pow.position.copy(hit[1]); pow.scale.setScalar(max(.01, hit[0])); pow.rotation.z = floor(t * 12) * .5;
    const seeing = during(t, M.bonk + .1, M.nothing, .3);
    dizzy.forEach((g, i) => { const a = t * 5 + i * PI / 2; g.visible = seeing > .05; g.position.set(headAt.x + 1.9 * cos(a), headAt.y + 1.5 + .4 * sin(a), headAt.z + 1.9 * sin(a) + .6); g.scale.setScalar(max(.01, seeing)); g.rotation.z = t * 3; });
    dust(t, t > M.nap ? M.nap + .4 : t > M.bonk ? M.bonk : M.sleep + .42, [t > M.bonk ? -6 : -3, F1 + .4, 1], 5, 5, .8);
    splash(t, M.splash, [TX, 3.4, 1.6], 7, 15, 1.4);
    confetti.forEach((q, i) => q(t, M.wow + .05 * i, [TX - 1.5 + i, 4, 3.4], 5, 17, 2));

    page(scene, camera);

    // ---- words on the picture ----
    const tags = [], name = (text, from, to, target, size = 128) => { const u = min(1, land(t, from)) * (1 - after(t, to - .12, .16)); if (u > .02) tags.push({text, x: 540, y: 330, to: target && px(target), grow: u, size}); };
    const crown = headAt.clone().add(v3(0, 1, 0));
    name('ONE DAD', at('climb', 'dad') + .05, at('climb', 'free') - .15, crown);
    name('$0', at('climb', 'free') - .05, begin[1] - .05, null, 210);
    name('ON BUTTON', at('button', 'thats'), begin[3], crown);
    name('STEERING', at('steer', 'thats'), begin[5], dad.chest.localToWorld(v3(-.13, .47, .03)));
    name('TURBO', at('ants', 'thats'), begin[8], hipAt.clone().add(v3(0, .5, 1)), 170);
    const [hx, hy] = px(headAt);
    [...M.taps, ...M.tapsB].forEach((w_, i) => { const u = min(1, land(t, w_)) * (1 - after(t, w_ + .5, .15)); if (u > .02) tags.push({text: String(i % 3 + 1), x: hx + 120, y: hy - 170, grow: u, size: 190, color: i > 2 ? '#b9bfca' : '#ffc21a'}); });
    if (shut) for (let i = 0; i < 3; i++) { const u = (t * .55 + i / 3) % 1; tags.push({text: 'Z', x: hx + 60 + 130 * u, y: hy - 90 - 260 * u, grow: sin(PI * u) * (1 - tapping), size: 70 + 60 * u, color: '#ffffff'}); }
    return tags;
  };
}
