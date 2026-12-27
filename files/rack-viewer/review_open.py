"""Render review images with the front door open. The .blend is only read, never saved.

Usage:
  python .claude/skills/blender-core/scripts/run_in_blender.py --blend rack.blend files/rack-viewer/review_open.py -- --out NEW.png
"""
import math
import os
import sys

import bpy

SKILLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".claude", "skills")
for skill in ("blender-core", "blender-asset-qa"):
    sys.path.insert(0, os.path.join(SKILLS, skill, "scripts"))
import _bpyx as bx  # noqa: E402
import review_shots  # noqa: E402


def run(out: str = "", angle: float = 110.0, res: int = 1000, **_) -> dict:
    views = ["front", "three_quarter"]
    stem = os.path.splitext(out)[0]
    existing = [p for p in (out, *(f"{stem}_{v}.png" for v in views)) if os.path.exists(p)]
    if existing:
        raise FileExistsError(f"refusing to overwrite {existing}")
    bpy.data.objects["Door_Front"].rotation_euler.z = -math.radians(angle)
    return review_shots.run(out=out, views=views, mode="material", res=res)


if __name__ == "__main__":
    p = bx.parser(__doc__)
    p.add_argument("--out", required=True, help="new .png file")
    p.add_argument("--angle", type=float, default=110.0, help="opening angle in degrees")
    p.add_argument("--res", type=int, default=1000)
    bx.cli(run, p)
