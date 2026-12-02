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


SOURCE = r"C:\Users\menon\Downloads\Sub\Final_Prototype\Handrail_Corrected\Submarine_Final_Prototype_HandrailCorrected.blend"
OUTPUT_DIR = r"C:\Users\menon\Downloads\Sub\Final_Prototype\NoRailing"
OUTPUT_BLEND = os.path.join(OUTPUT_DIR, "Submarine_Final_Prototype_NoRailing.blend")
OUTPUT_FBX = os.path.join(OUTPUT_DIR, "Submarine_Final_Prototype_NoRailing.fbx")
RENDER_SUBMARINE = os.path.join(OUTPUT_DIR, "Submarine_NoRailing_ThreeQuarter.png")
RENDER_OPEN = os.path.join(OUTPUT_DIR, "EscapeHatch_NoRailing_Open.png")
RENDER_CLOSED = os.path.join(OUTPUT_DIR, "EscapeHatch_NoRailing_Closed.png")
REPORT = r"C:\UE Projects\Submarine_Prototype\Verification\NoRailing_Build_Report.json"


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def create_collection(name):
    result = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(result)
    return result


def remove_railing_only_content():
    removed = []
    exact_names = {
        "SM_EscapeHatch_ProtectiveHandrails",
        "SM_EscapeHatch_ProtectiveHandrails_Rectangular_PreCorrection",
    }
    for obj in list(bpy.data.objects):
        if obj.name in exact_names or obj.name.startswith("Corrected_Handrail_"):
            removed.append(obj.name)
            bpy.data.objects.remove(obj, do_unlink=True)

    railing_collections = (
        "HANDRAIL_CORRECTED",
        "HANDRAIL_CORRECTION_BACKUP",
        "HANDRAIL_CORRECTION_VALIDATION",
    )
    for name in railing_collections:
        collection = bpy.data.collections.get(name)
        if not collection:
            continue
        for obj in list(collection.objects):
            if obj.name not in removed:
                removed.append(obj.name)
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(collection)

    material = bpy.data.materials.get("MAT_Final_Stainless_Handrail")
    if material and material.users == 0:
        bpy.data.materials.remove(material)
    return removed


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

    bpy.ops.object.camera_add(location=(6.8, -10.0, 5.5))
    camera = bpy.context.object
    camera.name = "NoRailing_Validation_Camera"
    camera.data.lens = 52
    base.link_only(camera, target_collection)
    scene.camera = camera

    lights = (
        ((4.0, -2.0, 6.0), 1250, 4.2),
        ((-4.0, -1.0, 4.0), 900, 3.6),
        ((0.0, 4.5, 5.0), 750, 3.0),
    )
    for index, (position, energy, size) in enumerate(lights):
        bpy.ops.object.light_add(type="AREA", location=position)
        light = bpy.context.object
        light.name = f"NoRailing_Validation_Light_{index+1}"
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
        look_at(light, (0.0, -1.0, 0.9))
        base.link_only(light, target_collection)
    return camera


def render(camera, frame, path, location, target, lens):
    scene = bpy.context.scene
    scene.frame_set(frame)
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
    removed = remove_railing_only_content()
    if bpy.data.objects.get("SM_EscapeHatch_ProtectiveHandrails"):
        raise RuntimeError("Active handrail object remains after removal")

    required = (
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
    )
    if not all(bpy.data.objects.get(name) for name in required):
        raise RuntimeError("A protected submarine or hatch component is missing")

    validation = create_collection("NO_RAILING_VALIDATION")
    camera = setup_render(validation)
    render(
        camera,
        1,
        RENDER_SUBMARINE,
        (8.6, -10.8, 6.6),
        (0.0, -0.2, 0.65),
        52,
    )
    render(
        camera,
        60,
        RENDER_OPEN,
        (3.55, -5.25, 3.35),
        (0.1, -1.20, 1.30),
        52,
    )
    render(
        camera,
        1,
        RENDER_CLOSED,
        (3.55, -5.25, 3.35),
        (0.0, -1.45, 1.25),
        52,
    )

    export_objects = []
    for name in ("IMPROVED_EXTERIOR", "ESCAPE_HATCH", "FINAL_HATCH_UPGRADE"):
        collection = bpy.data.collections.get(name)
        if collection:
            export_objects.extend(
                obj for obj in collection.objects
                if obj.type in {"MESH", "EMPTY"}
                and not obj.hide_render
                and "Handrail" not in obj.name
            )

    validation.hide_viewport = True
    validation.hide_render = True
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=OUTPUT_BLEND, check_existing=False)
    export_fbx(export_objects)

    report = {
        "blender_version": bpy.app.version_string,
        "source": SOURCE,
        "source_overwritten": False,
        "output_blend": OUTPUT_BLEND,
        "output_fbx": OUTPUT_FBX,
        "removed_railing_only_objects": removed,
        "remaining_handrail_objects": [obj.name for obj in bpy.data.objects if "Handrail" in obj.name],
        "protected_components_present": list(required),
        "open_action_present": "EscapeHatch_Open" in bpy.data.actions,
        "close_action_present": "EscapeHatch_Close" in bpy.data.actions,
        "lid_pivot": [round(v, 5) for v in bpy.data.objects["SM_EscapeHatch_Lid"].location],
        "export_node_count": len(export_objects),
        "screenshots": [RENDER_SUBMARINE, RENDER_OPEN, RENDER_CLOSED],
    }
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
    print("NO_RAILING_BUILD_REPORT_BEGIN")
    print(json.dumps(report, indent=2))
    print("NO_RAILING_BUILD_REPORT_END")


if __name__ == "__main__":
    main()
