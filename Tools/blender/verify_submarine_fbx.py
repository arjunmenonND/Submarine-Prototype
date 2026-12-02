import bpy
import json
import os
from mathutils import Vector


FBX_PATH = r"C:\Users\menon\Downloads\Sub\Submarine_Prototype.fbx"
REPORT_PATH = r"C:\UE Projects\Submarine_Prototype\Verification\Submarine_Prototype_fbx_verification.json"


def bounds(objects):
    corners = []
    for obj in objects:
        corners.extend(obj.matrix_world @ Vector(corner) for corner in obj.bound_box)
    return {
        "min": [round(min(c[i] for c in corners), 5) for i in range(3)],
        "max": [round(max(c[i] for c in corners), 5) for i in range(3)],
        "dimensions": [round(max(c[i] for c in corners) - min(c[i] for c in corners), 5) for i in range(3)],
    }


bpy.ops.wm.read_factory_settings(use_empty=True)

try:
    bpy.ops.import_scene.fbx(filepath=FBX_PATH)
except AttributeError:
    bpy.ops.wm.fbx_import(filepath=FBX_PATH)

meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
names = {obj.name for obj in meshes}
material_names = sorted({slot.material.name for obj in meshes for slot in obj.material_slots if slot.material})

checks = {
    "fbx_exists": os.path.isfile(FBX_PATH),
    "has_main_hull": "Cylinder.004" in names,
    "has_new_sail": "Prototype_Sail" in names,
    "has_sail_fairing": "Prototype_Sail_Fairing" in names,
    "has_masts": all(
        name in names
        for name in ("Mast_Visual_Center", "Mast_Visual_Antenna", "Mast_Visual_Snorkel")
    ),
    "has_fins": all(name in names for name in ("Cylinder.006", "Cylinder.007", "Cylinder.017", "Cylinder.018")),
    "has_propeller": all(name in names for name in ("Cylinder.001", "Plane.001", "Plane.002", "Plane.003", "Plane.004", "Plane.005")),
    "has_expected_materials": all(
        name in material_names
        for name in (
            "MAT_Hull_MatteCharcoal",
            "MAT_Sail_DeepCharcoal",
            "MAT_Masts_MutedMetal",
            "MAT_Propeller_MutedMetal",
        )
    ),
}

scene_bounds = bounds(meshes)
checks["scale_is_plausible_meters"] = (
    14.0 <= scene_bounds["dimensions"][1] <= 16.0
    and 3.0 <= scene_bounds["dimensions"][0] <= 4.5
    and 4.5 <= scene_bounds["dimensions"][2] <= 6.5
)

report = {
    "blender_version": bpy.app.version_string,
    "fbx_path": FBX_PATH,
    "mesh_count": len(meshes),
    "mesh_names": sorted(names),
    "materials": material_names,
    "bounds": scene_bounds,
    "checks": checks,
    "all_checks_passed": all(checks.values()),
}

os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
with open(REPORT_PATH, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2)

print("SUBMARINE_FBX_VERIFICATION_BEGIN")
print(json.dumps(report, indent=2))
print("SUBMARINE_FBX_VERIFICATION_END")

if not report["all_checks_passed"]:
    raise RuntimeError("One or more FBX verification checks failed")
