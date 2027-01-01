import {
  BufferAttribute, BufferGeometry, CanvasTexture, Color, DirectionalLight, DoubleSide, Group,
  HemisphereLight, InstancedMesh, MathUtils, Mesh, MeshBasicMaterial, MeshLambertMaterial, MeshPhysicalMaterial,
  MeshStandardMaterial, NeutralToneMapping, Object3D, PerspectiveCamera, PlaneGeometry, PMREMGenerator, PointLight, Points,
  PointsMaterial, Scene, SpotLight, SRGBColorSpace, Vector3, WebGLRenderer,
} from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import modelUrl from './scene.glb?url';
import { CATEGORIES } from './categories.js';
import { createScreen, faceCanvas, sheetCanvas } from './textures.js';

const { clamp, lerp } = MathUtils;
const span = (p, a, b) => clamp((p - a) / (b - a), 0, 1);
const easeOut = (t) => 1 - (1 - t) ** 4;
const easeInOut = (t) => (t < 0.5 ? 8 * t ** 4 : 1 - (-2 * t + 2) ** 4 / 2);

const easeBack = (t) => 1 + 2.4 * (t - 1) ** 3 + 1.4 * (t - 1) ** 2;
const bump = (t) => Math.sin(Math.PI * t);

// Scroll timeline, as fractions of the pinned section.
const OPEN = [0.015, 0.14], SPILL = [0.09, 0.36], RISE = [0.34, 0.5], SORT = [0.45, 0.79], TUCK = [0.85, 0.945], CLOSE = [0.935, 0.985];
// Lid angles in radians from upright: ajar with light spilling out, open, shut.
const AJAR = 1.2, WIDE = -0.3, SHUT = Math.PI / 2;
/** Files hover only between these points; elsewhere only the glow moves, so half the frames will do. */
export const isStill = (p) => p <= SPILL[0] || p >= SORT[1];
const breathe = () => new Promise((resolve) => setTimeout(resolve));

const texture = (canvas) => Object.assign(new CanvasTexture(canvas), { colorSpace: SRGBColorSpace, flipY: false, anisotropy: 4 });

/** Expand quantised attributes to floats so the node transform can be baked in. */
function bake(mesh) {
  const g = new BufferGeometry();
  for (const [name, size] of [['position', 3], ['normal', 3], ['uv', 2]]) {
    const from = mesh.geometry.attributes[name], out = new Float32Array(from.count * size);
    for (let i = 0; i < from.count; i++) for (let k = 0; k < size; k++) out[i * size + k] = from.getComponent(i, k);
    g.setAttribute(name, new BufferAttribute(out, size));
  }
  g.setIndex(mesh.geometry.index);
  return g.applyMatrix4(mesh.matrixWorld);
}

/** Soft coloured edge light, the cheap way to get the translucent look of moulded toys. */
function toy(material, rim, strength = 0.55) {
  material.onBeforeCompile = (shader) => {
    shader.uniforms.rim = { value: new Color(rim).multiplyScalar(strength) };
    shader.fragmentShader = `uniform vec3 rim;\n${shader.fragmentShader}`.replace('#include <emissivemap_fragment>',
      '#include <emissivemap_fragment>\n  totalEmissiveRadiance += rim * pow(1.0 - saturate(dot(normal, normalize(vViewPosition))), 2.6);');
  };
  return material;
}

function softDot(stops) {
  const c = Object.assign(document.createElement('canvas'), { width: 256, height: 256 }), g = c.getContext('2d');
  const fill = g.createRadialGradient(128, 128, 0, 128, 128, 128);
  stops.forEach(([at, color]) => fill.addColorStop(at, color));
  g.fillStyle = fill; g.fillRect(0, 0, 256, 256);
  return Object.assign(new CanvasTexture(c), { colorSpace: SRGBColorSpace });
}

export async function createStage(canvas, { reducedMotion = false } = {}) {
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: 'high-performance' });
  renderer.toneMapping = NeutralToneMapping;
  renderer.shadowMap.enabled = true;

  // Yield between the heavy steps so setup never blocks scrolling for long.
  await breathe();
  const scene = new Scene(), camera = new PerspectiveCamera(28, 1, 0.1, 20);
  const pmrem = new PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.03).texture;
  scene.environmentIntensity = 0.42;
  pmrem.dispose();

  // Animated-film lighting: soft key from the front left, lots of coloured bounce, bright rims from behind.
  const key = new SpotLight('#fff1dc', 27, 0, 0.42, 0.9, 2);
  key.position.set(-1.1, 3.0, 2.3);
  key.target.position.set(0, 0.4, -0.05);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.radius = 7; key.shadow.bias = -0.0004; key.shadow.normalBias = 0.006;
  key.shadow.camera.near = 1.5; key.shadow.camera.far = 6;
  const bounce = new HemisphereLight('#e9ffd0', '#14603a', 0.42);
  const rimWarm = new DirectionalLight('#ffd84a', 2.6), rimCool = new DirectionalLight('#7dff9a', 2.2);
  rimWarm.position.set(1.6, 0.8, -1.4); rimCool.position.set(-1.7, 0.9, -1.1);
  const glow = new PointLight('#d6ff6a', 0.4, 1.6, 2);
  scene.add(key, key.target, bounce, rimWarm, rimCool, glow);

  // Floor that catches shadows and fades out before its edges show, with a pulsing pool of light on top.
  const ground = new Mesh(new PlaneGeometry(4.4, 4.4), new MeshLambertMaterial({ color: '#12362a', transparent: true, alphaMap: softDot([[0, '#fff'], [0.35, '#999'], [1, '#000']]), depthWrite: false }));
  ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true;
  const pool = new Mesh(new PlaneGeometry(1.9, 1.5), new MeshBasicMaterial({ map: softDot([[0, 'rgb(255 224 74)'], [0.28, 'rgb(166 232 50 / 0.72)'], [0.6, 'rgb(28 140 66 / 0.26)'], [1, 'rgb(10 90 50 / 0)']]), transparent: true, depthWrite: false, toneMapped: false }));
  pool.rotation.x = -Math.PI / 2; pool.position.y = 0.002;
  scene.add(ground, pool);

  // Two depths of drifting sparks: small sharp ones behind, big soft ones near the lens.
  const spark = softDot([[0, '#fff'], [0.25, 'rgb(233 255 138 / 0.55)'], [1, 'rgb(200 255 90 / 0)']]);
  const sparks = [[110, 0.016, 2.4, -0.5, 0.75], [16, 0.075, 1.7, 0.75, 0.16]].map(([count, size, spread, z, opacity]) => {
    const at = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) at.set([(Math.random() - 0.5) * spread, Math.random() * 1.5, z + (Math.random() - 0.5) * 0.9], i * 3);
    const points = new Points(new BufferGeometry().setAttribute('position', new BufferAttribute(at, 3)),
      new PointsMaterial({ map: spark, color: '#d8ff7a', size, transparent: true, opacity, depthWrite: false }));
    scene.add(points);
    return points;
  });

  const [gltf, screen] = await Promise.all([
    new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(modelUrl),
    document.fonts.load('700 40px "Quicksand"').then(createScreen),
  ]);
  const root = gltf.scene;
  root.updateMatrixWorld(true);
  const part = (name) => root.getObjectByName(name);
  const folderModel = part('folder'), sheet = part('sheet');
  const sheetGeometry = bake(sheet);
  folderModel.removeFromParent(); sheet.removeFromParent();
  const gloss = { roughness: 0.38, clearcoat: 0.55, clearcoatRoughness: 0.3 };
  const neon = new MeshBasicMaterial({ color: '#c8ff3d', toneMapped: false });
  const finish = {
    shell: toy(new MeshPhysicalMaterial({ color: '#dedaca', ...gloss }), '#c9ff6a', 0.22),
    plate: new MeshStandardMaterial({ color: '#0c3325', roughness: 0.5 }),
    key: toy(new MeshStandardMaterial({ color: '#1d6a48', roughness: 0.42 }), '#a8ff6a', 0.35),
    accent: toy(new MeshStandardMaterial({ color: '#ffcf2e', roughness: 0.4 }), '#fff2a0', 0.35),
    strip: neon, logo: toy(new MeshPhysicalMaterial({ color: '#22a35c', ...gloss }), '#c9ff6a', 0.5),
  };
  root.traverse((o) => {
    if (!o.isMesh || o.name === 'screen') return;
    // The strip and logo share one exported material, so go by mesh name first.
    o.material = finish[o.name] ?? finish[o.material.name];
    o.castShadow = o.receiveShadow = o.material !== neon;
  });
  scene.add(root);

  const lid = part('lid'), hingeY = lid.position.y;
  const screenTexture = texture(screen.canvas);
  part('screen').material = new MeshBasicMaterial({ map: screenTexture, toneMapped: false, side: DoubleSide });
  glow.position.set(0, 0.12, -0.02); root.add(glow);

  await breathe();
  // Folders
  const folders = await Promise.all(CATEGORIES.map(async (cat) => {
    const group = new Group(), model = folderModel.clone();
    const face = texture(await faceCanvas(cat)), tint = new Color(cat.pop), pale = new Color(cat.pop).lerp(new Color('#fff'), 0.5);
    const parts = {
      folder_body: toy(new MeshPhysicalMaterial({ color: tint.clone().multiplyScalar(0.62), ...gloss }), pale),
      folder_front: toy(new MeshPhysicalMaterial({ color: tint, ...gloss }), pale),
      folder_face: new MeshBasicMaterial({ map: face, transparent: true, polygonOffset: true, polygonOffsetFactor: -2 }),
    };
    model.traverse((o) => {
      if (!o.isMesh) return;
      o.material = parts[o.material.name];
      o.castShadow = o.receiveShadow = o.material !== parts.folder_face;
    });
    group.add(model); scene.add(group);
    return { group, home: new Vector3(), tilt: 0, squash: 0 };
  }));

  // Files: one instanced mesh per category keeps this to nine draw calls.
  let seed = 11;
  const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const files = [];
  const meshes = await Promise.all(CATEGORIES.map(async (cat) => {
    const mesh = new InstancedMesh(sheetGeometry, toy(new MeshStandardMaterial({ map: texture(await sheetCanvas(cat)), roughness: 0.5 }), '#e9ffb0', 0.3), cat.count);
    mesh.castShadow = mesh.receiveShadow = true; mesh.frustumCulled = false; scene.add(mesh);
    return mesh;
  }));
  CATEGORIES.forEach((cat, k) => {
    for (let i = 0; i < cat.count; i++) files.push({ k, i, order: random() });
  });
  files.sort((a, b) => a.order - b.order);
  files.forEach((f, n) => {
    const t = n / (files.length - 1);
    f.spill = t; f.sort = clamp(t * 0.85 + random() * 0.15, 0, 1);
    f.start = new Vector3((random() - 0.5) * 0.46, 0.13 + random() * 0.26, 0);
    f.start.z = -0.17 - f.start.y * 0.31;
    // Even spread over a golden-angle spiral, so the cloud has no clumps or holes.
    const a = n * 2.39996, r = Math.sqrt((n + 0.5) / files.length);
    f.cloud = new Vector3(Math.cos(a) * r, Math.sin(a) * r, random());
    f.spin = new Vector3((random() - 0.5) * 0.9, (random() - 0.5) * 1.1, (random() - 0.5) * 0.9);
    f.phase = random() * 6.28; f.slot = f.i / Math.max(CATEGORIES[f.k].count - 1, 1);
  });

  let portrait = false, width = 1, height = 1, quality = 1;
  const views = [];
  function layout() {
    width = canvas.clientWidth; height = canvas.clientHeight;
    if (!width || !height) return;
    portrait = width / height < 0.95;
    renderer.setPixelRatio(Math.min(devicePixelRatio, portrait ? 1.6 : 1.8) * quality);
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    const cols = 3, rows = 3;
    folders.forEach((f, k) => {
      const row = Math.floor(k / cols), x = (k % cols) - 1;
      f.home.set(x * 0.325, 0.5 + (rows - 1 - row) * 0.258, -0.32 + Math.abs(x) * 0.07);
      f.tilt = -x * 0.13;
    });
    // [position, target] for the start, the spill and the sort. Distance grows until the content fits.
    const need = (halfWidth, halfHeight) => {
      const tan = Math.tan(MathUtils.degToRad(camera.fov / 2)), usable = portrait ? 0.94 : 0.62;
      return Math.max(halfHeight / tan, halfWidth / (tan * camera.aspect * usable));
    };
    const place = (x, y, z, ty, d) => ({ at: new Vector3(x, y, z).normalize().multiplyScalar(d).add(new Vector3(0, ty, 0)), to: new Vector3(0, ty, 0) });
    views[0] = place(-0.4, 0.42, 1, portrait ? 0.12 : 0.15, need(portrait ? 0.38 : 0.45, 0.33));
    views[1] = place(-0.16, 0.2, 1, portrait ? 0.52 : 0.45, need(portrait ? 0.48 : 0.68, 0.6));
    views[2] = place(0.12, 0.1, 1, portrait ? 0.62 : 0.61, need(0.54, portrait ? 0.8 : 0.74));
    views[3] = place(0.42, 0.4, 1, portrait ? 0.12 : 0.15, need(portrait ? 0.39 : 0.46, 0.35));
    // Leave room for the words: beside the scene on wide screens, above it on tall ones.
    if (portrait) camera.setViewOffset(width, height, 0, -height * 0.15, width, height);
    else camera.setViewOffset(width, height, -width * 0.19, 0, width, height);
  }

  const dummy = new Object3D(), a = new Vector3(), b = new Vector3(), goal = new Vector3(), look = new Vector3();
  const done = CATEGORIES.map(() => 0);

  const pointer = { x: 0, y: 0 }, neonFrom = new Color('#9dff3d'), neonTo = new Color('#ffe23d');
  /** Pose the whole scene for a scroll position. Pure in p, so scrolling back is an exact undo. */
  function render(p, time = 0) {
    if (!views.length) return;
    const drift = reducedMotion ? 0 : 1;
    const pulse = 0.5 + 0.5 * Math.sin(time * 1.7) * drift;
    sparks.forEach((points, i) => {
      points.position.set(Math.sin(time * 0.07 + i) * 0.08 - pointer.x * (i ? 0.16 : 0.03), Math.sin(time * 0.11 + i * 2) * 0.07 + p * (i ? 0.7 : 0.2), 0);
      points.rotation.y = time * 0.014 + p * (i ? 0.7 : 0.4);
    });

    // Laptop: hop and swing open, then shut with a squash.
    const opened = span(p, ...OPEN), shut = span(p, ...CLOSE) ** 2;
    lid.rotation.x = lerp(lerp(AJAR + Math.sin(time * 1.7) * 0.035 * drift * (1 - opened), WIDE, easeBack(opened)), SHUT, shut);
    const land = bump(span(p, CLOSE[1] - 0.004, 1)), hop = bump(span(p, OPEN[0], OPEN[0] + 0.07));
    root.position.y = hop * 0.035; root.scale.set(1 + land * 0.025, 1 - land * 0.12 + hop * 0.05, 1 + land * 0.025);
    lid.position.y = hingeY - shut * 0.0045;
    const lit = 1 - shut;
    neon.color.lerpColors(neonFrom, neonTo, pulse);
    glow.intensity = lit * (0.17 + pulse * 0.12) * lerp(1, 0.6, opened);
    pool.material.opacity = 0.34 + pulse * 0.26; pool.scale.setScalar(0.94 + pulse * 0.12);

    done.fill(0);
    let left = files.length;

    folders.forEach((f) => { f.squash = 0; });
    for (const f of files) {
      f.into = span(p, lerp(SORT[0], SORT[1] - 0.13, f.sort), lerp(SORT[0] + 0.13, SORT[1], f.sort));
      if (f.into > 0.62) folders[f.k].squash += bump(span(f.into, 0.62, 1));
    }

    // Folders next: files aim at where their folder is in this frame.
    let stored = 0;
    folders.forEach((f, k) => {
      const t = span(p, RISE[0] + k * 0.008, RISE[1] - 0.064 + k * 0.008), e = easeOut(t), rise = easeBack(t);
      const away = easeInOut(span(p, TUCK[0] + (8 - k) * 0.005, TUCK[1] - 0.04 + (8 - k) * 0.005));
      if (away > 0.97) stored++;
      f.group.visible = t > 0 && away < 0.97;
      const bob = Math.sin(time * 1.1 + k * 0.9) * 0.006 * drift * e;
      f.group.position.set(f.home.x * lerp(0.5, 1, e), lerp(-0.35, f.home.y, rise) + bob, lerp(-0.75, f.home.z, e));
      // Tuck back into the display, in the same grid the desktop shows.
      const y = 0.4 - Math.floor(k / 3) * 0.1;
      a.set(((k % 3) - 1) * 0.118, y, -0.17 - y * 0.31);
      f.group.position.lerp(a, away); f.group.position.z += bump(away) * 0.22;
      f.scale = lerp(1, 0.36, away);
      const squash = Math.min(f.squash, 1.6) * 0.055;
      f.group.scale.set(f.scale * (1 + squash), f.scale * (1 - squash), f.scale * (1 + squash));
      f.group.rotation.set(lerp(-0.7, 0.03, e) - away * 0.3, f.tilt * (1 - away) + pointer.x * 0.12, (1 - e) * (k % 2 ? 0.5 : -0.5));
    });

    for (const f of files) {
      const out = span(p, lerp(SPILL[0], SPILL[1] - 0.12, f.spill), lerp(SPILL[0] + 0.12, SPILL[1], f.spill)), into = f.into;
      if (out > 0) left--;
      if (into >= 0.98) done[f.k]++;
      if (out <= 0 || !folders[f.k].group.visible && into >= 1) { dummy.scale.setScalar(0); dummy.updateMatrix(); meshes[f.k].setMatrixAt(f.i, dummy.matrix); continue; }
      const e = easeOut(out), s = easeInOut(into);
      const rx = portrait ? 0.4 : 0.56, ry = portrait ? 0.5 : 0.36;
      a.set(f.cloud.x * rx, (portrait ? 0.62 : 0.53) + f.cloud.y * ry, 0.02 + f.cloud.z * 0.34);
      a.y += Math.sin(time * 0.8 + f.phase) * 0.012 * drift;
      a.lerpVectors(f.start, a, e);
      const home = folders[f.k].group.position;
      const size = folders[f.k].scale;
      goal.set(home.x + (f.slot - 0.5) * 0.135 * size, home.y + (0.112 + (f.i % 3) * 0.009) * size, home.z + (0.006 - (f.i % 3) * 0.008) * size);
      // Travel to a point above the folder, then drop straight in.
      const travel = Math.min(s / 0.72, 1), drop = span(s, 0.72, 1);
      b.copy(goal); b.y += 0.17 * (1 - drop); b.z += 0.02 * (1 - drop);
      dummy.position.lerpVectors(a, b, travel);
      dummy.position.z += bump(travel) * 0.2; dummy.position.x += bump(travel) * f.spin.y * 0.18;
      const loose = e * (1 - travel);
      dummy.rotation.set(f.spin.x * loose, f.spin.y * loose + pointer.x * 0.12 + bump(travel) * f.spin.z * 3 + Math.sin(time * 0.6 + f.phase) * 0.08 * loose * drift, f.spin.z * loose);
      // Stretch along the flight, settle on arrival.
      const stretch = bump(travel) * 0.14, grow = lerp(0.2, lerp(1.12, 0.92, travel), e) * size;
      dummy.scale.set(grow * (1 - stretch), grow * (1 + stretch), grow);
      dummy.updateMatrix(); meshes[f.k].setMatrixAt(f.i, dummy.matrix);
    }
    for (const m of meshes) m.instanceMatrix.needsUpdate = true;

    if (screen.draw(left, done, p > SORT[0] - 0.05, stored)) screenTexture.needsUpdate = true;

    const v1 = easeInOut(span(p, 0, 0.17)), v2 = easeInOut(span(p, 0.26, 0.45)), v3 = easeInOut(span(p, 0.89, 0.995));
    camera.position.lerpVectors(views[0].at, views[1].at, v1).lerp(views[2].at, v2).lerp(views[3].at, v3);
    camera.position.x += pointer.x * 0.22; camera.position.y = Math.max(camera.position.y - pointer.y * 0.12, 0.08);
    look.lerpVectors(views[0].to, views[1].to, v1).lerp(views[2].to, v2).lerp(views[3].to, v3);
    camera.lookAt(look);
    renderer.render(scene, camera);
    return done.reduce((sum, n) => sum + n, 0);
  }

  layout();
  // Compile every material and upload every texture now, not mid-scroll.
  folders.forEach((f) => { f.group.visible = true; });
  await renderer.compileAsync(scene, camera);
  scene.traverse((o) => { if (o.material?.map) renderer.initTexture(o.material.map); });
  await breathe();
  render(0.6);

  /** Trade sharpness for smoothness on slower GPUs. */
  const lowerQuality = () => {
    if (quality <= 0.6) return false;
    quality -= 0.2; layout();
    return true;
  };
  return { layout, render, lowerQuality, pointer };
}
