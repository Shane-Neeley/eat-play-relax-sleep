import * as THREE from "three/webgpu";
import {MeshBasicNodeMaterial} from "three/webgpu";
import {abs, color, cos, float, mix, positionLocal, sin, smoothstep, uniform, vec2, vec4} from "three/tsl";

export function createTidalVeil(config, {THREE: Three = THREE, world = {width: 17.2, height: 9.8}}) {
  const time = uniform(0);
  const bass = uniform(0);
  const mids = uniform(0);
  const highs = uniform(0);
  const gain = Number.isFinite(config.gain) ? Math.max(0.15, Math.min(1, config.gain)) : 0.72;
  const mint = color(config.colorA || "#256d5a");
  const amber = color(config.colorB || "#755a2d");
  const blue = color(config.colorC || "#244f64");
  const material = new MeshBasicNodeMaterial({
    transparent: true,
    depthWrite: false,
    side: Three.DoubleSide,
  });
  const point = positionLocal.xy;
  const phase = time.mul(0.32).add(bass.mul(0.22));
  const tide = sin(point.x.mul(0.28).add(sin(point.y.mul(0.52).add(phase.mul(0.72))).mul(0.8)).add(phase.mul(0.52)))
    .add(cos(point.y.mul(0.42).sub(point.x.mul(0.12)).sub(phase.mul(0.4))));
  const nestedContours = sin(tide.mul(2.15).add(phase.mul(0.12)));
  const contour = float(1).sub(smoothstep(0.018, 0.085, abs(nestedContours)));
  const caustic = abs(cos(point.x.mul(0.34).add(phase)).mul(sin(point.y.mul(0.48).sub(phase.mul(0.8)))));
  const inkMix = smoothstep(-0.72, 0.85, tide.add(point.y.mul(-0.1)).add(phase.mul(0.16)));
  const baseTint = mix(mint, blue, inkMix);
  const tint = mix(baseTint, amber, smoothstep(0.45, 1.15, tide.add(mids.mul(0.2))));
  const alpha = contour.mul(float(0.038).add(mids.mul(0.025))).add(caustic.mul(highs).mul(0.014)).mul(gain);
  material.colorNode = vec4(tint, alpha);
  const mesh = new Three.Mesh(new Three.PlaneGeometry(world.width, world.height), material);
  mesh.position.set(0, 0, -2.8);
  mesh.frustumCulled = false;

  return {
    object: mesh,
    update(seconds, controls) {
      time.value = seconds;
      bass.value = controls.bass ?? 0;
      mids.value = controls.mids ?? 0;
      highs.value = controls.highs ?? 0;
    },
    dispose() {
      mesh.geometry.dispose();
      material.dispose();
    },
  };
}
