"""Make a delivery copy: bake the live modifier stacks, then unwrap the final faces so bevels get UV space.

Usage:
  python .claude/skills/blender-core/scripts/run_in_blender.py --blend rack_v002.blend files/rack-viewer/finalize_rack.py -- --save NEW.blend
"""
import os
import sys

import bpy

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from finalize_toolbox import bx, unwrap  # noqa: E402


def run() -> dict:
    parts = [ob for ob in bpy.context.scene.objects if ob.type == "MESH"]
    depsgraph = bpy.context.evaluated_depsgraph_get()
    baked = {ob: bpy.data.meshes.new_from_object(ob.evaluated_get(depsgraph), preserve_all_data_layers=True,
                                                 depsgraph=depsgraph) for ob in parts}
    for ob, mesh in baked.items():
        ob.modifiers.clear()
        if "_bas_stack_modifiers" in ob:
            del ob["_bas_stack_modifiers"]
        ob.data = mesh
        mesh.name = ob.name
    for ob in parts:
        if not ob.name.endswith("_Label"):  # the nameplate has an authored layout
            unwrap(ob)
    for ob in parts:  # a saved selection would narrow the default scope of the QA and export tools
        ob.select_set(False)
    return {"ok": True, "tris": sum(bx.mesh_tris(ob, evaluated=False) for ob in parts)}


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--save", required=True, help="new .blend file")
    bx.cli(run, p)
