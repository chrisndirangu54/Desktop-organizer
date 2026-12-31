import {
  BufferAttribute, BufferGeometry, CanvasTexture, Color, DirectionalLight, DoubleSide, Group,
  InstancedMesh, MathUtils, Mesh, MeshBasicMaterial, MeshStandardMaterial, NeutralToneMapping, Object3D,
  MeshLambertMaterial, PerspectiveCamera, PlaneGeometry, PMREMGenerator, PointLight, Points, PointsMaterial, Scene, SpotLight,
  SRGBColorSpace, Vector3, WebGLRenderer,
} from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import modelUrl from './scene.glb?url';
import { CATEGORIES } from './categories.js';
import { createScreen, faceCanvas, labelCanvas, sheetCanvas } from './textures.js';

const { clamp, lerp } = MathUtils;
const span = (p, a, b) => clamp((p - a) / (b - a), 0, 1);
const easeOut = (t) => 1 - (1 - t) ** 4;
const easeInOut = (t) => (t < 0.5 ? 8 * t ** 4 : 1 - (-2 * t + 2) ** 4 / 2);

// Scroll timeline, as fractions of the pinned section.
const SPILL = [0.05, 0.36], RISE = [0.34, 0.52], SORT = [0.46, 0.84];
/** Files hover only between these points; outside them an unmoved scene needs no redraw. */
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

export async function createStage(canvas, { reducedMotion = false } = {}) {
  const renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: 'high-performance' });
  renderer.toneMapping = NeutralToneMapping;
  renderer.shadowMap.enabled = true;

  // Yield between the heavy steps so setup never blocks scrolling for long.
  await breathe();
  const scene = new Scene(), camera = new PerspectiveCamera(28, 1, 0.1, 20);
  const pmrem = new PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.03).texture;
  scene.environmentIntensity = 0.3;
  pmrem.dispose();

  // Cinematic rig: one warm spot from above, coloured rims from behind, and the display itself.
  const key = new SpotLight('#fff3e6', 34, 0, 0.42, 0.75, 2);
  key.position.set(-0.9, 3.1, 2.1);
  key.target.position.set(0, 0.35, -0.05);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.radius = 5; key.shadow.bias = -0.0004; key.shadow.normalBias = 0.004;
  key.shadow.camera.near = 1.5; key.shadow.camera.far = 6;
  const rimWarm = new DirectionalLight('#ffc27a', 1.5), rimCool = new DirectionalLight('#8fe6d0', 2.4);
  rimWarm.position.set(1.6, 0.6, -1.4); rimCool.position.set(-1.7, 0.8, -1.1);
  const glow = new PointLight('#d9f0e4', 0.16, 1.4, 2);
  glow.position.set(0, 0.2, 0.02);
  scene.add(key, key.target, rimWarm, rimCool, glow);

  // Floor that catches the pool of light and fades out before its edges show.
  const fade = Object.assign(document.createElement('canvas'), { width: 256, height: 256 }), pen = fade.getContext('2d');
  const falloff = pen.createRadialGradient(128, 128, 0, 128, 128, 128);
  falloff.addColorStop(0, '#fff'); falloff.addColorStop(0.35, '#999'); falloff.addColorStop(1, '#000');
  pen.fillStyle = falloff; pen.fillRect(0, 0, 256, 256);
  const ground = new Mesh(new PlaneGeometry(4.4, 4.4), new MeshLambertMaterial({ color: '#16302a', transparent: true, alphaMap: new CanvasTexture(fade), depthWrite: false }));
  ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true;
  scene.add(ground);

  // Dust drifting in the beam
  const MOTES = 140, motes = new Float32Array(MOTES * 3);
  for (let i = 0; i < MOTES; i++) motes.set([(Math.random() - 0.5) * 2.2, Math.random() * 1.4, (Math.random() - 0.5) * 1.6], i * 3);
  const dust = new Points(new BufferGeometry().setAttribute('position', new BufferAttribute(motes, 3)),
    new PointsMaterial({ color: '#ffe2b8', size: 0.0055, transparent: true, opacity: 0.4, depthWrite: false }));
  scene.add(dust);

  const [gltf, screen] = await Promise.all([
    new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(modelUrl),
    document.fonts.load('600 40px "Barlow Semi Condensed"').then(createScreen),
  ]);
  const root = gltf.scene;
  root.updateMatrixWorld(true);
  const part = (name) => root.getObjectByName(name);
  const folderModel = part('folder'), sheet = part('sheet');
  const sheetGeometry = bake(sheet);
  folderModel.removeFromParent(); sheet.removeFromParent();
  root.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = o.receiveShadow = true;
    // The original finish is nearly black; lift it to graphite so its shape reads on green.
    if (o.name !== 'screen') o.material.color.setScalar(1.5);
  });
  scene.add(root);

  const screenTexture = texture(screen.canvas);
  const screenMesh = part('screen');
  screenMesh.material = new MeshBasicMaterial({ map: screenTexture, toneMapped: false, side: DoubleSide });
  screenMesh.castShadow = false;

  await breathe();
  // Folders
  const folders = await Promise.all(CATEGORIES.map(async (cat) => {
    const group = new Group(), model = folderModel.clone();
    const [label, face] = (await Promise.all([labelCanvas(cat), faceCanvas(cat)])).map(texture);
    model.traverse((o) => {
      if (!o.isMesh) return;
      o.castShadow = o.receiveShadow = true;
      if (o.material.name === 'folder_label') o.material = new MeshStandardMaterial({ map: label, roughness: 0.5 });
      else if (o.material.name === 'folder_face') { o.material = new MeshStandardMaterial({ map: face, transparent: true, roughness: 0.6 }); o.castShadow = false; }
      else if (o.material.name === 'folder_body') o.material = new MeshStandardMaterial({ color: new Color(cat.color).lerp(new Color('#fff'), 0.06), roughness: 0.55 });
    });
    group.add(model); scene.add(group);
    return { group, home: new Vector3(), tilt: 0 };
  }));

  // Files: one instanced mesh per category keeps this to nine draw calls.
  let seed = 11;
  const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const files = [];
  const meshes = await Promise.all(CATEGORIES.map(async (cat) => {
    const mesh = new InstancedMesh(sheetGeometry, new MeshStandardMaterial({ map: texture(await sheetCanvas(cat)), roughness: 0.75 }), cat.count);
    mesh.castShadow = true; mesh.frustumCulled = false; scene.add(mesh);
    return mesh;
  }));
  CATEGORIES.forEach((cat, k) => {
    for (let i = 0; i < cat.count; i++) files.push({ k, i, order: random() });
  });
  files.sort((a, b) => a.order - b.order);
  files.forEach((f, n) => {
    const t = n / (files.length - 1);
    f.spill = t; f.sort = clamp(t * 0.85 + random() * 0.15, 0, 1);
    f.start = new Vector3((random() - 0.5) * 0.46, 0.07 + random() * 0.2, 0);
    f.start.z = -0.215 - f.start.y * 0.55;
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
      f.home.set(x * 0.315, 0.37 + (rows - 1 - row) * 0.252, -0.3 + Math.abs(x) * 0.05);
      f.tilt = -x * 0.09;
    });
    // [position, target] for the start, the spill and the sort. Distance grows until the content fits.
    const need = (halfWidth, halfHeight) => {
      const tan = Math.tan(MathUtils.degToRad(camera.fov / 2)), usable = portrait ? 0.94 : 0.62;
      return Math.max(halfHeight / tan, halfWidth / (tan * camera.aspect * usable));
    };
    const place = (x, y, z, ty, d) => ({ at: new Vector3(x, y, z).normalize().multiplyScalar(d).add(new Vector3(0, ty, 0)), to: new Vector3(0, ty, 0) });
    views[0] = place(-0.34, 0.36, 1, 0.16, need(0.39, 0.33));
    views[1] = place(-0.12, 0.2, 1, portrait ? 0.5 : 0.42, need(portrait ? 0.48 : 0.68, 0.58));
    views[2] = place(0.1, 0.1, 1, portrait ? 0.56 : 0.54, need(0.52, portrait ? 0.74 : 0.7));
    // Leave room for the words: beside the scene on wide screens, above it on tall ones.
    if (portrait) camera.setViewOffset(width, height, 0, -height * 0.15, width, height);
    else camera.setViewOffset(width, height, -width * 0.19, 0, width, height);
  }

  const dummy = new Object3D(), a = new Vector3(), b = new Vector3(), goal = new Vector3(), look = new Vector3();
  const done = CATEGORIES.map(() => 0);

  /** Pose the whole scene for a scroll position. Pure in p, so scrolling back is an exact undo. */
  function render(p, time = 0) {
    if (!views.length) return;
    const drift = reducedMotion ? 0 : 1;
    dust.position.set(Math.sin(time * 0.05) * 0.06, Math.sin(time * 0.09) * 0.05 + p * 0.12, 0);
    dust.rotation.y = time * 0.012 + p * 0.5;
    done.fill(0);
    let left = files.length;

    // Folders first: files aim at where their folder is in this frame.
    folders.forEach((f, k) => {
      const t = easeOut(span(p, RISE[0] + k * 0.008, RISE[1] - 0.064 + k * 0.008));
      f.group.visible = t > 0;
      f.group.position.set(f.home.x * lerp(0.5, 1, t), lerp(-0.35, f.home.y, t), lerp(-0.75, f.home.z, t));
      f.group.rotation.set(lerp(-0.7, 0.03, t), f.tilt, 0);
      f.group.scale.setScalar(1);
    });

    for (const f of files) {
      const out = span(p, lerp(SPILL[0], SPILL[1] - 0.12, f.spill), lerp(SPILL[0] + 0.12, SPILL[1], f.spill));
      const into = span(p, lerp(SORT[0], SORT[1] - 0.13, f.sort), lerp(SORT[0] + 0.13, SORT[1], f.sort));
      if (out > 0) left--;
      if (into >= 0.98) done[f.k]++;
      if (out <= 0) { dummy.scale.setScalar(0); dummy.updateMatrix(); meshes[f.k].setMatrixAt(f.i, dummy.matrix); continue; }
      const e = easeOut(out), s = easeInOut(into);
      const rx = portrait ? 0.4 : 0.56, ry = portrait ? 0.5 : 0.36;
      a.set(f.cloud.x * rx, (portrait ? 0.62 : 0.5) + f.cloud.y * ry, 0.02 + f.cloud.z * 0.34);
      a.y += Math.sin(time * 0.8 + f.phase) * 0.012 * drift;
      a.lerpVectors(f.start, a, e);
      const home = folders[f.k].group.position;
      goal.set(home.x + (f.slot - 0.5) * 0.15, home.y + 0.092 + (f.i % 3) * 0.008, home.z + 0.012 - f.slot * 0.024);
      // Travel to a point above the folder, then drop straight in.
      const travel = Math.min(s / 0.72, 1), drop = span(s, 0.72, 1);
      b.copy(goal); b.y += 0.17 * (1 - drop); b.z += 0.02 * (1 - drop);
      dummy.position.lerpVectors(a, b, travel);
      dummy.position.z += Math.sin(travel * Math.PI) * 0.16;
      const loose = e * (1 - travel);
      dummy.rotation.set(f.spin.x * loose, f.spin.y * loose + Math.sin(time * 0.6 + f.phase) * 0.08 * loose * drift, f.spin.z * loose);
      dummy.scale.setScalar(lerp(0.32, lerp(1.12, 0.94, travel), e));
      dummy.updateMatrix(); meshes[f.k].setMatrixAt(f.i, dummy.matrix);
    }
    for (const m of meshes) m.instanceMatrix.needsUpdate = true;

    if (screen.draw(left, done, p > SORT[0] - 0.05)) screenTexture.needsUpdate = true;

    const v1 = easeInOut(span(p, 0.02, 0.3)), v2 = easeInOut(span(p, 0.26, 0.45));
    camera.position.lerpVectors(views[0].at, views[1].at, v1).lerp(views[2].at, v2);
    look.lerpVectors(views[0].to, views[1].to, v1).lerp(views[2].to, v2);
    camera.lookAt(look);
    renderer.render(scene, camera);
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
  return { layout, render, lowerQuality };
}
