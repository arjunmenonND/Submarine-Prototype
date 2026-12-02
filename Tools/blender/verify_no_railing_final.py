import bpy
import json
import math
import os
from mathutils import Vector


BLEND = r"C:\Users\menon\Downloads\Sub\Final_Prototype\NoRailing\Submarine_Final_Prototype_NoRailing.blend"
FBX = r"C:\Users\menon\Downloads\Sub\Final_Prototype\NoRailing\Submarine_Final_Prototype_NoRailing.fbx"
OUTPUT_DIR = r"C:\Users\menon\Downloads\Sub\Final_Prototype\NoRailing"
REPORT = r"C:\UE Projects\Submarine_Prototype\Verification\NoRailing_Validation.json"

REQUIRED = {
    "SM_Hull_Main",
    "SM_Sail",
    "SM_Sail_Fairing",
    "SM_Propeller_Hub",
    "SM_Rudder_Upper",
    "SM_Rudder_Lower",
    "SM_EscapeHatch_Rim",
    "SM_EscapeHatch_Lid",
    "SM_EscapeHatch_Hinge",
    "SM_EscapeHatch_LockingWheel",
    "SM_EscapeHatch_LockingHandles",
    "SM_EscapeHatch_HydraulicCylinder",
    "SM_EscapeHatch_HydraulicRod",
    "SM_EscapeHatch_AccessShaft",
    "SM_EscapeHatch_Ladder",
}


def bounds(obj):
    points = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    return {
        "min": [min(p[i] for p in points) for i in range(3)],
        "max": [max(p[i] for p in points) for i in range(3)],
    }


scene = bpy.context.scene
meshes = {obj.name: obj for obj in scene.objects if obj.type == "MESH"}
lid = meshes["SM_EscapeHatch_Lid"]
hull = meshes["SM_Hull_Main"]
actions = {action.name: action for action in bpy.data.actions}

checks = {
    "blend_exists": os.path.isfile(BLEND),
    "no_handrail_objects": not any("Handrail" in obj.name for obj in bpy.data.objects),
    "protected_components_present": REQUIRED.issubset(meshes),
    "open_action_present": "EscapeHatch_Open" in actions,
    "close_action_present": "EscapeHatch_Close" in actions,
    "hinge_pivot_preserved": (lid.location - Vector((0.73, -1.65, 1.31))).length < 0.01,
    "hydraulic_constraints_preserved": (
        "Track_Lid_Attachment" in meshes["SM_EscapeHatch_HydraulicCylinder"].constraints
        and "Extend_To_Lid" in meshes["SM_EscapeHatch_HydraulicRod"].constraints
    ),
}

lid.animation_data.action = actions["EscapeHatch_Open"]
open_states = {}
hull_box = bounds(hull)
no_hull_intersection = True
for frame, expected in ((1, 0.0), (30, 45.0), (60, 100.0)):
    scene.frame_set(frame)
    lid_box = bounds(lid)
    vertical_clearance = lid_box["min"][2] - hull_box["max"][2]
    angle = math.degrees(lid.rotation_euler.y)
    open_states[str(frame)] = {
        "angle_degrees": round(angle, 4),
        "expected_degrees": expected,
        "lid_to_hull_vertical_clearance": round(vertical_clearance, 5),
    }
    no_hull_intersection = no_hull_intersection and vertical_clearance > 0.05
checks["open_animation_angles_correct"] = all(
    abs(open_states[str(frame)]["angle_degrees"] - expected) < 0.1
    for frame, expected in ((1, 0.0), (30, 45.0), (60, 100.0))
)
checks["lid_clears_hull_all_states"] = no_hull_intersection

lid.animation_data.action = actions["EscapeHatch_Close"]
close_angles = {}
for frame in (1, 30, 60):
    scene.frame_set(frame)
    close_angles[str(frame)] = round(math.degrees(lid.rotation_euler.y), 4)
checks["close_animation_angles_correct"] = all(
    abs(close_angles[str(frame)] - expected) < 0.1
    for frame, expected in ((1, 100.0), (30, 45.0), (60, 0.0))
)

scene.frame_set(1)
lid.animation_data.action = actions["EscapeHatch_Open"]
hit, location, normal, face_index = hull.ray_cast(
    Vector((0.0, -1.65, 2.0)), Vector((0.0, 0.0, -1.0)), distance=4.0
)
checks["real_hatch_opening_preserved"] = hit and location.z < 0.8

blend_report = {
    "checks": checks,
    "open_states": open_states,
    "close_angles": close_angles,
    "opening_center_hit_z": round(location.z, 5) if hit else None,
    "mesh_count_in_blend_including_hidden_backups": len(meshes),
}

bpy.ops.wm.read_factory_settings(use_empty=True)
try:
    bpy.ops.import_scene.fbx(filepath=FBX)
except AttributeError:
    bpy.ops.wm.fbx_import(filepath=FBX)

fbx_meshes = {obj.name: obj for obj in bpy.context.scene.objects if obj.type == "MESH"}
fbx_actions = sorted(action.name for action in bpy.data.actions)
fbx_lid = fbx_meshes.get("SM_EscapeHatch_Lid")
fbx_checks = {
    "fbx_exists": os.path.isfile(FBX),
    "no_handrails_exported": not any("Handrail" in name for name in fbx_meshes),
    "protected_components_roundtrip": REQUIRED.issubset(fbx_meshes),
    "expected_mesh_count": len(fbx_meshes) == 62,
    "hinge_pivot_roundtrip": fbx_lid is not None and (fbx_lid.location - Vector((0.73, -1.65, 1.31))).length < 0.02,
    "open_and_close_animations_roundtrip": len(fbx_actions) >= 2,
}

screenshots = {
    name: os.path.isfile(os.path.join(OUTPUT_DIR, name)) and os.path.getsize(os.path.join(OUTPUT_DIR, name)) > 10000
    for name in (
        "Submarine_NoRailing_ThreeQuarter.png",
        "EscapeHatch_NoRailing_Open.png",
        "EscapeHatch_NoRailing_Closed.png",
    )
}

report = {
    "blender_version": bpy.app.version_string,
    "blend": blend_report,
    "fbx": {
        "checks": fbx_checks,
        "mesh_count": len(fbx_meshes),
        "actions": fbx_actions,
        "lid_pivot": [round(v, 5) for v in fbx_lid.location] if fbx_lid else None,
    },
    "screenshots": screenshots,
    "all_checks_passed": all(list(checks.values()) + list(fbx_checks.values()) + list(screenshots.values())),
}
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
with open(REPORT, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2)
print("NO_RAILING_VALIDATION_BEGIN")
print(json.dumps(report, indent=2))
print("NO_RAILING_VALIDATION_END")
if not report["all_checks_passed"]:
    raise RuntimeError("One or more no-railing validation checks failed")
