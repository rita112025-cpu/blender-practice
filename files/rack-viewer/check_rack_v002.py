"""Re-import rack_v002.glb into an empty scene and check names, size, hinges, clearances and door swing.

Usage:
  python .claude/skills/blender-core/scripts/run_in_blender.py --empty --require-pass files/rack-viewer/check_rack_v002.py -- --file rack_v002.glb
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".claude", "skills",
                                "blender-core", "scripts"))
import _bpyx as bx  # noqa: E402

FRAME = ["Base", "Top", "Side_L", "Side_R"]
DOORS = {"Door_Front": (-0.294, -0.388), "Door_Rear": (0.294, 0.388)}  # expected hinge XY
POSTS = [f"Post_{i}" for i in range(1, 5)]
DEVICES = {"Device_1U": 1, "Device_2U": 2, "Device_4U": 4}
DETAILS = ("Panel", "Handles", "LEDs")
LABEL = "Door_Front_Label"
SIZE, UNIT = (0.6, 0.8, 2.0), 0.04445
# Opening swings the free edge outwards: both doors turn clockwise seen from above.
SWING = [-math.radians(a) for a in range(0, 111, 5)]


def triangles(obs: list, turn: Matrix | None = None) -> BVHTree:
    verts, faces = [], []
    for ob in obs:
        matrix = (turn @ ob.matrix_world) if turn else ob.matrix_world
        base = len(verts)
        verts += [matrix @ v.co for v in ob.data.vertices]
        faces += [tuple(base + i for i in p.vertices) for p in ob.data.polygons]
    return BVHTree.FromPolygons(verts, faces)


def bounds(obs: list) -> tuple:
    points = [ob.matrix_world @ v.co for ob in obs for v in ob.data.vertices]
    return tuple(Vector(f(p[i] for p in points) for i in range(3)) for f in (min, max))


def family(name: str) -> list:
    ob = bpy.data.objects[name]
    return [ob, *ob.children_recursive]


def run(file: str = "", **_) -> dict:
    if bpy.data.objects:
        raise ValueError("expected an empty scene (use --empty)")
    if bpy.ops.import_scene.gltf(filepath=os.path.abspath(file)) != {"FINISHED"}:
        raise RuntimeError(f"import failed: {file}")
    bpy.context.view_layer.update()
    checks = {}

    def check(name: str, passed: bool, value: object) -> None:
        checks[name] = {"pass": bool(passed), "value": value}

    expected = {LABEL, *FRAME, *DOORS, *POSTS, *DEVICES, *(f"{d}_{part}" for d in DEVICES for part in DETAILS)}
    found = {ob.name for ob in bpy.data.objects}
    check("names", expected == found, {"missing": sorted(expected - found), "extra": sorted(found - expected)})
    if expected - found:
        return {"ok": True, "pass": False, "checks": checks}
    meshes = [bpy.data.objects[n] for n in sorted(expected)]

    for label, obs in (("frame_size", family("Base") + family("Top")), ("overall_size", meshes)):
        low, high = bounds(obs)
        size = high - low
        check(label, all(abs(size[i] - SIZE[i]) <= SIZE[i] * 0.01 for i in range(3)), bx.r(size, 5))

    for name, (x, y) in DOORS.items():
        ob = bpy.data.objects[name]
        origin = ob.matrix_world.translation
        near = [ob.matrix_world @ v.co for v in ob.data.vertices]
        # The hinge barrel is centred on the axis, so vertices surround the origin at barrel radius.
        barrel = [p for p in near if (p.xy - origin.xy).length <= 0.0061 and abs(p.z - 1.0) < 0.05]
        centre = sum((p.xy for p in barrel), Vector((0, 0))) / max(len(barrel), 1)
        check(f"hinge_{name}", (origin.xy - Vector((x, y))).length < 1e-4
              and bool(barrel) and (centre - origin.xy).length < 5e-4,
              {"origin": bx.r(origin, 5), "barrel_centre": bx.r(centre, 5)})

    for name, units in DEVICES.items():
        ob = bpy.data.objects[name]
        low, high = bounds([ob])
        check(f"height_{name}", abs(high.z - low.z - units * UNIT) < 1e-4, round(high.z - low.z, 5))
        kids = {c.name for c in ob.children}
        check(f"children_{name}", kids == {f"{name}_{part}" for part in DETAILS}, sorted(kids))
        low, high = bounds(family(name))
        check(f"between_posts_{name}", low.x > -0.225 and high.x < 0.225 and low.y >= -0.32 and high.y <= 0.32,
              {"low": bx.r(low), "high": bx.r(high)})

    label = bpy.data.objects[LABEL]
    images = [n.image for n in label.active_material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]
    check("label", label.parent == bpy.data.objects["Door_Front"] and len(images) == 1 and min(images[0].size) > 0,
          {"parent": label.parent and label.parent.name, "images": [list(i.size) for i in images]})

    empty = [ob.name for ob in meshes if not ob.data.materials or None in ob.data.materials[:]]
    check("materials", not empty, {"without": empty, "count": len(bpy.data.materials)})

    trees = {name: triangles(family(name)) for name in [*FRAME, *DOORS, *POSTS, *DEVICES]}
    separate = [(a, b) for a in DEVICES for b in trees if b != a and (b not in DEVICES or a < b)]
    hits = [f"{a} x {b}" for a, b in separate if trees[a].overlap(trees[b])]
    check("device_overlaps", not hits, hits)

    for name in DOORS:
        pivot = Matrix.Translation(bpy.data.objects[name].matrix_world.translation)
        others = [n for n in trees if n != name]
        blocked = []
        for angle in SWING:
            door = triangles(family(name), pivot @ Matrix.Rotation(angle, 4, "Z") @ pivot.inverted())
            blocked += [f"{round(math.degrees(angle))} deg: {n}" for n in others if door.overlap(trees[n])]
        check(f"swing_{name}", not blocked, blocked or "0 to -110 deg clear")

    tris = {}
    for ob in meshes:
        ob.data.calc_loop_triangles()
        tris[ob.name] = len(ob.data.loop_triangles)
    return {"ok": True, "pass": all(c["pass"] for c in checks.values()), "checks": checks,
            "tris_total": sum(tris.values()), "tris": tris}


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--file", required=True, help="delivered .glb")
    bx.cli(run, p)
