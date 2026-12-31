// Storybook look for a Three.js scene: flat color, soft shadow and an ink line
// wherever one thing ends and another begins. Served to scenes as './toon.mjs'.
//
//   import {toon, inked, trough, chevrons, along} from './toon.mjs';
//   const paint = toon(T), draw = inked(T, renderer);
//   scene.add(new T.Mesh(geometry, paint(0xe8432e)));
//   draw(scene, camera);
//
// Meshes on layer 1 are effects such as smoke, fire and arrows. They get no ink
// and draw over the lines. userData.ink = 0 turns lines off for far scenery.

export function toon(T, {steps = [150, 215, 255]} = {}) {
  const ramp = new T.DataTexture(new Uint8Array(steps.flatMap(v => [v, v, v, 255])), steps.length, 1);
  ramp.minFilter = ramp.magFilter = T.NearestFilter;
  ramp.needsUpdate = true;
  const made = new Map();
  return (color, options = {}) => {
    const key = color + JSON.stringify(options);
    if (!made.has(key)) made.set(key, new T.MeshToonMaterial({color, gradientMap: ramp, side: T.DoubleSide, ...options}));
    return made.get(key);
  };
}

const QUAD = 'varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,0.,1.);}';

export function inked(T, renderer, {width = 1080, height = 1920, sharp = 1.5, line = 3.2, ink = 0x14131c} = {}) {
  const w = Math.round(width * sharp), h = Math.round(height * sharp);
  const target = samples => new T.WebGLRenderTarget(w, h, {type: T.HalfFloatType, samples});
  const color = target(4), data = target(0), page = target(4);
  data.texture.minFilter = data.texture.magFilter = T.NearestFilter;
  // Normal, distance and a number per mesh. Lines fall where these jump.
  const probe = new T.ShaderMaterial({side: T.DoubleSide, uniforms: {id: {value: 0}},
    vertexShader: 'varying vec3 n;varying float d;void main(){vec4 p=modelViewMatrix*vec4(position,1.);n=normalMatrix*normal;d=-p.z;gl_Position=projectionMatrix*p;}',
    fragmentShader: 'uniform float id;varying vec3 n;varying float d;void main(){vec3 q=normalize(n)*(gl_FrontFacing?1.:-1.);gl_FragColor=vec4(q.xy,d,id);}'});
  const depthOnly = new T.MeshBasicMaterial({colorWrite: false, side: T.DoubleSide});
  const compose = new T.ShaderMaterial({depthTest: false, depthWrite: false, vertexShader: QUAD,
    uniforms: {c: {value: color.texture}, g: {value: data.texture}, px: {value: new T.Vector2(1 / w, 1 / h)},
      r: {value: line * sharp / 2}, ink: {value: new T.Color(ink)}},
    fragmentShader: `uniform sampler2D c,g;uniform vec2 px;uniform float r;uniform vec3 ink;varying vec2 v;
      float jump(vec4 a,vec4 b){
        if(a.a<.5&&b.a<.5)return 0.;
        if(abs(a.a-b.a)>.25)return 1.;
        float near=min(a.b,b.b);
        float step_=smoothstep(.02,.05,abs(a.b-b.b)/near);
        return max(step_,.8*smoothstep(.55,.9,length(a.rg-b.rg)));
      }
      void main(){
        vec4 m=texture2D(g,v);float e=0.;
        for(int i=0;i<12;i++){
          float a=float(i)*.5236;vec2 o=vec2(cos(a),sin(a))*px*r;
          e+=jump(m,texture2D(g,v+o));
        }
        gl_FragColor=vec4(mix(texture2D(c,v).rgb,ink,smoothstep(.08,.42,e/12.)),1.);
      }`});
  const show = new T.ShaderMaterial({depthTest: false, depthWrite: false, vertexShader: QUAD, uniforms: {c: {value: page.texture}},
    fragmentShader: 'uniform sampler2D c;varying vec2 v;void main(){gl_FragColor=vec4(texture2D(c,v).rgb,1.);\n#include <colorspace_fragment>\n}'});
  const flat = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), sheet = new T.Scene();
  const quad = new T.Mesh(new T.PlaneGeometry(2, 2), compose);
  quad.frustumCulled = false;
  sheet.add(quad);
  let next = 1;
  const seen = new WeakSet(), clear = new T.Color(0, 0, 1000);
  function tag(o) {
    if (!o.isMesh || seen.has(o)) return;
    seen.add(o);
    const id = o.userData.ink === 0 ? 0 : o.userData.ink ?? next++;
    const before = o.onBeforeRender;
    o.onBeforeRender = function (r, s, c, g, m, group) {
      if (m === probe) { m.uniforms.id.value = id; m.uniformsNeedUpdate = true; }
      before.call(this, r, s, c, g, m, group);
    };
  }
  return function draw(scene, camera) {
    scene.traverse(tag);
    const back = scene.background, shadows = renderer.shadowMap.autoUpdate;
    camera.layers.set(0);
    renderer.setRenderTarget(color);
    renderer.render(scene, camera);
    renderer.shadowMap.autoUpdate = false;
    scene.background = null;
    scene.overrideMaterial = probe;
    const old = renderer.getClearColor(new T.Color()), alpha = renderer.getClearAlpha();
    renderer.setClearColor(clear, 0);
    renderer.setRenderTarget(data);
    renderer.render(scene, camera);
    renderer.setClearColor(old, alpha);
    quad.material = compose;
    renderer.setRenderTarget(page);
    renderer.render(sheet, flat);
    // Effects sit on top of the ink but still hide behind solid things.
    renderer.autoClear = false;
    renderer.clearDepth();
    scene.overrideMaterial = depthOnly;
    renderer.render(scene, camera);
    scene.overrideMaterial = null;
    camera.layers.set(1);
    renderer.render(scene, camera);
    renderer.autoClear = true;
    camera.layers.set(0);
    scene.background = back;
    renderer.shadowMap.autoUpdate = shadows;
    quad.material = show;
    renderer.setRenderTarget(null);
    renderer.render(sheet, flat);
  };
}

// A pipe with its near half sawn off, so you can watch what's inside.
// radius may be a number or a function of 0..1 along the curve.
export function trough(T, curve, radius, {wall = .16, steps = 60, front = new T.Vector3(0, 0, 1)} = {}) {
  const size = typeof radius === 'function' ? radius : () => radius;
  const arc = 12, ring = [];
  for (let i = 0; i <= arc; i++) ring.push([Math.PI * i / arc, 0]);
  for (let i = arc; i >= 0; i--) ring.push([Math.PI * i / arc, 1]);
  ring.push(ring[0]);
  const points = [], index = [], at = new T.Vector3(), way = new T.Vector3(), side = new T.Vector3(), up = new T.Vector3();
  for (let j = 0; j <= steps; j++) {
    const u = j / steps, r = size(u);
    curve.getPointAt(u, at);
    curve.getTangentAt(u, way);
    side.crossVectors(way, front).normalize();
    up.crossVectors(side, way).normalize();
    for (const [a, outer] of ring) {
      const q = r + outer * wall, x = Math.cos(a) * q, y = -Math.sin(a) * q;
      points.push(at.x + side.x * x + up.x * y, at.y + side.y * x + up.y * y, at.z + side.z * x + up.z * y);
    }
  }
  const n = ring.length;
  for (let j = 0; j < steps; j++) for (let i = 0; i < n - 1; i++) {
    const a = j * n + i, b = a + n;
    index.push(a, b, a + 1, b, b + 1, a + 1);
  }
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(points, 3));
  g.setIndex(index);
  const flat = g.toNonIndexed();
  flat.computeVertexNormals();
  return flat;
}

// Bold arrows that ride a curve. Call the returned function every frame with a
// phase, a 0..1 strength and an optional range of the curve to use.
export function chevrons(T, parent, curve, color, {count = 6, size = .5, lift = .1, outline = 0x14131c} = {}) {
  const s = new T.Shape([[-1, -.75], [.15, -.75], [1, 0], [.15, .75], [-1, .75], [-.2, 0]].map(([x, y]) => new T.Vector2(x, y)));
  const g = new T.ShapeGeometry(s), items = [];
  const face = new T.MeshBasicMaterial({color, side: T.DoubleSide}), edge = new T.MeshBasicMaterial({color: outline, side: T.DoubleSide});
  for (let i = 0; i < count; i++) {
    const m = new T.Group(), a = new T.Mesh(g, face), b = new T.Mesh(g, edge);
    b.scale.setScalar(1.28);
    b.position.set(-.04, 0, -.03);
    m.add(a, b);
    m.traverse(o => o.layers.set(1));
    parent.add(m);
    items.push(m);
  }
  const at = new T.Vector3(), way = new T.Vector3();
  return (phase, strength = 1, from = 0, to = 1) => items.forEach((m, i) => {
    const u = ((i / count + phase) % 1 + 1) % 1;
    curve.getPointAt(from + (to - from) * u, at);
    curve.getTangentAt(from + (to - from) * u, way);
    m.visible = strength > .02;
    m.position.copy(at);
    m.position.z += lift;
    m.rotation.set(0, 0, Math.atan2(way.y, way.x));
    m.scale.setScalar(Math.max(1e-3, size * strength * Math.min(1, u * 8, (1 - u) * 8)));
  });
}

export const along = (T, points, tension = .5) =>
  new T.CatmullRomCurve3(points.map(p => new T.Vector3(...p)), false, 'catmullrom', tension);
