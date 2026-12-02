import bpy
import json
from mathutils import Vector

scene = bpy.context.scene
depsgraph = bpy.context.evaluated_depsgraph_get()
names = (
    "SM_EscapeHatch_HydraulicCylinder",
    "SM_EscapeHatch_HydraulicRod",
    "SM_EscapeHatch_ProtectiveHandrails",
    "SM_EscapeHatch_Lid",
)
report = {}
for frame in (1, 30, 60):
    scene.frame_set(frame)
    depsgraph.update()
    lid_anchor = bpy.data.objects["RIG_EscapeHatch_Hydraulic_LidAnchor"].evaluated_get(depsgraph)
    base_anchor = bpy.data.objects["RIG_EscapeHatch_Hydraulic_BaseAnchor"].evaluated_get(depsgraph)
    frame_data = {
        "base_anchor": [round(v, 5) for v in base_anchor.matrix_world.translation],
        "lid_anchor": [round(v, 5) for v in lid_anchor.matrix_world.translation],
        "anchor_distance": round((lid_anchor.matrix_world.translation - base_anchor.matrix_world.translation).length, 5),
    }
    for name in names:
        obj = bpy.data.objects[name].evaluated_get(depsgraph)
        points = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
        frame_data[name] = {
            "origin": [round(v, 5) for v in obj.matrix_world.translation],
            "bounds_min": [round(min(p[i] for p in points), 5) for i in range(3)],
            "bounds_max": [round(max(p[i] for p in points), 5) for i in range(3)],
        }
    report[str(frame)] = frame_data
print("FINAL_HYDRAULIC_INSPECTION=" + json.dumps(report, indent=2))
