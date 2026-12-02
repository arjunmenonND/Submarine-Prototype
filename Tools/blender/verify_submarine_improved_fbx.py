import bpy
import json
import os
from mathutils import Vector


FBX_PATH = r"C:\Users\menon\Downloads\Sub\Improved\Submarine_Improved.fbx"
REPORT_PATH = r"C:\UE Projects\Submarine_Prototype\Verification\Submarine_Improved_fbx_verification.json"


def bounds(objects):
    corners = []
    for obj in objects:
        corners.extend(obj.matrix_world @ Vector(corner) for corner in obj.bound_box)
    return {
        "min": [round(min(c[i] for c in corners), 5) for i in range(3)],
        "max": [round(max(c[i] for c in corners), 5) for i in range(3)],
        "dimensions": [
            round(max(c[i] for c in corners) - min(c[i] for c in corners), 5)
            for i in range(3)
        ],
    }


bpy.ops.wm.read_factory_settings(use_empty=True)
try:
    bpy.ops.import_scene.fbx(filepath=FBX_PATH)
except AttributeError:
    bpy.ops.wm.fbx_import(filepath=FBX_PATH)

meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
names = {obj.name for obj in meshes}
material_names = sorted(
    {slot.material.name for obj in meshes for slot in obj.material_slots if slot.material}
)
scene_bounds = bounds(meshes)

checks = {
    "fbx_exists": os.path.isfile(FBX_PATH),
    "has_main_hull": "SM_Hull_Main" in names,
    "has_sail_and_fairing": all(n in names for n in ("SM_Sail", "SM_Sail_Fairing")),
    "has_four_masts": all(
        n in names
        for n in (
            "SM_Mast_Periscopic",
            "SM_Mast_Antenna_A",
            "SM_Mast_Antenna_B",
            "SM_Mast_Snorkel",
        )
    ),
    "has_control_planes": all(
        n in names
        for n in (
            "SM_SailPlane_Port",
            "SM_SailPlane_Starboard",
            "SM_BowPlane_Port",
            "SM_BowPlane_Starboard",
            "SM_SternPlane_Port",
            "SM_SternPlane_Starboard",
        )
    ),
    "has_upper_and_lower_rudders": all(
        n in names for n in ("SM_Rudder_Upper", "SM_Rudder_Lower")
    ),
    "has_six_propeller_blades": all(
        f"SM_Propeller_Blade_{i:02d}" in names for i in range(1, 7)
    ),
    "has_propeller_hub": all(
        n in names for n in ("SM_Propeller_Shaft", "SM_Propeller_Hub", "SM_Propeller_Cap")
    ),
    "has_expected_materials": all(
        n in material_names
        for n in (
            "MAT_Hull_NavalCharcoal",
            "MAT_Sail_NavalCharcoal",
            "MAT_Masts_DarkMetal",
            "MAT_Propeller_Bronze",
            "MAT_Hull_Detail",
            "MAT_Panel_Seam",
        )
    ),
    "no_preserved_source_meshes_exported": not any(
        n in names for n in ("Cylinder.004", "Prototype_Sail", "Legacy_Sail_Preserved")
    ),
    "scale_is_plausible_meters": (
        17.0 <= scene_bounds["dimensions"][1] <= 18.5
        and 4.0 <= scene_bounds["dimensions"][0] <= 4.6
        and 5.5 <= scene_bounds["dimensions"][2] <= 6.4
    ),
    "mesh_count_is_expected": len(meshes) == 46,
}

report = {
    "blender_version": bpy.app.version_string,
    "fbx_path": FBX_PATH,
    "mesh_count": len(meshes),
    "mesh_names": sorted(names),
    "materials": material_names,
    "bounds": scene_bounds,
    "polygon_count": sum(len(obj.data.polygons) for obj in meshes),
    "checks": checks,
    "all_checks_passed": all(checks.values()),
}

os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
with open(REPORT_PATH, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2)

print("SUBMARINE_IMPROVED_FBX_VERIFICATION_BEGIN")
print(json.dumps(report, indent=2))
print("SUBMARINE_IMPROVED_FBX_VERIFICATION_END")

if not report["all_checks_passed"]:
    raise RuntimeError("One or more improved FBX verification checks failed")
