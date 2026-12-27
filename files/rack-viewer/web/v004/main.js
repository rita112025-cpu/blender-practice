import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import rackBytes from "../rack.glb";

const UNIT_MM = 44.45;
const DOOR_MS = 600;
const VIEW_MS = 450;
const DOOR_OPEN = -THREE.MathUtils.degToRad(110); // both doors swing outwards in this direction
const CLICK_SLOP = 6; // px of travel before a press counts as a drag
const TARGET = new THREE.Vector3(0, 0.98, 0);
const HOME = { minDistance: 0.9, phi: THREE.MathUtils.degToRad(78), theta: THREE.MathUtils.degToRad(24) };
// Metres shown around the 0.108 x 0.027 m nameplate, and how close the camera may get to it.
const LABEL_VIEW = { width: 0.17, height: 0.12, minDistance: 0.12 };

/** All devices are fictional. Listed top to bottom, as mounted. */
const DEVICES = [
  { id: "Device_1U", name: "示範交換器 A1", units: 1, tone: "#2b6a74",
    purpose: "把機櫃內的示範設備連在一起，讓它們互相傳送資料。" },
  { id: "Device_2U", name: "示範主機 B2", units: 2, tone: "#3d5488",
    purpose: "執行示範用的運算工作，前方有八個抽取式模組槽。" },
  { id: "Device_4U", name: "示範儲存櫃 C4", units: 4, tone: "#7d5a34",
    purpose: "集中存放示範資料，前方有十個直立式硬碟槽。" },
];

const byId = (id) => document.getElementById(id);
const canvas = byId("view");
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

/** Running animations by key; starting one with the same key replaces it. */
const animations = new Map();
let framePending = false;
let renderFrame = null;

function invalidate() {
  if (framePending || !renderFrame) return;
  framePending = true;
  requestAnimationFrame(renderFrame);
}

function animate(key, duration, apply) {
  if (reducedMotion.matches) {
    animations.delete(key);
    apply(1);
  } else {
    animations.set(key, { start: performance.now(), duration, apply });
  }
  invalidate();
}

function stepAnimations(now) {
  for (const [key, { start, duration, apply }] of animations) {
    const t = THREE.MathUtils.clamp((now - start) / duration, 0, 1);
    apply(t * t * (3 - 2 * t));
    if (t === 1) animations.delete(key);
  }
}

function createView() {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.shadowMap.enabled = true;

  const scene = new THREE.Scene();
  scene.background = new THREE.Color("#d3d9dc");
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  pmrem.dispose();
  scene.environmentIntensity = 0.5;

  const key = new THREE.DirectionalLight("#ffffff", 2);
  key.position.set(1.5, 5, 2.4);
  key.target.position.copy(TARGET);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.normalBias = 0.01;
  Object.assign(key.shadow.camera, { left: -2.5, right: 2.5, top: 2.5, bottom: -2.5, near: 0.5, far: 12 });
  scene.add(key, key.target);

  const floor = new THREE.Mesh(new THREE.PlaneGeometry(12, 12), new THREE.ShadowMaterial({ opacity: 0.22 }));
  floor.rotation.x = -Math.PI / 2;
  floor.receiveShadow = true;
  scene.add(floor);

  const camera = new THREE.PerspectiveCamera(32, 1, 0.05, 40);
  const controls = new OrbitControls(camera, canvas);
  controls.target.copy(TARGET);
  controls.enablePan = false;
  controls.enableDamping = !reducedMotion.matches;
  controls.minDistance = HOME.minDistance;
  controls.maxDistance = 14;
  controls.maxPolarAngle = THREE.MathUtils.degToRad(92);
  return { renderer, scene, camera, controls };
}

/** Distance at which the closed rack plus an open front door fits the current canvas shape. */
function homeDistance(camera) {
  const halfV = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
  return Math.max(1.12 / halfV, 0.98 / (halfV * camera.aspect)) + 0.4;
}

/**
 * Camera poses: "home" frames the whole rack, "label" faces the front door's nameplate.
 * getLabel() returns the nameplate's resting centre and outward direction in world space.
 */
function setupCamera({ renderer, camera, controls }, getLabel) {
  let pose = "home"; // null once the user has moved the camera
  const orbit = (point, centre) => new THREE.Spherical().setFromVector3(point.clone().sub(centre));
  const place = ({ radius, phi, theta }, centre) => {
    camera.position.setFromSphericalCoords(radius, phi, theta).add(centre);
    camera.lookAt(controls.target);
  };

  const poses = {
    home: () => ({ target: TARGET, eye: new THREE.Spherical(homeDistance(camera), HOME.phi, HOME.theta) }),
    label() {
      const { centre, outward } = getLabel();
      const halfV = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
      const distance = Math.max(LABEL_VIEW.height / (2 * halfV), LABEL_VIEW.width / (2 * halfV * camera.aspect));
      return { target: centre, eye: orbit(centre.clone().addScaledVector(outward, distance), TARGET) };
    },
  };

  /** Eyes are spherical around the rack's centre, so the camera swings around the rack and not through it. */
  function goTo(name) {
    // An update without damping discards leftover drag momentum.
    controls.enableDamping = false;
    controls.update();
    controls.enableDamping = !reducedMotion.matches;
    const from = { target: controls.target.clone(), eye: orbit(camera.position, TARGET) };
    const to = poses[name]();
    const turn = THREE.MathUtils.euclideanModulo(to.eye.theta - from.eye.theta + Math.PI, 2 * Math.PI) - Math.PI;
    pose = name;
    controls.minDistance = LABEL_VIEW.minDistance;
    animate("view", VIEW_MS, (t) => {
      controls.target.lerpVectors(from.target, to.target, t);
      place({
        radius: THREE.MathUtils.lerp(from.eye.radius, to.eye.radius, t),
        phi: THREE.MathUtils.lerp(from.eye.phi, to.eye.phi, t),
        theta: from.eye.theta + turn * t,
      }, TARGET);
      if (t === 1 && name === "home") controls.minDistance = HOME.minDistance;
    });
  }

  function takeOver() {
    animations.delete("view");
    pose = null;
  }

  function resize() {
    const { clientWidth: width, clientHeight: height } = canvas.parentElement;
    if (!width || !height) return;
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    if (pose) {
      animations.delete("view");
      const { target, eye } = poses[pose]();
      controls.target.copy(target);
      place(eye, TARGET);
    }
    invalidate();
  }

  controls.addEventListener("start", takeOver);
  controls.addEventListener("change", invalidate);
  canvas.addEventListener("keydown", (event) => {
    const step = { ArrowLeft: [0, -0.12], ArrowRight: [0, 0.12], ArrowUp: [-0.08, 0], ArrowDown: [0.08, 0] }[event.key];
    const zoom = { "+": 0.88, "=": 0.88, "-": 1.14 }[event.key];
    if (event.ctrlKey || event.metaKey || event.altKey || (!step && !zoom)) return;
    event.preventDefault();
    takeOver();
    const { radius, phi, theta } = orbit(camera.position, controls.target);
    place({
      radius: THREE.MathUtils.clamp(radius * (zoom ?? 1), controls.minDistance, controls.maxDistance),
      phi: THREE.MathUtils.clamp(phi + (step?.[0] ?? 0), 0.05, controls.maxPolarAngle),
      theta: theta + (step?.[1] ?? 0),
    }, controls.target);
    invalidate();
  });
  byId("reset").addEventListener("click", () => goTo("home"));
  byId("show-label").addEventListener("click", () => goTo("label"));
  new ResizeObserver(resize).observe(canvas.parentElement);
  resize();

  /** Step back to the full view, so a door never swings through a camera parked at the nameplate. */
  return function leaveLabel() {
    if (pose === "label" || !controls.target.equals(TARGET)) goTo("home");
  };
}

/** Returns a function giving the angle the door rests at, or is swinging towards. */
function setupDoor(rack, objectName, buttonId, label, beforeSwing) {
  const door = rack.getObjectByName(objectName);
  const button = byId(buttonId);
  let open = false;
  const restingAngle = () => (open ? DOOR_OPEN : 0);
  button.addEventListener("click", () => {
    beforeSwing();
    open = !open;
    button.textContent = `${open ? "關上" : "打開"}${label}`;
    const from = door.rotation.y; // may be mid-swing
    const to = restingAngle();
    animate(objectName, DOOR_MS, (t) => { door.rotation.y = THREE.MathUtils.lerp(from, to, t); });
  });
  return restingAngle;
}

/** Nameplate centre and outward direction for a given door angle, independent of any running swing. */
function labelLocator(rack, getAngle) {
  const door = rack.getObjectByName("Door_Front");
  rack.updateMatrixWorld(true);
  const centre = new THREE.Box3().setFromObject(rack.getObjectByName("Door_Front_Label")).getCenter(new THREE.Vector3());
  const offset = door.worldToLocal(centre); // measured while the door is closed
  const up = new THREE.Vector3(0, 1, 0);
  return () => ({
    centre: offset.clone().applyAxisAngle(up, getAngle()).add(door.position),
    outward: new THREE.Vector3(0, 0, 1).applyAxisAngle(up, getAngle()),
  });
}

function setupDevices(rack, camera, beforeListSelect) {
  const buttons = new Map();
  const materials = new Map();

  for (const device of DEVICES) {
    // Devices share materials in the file, so each needs its own copies to light up alone.
    const own = [];
    rack.getObjectByName(device.id).traverse((node) => {
      node.userData.deviceId = device.id;
      if (!node.isMesh) return;
      node.material = node.material.clone();
      if (!node.material.name.startsWith("M_LED")) own.push(node.material);
    });
    materials.set(device.id, own);

    const button = document.createElement("button");
    button.type = "button";
    button.className = "device";
    button.style.setProperty("--units", device.units);
    button.style.setProperty("--tone", device.tone);
    button.setAttribute("aria-pressed", "false");
    for (const text of [device.name, `${device.units}U`]) {
      const span = document.createElement("span");
      span.textContent = text;
      button.append(span);
    }
    button.addEventListener("click", () => {
      beforeListSelect();
      select(device.id);
    });
    byId("device-list").append(button);
    buttons.set(device.id, button);
  }

  function describe(device) {
    if (!device) {
      const empty = document.createElement("p");
      empty.className = "empty";
      empty.textContent = "尚未選取設備。";
      byId("detail").replaceChildren(empty);
      return;
    }
    const title = document.createElement("h2");
    title.textContent = device.name;
    const facts = document.createElement("dl");
    for (const [term, value] of [["U 數", `${device.units}U`], ["高度", `${+(device.units * UNIT_MM).toFixed(2)} mm`]]) {
      const dt = document.createElement("dt");
      const dd = document.createElement("dd");
      dt.textContent = term;
      dd.textContent = value;
      facts.append(dt, dd);
    }
    const purpose = document.createElement("p");
    purpose.className = "purpose";
    purpose.textContent = device.purpose;
    byId("detail").replaceChildren(title, facts, purpose);
  }

  function select(id) {
    for (const device of DEVICES) {
      const active = device.id === id;
      buttons.get(device.id).setAttribute("aria-pressed", String(active));
      for (const material of materials.get(device.id)) {
        material.emissive.set(active ? device.tone : "#000000");
        material.emissiveIntensity = active ? 1.6 : 1;
      }
    }
    describe(DEVICES.find((device) => device.id === id));
    invalidate();
  }

  const raycaster = new THREE.Raycaster();
  function deviceAt(event) {
    const box = canvas.getBoundingClientRect();
    raycaster.setFromCamera(new THREE.Vector2(
      ((event.clientX - box.left) / box.width) * 2 - 1,
      1 - ((event.clientY - box.top) / box.height) * 2,
    ), camera);
    // Glass can be clicked through; anything opaque in front of a device blocks it.
    const hit = raycaster.intersectObject(rack, true).find(({ object }) => !object.material.transparent);
    return hit?.object.userData.deviceId;
  }

  let press = null;
  canvas.addEventListener("pointerdown", (event) => {
    press = event.isPrimary && event.button === 0 ? { x: event.clientX, y: event.clientY } : null;
  });
  canvas.addEventListener("pointerup", (event) => {
    if (press && Math.hypot(event.clientX - press.x, event.clientY - press.y) < CLICK_SLOP) select(deviceAt(event));
    press = null;
  });
  canvas.addEventListener("pointermove", (event) => {
    if (event.pointerType === "mouse" && !event.buttons) {
      canvas.classList.toggle("over-device", Boolean(deviceAt(event)));
    }
  });
  describe(null);
}

async function start() {
  const view = createView();
  const { scene: rack } = await new GLTFLoader().parseAsync(rackBytes.buffer, "");
  rack.traverse((node) => {
    if (!node.isMesh) return;
    node.castShadow = !node.material.transparent;
    node.receiveShadow = true;
  });
  view.scene.add(rack);

  renderFrame = (now) => {
    framePending = false;
    stepAnimations(now);
    view.controls.update();
    view.renderer.render(view.scene, view.camera);
    if (animations.size) invalidate();
  };
  let leaveLabel = null;
  const beforeSwing = () => leaveLabel();
  const frontAngle = setupDoor(rack, "Door_Front", "door-front", "前門", beforeSwing);
  setupDoor(rack, "Door_Rear", "door-rear", "後門", beforeSwing);
  leaveLabel = setupCamera(view, labelLocator(rack, frontAngle));
  setupDevices(rack, view.camera, leaveLabel);

  // Read-only probe so automated checks can locate parts on screen and read door angles.
  window.rackProbe = {
    screen(name) {
      const box = canvas.getBoundingClientRect();
      const centre = new THREE.Box3().setFromObject(rack.getObjectByName(name)).getCenter(new THREE.Vector3());
      const p = centre.project(view.camera);
      return { x: box.left + ((p.x + 1) / 2) * box.width, y: box.top + ((1 - p.y) / 2) * box.height };
    },
    doorDegrees: (name) => THREE.MathUtils.radToDeg(rack.getObjectByName(name).rotation.y),
    camera: () => view.camera.position.toArray(),
  };
}

start().catch(() => {
  const failure = byId("failure");
  failure.textContent = "無法顯示 3D 模型。請改用支援 WebGL 2 的瀏覽器，或開啟硬體加速後重新載入。";
  failure.hidden = false;
});
