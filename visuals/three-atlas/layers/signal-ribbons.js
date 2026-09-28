import * as THREE from "three/webgpu";
import {MeshBasicNodeMaterial} from "three/webgpu";
import {cos, float, positionLocal, sin, uniform, vec3} from "three/tsl";

const DEFAULT_COLORS = ["#5de5b6", "#80c9d9", "#f2ba69", "#c3e6d7"];

export function createSignalRibbons(config, {THREE: Three = THREE, signal, world = {width: 17.2, height: 9.4}}) {
  const group = new Three.Group();
  const bands = Math.max(3, Math.min(8, config.bands ?? 5));
  const t = uniform(0);
  const uniforms = {
    bass: uniform(0), mids: uniform(0), highs: uniform(0),
    energy: uniform(0), onset: uniform(0),
  };
  const colors = Array.isArray(config.colors) && config.colors.length ? config.colors : DEFAULT_COLORS;
  const width = Number.isFinite(config.width) ? Math.max(4, Math.min(24, config.width)) : world.width * 0.55;
  const centerX = Number.isFinite(config.centerX) ? config.centerX : -world.width * 0.27;
  const laneSpacing = world.height / (bands + 1);

  for (let band = 0; band < bands; band += 1) {
    const points = [];
    for (let i = 0; i <= 220; i += 1) {
      const x = centerX + (i / 220 - 0.5) * width;
      const wave = Math.sin(i * 0.035 + band * 0.92) * laneSpacing * 0.44 + Math.sin(i * 0.012 - band * 1.3) * laneSpacing * 0.15;
      const y = -world.height / 2 + laneSpacing * (band + 1) + wave;
      points.push(new Three.Vector3(x, y, -0.48 - band * 0.035));
    }
    const geometry = new Three.TubeGeometry(new Three.CatmullRomCurve3(points), 440, 0.013 + (band % 3) * 0.003, 4, false);
    const material = new MeshBasicNodeMaterial({
      color: colors[band % colors.length],
      transparent: true,
      opacity: 0.17 + (bands - band) * 0.018,
      depthWrite: false,
    });
    const phase = float(band * 1.7);
    const lowWave = sin(positionLocal.x.mul(0.64).add(t.mul(0.65 + band * 0.08)).add(phase));
    const fineWave = sin(positionLocal.x.mul(1.37).sub(t.mul(0.42)).add(phase.mul(1.9)));
    const swell = float(0.095).add(uniforms.bass.mul(0.27)).add(uniforms.energy.mul(0.1));
    const yOffset = lowWave.mul(swell).add(fineWave.mul(0.055).mul(uniforms.highs.add(0.25)));
    const zOffset = cos(positionLocal.x.mul(0.24).sub(t.mul(0.31))).mul(0.11).mul(uniforms.mids.add(0.15));
    material.positionNode = positionLocal.add(vec3(0, yOffset, zOffset));
    const mesh = new Three.Mesh(geometry, material);
    mesh.frustumCulled = false;
    group.add(mesh);
  }

  return {
    object: group,
    update(time, controls) {
      t.value = time;
      for (const key of ["bass", "mids", "highs", "energy", "onset"]) uniforms[key].value = controls[key] ?? 0;
      signal?.(controls);
    },
    dispose() {
      group.traverse((object) => {
        object.geometry?.dispose?.();
        object.material?.dispose?.();
      });
    },
  };
}
