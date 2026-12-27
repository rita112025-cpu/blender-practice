"""Build a fictional equipment rack in an empty scene (metres, front = -Y, resting on z=0).

Base and Top define the 0.6 x 0.8 x 2.0 envelope; every other part stays inside it.
Each door's origin is on its hinge axis: the left edge as seen when facing that door.
Sizes are checked before modelling: a wall or recess must be deeper than two bevel widths.
Small hardware (handles, hinges, LEDs, brackets, nameplate) keeps plain edges and a triangle budget.
Usage:
  python .claude/skills/blender-core/scripts/run_in_blender.py --empty files/rack-viewer/build_rack_v002.py -- --label LABEL.png --save NEW.blend
"""
import argparse
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

SKILLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".claude", "skills")
for skill in ("blender-core", "blender-hardsurface-modeling"):
    sys.path.insert(0, os.path.join(SKILLS, skill, "scripts"))
import _bpyx as bx  # noqa: E402
import apply_stack  # noqa: E402

WIDTH, DEPTH, HEIGHT, BOARD = 0.6, 0.8, 2.0, 0.02
UNIT = 0.04445
RACK_FLOOR = 0.10          # bottom of U1
BEVEL = 0.002
GAP = 0.0015               # visible reveal between separate parts
SINK = 0.003               # joined parts penetrate so no visible faces are coplanar

SMALL_LIMIT = 0.15         # share of all triangles that small hardware may use
POCKET_DEPTH = 0.006       # recess in the outer face of each side panel
POCKET_MARGIN = (0.065, 0.13)  # rim left around the recess (Y, Z)
LABEL_SIZE, LABEL_STRIP = (0.108, 0.027), 0.055

DOOR_HALF_WIDTH = 0.294    # leaves room for the 6 mm hinge barrel inside the envelope
DOOR_FACE = 0.388          # outer door face; the handle uses the last 12 mm of depth
DOOR_LOW, DOOR_HIGH = BOARD + GAP, HEIGHT - BOARD - GAP

POST_INNER, POST_OUTER = 0.225, 0.265
POST_FRONT, POST_BACK = 0.29, 0.32
DEVICE_HALF_WIDTH = POST_INNER - GAP
BODY_FRONT, BODY_BACK = -0.295, 0.25

# name: (height in U, lowest U, drive-bay columns, drive-bay rows)
DEVICES = {"Device_4U": (4, 17, 10, 1), "Device_2U": (2, 23, 4, 2), "Device_1U": (1, 27, 4, 1)}


def material(name: str, color: tuple, metallic: float, roughness: float, alpha: float = 1.0,
             emission: float = 0.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    bsdf = bx.node(mat.node_tree, "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Alpha"].default_value = alpha
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission
    if alpha < 1.0:
        mat.surface_render_method = "BLENDED"
    mat.diffuse_color = (*color, alpha)
    return mat


def require_bevel_room(label: str, **sizes: float) -> None:
    """Two opposing bevels meet inside every wall and recess; without spare room they collapse faces."""
    tight = {k: round(v, 5) for k, v in sizes.items() if v <= 2 * BEVEL + 1e-6}
    if tight:
        raise ValueError(f"{label}: {tight} must exceed two bevel widths ({2 * BEVEL} m)")


class Part:
    """Collects closed shells, each with a material slot, into one mesh object."""

    def __init__(self, name: str, *materials: bpy.types.Material):
        self.name, self.materials, self.bm = name, materials, bmesh.new()
        self.small = self.bm.faces.layers.int.new("small_part")
        self.weight = self.bm.edges.layers.float.new("bevel_weight_edge")

    def _finish(self, verts: list, slot: int, small: bool = False) -> None:
        faces = {f for v in verts for f in v.link_faces}
        for face in faces:
            face.material_index = slot
            face[self.small] = int(small)
        bmesh.ops.recalc_face_normals(self.bm, faces=list(faces))
        for edge in {e for f in faces for e in f.edges}:
            if edge.calc_face_angle(0.0) > math.radians(30):
                edge[self.weight] = 0.0 if small else 1.0
                edge.smooth = not small  # plain hardware edges stay crisp

    def box(self, low: tuple, high: tuple, slot: int = 0, small: bool = False) -> None:
        lo, hi = Vector(low), Vector(high)
        if not small:
            require_bevel_room(self.name, **dict(zip("xyz", hi - lo)))
        matrix = Matrix.Translation((lo + hi) / 2) @ Matrix.Diagonal((*(hi - lo), 1.0))
        self._finish(bmesh.ops.create_cube(self.bm, size=1.0, matrix=matrix)["verts"], slot, small)

    def cylinder(self, center: tuple, radius: float, length: float, axis: str, slot: int = 0,
                 segments: int = 12) -> None:
        turn = Matrix.Rotation(math.radians(90), 4, "X") if axis == "Y" else Matrix.Identity(4)
        made = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=True, segments=segments, radius1=radius,
                                     radius2=radius, depth=length, matrix=Matrix.Translation(center) @ turn)
        self._finish(made["verts"], slot, small=True)

    def ring(self, half_x: float, z: tuple, y: tuple, border: float, slot: int = 0) -> None:
        """Rectangular frame in the XZ plane with a through opening."""
        require_bevel_room(self.name, thickness=abs(y[1] - y[0]), border=border,
                           opening=min(2 * (half_x - border), z[1] - z[0] - 2 * border))
        def loop(inset: float, depth: float) -> list:
            x, low, high = half_x - inset, z[0] + inset, z[1] - inset
            return [self.bm.verts.new(c) for c in
                    ((-x, depth, low), (x, depth, low), (x, depth, high), (-x, depth, high))]
        loops = [loop(0, y[0]), loop(0, y[1]), loop(border, y[1]), loop(border, y[0])]
        for a, b in zip(loops, loops[1:] + loops[:1]):
            for i in range(4):
                j = (i + 1) % 4
                self.bm.faces.new((a[i], a[j], b[j], b[i]))
        self._finish([v for one in loops for v in one], slot)

    def recessed_board(self, outer: float, inner: float, half_y: float, z: tuple, slot: int = 0) -> None:
        """Board in the YZ plane with a shallow recess in its outer face."""
        (my, mz), floor = POCKET_MARGIN, outer + math.copysign(POCKET_DEPTH, inner - outer)
        require_bevel_room(self.name, recess_depth=POCKET_DEPTH, wall_behind=abs(inner - floor), rim=min(my, mz),
                           recess_width=2 * (half_y - my), recess_height=z[1] - z[0] - 2 * mz)

        def loop(x: float, inset_y: float, inset_z: float) -> list:
            y, low, high = half_y - inset_y, z[0] + inset_z, z[1] - inset_z
            return [self.bm.verts.new(c) for c in ((x, -y, low), (x, y, low), (x, y, high), (x, -y, high))]
        loops = [loop(inner, 0, 0), loop(outer, 0, 0), loop(outer, my, mz), loop(floor, my, mz)]
        self.bm.faces.new(loops[0])
        self.bm.faces.new(loops[-1])
        for a, b in zip(loops, loops[1:]):
            for i in range(4):
                j = (i + 1) % 4
                self.bm.faces.new((a[i], a[j], b[j], b[i]))
        self._finish([v for one in loops for v in one], slot)

    def build(self, origin: tuple = (0, 0, 0), parent: bpy.types.Object | None = None) -> bpy.types.Object:
        """Origin is a world position; geometry was authored in world space."""
        self.bm.transform(Matrix.Translation(-Vector(origin)))
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for mat in self.materials:
            mesh.materials.append(mat)
        ob = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        ob.location = Vector(origin) - (parent.location if parent else Vector())
        ob.parent = parent
        return ob


def build_frame(paint: bpy.types.Material, steel: bpy.types.Material) -> None:
    x, y = WIDTH / 2, DEPTH / 2
    for name, low in (("Base", 0.0), ("Top", HEIGHT - BOARD)):
        part = Part(name, paint)
        part.box((-x, -y, low), (x, y, low + BOARD))
        part.build()

    side_y = DOOR_FACE - BOARD - GAP
    z = (BOARD - SINK, HEIGHT - BOARD + SINK)
    for name, side in (("Side_L", -1), ("Side_R", 1)):
        part = Part(name, paint)
        part.recessed_board(side * x, side * (x - BOARD), side_y, z)
        part.build()

    # Posts 1-2 are at the front (left, right), 3-4 at the back. Brackets sit just below each device.
    corners = ((-1, -1), (1, -1), (-1, 1), (1, 1))
    for number, (sx, sy) in enumerate(corners, 1):
        part = Part(f"Post_{number}", steel)
        ys = sorted((sy * POST_FRONT, sy * POST_BACK))
        xs = sorted((sx * POST_INNER, sx * POST_OUTER))
        part.box((xs[0], ys[0], z[0]), (xs[1], ys[1], z[1]))
        bracket_x = sorted((sx * (POST_INNER - 0.015), sx * (POST_INNER + 0.010)))
        # Brackets reach inwards past the post so they carry the chassis.
        bracket_y = sorted((sy * (POST_FRONT - 0.060), sy * (POST_FRONT + 0.010)))
        for units, start, _, _ in DEVICES.values():
            top = RACK_FLOOR + (start - 1) * UNIT - GAP
            part.box((bracket_x[0], bracket_y[0], top - 0.008), (bracket_x[1], bracket_y[1], top), small=True)
        part.build()


def build_door(name: str, front: bool, paint: bpy.types.Material, steel: bpy.types.Material,
               infill: bpy.types.Material) -> bpy.types.Object:
    """Author the door facing -Y with its hinge at -X; the rear door is the same shape turned 180 degrees."""
    part = Part(name, paint, steel, infill)
    outer, inner = -DOOR_FACE, -DOOR_FACE + BOARD
    middle = (outer + inner) / 2
    border = 0.045
    part.ring(DOOR_HALF_WIDTH, (DOOR_LOW, DOOR_HIGH), (outer, inner), border)
    pane = DOOR_HALF_WIDTH - border + 0.004
    pane_z = (DOOR_LOW + border - 0.004, DOOR_HIGH - border + 0.004)
    part.box((-pane, middle - 0.003, pane_z[0]), (pane, middle + 0.003, pane_z[1]), 2)
    if not front:
        for i in range(12):
            z = 0.45 + i * 0.10
            part.box((-0.19, middle - 0.0075, z), (0.19, middle + 0.0010, z + 0.016), 0)
    part.box((0.262, -DEPTH / 2, 0.93), (0.280, outer + 0.006, 1.13), 1, small=True)
    for z in (0.25, 1.0, 1.75):
        part.cylinder((-DOOR_HALF_WIDTH, outer, z), 0.006, 0.08, "Z", 1)
    hinge = Vector((-DOOR_HALF_WIDTH, outer, DOOR_LOW))
    if not front:
        half_turn = Matrix.Rotation(math.pi, 4, "Z")
        part.bm.transform(half_turn)
        hinge = half_turn @ hinge
    return part.build(tuple(hinge))


def build_label(door: bpy.types.Object, image_path: str) -> None:
    """Nameplate on the top rail of the front door. The front face shows the image; other faces use its plain strip."""
    mat = material("M_Label", (0.8, 0.8, 0.8), 0.0, 0.6)
    image = bpy.data.images.load(os.path.abspath(image_path))
    image.name = "T_Label"
    image.pack()
    texture = mat.node_tree.nodes.new("ShaderNodeTexImage")
    texture.image = image
    mat.node_tree.links.new(texture.outputs["Color"], bx.node(mat.node_tree, "BSDF_PRINCIPLED").inputs["Base Color"])

    (w, h), z = LABEL_SIZE, DOOR_HIGH - 0.0225
    part = Part("Door_Front_Label", mat)
    part.box((-w / 2, -DOOR_FACE - 0.0015, z - h / 2), (w / 2, -DOOR_FACE + 0.003, z + h / 2), small=True)
    uv = part.bm.loops.layers.uv.new("UVMap")
    others = 0
    for face in part.bm.faces:
        if face.normal.y < -0.9:
            for loop in face.loops:
                co = loop.vert.co
                loop[uv].uv = (co.x / w + 0.5, LABEL_STRIP + (1 - LABEL_STRIP) * ((co.z - z) / h + 0.5))
            continue
        left = 0.01 + others * 0.19
        for loop, corner in zip(face.loops, ((0, 0), (0.17, 0), (0.17, 0.035), (0, 0.035))):
            loop[uv].uv = (left + corner[0], 0.01 + corner[1])
        others += 1
    part.build((0.0, -DOOR_FACE, z), door)


def build_device(name: str, spec: tuple, mats: dict) -> None:
    units, start, columns, rows = spec
    low = RACK_FLOOR + (start - 1) * UNIT
    height = units * UNIT
    mid = low + height / 2

    body = Part(name, mats["chassis"])
    body.box((-DEVICE_HALF_WIDTH, BODY_FRONT, low), (DEVICE_HALF_WIDTH, BODY_BACK, low + height))
    parent = body.build((0.0, BODY_FRONT, mid))

    panel = Part(f"{name}_Panel", mats["panel"], mats["bay"])
    face = BODY_FRONT - 0.006
    edge = DEVICE_HALF_WIDTH - 0.002
    panel.box((-edge, face, low + 0.002), (edge, BODY_FRONT + 0.004, low + height - 0.002))
    left, right, margin, space = -0.180, 0.135, 0.009, 0.005
    cell_x = (right - left + space) / columns
    cell_z = (height - 2 * margin + space) / rows
    for column in range(columns):
        for row in range(rows):
            x, z = left + column * cell_x, low + margin + row * cell_z
            panel.box((x, face - 0.004, z), (x + cell_x - space, face + 0.004, z + cell_z - space), 1)
    panel.build((0.0, BODY_FRONT, mid), parent)

    handles = Part(f"{name}_Handles", mats["steel"])
    half = height / 2 - 0.007
    for x in (-0.204, 0.204):
        handles.box((x - 0.005, -0.318, mid - half), (x + 0.005, -0.310, mid + half), small=True)
        for z in (mid - half + 0.0015, mid + half - 0.0085):
            handles.box((x - 0.0035, -0.313, z), (x + 0.0035, face + 0.003, z + 0.007), small=True)
    handles.build((0.0, BODY_FRONT, mid), parent)

    lights = Part(f"{name}_LEDs", mats["green"], mats["amber"], mats["blue"])
    for slot, x in enumerate((0.150, 0.166, 0.182)):
        lights.cylinder((x, face - 0.001, mid), 0.005, 0.008, "Y", slot, segments=8)
    lights.build((0.0, BODY_FRONT, mid), parent)


def add_uvs(meshes: list) -> None:
    """Unwrap base meshes; objects are handled one by one so islands stay inside their own tile."""
    for ob in meshes:
        bx.select_only([ob], ob)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        result = bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.01)
        bpy.ops.object.mode_set(mode="OBJECT")
        if result != {"FINISHED"}:
            raise RuntimeError(f"UV unwrap failed for {ob.name}")
    for ob in meshes:  # a saved selection would narrow the default scope of the QA and export tools
        ob.select_set(False)


def triangle_budget(meshes: list) -> dict:
    """Final triangles per object, and how many belong to small hardware."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    table = {}
    for ob in meshes:
        evaluated = ob.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        try:
            mesh.calc_loop_triangles()
            flags = mesh.attributes["small_part"].data
            small = sum(flags[t.polygon_index].value for t in mesh.loop_triangles)
            table[ob.name] = {"tris": len(mesh.loop_triangles), "small": small}
        finally:
            evaluated.to_mesh_clear()
    total, small = (sum(row[key] for row in table.values()) for key in ("tris", "small"))
    if small > SMALL_LIMIT * total:
        raise ValueError(f"small hardware uses {small} of {total} triangles ({small / total:.1%}), limit {SMALL_LIMIT:.0%}")
    return {"total": total, "small": small, "small_share": round(small / total, 4), "objects": table}


def new_file(path: str) -> str:
    """bx.cli saves after run(), so an existing target has to be rejected while parsing."""
    if os.path.exists(path):
        raise argparse.ArgumentTypeError(f"refusing to overwrite {path}")
    return path


def run(label: str = "", **_) -> dict:
    if bpy.data.objects:
        raise ValueError("expected an empty scene (use --empty)")
    scene = bpy.context.scene
    scene.unit_settings.system, scene.unit_settings.scale_length = "METRIC", 1.0
    scene.world = bpy.data.worlds.new("W_Review")
    scene.world.color = (0.55, 0.57, 0.60)  # light backdrop for review images; not exported

    paint = material("M_FramePaint", (0.15, 0.17, 0.20), 0.2, 0.45)
    steel = material("M_Steel", (0.56, 0.58, 0.60), 0.9, 0.35)
    glass = material("M_SmokedGlass", (0.10, 0.14, 0.17), 0.0, 0.08, alpha=0.22)
    mesh_grey = material("M_RearPanel", (0.26, 0.285, 0.32), 0.3, 0.5)
    shared = {
        "steel": steel,
        "chassis": material("M_Chassis", (0.30, 0.32, 0.34), 0.7, 0.42),
        "bay": material("M_DriveBay", (0.035, 0.040, 0.048), 0.1, 0.55),
        "green": material("M_LED_Green", (0.05, 0.90, 0.25), 0.0, 0.3, emission=2.0),
        "amber": material("M_LED_Amber", (1.00, 0.50, 0.05), 0.0, 0.3, emission=2.0),
        "blue": material("M_LED_Blue", (0.10, 0.45, 1.00), 0.0, 0.3, emission=2.0),
    }
    panel_colors = {"Device_1U": (0.10, 0.30, 0.34), "Device_2U": (0.16, 0.22, 0.38),
                    "Device_4U": (0.36, 0.24, 0.14)}

    build_frame(paint, steel)
    build_label(build_door("Door_Front", True, paint, steel, glass), label)
    build_door("Door_Rear", False, paint, steel, mesh_grey)
    for name, spec in DEVICES.items():
        panel = material(f"M_Panel_{name[-2:]}", panel_colors[name], 0.2, 0.45)
        build_device(name, spec, {**shared, "panel": panel})

    bpy.context.view_layer.update()
    meshes = [ob for ob in scene.objects if ob.type == "MESH"]
    add_uvs([ob for ob in meshes if not ob.name.endswith("_Label")])
    apply_stack.run(objects=[ob.name for ob in meshes], preset="midpoly", width=BEVEL, segments=2, triangulate=True)
    for ob in meshes:
        ob.modifiers["HS_Bevel"].limit_method = "WEIGHT"  # hardware edges carry no bevel weight
    return {"ok": True, "budget": triangle_budget(meshes)}


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--label", required=True, help="nameplate .png from make_label.py")
    p.add_argument("--save", type=new_file, required=True, help="new .blend file")
    bx.cli(run, p)
