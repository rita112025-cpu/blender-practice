"""Render the fictional nameplate texture (4:1 PNG). The bottom 6% stays plain for the plate's hidden faces.

Usage:
  python .claude/skills/blender-core/scripts/run_in_blender.py --empty files/rack-viewer/make_label.py -- --out NEW.png
"""
import os
import sys

import bpy

SKILLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".claude", "skills")
sys.path.insert(0, os.path.join(SKILLS, "blender-core", "scripts"))
import _bpyx as bx  # noqa: E402

LINES = (("FICTIONAL RACK", 0.42, 0.16), ("MODEL ZZ-2000   S/N DEMO-0001", 0.205, -0.24))


def flat_material(name: str, color: tuple) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.0)
    return mat


def run(out: str = "") -> dict:
    out = os.path.abspath(out)
    if os.path.exists(out):
        raise FileExistsError(f"refusing to overwrite {out}")
    scene = bpy.context.scene
    ink, paper = flat_material("Ink", (0.01, 0.015, 0.02)), flat_material("Paper", (0.80, 0.82, 0.80))

    mesh = bpy.data.meshes.new("Paper")
    mesh.from_pydata([(-3, -1, -0.1), (3, -1, -0.1), (3, 1, -0.1), (-3, 1, -0.1)], [], [(0, 1, 2, 3)])
    mesh.materials.append(paper)
    scene.collection.objects.link(bpy.data.objects.new("Paper", mesh))
    for body, size, y in LINES:
        curve = bpy.data.curves.new(body, "FONT")
        curve.body, curve.size = body, size
        curve.align_x, curve.align_y = "CENTER", "CENTER"
        curve.materials.append(ink)
        text = bpy.data.objects.new(body, curve)
        text.location.y = y
        scene.collection.objects.link(text)

    camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    camera.data.type, camera.data.ortho_scale = "ORTHO", 4.0
    camera.location.z = 5
    scene.collection.objects.link(camera)
    scene.camera = camera

    render, shading = scene.render, scene.display.shading
    render.engine = "BLENDER_WORKBENCH"
    render.resolution_x, render.resolution_y, render.resolution_percentage = 1024, 256, 100
    render.image_settings.media_type = "IMAGE"
    render.image_settings.file_format, render.image_settings.color_mode = "PNG", "RGB"
    render.filepath = out
    shading.light, shading.color_type = "FLAT", "MATERIAL"
    scene.view_settings.view_transform = "Standard"
    if bpy.ops.render.render(write_still=True) != {"FINISHED"} or not os.path.isfile(out):
        raise RuntimeError(f"label render failed: {out}")
    return {"ok": True, "file": out}


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--out", required=True, help="new .png file")
    bx.cli(run, p)
