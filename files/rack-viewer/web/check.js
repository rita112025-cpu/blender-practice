import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import rackBytes from "../rack.glb";

// glTF is Y-up and a model's front faces +Z, so the front view looks from +Z.
const COLUMNS = 3;
const ROWS = 2;
const VIEWS = [
  { title: "正面（+Z）", from: [0, 0, 1], scale: true },
  { title: "右側（+X）", from: [1, 0, 0], scale: true },
  { title: "背面（−Z）", from: [0, 0, -1], scale: true },
  { title: "斜側，前門關閉", from: [0.62, 0.38, 1] },
  { title: "斜側，前門打開 110°", from: [0.62, 0.38, 1], open: true },
  { title: "前門標籤", from: [0, 0, 1], focus: "Door_Front_Label", height: 0.075, width: 0.13 },
];
const VIEW_HEIGHT = 2.5; // metres shown vertically

/** Vertical ruler with a tick every 0.5 m, standing beside the rack in the given view. */
function ruler(view, size) {
  const right = new THREE.Vector3(0, 1, 0).cross(new THREE.Vector3(...view.from)).normalize();
  const half = Math.abs(right.x) > 0.5 ? size.x / 2 : size.z / 2;
  const points = [right.clone().multiplyScalar(half + 0.12), right.clone().multiplyScalar(half + 0.12).setY(2)];
  for (let y = 0; y <= 2; y += 0.5) {
    points.push(right.clone().multiplyScalar(half + 0.06).setY(y), right.clone().multiplyScalar(half + 0.18).setY(y));
  }
  return new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(points), new THREE.LineBasicMaterial({ color: "#b3261e" }));
}

function caption(text, column, row) {
  const label = document.createElement("p");
  label.className = "caption";
  label.textContent = text;
  label.style.left = `${(column / COLUMNS) * 100}vw`;
  label.style.top = `${(row / ROWS) * 100}vh`;
  document.body.append(label);
}

async function start() {
  const renderer = new THREE.WebGLRenderer({ canvas: document.getElementById("views"), antialias: true, preserveDrawingBuffer: true });
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.setScissorTest(true);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color("#d3d9dc");
  scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.5;
  const light = new THREE.DirectionalLight("#ffffff", 1.2);
  scene.add(light);

  const { scene: rack } = await new GLTFLoader().parseAsync(rackBytes.buffer, "");
  scene.add(rack);
  const box = new THREE.Box3().setFromObject(rack);
  const size = box.getSize(new THREE.Vector3());
  const door = rack.getObjectByName("Door_Front");
  VIEWS.forEach(({ title }, index) => caption(title, index % COLUMNS, Math.floor(index / COLUMNS)));

  const draw = () => {
    renderer.setSize(window.innerWidth, window.innerHeight, false);
    const cell = { width: window.innerWidth / COLUMNS, height: window.innerHeight / ROWS };
    VIEWS.forEach((view, index) => {
      const column = index % COLUMNS;
      const row = Math.floor(index / COLUMNS);
      door.rotation.y = view.open ? -THREE.MathUtils.degToRad(110) : 0;
      rack.updateMatrixWorld(true);
      const target = new THREE.Box3().setFromObject(view.focus ? rack.getObjectByName(view.focus) : rack).getCenter(new THREE.Vector3());
      if (!view.focus) target.y = size.y / 2;
      const aspect = cell.width / cell.height;
      const halfHeight = Math.max(view.height ?? VIEW_HEIGHT, (view.width ?? 1.5) / aspect) / 2;
      const halfWidth = halfHeight * aspect;
      const camera = new THREE.OrthographicCamera(-halfWidth, halfWidth, halfHeight, -halfHeight, 0.01, 20);
      const direction = new THREE.Vector3(...view.from).normalize();
      camera.position.copy(target).addScaledVector(direction, 5);
      camera.lookAt(target);
      light.position.copy(direction).add(new THREE.Vector3(-0.4, 0.8, 0.3));
      const scale = view.scale ? ruler(view, size) : null;
      if (scale) scene.add(scale);
      const y = window.innerHeight - (row + 1) * cell.height;
      renderer.setViewport(column * cell.width, y, cell.width, cell.height);
      renderer.setScissor(column * cell.width, y, cell.width, cell.height);
      renderer.render(scene, camera);
      if (scale) scene.remove(scale);
    });
  };
  draw();
  window.addEventListener("resize", draw);

  const materials = new Map();
  let triangles = 0;
  rack.traverse((node) => {
    if (!node.isMesh) return;
    triangles += (node.geometry.index?.count ?? node.geometry.attributes.position.count) / 3;
    const { name, color, metalness, roughness, opacity, transparent, map, emissiveIntensity } = node.material;
    materials.set(name, {
      color: color.getHexString(), metalness, roughness, opacity, transparent, emissiveIntensity,
      map: map ? [map.image.width, map.image.height] : null,
    });
  });
  window.rackCheck = { size: size.toArray(), min: box.min.toArray(), triangles, materials: Object.fromEntries(materials) };
  const mm = (value) => Math.round(value * 1000);
  document.getElementById("facts").textContent =
    `寬 ${mm(size.x)} × 高 ${mm(size.y)} × 深 ${mm(size.z)} mm｜${triangles} 三角面｜紅色尺標每格 0.5 m，共 2 m`;
}

start().catch((error) => {
  document.getElementById("facts").textContent = `無法顯示 3D 模型：${error.message}`;
});
