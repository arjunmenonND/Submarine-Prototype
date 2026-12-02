import bpy
import json
import math
import os
import sys
from mathutils import Vector


TOOLS_DIR = r"C:\UE Projects\Submarine_Prototype\Tools\blender"
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
import build_escape_hatch as base


SOURCE = r"C:\Users\menon\Downloads\Sub\Final_Prototype\Submarine_Final_Prototype.blend"
OUTPUT_DIR = r"C:\Users\menon\Downloads\Sub\Final_Prototype\Handrail_Corrected"
OUTPUT_BLEND = os.path.join(OUTPUT_DIR, "Submarine_Final_Prototype_HandrailCorrected.blend")
OUTPUT_FBX = os.path.join(OUTPUT_DIR, "Submarine_Final_Prototype_HandrailCorrected.fbx")
REFERENCE_RENDER = os.path.join(OUTPUT_DIR, "Hatch_Handrail_ReferenceAngle.png")
TOP_RENDER = os.path.join(OUTPUT_DIR, "Hatch_Handrail_TopDown.png")
NOTES = os.path.join(OUTPUT_DIR, "Handrail_Correction_Notes.md")
REPORT = r"C:\UE Projects\Submarine_Prototype\Verification\Handrail_Correction_Build_Report.json"

HATCH_Y = -1.65
RAIL_X = 1.55
RAIL_Y_AFT = -2.46
RAIL_Y_FORWARD = -0.84
DECK_Z = 1.14


def ensure_collection(name):
    scene = bpy.context.scene
    result = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if result.name not in scene.collection.children:
        scene.collection.children.link(result)
    return result


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def create_rounded_u_rail(mat, target_collection):
    curve_data = bpy.data.curves.new("Corrected_Handrail_U_Curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.resolution_u = 16
    curve_data.bevel_depth = 0.038
    curve_data.bevel_resolution = 4
    curve_data.resolution_u = 16
    spline = curve_data.splines.new("BEZIER")
    spline.bezier_points.add(3)
    coordinates = (
        (RAIL_X, RAIL_Y_AFT, DECK_Z + 0.05),
        (RAIL_X, RAIL_Y_AFT, 2.05),
        (RAIL_X, RAIL_Y_FORWARD, 2.05),
        (RAIL_X, RAIL_Y_FORWARD, DECK_Z + 0.05),
    )
    for point, coordinate in zip(spline.bezier_points, coordinates):
        point.co = coordinate
        point.handle_left_type = "AUTO"
        point.handle_right_type = "AUTO"
    curve_obj = bpy.data.objects.new("Corrected_Handrail_UpperWithSupports", curve_data)
    target_collection.objects.link(curve_obj)
    curve_obj.data.materials.append(mat)
    base.set_active(curve_obj)
    bpy.ops.object.convert(target="MESH")
    curve_obj = bpy.context.object
    curve_obj.name = "Corrected_Handrail_UpperWithSupports"
    base.smooth(curve_obj)
    base.smart_uv(curve_obj)
    return curve_obj


def create_corrected_handrail(mat, target_collection):
    parts = [create_rounded_u_rail(mat, target_collection)]
    parts.append(base.cylinder_between(
        "Corrected_Handrail_Lower",
        (RAIL_X, RAIL_Y_AFT, 1.63),
        (RAIL_X, RAIL_Y_FORWARD, 1.63),
        0.038,
        mat,
        target_collection,
        18,
    ))
    for y in (RAIL_Y_AFT, RAIL_Y_FORWARD):
        parts.append(base.add_cylinder(
            "Corrected_Handrail_MountPlate",
            0.135,
            0.035,
            (RAIL_X, y, DECK_Z + 0.025),
            mat,
            target_collection,
            24,
        ))
        for index in range(4):
            angle = 2.0 * math.pi * index / 4
            parts.append(base.add_cylinder(
                "Corrected_Handrail_MountBolt",
                0.016,
                0.025,
                (
                    RAIL_X + 0.092 * math.cos(angle),
                    y + 0.092 * math.sin(angle),
                    DECK_Z + 0.055,
                ),
                mat,
                target_collection,
                10,
            ))
    rail = base.join_objects(parts, "SM_EscapeHatch_ProtectiveHandrails")
    base.smooth(rail)
    base.smart_uv(rail)
    return rail


def setup_render(target_collection):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1100
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    if scene.world.use_nodes:
        background = scene.world.node_tree.nodes.get("Background")
        if background:
            background.inputs["Color"].default_value = (0.018, 0.026, 0.038, 1.0)
            background.inputs["Strength"].default_value = 0.42

    bpy.ops.object.camera_add(location=(3.6, -5.4, 3.35))
    camera = bpy.context.object
    camera.name = "Handrail_Correction_Camera"
    camera.data.lens = 52
    base.link_only(camera, target_collection)
    scene.camera = camera
    for index, (position, energy, size) in enumerate((
        ((4.0, -2.5, 6.0), 1250, 4.0),
        ((-3.5, -1.0, 4.5), 850, 3.5),
        ((0.0, 4.0, 5.0), 700, 3.0),
    )):
        bpy.ops.object.light_add(type="AREA", location=position)
        light = bpy.context.object
        light.name = f"Handrail_Correction_Light_{index+1}"
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
        look_at(light, (0.0, HATCH_Y, 1.2))
        base.link_only(light, target_collection)
    return camera


def render(camera, path, location, target, lens):
    scene = bpy.context.scene
    scene.frame_set(60)
    camera.location = location
    camera.data.lens = lens
    look_at(camera, target)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def export_fbx(objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.hide_set(False)
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.fbx(
        filepath=OUTPUT_FBX,
        use_selection=True,
        object_types={"MESH", "EMPTY"},
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z",
        axis_up="Y",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_actions=True,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
    )


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    scene = bpy.context.scene
    scene.frame_set(60)
    lid = bpy.data.objects.get("SM_EscapeHatch_Lid")
    old_rail = bpy.data.objects.get("SM_EscapeHatch_ProtectiveHandrails")
    if not lid or not old_rail:
        raise RuntimeError("Expected existing lid and protective handrail were not found")

    backup = ensure_collection("HANDRAIL_CORRECTION_BACKUP")
    corrected = ensure_collection("HANDRAIL_CORRECTED")
    validation = ensure_collection("HANDRAIL_CORRECTION_VALIDATION")
    old_rail.name = "SM_EscapeHatch_ProtectiveHandrails_Rectangular_PreCorrection"
    base.link_only(old_rail, backup)
    old_rail.hide_viewport = True
    old_rail.hide_render = True
    backup.hide_viewport = True
    backup.hide_render = True

    rail_material = bpy.data.materials.get("MAT_Final_Stainless_Handrail")
    if not rail_material:
        raise RuntimeError("Existing stainless handrail material is missing")
    rail = create_corrected_handrail(rail_material, corrected)

    camera = setup_render(validation)
    render(
        camera,
        REFERENCE_RENDER,
        (3.55, -5.45, 3.25),
        (0.15, -1.15, 1.20),
        50,
    )
    render(
        camera,
        TOP_RENDER,
        (0.0, HATCH_Y, 7.20),
        (0.0, HATCH_Y, 1.15),
        48,
    )

    export_objects = []
    for name in ("IMPROVED_EXTERIOR", "ESCAPE_HATCH", "FINAL_HATCH_UPGRADE", "HANDRAIL_CORRECTED"):
        source_collection = bpy.data.collections.get(name)
        if source_collection:
            export_objects.extend(
                obj for obj in source_collection.objects
                if obj.type in {"MESH", "EMPTY"} and not obj.hide_render
            )
    validation.hide_viewport = True
    validation.hide_render = True
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=OUTPUT_BLEND, check_existing=False)
    export_fbx(export_objects)

    notes = f"""# Protective Handrail Placement Correction

- Source: `{SOURCE}`
- Corrected output: `{OUTPUT_BLEND}`
- The former rectangular enclosure is preserved only in the hidden `HANDRAIL_CORRECTION_BACKUP` collection and is excluded from export.
- The active rail is located entirely on the hatch lid opening side at local X approximately {RAIL_X:.2f} m.
- It is positioned relative to the hinge and the lid's +X opening direction, not relative to the camera.
- The forward and opposite sides of the circular opening remain unobstructed.
- The rail uses a rounded upper U-tube, a second horizontal lower tube, two vertical supports, two deck mounting plates, and eight mounting fasteners.
- Existing hatch, hinge, hydraulic mechanism, locking components, shaft, ladder, submarine geometry, materials, and animations were not changed.
- No Unreal Engine files were modified.
"""
    with open(NOTES, "w", encoding="utf-8") as handle:
        handle.write(notes)

    scene.frame_set(60)
    lid_points = [lid.matrix_world @ Vector(corner) for corner in lid.bound_box]
    rail_points = [rail.matrix_world @ Vector(corner) for corner in rail.bound_box]
    lid_max_x = max(p.x for p in lid_points)
    rail_min_x = min(p.x for p in rail_points)
    report = {
        "blender_version": bpy.app.version_string,
        "source": SOURCE,
        "source_overwritten": False,
        "output_blend": OUTPUT_BLEND,
        "output_fbx": OUTPUT_FBX,
        "reference_render": REFERENCE_RENDER,
        "top_down_render": TOP_RENDER,
        "old_rectangular_rail_archived": True,
        "new_rail_name": rail.name,
        "new_rail_bounds": {
            "min": [round(min(p[i] for p in rail_points), 5) for i in range(3)],
            "max": [round(max(p[i] for p in rail_points), 5) for i in range(3)],
        },
        "fully_open_lid_max_x": round(lid_max_x, 5),
        "new_rail_min_x": round(rail_min_x, 5),
        "lid_to_rail_x_clearance": round(rail_min_x - lid_max_x, 5),
        "export_node_count": len(export_objects),
    }
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
    print("HANDRAIL_CORRECTION_BUILD_REPORT_BEGIN")
    print(json.dumps(report, indent=2))
    print("HANDRAIL_CORRECTION_BUILD_REPORT_END")


if __name__ == "__main__":
    main()
