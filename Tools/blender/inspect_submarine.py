import bpy
import json
from mathutils import Vector


def vec(v):
    return [round(float(x), 6) for x in v]


scene = bpy.context.scene
objects = []

for obj in scene.objects:
    world_corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    world_min = [min(c[i] for c in world_corners) for i in range(3)]
    world_max = [max(c[i] for c in world_corners) for i in range(3)]
    item = {
        "name": obj.name,
        "type": obj.type,
        "location": vec(obj.location),
        "rotation_euler": vec(obj.rotation_euler),
        "scale": vec(obj.scale),
        "dimensions": vec(obj.dimensions),
        "world_bounds_min": vec(world_min),
        "world_bounds_max": vec(world_max),
        "parent": obj.parent.name if obj.parent else None,
        "materials": [slot.material.name if slot.material else None for slot in obj.material_slots],
    }
    if obj.type == "MESH":
        item.update(
            vertices=len(obj.data.vertices),
            edges=len(obj.data.edges),
            polygons=len(obj.data.polygons),
            modifiers=[{"name": m.name, "type": m.type} for m in obj.modifiers],
        )
    objects.append(item)

materials = []
for mat in bpy.data.materials:
    materials.append(
        {
            "name": mat.name,
            "use_nodes": bool(mat.use_nodes),
            "diffuse_color": vec(mat.diffuse_color),
            "roughness": round(float(mat.roughness), 6),
            "metallic": round(float(mat.metallic), 6),
        }
    )

payload = {
    "blender_version": bpy.app.version_string,
    "scene": scene.name,
    "unit_system": scene.unit_settings.system,
    "unit_scale": scene.unit_settings.scale_length,
    "objects": objects,
    "materials": materials,
}

print("SUBMARINE_INSPECTION_JSON_BEGIN")
print(json.dumps(payload, indent=2))
print("SUBMARINE_INSPECTION_JSON_END")
