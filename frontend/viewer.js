// A 3D model on the page: turn, zoom, choose the light, click on a part. The models come from bench.py (web.glb); every mesh carries the name of its part.
import { NeutralToneMapping, Box3, Color, DirectionalLight, GLTFLoader, Mesh, OrbitControls, PCFShadowMap, PMREMGenerator, PerspectiveCamera, PlaneGeometry, Raycaster, RoomEnvironment, Scene, ShadowMaterial, Vector2, Vector3, WebGLRenderer } from "/vendor/three.js";

// The same lights as in the renders (shoot3d.LOOKS): where the sun comes from (compass, height), its colour and strength, the light of the sky, the backdrop
export const LOOKS = {
  studio: ["影棚", 215, 40, 0xfff8ee, 2.2, .75, 0xe4e8e4], morning: ["清晨", 128, 24, 0xffd6a3, 3.4, .5, 0xd9e2e8], noon: ["正午", 205, 46, 0xffedcc, 3.6, .55, 0xd6e3ec],
  late: ["傍晚", 236, 21, 0xffbd75, 3.6, .42, 0xe9dcc9], back: ["逆光", 38, 24, 0xffcc8c, 4, .4, 0xe6dfd2], dusk: ["黄昏", 250, 7, 0xff8c52, 2.6, .3, 0xb9b3c4],
};
const FOV = 38;

export function createViewer(box, { pick = () => {} } = {}) {
  const renderer = new WebGLRenderer({ antialias: true }), scene = new Scene(), camera = new PerspectiveCamera(FOV, 1, .05, 1000), controls = new OrbitControls(camera, renderer.domElement);
  renderer.toneMapping = NeutralToneMapping; renderer.shadowMap.enabled = true; renderer.shadowMap.type = PCFShadowMap; renderer.setPixelRatio(Math.min(2, devicePixelRatio));
  const pmrem = new PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), .04).texture; pmrem.dispose();
  const sun = new DirectionalLight(), ground = new Mesh(new PlaneGeometry(1, 1).rotateX(-Math.PI / 2), new ShadowMaterial({ opacity: .28 }));
  sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.normalBias = .03; ground.receiveShadow = true;
  scene.add(sun, sun.target, ground);
  renderer.domElement.setAttribute("aria-label", "3D 模型，拖动旋转，滚轮缩放，点击选中部位"); renderer.domElement.tabIndex = 0;
  box.append(renderer.domElement);
  let model = null, size = 10, look = "noon", chosen = null, frame = 0, loading = 0, dead = false;
  const draw = () => { if (!frame && !dead) frame = requestAnimationFrame(() => { frame = 0; if (controls.update()) draw(); renderer.render(scene, camera); }); };
  controls.enableDamping = true; controls.dampingFactor = .12; controls.maxPolarAngle = Math.PI * .53; controls.addEventListener("change", draw);
  const fit = new ResizeObserver(() => { const w = box.clientWidth, h = box.clientHeight; if (w && h) { renderer.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix(); draw(); } });
  fit.observe(box);

  function light(name) {
    look = LOOKS[name] ? name : "noon";
    const [, azimuth, height, colour, strength, sky, backdrop] = LOOKS[look], a = azimuth * Math.PI / 180, e = height * Math.PI / 180, r = size * 2, s = size * .9;
    sun.color.set(colour); sun.intensity = strength; scene.environmentIntensity = sky; scene.background = new Color(backdrop);
    sun.target.position.set(0, size * .3, 0); sun.position.set(Math.sin(a) * Math.cos(e) * r, Math.sin(e) * r + size * .3, -Math.cos(a) * Math.cos(e) * r);
    Object.assign(sun.shadow.camera, { left: -s, right: s, top: s, bottom: -s, near: .1, far: r * 2.5 }); sun.shadow.camera.updateProjectionMatrix(); draw();
  }
  function select(part) {
    chosen = part;
    model?.traverse((o) => { if (o.isMesh) { const on = part && o.userData.part === part; o.material = on ? (o.userData.lit ??= Object.assign(o.userData.plain.clone(), { emissive: new Color(0x2f8f6b), emissiveIntensity: .45 })) : o.userData.plain; } });
    draw();
  }
  function release(root) {
    root?.traverse((o) => { if (o.isMesh) { o.geometry.dispose(); o.userData.plain?.dispose(); o.userData.lit?.dispose(); o.dispose?.(); } });
  }
  /** Shows another model. The view stays when it is a new version of the same thing. */
  async function load(url, keepView = false) {
    const mine = ++loading, gltf = await new GLTFLoader().loadAsync(url);
    if (mine !== loading || dead) return release(gltf.scene);
    if (model) { scene.remove(model); release(model); }
    model = gltf.scene;
    model.traverse((o) => { if (o.isMesh) { let p = o; while (p && !p.userData.part) p = p.parent; o.userData.part = p?.userData.part || ""; o.userData.plain = o.material; o.castShadow = o.receiveShadow = true; } });
    scene.add(model);
    const bounds = new Box3().setFromObject(model), extent = bounds.getSize(new Vector3()), middle = bounds.getCenter(new Vector3());
    size = Math.max(extent.x, extent.y, extent.z, .01); ground.scale.setScalar(size * 40); ground.position.y = Math.min(0, bounds.min.y) - size * .0005;
    camera.near = size / 400; camera.far = size * 60; camera.updateProjectionMatrix(); controls.minDistance = size * .05; controls.maxDistance = size * 8;
    if (!keepView) {
      // as near as the corners of the model allow
      const from = new Vector3(.46, .24, .86).normalize(), right = new Vector3(0, 1, 0).cross(from).normalize(), up = from.clone().cross(right), t = Math.tan(FOV * Math.PI / 360) * .9;
      let d = size * .6;
      for (let i = 0; i < 8; i++) {
        const c = new Vector3(i & 1 ? .5 : -.5, i & 2 ? .5 : -.5, i & 4 ? .5 : -.5).multiply(extent);
        d = Math.max(d, c.dot(from) + Math.max(Math.abs(c.dot(up)) / t, Math.abs(c.dot(right)) / (t * camera.aspect)));
      }
      controls.target.copy(middle); camera.position.copy(middle).addScaledVector(from, d);
    }
    controls.update(); light(look); select(null);
  }
  light(look);
  let down = null;
  renderer.domElement.addEventListener("pointerdown", (e) => { down = [e.clientX, e.clientY]; });
  renderer.domElement.addEventListener("pointerup", (e) => {
    if (!model || !down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5) return;
    const r = renderer.domElement.getBoundingClientRect(), ray = new Raycaster();
    ray.setFromCamera(new Vector2((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2), camera);
    const part = ray.intersectObject(model, true)[0]?.object.userData.part || null, next = part === chosen ? null : part;
    select(next); pick(next);
  });
  // Cameras as the films have them: place p and target q in metres with Z up, lens in millimetres for a sensor whose longer side is 36 mm
  const angle = (lens, wide) => 2 * Math.atan((wide >= 1 ? 18 / wide : 18) / lens) * 180 / Math.PI;
  /** Look through a camera of the film. wide: width / height of the picture. */
  function through({ p, q, lens = 35 }, wide) {
    controls.maxPolarAngle = Math.PI * .97; controls.minDistance = .05;
    camera.fov = angle(lens, wide); camera.near = .05; camera.updateProjectionMatrix();
    camera.position.set(p[0], p[2], -p[1]); controls.target.set(q[0], q[2], -q[1]); controls.update(); draw();
  }
  function camera_() { const f = (v) => [v.x, -v.z, v.y].map((x) => Math.round(x * 100) / 100); return { p: f(camera.position), q: f(controls.target) }; }
  return {
    load, light, select, through, camera: camera_,
    view: () => { const p = (v) => v.toArray().map((x) => Math.round(x * 1000) / 1000); return { position: p(camera.position), target: p(controls.target), fov: FOV, look }; },
    close: () => { dead = true; loading++; cancelAnimationFrame(frame); fit.disconnect(); controls.dispose(); release(model); renderer.dispose(); renderer.domElement.remove(); },
  };
}
