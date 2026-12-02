import bpy
import json
import math
import os
from mathutils import Vector


FINAL_BLEND = r"C:\Users\menon\Downloads\Sub\Improved\Hatch_Final\Submarine_With_Hatch.blend"
FULL_FBX = r"C:\Users\menon\Downloads\Sub\Improved\Hatch_Final\Submarine_With_Hatch.fbx"
LID_FBX = r"C:\Users\menon\Downloads\Sub\Improved\Hatch_Final\SM_EscapeHatch_Lid.fbx"
BASE_FBX = r"C:\Users\menon\Downloads\Sub\Improved\Hatch_Final\SM_EscapeHatch_Base.fbx"
REPORT = r"C:\UE Projects\Submarine_Prototype\Verification\Escape_Hatch_Validation.json"

COMPONENTS = {
    "SM_EscapeHatch_Rim",
    "SM_EscapeHatch_Lid",
    "SM_EscapeHatch_Hinge",
    "SM_EscapeHatch_LockingWheel",
    "SM_EscapeHatch_LockingHandles",
    "SM_EscapeHatch_HydraulicSupport",
    "SM_EscapeHatch_AccessShaft",
    "SM_EscapeHatch_Ladder",
}
LID_PARTS = {
    "SM_EscapeHatch_Lid",
    "SM_EscapeHatch_LockingWheel",
    "SM_EscapeHatch_LockingHandles",
}
BASE_PARTS = COMPONENTS - LID_PARTS


def world_bounds(obj):
    points = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    return {
        "min": [min(p[i] for p in points) for i in range(3)],
        "max": [max(p[i] for p in points) for i in range(3)],
    }


def overlap(a, b):
    return all(a["min"][i] <= b["max"][i] and a["max"][i] >= b["min"][i] for i in range(3))


def import_fbx(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try:
        bpy.ops.import_scene.fbx(filepath=path)
    except AttributeError:
        bpy.ops.wm.fbx_import(filepath=path)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    return {
        "path": path,
        "exists": os.path.isfile(path),
        "mesh_count": len(meshes),
        "mesh_names": sorted(o.name for o in meshes),
        "materials": sorted({s.material.name for o in meshes for s in o.material_slots if s.material}),
        "objects": meshes,
    }


# Blend checks are performed before resetting the scene for FBX imports.
scene = bpy.context.scene
blend_meshes = {o.name: o for o in scene.objects if o.type == "MESH"}
lid = blend_meshes.get("SM_EscapeHatch_Lid")
hull = blend_meshes.get("SM_Hull_Main")
sail = blend_meshes.get("SM_Sail")
wheel = blend_meshes.get("SM_EscapeHatch_LockingWheel")
actions = {a.name: a for a in bpy.data.actions}

blend_checks = {
    "blend_exists": os.path.isfile(FINAL_BLEND),
    "all_named_components_present": COMPONENTS.issubset(blend_meshes),
    "submarine_geometry_preserved": all(n in blend_meshes for n in ("SM_Hull_Main", "SM_Sail", "SM_Propeller_Hub", "SM_Rudder_Upper", "SM_Rudder_Lower")),
    "hidden_hull_backup_present": "SM_Hull_Main_PreHatch_Backup" in blend_meshes,
    "open_action_present": "EscapeHatch_Open" in actions,
    "close_action_present": "EscapeHatch_Close" in actions,
    "lid_is_separate_mesh": lid is not None and lid.type == "MESH",
    "wheel_parented_to_lid": wheel is not None and wheel.parent == lid,
    "all_hatch_meshes_have_uvs": all(len(blend_meshes[name].data.uv_layers) > 0 for name in COMPONENTS),
}

lid.animation_data.action = actions["EscapeHatch_Open"]
open_angles = {}
wheel_positions = {}
for frame in (1, 30, 60):
    scene.frame_set(frame)
    open_angles[str(frame)] = round(math.degrees(lid.rotation_euler.y), 3)
    wheel_positions[str(frame)] = [round(v, 5) for v in wheel.matrix_world.translation]
open_motion = (Vector(wheel_positions["60"]) - Vector(wheel_positions["1"])).length
blend_checks["open_animation_angles_correct"] = all(
    abs(open_angles[str(frame)] - expected) < 0.1
    for frame, expected in ((1, 0.0), (30, 45.0), (60, 100.0))
)
blend_checks["lid_children_follow_animation"] = open_motion > 0.2

scene.frame_set(60)
blend_checks["fully_open_lid_clears_sail"] = not overlap(world_bounds(lid), world_bounds(sail))

lid.animation_data.action = actions["EscapeHatch_Close"]
close_angles = {}
for frame in (1, 30, 60):
    scene.frame_set(frame)
    close_angles[str(frame)] = round(math.degrees(lid.rotation_euler.y), 3)
blend_checks["close_animation_angles_correct"] = all(
    abs(close_angles[str(frame)] - expected) < 0.1
    for frame, expected in ((1, 100.0), (30, 45.0), (60, 0.0))
)

scene.frame_set(1)
lid.animation_data.action = actions["EscapeHatch_Open"]
pivot = [round(v, 5) for v in lid.location]
blend_checks["hinge_pivot_correct"] = all(abs(pivot[i] - expected) < 0.01 for i, expected in enumerate((0.73, -1.65, 1.31)))

hit, location, normal, face_index = hull.ray_cast(
    Vector((0.0, -1.65, 2.0)),
    Vector((0.0, 0.0, -1.0)),
    distance=4.0,
)
blend_checks["genuine_hull_opening"] = hit and location.z < 0.8

blend_report = {
    "checks": blend_checks,
    "open_angles_degrees": open_angles,
    "close_angles_degrees": close_angles,
    "lid_hinge_pivot": pivot,
    "wheel_motion_m": round(open_motion, 5),
    "opening_center_ray_hit_z": round(location.z, 5) if hit else None,
    "hull_polygons": len(hull.data.polygons),
    "hatch_polygons": sum(len(blend_meshes[name].data.polygons) for name in COMPONENTS),
}

full = import_fbx(FULL_FBX)
full_names = set(full["mesh_names"])
full_checks = {
    "file_exists": full["exists"],
    "all_hatch_components_present": COMPONENTS.issubset(full_names),
    "submarine_present": all(n in full_names for n in ("SM_Hull_Main", "SM_Sail", "SM_Propeller_Hub")),
    "expected_mesh_count": full["mesh_count"] == 54,
    "backup_not_exported": "SM_Hull_Main_PreHatch_Backup" not in full_names,
}
full.pop("objects")

lid_fbx = import_fbx(LID_FBX)
lid_names = set(lid_fbx["mesh_names"])
lid_obj = next((o for o in lid_fbx["objects"] if o.name == "SM_EscapeHatch_Lid"), None)
lid_checks = {
    "file_exists": lid_fbx["exists"],
    "contains_only_movable_parts": lid_names == LID_PARTS,
    "expected_mesh_count": lid_fbx["mesh_count"] == 3,
    "lid_pivot_roundtrip": lid_obj is not None and (lid_obj.location - Vector((0.73, -1.65, 1.31))).length < 0.02,
}
lid_fbx["lid_location_after_roundtrip"] = [round(v, 5) for v in lid_obj.location] if lid_obj else None
lid_fbx.pop("objects")

base = import_fbx(BASE_FBX)
base_names = set(base["mesh_names"])
base_checks = {
    "file_exists": base["exists"],
    "contains_only_stationary_parts": base_names == BASE_PARTS,
    "expected_mesh_count": base["mesh_count"] == 5,
}
base.pop("objects")

render_paths = [
    r"C:\Users\menon\Downloads\Sub\Improved\Hatch_Final\Hatch_Closed.png",
    r"C:\Users\menon\Downloads\Sub\Improved\Hatch_Final\Hatch_Partially_Open.png",
    r"C:\Users\menon\Downloads\Sub\Improved\Hatch_Final\Hatch_Fully_Open.png",
    r"C:\Users\menon\Downloads\Sub\Improved\Hatch_Final\Hatch_Ladder_Closeup.png",
    r"C:\Users\menon\Downloads\Sub\Improved\Hatch_Final\Submarine_With_Hatch_Perspective.png",
]
render_checks = {os.path.basename(p): os.path.isfile(p) and os.path.getsize(p) > 10000 for p in render_paths}

all_checks = list(blend_checks.values()) + list(full_checks.values()) + list(lid_checks.values()) + list(base_checks.values()) + list(render_checks.values())
report = {
    "blender_version": bpy.app.version_string,
    "blend": blend_report,
    "full_fbx": {"report": full, "checks": full_checks},
    "lid_fbx": {"report": lid_fbx, "checks": lid_checks},
    "base_fbx": {"report": base, "checks": base_checks},
    "renders": render_checks,
    "all_checks_passed": all(all_checks),
}
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
with open(REPORT, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2)
print("ESCAPE_HATCH_VALIDATION_BEGIN")
print(json.dumps(report, indent=2))
print("ESCAPE_HATCH_VALIDATION_END")
if not report["all_checks_passed"]:
    raise RuntimeError("One or more escape hatch validation checks failed")
