"""Build the base meshes of a fictional metal toolbox in an empty scene (metres, resting on z=0)."""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".claude", "skills",
                                "blender-core", "scripts"))
import _bpyx as bx  # noqa: E402

ROOT = "SM_Toolbox"


def material(name: str, color: tuple, metallic: float, roughness: float) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    bsdf = bx.node(mat.node_tree, "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    mat.diffuse_color = (*color, 1.0)
    return mat


def add_box(bm: bmesh.types.BMesh, low: tuple, high: tuple) -> None:
    lo, hi = Vector(low), Vector(high)
    matrix = Matrix.Translation((lo + hi) / 2) @ Matrix.Diagonal((*(hi - lo), 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=matrix)


def add_cylinder(bm: bmesh.types.BMesh, center: tuple, radius: float, length: float, axis: str,
                 segments: int = 24) -> None:
    rotation = Matrix.Rotation(math.radians(90), 4, "Y") if axis == "X" else Matrix.Identity(4)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=radius, radius2=radius,
                          depth=length, matrix=Matrix.Translation(center) @ rotation)


def add_profile(bm: bmesh.types.BMesh, profile: list, half_width: float) -> None:
    """Extrude a closed YZ profile along X."""
    left = [bm.verts.new((-half_width, y, z)) for y, z in profile]
    right = [bm.verts.new((half_width, y, z)) for y, z in profile]
    bm.faces.new(left)
    bm.faces.new(right)
    for i in range(len(profile)):
        j = (i + 1) % len(profile)
        bm.faces.new((left[i], left[j], right[j], right[i]))


def make_object(name: str, bm: bmesh.types.BMesh, mat: bpy.types.Material | None,
                parent: bpy.types.Object | None) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if mat:
        mesh.materials.append(mat)
    ob = bpy.data.objects.new(name, mesh)
    ob.parent = parent
    bpy.context.scene.collection.objects.link(ob)
    return ob


def run() -> dict:
    if bpy.data.objects:
        raise ValueError("expected an empty scene (use --empty)")
    paint = material("M_PaintRed", (0.55, 0.035, 0.025), 0.0, 0.38)
    steel = material("M_Steel", (0.56, 0.57, 0.58), 1.0, 0.32)
    rubber = material("M_Rubber", (0.025, 0.025, 0.028), 0.0, 0.75)
    root = bpy.data.objects.new(ROOT, None)
    bpy.context.scene.collection.objects.link(root)

    # Neighbouring parts penetrate by a few millimetres so no two visible faces are coplanar.
    bm = bmesh.new()
    add_box(bm, (-0.210, -0.100, 0.008), (0.210, 0.100, 0.150))
    make_object("TB_Body", bm, paint, root)

    bm = bmesh.new()
    add_profile(bm, [(-0.103, 0.146), (0.103, 0.146), (0.103, 0.185), (0.085, 0.203),
                     (-0.085, 0.203), (-0.103, 0.185)], 0.213)
    make_object("TB_Lid", bm, paint, root)

    bm = bmesh.new()
    for x in (-0.070, 0.070):
        add_box(bm, (x - 0.008, -0.013, 0.199), (x + 0.008, 0.013, 0.250))
    make_object("TB_HandlePosts", bm, steel, root)

    bm = bmesh.new()
    add_cylinder(bm, (0.0, 0.0, 0.236), 0.010, 0.140, "X", 32)
    make_object("TB_Grip", bm, rubber, root)

    bm = bmesh.new()
    for x in (-0.140, 0.140):
        add_box(bm, (x - 0.018, -0.108, 0.118), (x + 0.018, -0.098, 0.172))
        add_box(bm, (x - 0.012, -0.113, 0.124), (x + 0.012, -0.106, 0.160))
    make_object("TB_Latches", bm, steel, root)

    bm = bmesh.new()
    for x in (-0.130, 0.130):
        add_cylinder(bm, (x, 0.106, 0.146), 0.007, 0.060, "X")
    make_object("TB_Hinges", bm, steel, root)

    bm = bmesh.new()
    for x in (-0.180, 0.180):
        for y in (-0.075, 0.075):
            add_cylinder(bm, (x, y, 0.006), 0.014, 0.012, "Z")
    make_object("TB_Feet", bm, rubber, root)

    bm = bmesh.new()
    # 8 mm deep: the inner and outer 3 mm bevels need more than 6 mm of wall.
    add_box(bm, (-0.105, -0.120, 0.035), (0.105, -0.092, 0.105))
    make_object("CUT_FrontPanel", bm, paint, None)

    bpy.context.view_layer.update()
    return {"ok": True, "objects": {o.name: bx.r(o.dimensions) for o in bpy.data.objects if o.type == "MESH"}}


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--save", required=True, help="new .blend file")
    bx.cli(run, p)
