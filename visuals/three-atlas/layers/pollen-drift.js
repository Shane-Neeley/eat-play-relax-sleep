import * as THREE from "three/webgpu";
import {SpriteNodeMaterial} from "three/webgpu";
import {Fn, color, float, fract, instanceIndex, instancedArray, length, max, mix, sin, smoothstep, uniform, uv, vec3, vec4} from "three/tsl";

const DEFAULT_COLORS = ["#9be7cb", "#f2c879"];

export function createPollenDrift(config, {THREE: Three = THREE, webgpu, world = {width: 17.2, height: 9.4}}) {
  const group = new Three.Group();
  const count = Math.max(64, Math.min(16000, Math.floor(config.count ?? 1400)));
  const clock = uniform(0);
  const bass = uniform(0);
  const highs = uniform(0);
  const speed = Number.isFinite(config.speed) ? Math.max(0.05, Math.min(2.5, config.speed)) : 0.42;
  const width = Number.isFinite(config.width) ? Math.max(4, Math.min(24, config.width)) : world.width * 0.96;
  const height = Number.isFinite(config.height) ? Math.max(4, Math.min(14, config.height)) : world.height * 0.94;
  const palette = (Array.isArray(config.colors) && config.colors.length ? config.colors : DEFAULT_COLORS).map((value) => color(value));
  const sparkle = webgpu ? instancedArray(count, "float").setName("EPRS.Atlas.PollenPulse") : null;
  let computeNode = null;

  if (sparkle) {
    computeNode = Fn(() => {
      const id = float(instanceIndex);
      const pulse = float(0.5).add(sin(clock.mul(1.3).add(id.mul(0.7))).mul(0.5));
      sparkle.element(instanceIndex).assign(pulse);
    })().compute(count).setName("EPRS Atlas: audio-tinted pollen drift");
  }

  const material = new SpriteNodeMaterial({transparent: true, depthWrite: false, sizeAttenuation: false});
  const id = float(instanceIndex);
  const seed = fract(sin(id.mul(12.9898)).mul(43758.5453));
  const seedB = fract(sin(id.mul(39.346)).mul(24634.6345));
  const drift = fract(seedB.add(clock.mul(speed).div(height)));
  const x = seed.sub(0.5).mul(width).add(sin(clock.mul(0.26).add(id.mul(0.13))).mul(0.16).mul(float(1).add(highs)));
  const y = drift.sub(0.5).mul(height);
  material.positionNode = vec3(x, y, float(-0.18).sub(seed.mul(0.5)));
  const tint = palette.length === 1 ? palette[0] : mix(palette[0], palette[palette.length - 1], seed);
  const shaderPulse = float(0.5).add(sin(clock.mul(1.3).add(id.mul(0.7))).mul(0.5));
  const twinkle = sparkle ? sparkle.toAttribute() : shaderPulse;
  const roundMask = float(1).sub(smoothstep(0.35, 0.5, length(uv().sub(0.5))));
  const plateMask = smoothstep(width * 0.14, width * 0.22, x)
    .mul(smoothstep(-height * 0.31, -height * 0.23, y))
    .mul(float(1).sub(smoothstep(height * 0.30, height * 0.36, y)));
  const labelMask = smoothstep(-width * 0.48, -width * 0.40, x)
    .mul(smoothstep(height * 0.30, height * 0.37, y));
  const footerMask = smoothstep(-width * 0.5, -width * 0.42, x)
    .mul(float(1).sub(smoothstep(width * 0.34, width * 0.45, x)))
    .mul(float(1).sub(smoothstep(-height * 0.49, -height * 0.40, y)));
  const clearMask = float(1).sub(max(plateMask, max(labelMask, footerMask))).max(0);
  material.colorNode = vec4(tint, float(0.36).add(twinkle.mul(0.46)).add(bass.mul(0.08)).mul(roundMask).mul(clearMask));
  material.scaleNode = float(0.035).add(seed.mul(0.022)).add(twinkle.mul(0.018)).add(highs.mul(0.01));
  const instances = new Three.InstancedMesh(new Three.PlaneGeometry(1, 1), material, count);
  const identity = new Three.Matrix4();
  for (let index = 0; index < count; index += 1) instances.setMatrixAt(index, identity);
  instances.instanceMatrix.needsUpdate = true;
  instances.frustumCulled = false;
  group.add(instances);

  return {
    object: group,
    computeNode,
    update(time, controls) {
      clock.value = time;
      bass.value = controls.bass ?? 0;
      highs.value = controls.highs ?? 0;
    },
    dispose() {
      group.traverse((object) => {
        object.geometry?.dispose?.();
        object.material?.dispose?.();
      });
    },
  };
}
