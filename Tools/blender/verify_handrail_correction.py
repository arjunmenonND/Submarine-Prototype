import bpy
import json
import math
import os
from mathutils import Vector


BLEND = r"C:\Users\menon\Downloads\Sub\Final_Prototype\Handrail_Corrected\Submarine_Final_Prototype_HandrailCorrected.blend"
FBX = r"C:\Users\menon\Downloads\Sub\Final_Prototype\Handrail_Corrected\Submarine_Final_Prototype_HandrailCorrected.fbx"
REFERENCE_RENDER = r"C:\Users\menon\Downloads\Sub\Final_Prototype\Handrail_Corrected\Hatch_Handrail_ReferenceAngle.png"
TOP_RENDER = r"C:\Users\menon\Downloads\Sub\Final_Prototype\Handrail_Corrected\Hatch_Handrail_TopDown.png"
REPORT = r"C:\UE Projects\Submarine_Prototype\Verification\Handrail_Correction_Validation.json"


def object_bounds(obj):
    points = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return {
        "min": [min(p[i] for p in points) for i in range(3)],
        "max": [max(p[i] for p in points) for i in range(3)],
    }


scene = bpy.context.scene
scene.frame_set(60)
meshes = {o.name: o for o in scene.objects if o.type == "MESH"}
rail = meshes.get("SM_EscapeHatch_ProtectiveHandrails")
lid = meshes.get("SM_EscapeHatch_Lid")
old = meshes.get("SM_EscapeHatch_ProtectiveHandrails_Rectangular_PreCorrection")
rail_bounds = object_bounds(rail)
lid_bounds = object_bounds(lid)
clearance = rail_bounds["min"][0] - lid_bounds["max"][0]

preserved_names = {
    "SM_Hull_Main",
    "SM_Sail",
    "SM_Propeller_Hub",
    "SM_EscapeHatch_Rim",
    "SM_EscapeHatch_Lid",
    "SM_EscapeHatch_Hinge",
    "SM_EscapeHatch_LockingWheel",
    "SM_EscapeHatch_HydraulicCylinder",
    "SM_EscapeHatch_HydraulicRod",
    "SM_EscapeHatch_AccessShaft",
    "SM_EscapeHatch_Ladder",
}
actions = {a.name for a in bpy.data.actions}
blend_checks = {
    "blend_exists": os.path.isfile(BLEND),
    "corrected_rail_present": rail is not None,
    "rectangular_rail_archived_hidden": old is not None and old.hide_viewport and old.hide_render,
    "rail_entirely_on_lid_opening_side": rail_bounds["min"][0] > 1.40,
    "forward_and_opposite_sides_clear": rail_bounds["min"][0] > 0.75,
    "fully_open_lid_clearance": clearance > 0.25,
    "preserved_components_present": preserved_names.issubset(meshes),
    "open_and_close_actions_preserved": {"EscapeHatch_Open", "EscapeHatch_Close"}.issubset(actions),
    "hydraulic_constraints_preserved": (
        "Track_Lid_Attachment" in meshes["SM_EscapeHatch_HydraulicCylinder"].constraints
        and "Extend_To_Lid" in meshes["SM_EscapeHatch_HydraulicRod"].constraints
    ),
    "ladder_and_shaft_stationary": meshes["SM_EscapeHatch_Ladder"].parent is None and meshes["SM_EscapeHatch_AccessShaft"].parent is None,
    "rail_has_uvs": len(rail.data.uv_layers) > 0,
}

bpy.ops.wm.read_factory_settings(use_empty=True)
try:
    bpy.ops.import_scene.fbx(filepath=FBX)
except AttributeError:
    bpy.ops.wm.fbx_import(filepath=FBX)
fbx_meshes = {o.name: o for o in bpy.context.scene.objects if o.type == "MESH"}
fbx_actions = sorted(a.name for a in bpy.data.actions)
fbx_checks = {
    "fbx_exists": os.path.isfile(FBX),
    "corrected_rail_roundtrip": "SM_EscapeHatch_ProtectiveHandrails" in fbx_meshes,
    "old_rectangular_rail_not_exported": "SM_EscapeHatch_ProtectiveHandrails_Rectangular_PreCorrection" not in fbx_meshes,
    "expected_mesh_count": len(fbx_meshes) == 63,
    "preserved_components_roundtrip": preserved_names.issubset(fbx_meshes),
    "animations_roundtrip": len(fbx_actions) >= 2,
}

render_checks = {
    "reference_angle_exists": os.path.isfile(REFERENCE_RENDER) and os.path.getsize(REFERENCE_RENDER) > 10000,
    "top_down_exists": os.path.isfile(TOP_RENDER) and os.path.getsize(TOP_RENDER) > 10000,
}
report = {
    "blender_version": bpy.app.version_string,
    "blend_checks": blend_checks,
    "fbx_checks": fbx_checks,
    "render_checks": render_checks,
    "rail_bounds": {key: [round(v, 5) for v in values] for key, values in rail_bounds.items()},
    "fully_open_lid_clearance_m": round(clearance, 5),
    "fbx_mesh_count": len(fbx_meshes),
    "fbx_actions": fbx_actions,
    "all_checks_passed": all(list(blend_checks.values()) + list(fbx_checks.values()) + list(render_checks.values())),
}
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
with open(REPORT, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2)
print("HANDRAIL_CORRECTION_VALIDATION_BEGIN")
print(json.dumps(report, indent=2))
print("HANDRAIL_CORRECTION_VALIDATION_END")
if not report["all_checks_passed"]:
    raise RuntimeError("One or more handrail correction checks failed")
