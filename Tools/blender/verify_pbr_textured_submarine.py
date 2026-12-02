import bpy
import json
import os
from mathutils import Vector


BLEND = r"C:\Users\menon\Downloads\Sub\Final_Prototype\PBR_Textured\Submarine_Final_Prototype_PBR.blend"
FBX = r"C:\Users\menon\Downloads\Sub\Final_Prototype\PBR_Textured\Submarine_Final_Prototype_PBR.fbx"
OUTPUT_DIR = r"C:\Users\menon\Downloads\Sub\Final_Prototype\PBR_Textured"
TEXTURE_DIR = os.path.join(OUTPUT_DIR, "Textures")
REPORT = r"C:\UE Projects\Submarine_Prototype\Verification\PBR_Textured_Validation.json"

TEXTURES = {
    "Hull_BaseColor_2K.png": (2048, 2048, "sRGB"),
    "Hull_Roughness_2K.png": (2048, 2048, "Non-Color"),
    "Hull_Metallic_2K.png": (2048, 2048, "Non-Color"),
    "Hull_Normal_2K.png": (2048, 2048, "Non-Color"),
    "Hatch_BaseColor_1K.png": (1024, 1024, "sRGB"),
    "Hatch_Roughness_1K.png": (1024, 1024, "Non-Color"),
    "Hatch_Metallic_1K.png": (1024, 1024, "Non-Color"),
    "Hatch_Normal_1K.png": (1024, 1024, "Non-Color"),
    "Hardware_BaseColor_1K.png": (1024, 1024, "sRGB"),
    "Hardware_Roughness_1K.png": (1024, 1024, "Non-Color"),
    "Hardware_Metallic_1K.png": (1024, 1024, "Non-Color"),
    "Hardware_Normal_1K.png": (1024, 1024, "Non-Color"),
    "Propeller_BaseColor_1K.png": (1024, 1024, "sRGB"),
    "Propeller_Roughness_1K.png": (1024, 1024, "Non-Color"),
    "Propeller_Metallic_1K.png": (1024, 1024, "Non-Color"),
    "Propeller_Normal_1K.png": (1024, 1024, "Non-Color"),
}
MATERIALS = {
    "M_PBR_Hull_2K",
    "M_PBR_Hatch_1K",
    "M_PBR_Hardware_1K",
    "M_PBR_Propeller_1K",
}


def image_by_basename(filename):
    for image in bpy.data.images:
        if os.path.basename(bpy.path.abspath(image.filepath)) == filename:
            return image
    return None


texture_report = {}
texture_checks = []
for filename, (width, height, expected_space) in TEXTURES.items():
    path = os.path.join(TEXTURE_DIR, filename)
    image = image_by_basename(filename)
    exists = os.path.isfile(path) and os.path.getsize(path) > 1000
    dimensions_ok = image is not None and tuple(image.size) == (width, height)
    normalized_relative = image.filepath.replace("\\", "/") if image else ""
    path_ok = image is not None and normalized_relative.startswith("//Textures/") and os.path.isfile(bpy.path.abspath(image.filepath))
    colorspace = image.colorspace_settings.name if image else None
    colorspace_ok = colorspace == expected_space
    texture_report[filename] = {
        "exists": exists,
        "dimensions": list(image.size) if image else None,
        "expected_dimensions": [width, height],
        "relative_path": image.filepath if image else None,
        "path_resolves": path_ok,
        "colorspace": colorspace,
        "expected_colorspace": expected_space,
    }
    texture_checks.extend((exists, dimensions_ok, path_ok, colorspace_ok))

material_report = {}
material_checks = []
for name in MATERIALS:
    material = bpy.data.materials.get(name)
    image_nodes = [node for node in material.node_tree.nodes if node.type == "TEX_IMAGE"] if material else []
    normal_nodes = [node for node in material.node_tree.nodes if node.type == "NORMAL_MAP"] if material else []
    node_names = {node.name for node in image_nodes}
    check = material is not None and len(image_nodes) == 4 and len(normal_nodes) == 1 and {
        "TEX_BaseColor", "TEX_Roughness", "TEX_Metallic", "TEX_Normal"
    }.issubset(node_names)
    material_report[name] = {
        "present": material is not None,
        "image_nodes": sorted(node_names),
        "normal_node_count": len(normal_nodes),
        "check_passed": check,
    }
    material_checks.append(check)

meshes = {obj.name: obj for obj in bpy.context.scene.objects if obj.type == "MESH"}
assignment_expectations = {
    "SM_Hull_Main": "M_PBR_Hull_2K",
    "SM_Sail": "M_PBR_Hull_2K",
    "SM_EscapeHatch_Lid": "M_PBR_Hatch_1K",
    "SM_EscapeHatch_Rim": "M_PBR_Hatch_1K",
    "SM_EscapeHatch_Hinge": "M_PBR_Hardware_1K",
    "SM_EscapeHatch_LockingWheel": "M_PBR_Hardware_1K",
    "SM_Mast_Periscopic": "M_PBR_Hardware_1K",
    "SM_Propeller_Hub": "M_PBR_Propeller_1K",
    "SM_Propeller_Blade_01": "M_PBR_Propeller_1K",
}
assignment_report = {}
assignment_checks = []
for object_name, expected_material in assignment_expectations.items():
    obj = meshes.get(object_name)
    assigned = [slot.material.name for slot in obj.material_slots if slot.material] if obj else []
    passed = assigned == [expected_material]
    assignment_report[object_name] = {"assigned": assigned, "expected": expected_material, "passed": passed}
    assignment_checks.append(passed)

lid = meshes.get("SM_EscapeHatch_Lid")
blend_checks = {
    "blend_exists": os.path.isfile(BLEND),
    "four_pbr_materials_present": MATERIALS.issubset({material.name for material in bpy.data.materials}),
    "all_visible_export_meshes_have_uvs": all(
        len(obj.data.uv_layers) > 0
        for obj in meshes.values()
        if not obj.hide_render and not any("BACKUP" in collection.name for collection in obj.users_collection)
    ),
    "no_railing_recreated": not any("Handrail" in obj.name for obj in bpy.data.objects),
    "lid_separate": lid is not None and lid.type == "MESH",
    "lid_pivot_preserved": lid is not None and (lid.location - Vector((0.73, -1.65, 1.31))).length < 0.01,
    "open_action_preserved": "EscapeHatch_Open" in bpy.data.actions,
    "close_action_preserved": "EscapeHatch_Close" in bpy.data.actions,
}

render_checks = {
    filename: os.path.isfile(os.path.join(OUTPUT_DIR, filename)) and os.path.getsize(os.path.join(OUTPUT_DIR, filename)) > 10000
    for filename in (
        "Submarine_PBR_Complete.png",
        "EscapeHatch_PBR_Closeup.png",
        "EscapeHatch_PBR_Open.png",
        "EscapeHatch_PBR_Closed.png",
    )
}

with open(FBX, "rb") as handle:
    fbx_bytes = handle.read()
fbx_texture_reference_report = {
    filename: filename.encode("utf-8") in fbx_bytes for filename in TEXTURES
}

bpy.ops.wm.read_factory_settings(use_empty=True)
try:
    bpy.ops.import_scene.fbx(filepath=FBX)
except AttributeError:
    bpy.ops.wm.fbx_import(filepath=FBX)

fbx_meshes = {obj.name: obj for obj in bpy.context.scene.objects if obj.type == "MESH"}
fbx_materials = {material.name: material for material in bpy.data.materials}
fbx_assignment_report = {}
fbx_assignment_checks = []
for object_name, expected_material in assignment_expectations.items():
    obj = fbx_meshes.get(object_name)
    assigned = [slot.material.name for slot in obj.material_slots if slot.material] if obj else []
    passed = expected_material in assigned
    fbx_assignment_report[object_name] = {"assigned": assigned, "expected": expected_material, "passed": passed}
    fbx_assignment_checks.append(passed)

fbx_actions = sorted(action.name for action in bpy.data.actions)
fbx_lid = fbx_meshes.get("SM_EscapeHatch_Lid")
fbx_checks = {
    "fbx_exists": os.path.isfile(FBX),
    "expected_mesh_count": len(fbx_meshes) == 62,
    "four_material_slots_roundtrip": MATERIALS.issubset(fbx_materials),
    "lid_pivot_roundtrip": fbx_lid is not None and (fbx_lid.location - Vector((0.73, -1.65, 1.31))).length < 0.02,
    "open_close_animations_roundtrip": len(fbx_actions) >= 2,
    "no_railing_roundtrip": not any("Handrail" in name for name in fbx_meshes),
}

all_checks = (
    texture_checks
    + material_checks
    + assignment_checks
    + list(blend_checks.values())
    + list(render_checks.values())
    + fbx_assignment_checks
    + list(fbx_checks.values())
)
report = {
    "blender_version": bpy.app.version_string,
    "textures": texture_report,
    "materials": material_report,
    "blend_assignments": assignment_report,
    "blend_checks": blend_checks,
    "renders": render_checks,
    "fbx": {
        "checks": fbx_checks,
        "mesh_count": len(fbx_meshes),
        "material_names": sorted(fbx_materials),
        "assignments": fbx_assignment_report,
        "actions": fbx_actions,
        "binary_texture_references": fbx_texture_reference_report,
        "all_texture_filenames_referenced": all(fbx_texture_reference_report.values()),
    },
    "all_checks_passed": all(all_checks),
}
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
with open(REPORT, "w", encoding="utf-8") as handle:
    json.dump(report, handle, indent=2)
print("PBR_TEXTURED_VALIDATION_BEGIN")
print(json.dumps(report, indent=2))
print("PBR_TEXTURED_VALIDATION_END")
if not report["all_checks_passed"]:
    raise RuntimeError("One or more PBR textured validation checks failed")
