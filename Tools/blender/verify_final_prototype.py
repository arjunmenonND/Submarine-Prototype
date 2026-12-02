import bpy
import json
import math
import os
from mathutils import Vector


BLEND = r"C:\Users\menon\Downloads\Sub\Final_Prototype\Submarine_Final_Prototype.blend"
FBX = r"C:\Users\menon\Downloads\Sub\Final_Prototype\Submarine_Final_Prototype.fbx"
REPORT = r"C:\UE Projects\Submarine_Prototype\Verification\Final_Prototype_Validation.json"

REQUIRED = {
    "SM_Hull_Main",
    "SM_Sail",
    "SM_Propeller_Hub",
    "SM_Rudder_Upper",
    "SM_Rudder_Lower",
    "SM_EscapeHatch_Rim",
    "SM_EscapeHatch_Lid",
    "SM_EscapeHatch_Hinge",
    "SM_EscapeHatch_LockingWheel",
    "SM_EscapeHatch_LockingClamps",
    "SM_EscapeHatch_WatertightSeal",
    "SM_EscapeHatch_HydraulicSupport",
    "SM_EscapeHatch_HydraulicCylinder",
    "SM_EscapeHatch_HydraulicRod",
    "SM_EscapeHatch_ProtectiveHandrails",
    "SM_EscapeHatch_AccessShaft",
    "SM_EscapeHatch_Ladder",
}


def bounds(obj):
    points = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return {
        "min": [min(p[i] for p in points) for i in range(3)],
        "max": [max(p[i] for p in points) for i in range(3)],
    }


scene = bpy.context.scene
meshes = {o.name: o for o in scene.objects if o.type == "MESH"}
lid = meshes["SM_EscapeHatch_Lid"]
hull = meshes["SM_Hull_Main"]
rod = meshes["SM_EscapeHatch_HydraulicRod"]
housing = meshes["SM_EscapeHatch_HydraulicCylinder"]
ladder = meshes["SM_EscapeHatch_Ladder"]
shaft = meshes["SM_EscapeHatch_AccessShaft"]
handrails = meshes["SM_EscapeHatch_ProtectiveHandrails"]
base_anchor = bpy.data.objects["RIG_EscapeHatch_Hydraulic_BaseAnchor"]
lid_anchor = bpy.data.objects["RIG_EscapeHatch_Hydraulic_LidAnchor"]
actions = {a.name: a for a in bpy.data.actions}

checks = {
    "blend_exists": os.path.isfile(BLEND),
    "required_objects_present": REQUIRED.issubset(meshes),
    "submarine_geometry_preserved": all(n in meshes for n in ("SM_Hull_Main", "SM_Sail", "SM_Propeller_Hub", "SM_Rudder_Upper", "SM_Rudder_Lower")),
    "open_action_present": "EscapeHatch_Open" in actions,
    "close_action_present": "EscapeHatch_Close" in actions,
    "lid_hinge_pivot_correct": (lid.location - Vector((0.73, -1.65, 1.31))).length < 0.01,
    "hatch_uvs_present": all(len(meshes[n].data.uv_layers) > 0 for n in REQUIRED if n in meshes),
    "hydraulic_constraints_present": (
        "Track_Lid_Attachment" in housing.constraints
        and "Extend_To_Lid" in rod.constraints
    ),
}

lid.animation_data.action = actions["EscapeHatch_Open"]
state_report = {}
ladder_locations = []
shaft_locations = []
hydraulic_ok = True
rail_clearance_ok = True
depsgraph = bpy.context.evaluated_depsgraph_get()
for frame, expected in ((1, 0.0), (30, 45.0), (60, 100.0)):
    scene.frame_set(frame)
    depsgraph.update()
    eval_lid = lid.evaluated_get(depsgraph)
    eval_rod = rod.evaluated_get(depsgraph)
    eval_housing = housing.evaluated_get(depsgraph)
    eval_base = base_anchor.evaluated_get(depsgraph)
    eval_target = lid_anchor.evaluated_get(depsgraph)
    base_pos = eval_base.matrix_world.translation
    target_pos = eval_target.matrix_world.translation
    rod_start = eval_rod.matrix_world.translation
    rod_end = eval_rod.matrix_world @ Vector((0.0, 1.0, 0.0))
    target_direction = (target_pos - base_pos).normalized()
    housing_direction = (eval_housing.matrix_world.to_3x3() @ Vector((0.0, 0.0, 1.0))).normalized()
    rod_start_error = (rod_start - base_pos).length
    rod_end_error = (rod_end - target_pos).length
    housing_alignment = housing_direction.dot(target_direction)
    hydraulic_ok = hydraulic_ok and rod_start_error < 0.01 and rod_end_error < 0.02 and housing_alignment > 0.995

    lid_box = bounds(eval_lid)
    side_gap = 1.35 - 0.04 - lid_box["max"][0]
    rear_gap = lid_box["min"][1] - (-2.48 + 0.04)
    rail_clearance_ok = rail_clearance_ok and side_gap > 0.10 and rear_gap > 0.08
    ladder_locations.append(Vector(ladder.matrix_world.translation))
    shaft_locations.append(Vector(shaft.matrix_world.translation))
    state_report[str(frame)] = {
        "lid_angle_degrees": round(math.degrees(lid.rotation_euler.y), 4),
        "expected_angle_degrees": expected,
        "hydraulic_anchor_distance": round((target_pos - base_pos).length, 5),
        "piston_start_error": round(rod_start_error, 6),
        "piston_end_error": round(rod_end_error, 6),
        "housing_alignment_dot": round(housing_alignment, 6),
        "side_rail_clearance": round(side_gap, 5),
        "rear_rail_clearance": round(rear_gap, 5),
    }

checks["open_animation_angles_correct"] = all(
    abs(state_report[str(f)]["lid_angle_degrees"] - expected) < 0.1
    for f, expected in ((1, 0.0), (30, 45.0), (60, 100.0))
)
checks["hydraulic_connected_and_aligned"] = hydraulic_ok
checks["handrails_clear_lid_sweep"] = rail_clearance_ok
checks["ladder_and_shaft_stationary"] = all((v - ladder_locations[0]).length < 1e-6 for v in ladder_locations) and all((v - shaft_locations[0]).length < 1e-6 for v in shaft_locations)

lid.animation_data.action = actions["EscapeHatch_Close"]
close_angles = {}
for frame in (1, 30, 60):
    scene.frame_set(frame)
    close_angles[str(frame)] = round(math.degrees(lid.rotation_euler.y), 4)
checks["close_animation_angles_correct"] = all(
    abs(close_angles[str(f)] - expected) < 0.1
    for f, expected in ((1, 100.0), (30, 45.0), (60, 0.0))
)

scene.frame_set(1)
lid.animation_data.action = actions["EscapeHatch_Open"]
hit, location, normal, face_index = hull.ray_cast(
    Vector((0.0, -1.65, 2.0)), Vector((0.0, 0.0, -1.0)), distance=4.0
)
checks["genuine_hull_opening"] = hit and location.z < 0.8

blend_report = {
    "checks": checks,
    "open_states": state_report,
    "close_angles": close_angles,
    "opening_center_hit_z": round(location.z, 5) if hit else None,
    "mesh_count": len(meshes),
    "hatch_polygon_count": sum(len(meshes[n].data.polygons) for n in REQUIRED if n.startswith("SM_EscapeHatch")),
}

# Independent clean FBX import.
bpy.ops.wm.read_factory_settings(use_empty=True)
try:
    bpy.ops.import_scene.fbx(filepath=FBX)
except AttributeError:
    bpy.ops.wm.fbx_import(filepath=FBX)

fbx_meshes = {o.name: o for o in bpy.context.scene.objects if o.type == "MESH"}
fbx_actions = sorted(a.name for a in bpy.data.actions)
fbx_lid = fbx_meshes.get("SM_EscapeHatch_Lid")
fbx_checks = {
    "fbx_exists": os.path.isfile(FBX),
    "required_objects_roundtrip": REQUIRED.issubset(fbx_meshes),
    "expected_mesh_count": len(fbx_meshes) == 63,
    "source_backups_not_exported": not any("PreUpgrade" in name or "Backup" in name for name in fbx_meshes),
    "lid_pivot_roundtrip": fbx_lid is not None and (fbx_lid.location - Vector((0.73, -1.65, 1.31))).length < 0.02,
    "animation_data_imported": len(fbx_actions) > 0 and fbx_lid is not None and fbx_lid.animation_data is not None,
}

render_names = (
    "Submarine_ThreeQuarter.png",
    "Hatch_Closed.png",
    "Hatch_Partially_Open.png",
    "Hatch_Fully_Open.png",
    "Hatch_Hydraulic_Closeup.png",
    "Hatch_TopDown_Ladder.png",
)
render_dir = r"C:\Users\menon\Downloads\Sub\Final_Prototype"
render_checks = {
    name: os.path.isfile(os.path.join(render_dir, name)) and os.path.getsize(os.path.join(render_dir, name)) > 10000
    for name in render_names
}

all_values = list(checks.values()) + list(fbx_checks.values()) + list(render_checks.values())
report = {
    "blender_version": bpy.app.version_string,
    "blend": blend_report,
    "fbx": {
        "checks": fbx_checks,
        "mesh_count": len(fbx_meshes),
        "action_names": fbx_actions,
        "lid_location": [round(v, 5) for v in fbx_lid.location] if fbx_lid else None,
        "materials": sorted({s.material.name for o in fbx_meshes.values() for s in o.material_slots if s.material}),
    },
    "renders": render_checks,
    "all_checks_passed": all(all_values),
}
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
with open(REPORT, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2)
print("FINAL_PROTOTYPE_VALIDATION_BEGIN")
print(json.dumps(report, indent=2))
print("FINAL_PROTOTYPE_VALIDATION_END")
if not report["all_checks_passed"]:
    raise RuntimeError("One or more final prototype validation checks failed")
