import bpy
import json
import os
from mathutils import Vector


SOURCE = r"C:\Users\menon\Downloads\Sub\Improved\Submarine_Improved.blend"
REPORT = r"C:\UE Projects\Submarine_Prototype\Verification\Hatch_Source_Inspection.json"


def world_bounds(obj):
    points = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    minimum = [min(p[i] for p in points) for i in range(3)]
    maximum = [max(p[i] for p in points) for i in range(3)]
    return {
        "min": [round(v, 5) for v in minimum],
        "max": [round(v, 5) for v in maximum],
        "dimensions": [round(maximum[i] - minimum[i], 5) for i in range(3)],
    }


objects = []
for obj in bpy.context.scene.objects:
    if obj.type != "MESH":
        continue
    objects.append({
        "name": obj.name,
        "collection": [c.name for c in obj.users_collection],
        "location": [round(v, 5) for v in obj.location],
        "rotation": [round(v, 5) for v in obj.rotation_euler],
        "scale": [round(v, 5) for v in obj.scale],
        "bounds": world_bounds(obj),
        "vertices": len(obj.data.vertices),
        "polygons": len(obj.data.polygons),
        "materials": [s.material.name for s in obj.material_slots if s.material],
        "uv_layers": len(obj.data.uv_layers),
        "hidden_viewport": obj.hide_viewport,
        "hidden_render": obj.hide_render,
    })

key_names = [
    "SM_Hull_Main", "SM_Sail", "SM_Sail_Fairing", "SM_Rudder_Upper",
    "SM_Rudder_Lower", "SM_Propeller_Hub", "SM_BowPlane_Port",
    "SM_SternPlane_Port", "SM_SailPlane_Port",
]
report = {
    "blender_version": bpy.app.version_string,
    "source": bpy.data.filepath,
    "scene_unit_scale": bpy.context.scene.unit_settings.scale_length,
    "mesh_count": len(objects),
    "materials": sorted(m.name for m in bpy.data.materials),
    "key_objects": {name: next((o for o in objects if o["name"] == name), None) for name in key_names},
    "all_meshes": objects,
}
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
with open(REPORT, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2)
print("HATCH_SOURCE_INSPECTION_BEGIN")
print(json.dumps({
    "blender_version": report["blender_version"],
    "mesh_count": report["mesh_count"],
    "materials": report["materials"],
    "key_objects": report["key_objects"],
}, indent=2))
print("HATCH_SOURCE_INSPECTION_END")
