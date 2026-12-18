"""Optional offline Blender Python (bpy) procedural glTF/GLB asset helper.

Used strictly when `blender` is detected on the host machine; gracefully
degrades to pure Pillow + Godot runtime procedural geometry when Blender is absent.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def blender_available() -> bool:
    return shutil.which("blender") is not None


BLENDER_GLB_SCRIPT = '''import bpy, sys, json, pathlib

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
out_dir = pathlib.Path(argv[0]) if argv else pathlib.Path(".")
out_dir.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.5, 0))
obj = bpy.context.active_object
bpy.ops.object.modifier_add(type="BEVEL")
obj.modifiers["Bevel"].width = 0.08
obj.modifiers["Bevel"].segments = 2
bpy.ops.export_scene.gltf(filepath=str(out_dir / "beveled_prop_cube.glb"), export_format="GLB")
'''


def export_optional_blender_assets(output_dir: Path, timeout_seconds: int = 45) -> dict[str, object]:
    """Generate starter beveled GLB asset templates if Blender is installed."""
    blender_bin = shutil.which("blender")
    if not blender_bin:
        return {
            "status": "skipped",
            "reason": "blender_not_installed",
            "fallback": "godot_mesh_data_tool_and_pillow_textures",
        }
    output_dir.mkdir(parents=True, exist_ok=True)
    script_path = output_dir / "_voxelriot_export.py"
    script_path.write_text(BLENDER_GLB_SCRIPT, encoding="utf-8")
    proc = subprocess.run(
        [blender_bin, "--background", "--python", str(script_path), "--", str(output_dir)],
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
        check=False,
    )
    return {
        "status": "ok" if proc.returncode == 0 else "error",
        "returncode": proc.returncode,
        "output_dir": str(output_dir),
    }
