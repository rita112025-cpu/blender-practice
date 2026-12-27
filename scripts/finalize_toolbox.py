"""Bake the live modifier stacks into a delivery copy, drop the cutters and unwrap every part."""
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".claude", "skills",
                                "blender-core", "scripts"))
import _bpyx as bx  # noqa: E402


def unwrap(ob: bpy.types.Object) -> None:
    while ob.data.uv_layers:
        ob.data.uv_layers.remove(ob.data.uv_layers[0])
    ob.data.uv_layers.new(name="UVMap")
    bx.select_only([ob])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    result = bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.005)
    bpy.ops.object.mode_set(mode="OBJECT")
    if result != {"FINISHED"}:
        raise RuntimeError(f"unwrap failed for {ob.name}")


def run() -> dict:
    parts = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("TB_")]
    if not parts:
        raise ValueError("no TB_ meshes found")
    depsgraph = bpy.context.evaluated_depsgraph_get()
    baked = {ob: bpy.data.meshes.new_from_object(ob.evaluated_get(depsgraph), preserve_all_data_layers=True,
                                                 depsgraph=depsgraph) for ob in parts}
    for ob, mesh in baked.items():
        ob.modifiers.clear()
        if "_bas_stack_modifiers" in ob:
            del ob["_bas_stack_modifiers"]
        ob.data = mesh
        mesh.name = ob.name
    for cutter in [o for o in bpy.data.objects if o.name.startswith("CUT_")]:
        bpy.data.objects.remove(cutter, do_unlink=True)
    for ob in parts:
        unwrap(ob)
    return {"ok": True, "tris": {ob.name: bx.mesh_tris(ob, evaluated=False) for ob in parts}}


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--save", required=True, help="new .blend file")
    bx.cli(run, p)
