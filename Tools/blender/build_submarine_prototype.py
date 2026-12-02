import bpy
import json
import math
import os
from mathutils import Vector


SOURCE_BLEND = r"C:\Users\menon\Downloads\Sub\Submarine.blend"
OUTPUT_BLEND = r"C:\Users\menon\Downloads\Sub\Submarine_Prototype.blend"
OUTPUT_FBX = r"C:\Users\menon\Downloads\Sub\Submarine_Prototype.fbx"
REPORT_JSON = r"C:\UE Projects\Submarine_Prototype\Verification\Submarine_Prototype_build_report.json"
PREVIEW_PNG = r"C:\UE Projects\Submarine_Prototype\Verification\Submarine_Prototype_preview.png"


def clear_selection():
    for obj in bpy.context.selected_objects:
        obj.select_set(False)


def activate(obj):
    clear_selection()
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def move_to_collection(obj, collection):
    for current in list(obj.users_collection):
        current.objects.unlink(obj)
    collection.objects.link(obj)


def make_material(name, base_color, metallic, roughness, noise_scale, roughness_variation, bump_strength):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*base_color, 1.0)
    mat.metallic = metallic
    mat.roughness = roughness

    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (520, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (240, 0)
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness

    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-520, -40)
    noise.inputs["Scale"].default_value = noise_scale
    noise.inputs["Detail"].default_value = 3.0
    noise.inputs["Roughness"].default_value = 0.62

    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (-250, 100)
    lo = max(0.0, roughness - roughness_variation)
    hi = min(1.0, roughness + roughness_variation)
    ramp.color_ramp.elements[0].color = (lo, lo, lo, 1.0)
    ramp.color_ramp.elements[1].color = (hi, hi, hi, 1.0)

    bump = nodes.new("ShaderNodeBump")
    bump.location = (-30, -170)
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.035

    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Roughness"])
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
    return mat


def assign_material(obj, material):
    obj.data.materials.clear()
    obj.data.materials.append(material)


def smooth_mesh(obj):
    for polygon in obj.data.polygons:
        polygon.use_smooth = True


def create_rounded_cube(name, location, dimensions, bevel_width, material, collection):
    bpy.ops.mesh.primitive_cube_add(location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    activate(obj)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    bevel = obj.modifiers.new("Rounded_Sail_Bevel", "BEVEL")
    bevel.width = bevel_width
    bevel.segments = 8
    bevel.limit_method = "ANGLE"
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    smooth_mesh(obj)
    assign_material(obj, material)
    move_to_collection(obj, collection)
    return obj


def create_tapered_rounded_sail(name, location, material, collection):
    bottom_x = 0.66
    bottom_y = 1.16
    top_x = 0.54
    top_y = 0.98
    half_height = 0.68
    vertices = [
        (-bottom_x, -bottom_y, -half_height),
        (bottom_x, -bottom_y, -half_height),
        (bottom_x, bottom_y, -half_height),
        (-bottom_x, bottom_y, -half_height),
        (-top_x, -top_y, half_height),
        (top_x, -top_y, half_height),
        (top_x, top_y, half_height),
        (-top_x, top_y, half_height),
    ]
    faces = [
        (0, 1, 2, 3),
        (4, 7, 6, 5),
        (0, 4, 5, 1),
        (1, 5, 6, 2),
        (2, 6, 7, 3),
        (4, 0, 3, 7),
    ]
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.location = location
    activate(obj)
    bevel = obj.modifiers.new("Rounded_Tapered_Sail_Bevel", "BEVEL")
    bevel.width = 0.22
    bevel.segments = 10
    bevel.limit_method = "ANGLE"
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    smooth_mesh(obj)
    assign_material(obj, material)
    return obj


def create_scaled_uv_sphere(name, location, dimensions, material, collection):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    activate(obj)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    smooth_mesh(obj)
    assign_material(obj, material)
    move_to_collection(obj, collection)
    return obj


def create_cylinder(name, location, radius, depth, material, collection, rotation=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=radius, depth=depth, location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    smooth_mesh(obj)
    assign_material(obj, material)
    move_to_collection(obj, collection)
    return obj


def create_cone(name, location, radius1, radius2, depth, material, collection):
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=radius1, radius2=radius2, depth=depth, location=location)
    obj = bpy.context.object
    obj.name = name
    smooth_mesh(obj)
    assign_material(obj, material)
    move_to_collection(obj, collection)
    return obj


def point_camera(camera, target):
    direction = Vector(target) - camera.location
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def create_preview(preview_path):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 700
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = preview_path
    scene.render.film_transparent = False
    scene.world.color = (0.008, 0.015, 0.024)

    camera_data = bpy.data.cameras.new("Prototype_Verification_Camera")
    camera = bpy.data.objects.new("Prototype_Verification_Camera", camera_data)
    scene.collection.objects.link(camera)
    camera.location = (11.8, -15.2, 7.2)
    camera.data.lens = 55
    point_camera(camera, (0.0, -0.4, 0.75))
    scene.camera = camera

    key_data = bpy.data.lights.new("Prototype_Key", "AREA")
    key_data.energy = 1500
    key_data.shape = "DISK"
    key_data.size = 7.0
    key = bpy.data.objects.new("Prototype_Key", key_data)
    scene.collection.objects.link(key)
    key.location = (5.5, -3.0, 8.0)
    point_camera(key, (0.0, 0.0, 0.8))

    fill_data = bpy.data.lights.new("Prototype_Fill", "AREA")
    fill_data.energy = 850
    fill_data.size = 6.0
    fill = bpy.data.objects.new("Prototype_Fill", fill_data)
    scene.collection.objects.link(fill)
    fill.location = (-5.0, 2.0, 4.5)
    point_camera(fill, (0.0, 0.0, 1.0))

    rim_data = bpy.data.lights.new("Prototype_Rim", "AREA")
    rim_data.energy = 1100
    rim_data.size = 4.0
    rim = bpy.data.objects.new("Prototype_Rim", rim_data)
    scene.collection.objects.link(rim)
    rim.location = (1.5, 7.0, 5.0)
    point_camera(rim, (0.0, 1.0, 1.2))

    bpy.ops.render.render(write_still=True)

    for obj in (camera, key, fill, rim):
        bpy.data.objects.remove(obj, do_unlink=True)


def export_fbx(filepath, export_objects):
    clear_selection()
    for obj in export_objects:
        obj.hide_set(False)
        obj.select_set(True)
    bpy.context.view_layer.objects.active = export_objects[0]
    bpy.ops.export_scene.fbx(
        filepath=filepath,
        use_selection=True,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        object_types={"MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        axis_forward="-Z",
        axis_up="Y",
        path_mode="AUTO",
        bake_anim=False,
    )


def world_bounds(obj):
    corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    return {
        "min": [round(min(c[i] for c in corners), 5) for i in range(3)],
        "max": [round(max(c[i] for c in corners), 5) for i in range(3)],
    }


def main():
    if os.path.normcase(bpy.data.filepath) != os.path.normcase(SOURCE_BLEND):
        raise RuntimeError(f"Expected source file {SOURCE_BLEND}, opened {bpy.data.filepath}")
    if os.path.normcase(OUTPUT_BLEND) == os.path.normcase(SOURCE_BLEND):
        raise RuntimeError("Output path must not overwrite the source blend file")

    os.makedirs(os.path.dirname(OUTPUT_BLEND), exist_ok=True)
    os.makedirs(os.path.dirname(REPORT_JSON), exist_ok=True)

    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    hull_mat = make_material(
        "MAT_Hull_MatteCharcoal", (0.018, 0.022, 0.026), 0.18, 0.72, 7.0, 0.07, 0.08
    )
    sail_mat = make_material(
        "MAT_Sail_DeepCharcoal", (0.010, 0.013, 0.016), 0.15, 0.78, 9.0, 0.06, 0.06
    )
    detail_mat = make_material(
        "MAT_Masts_MutedMetal", (0.025, 0.030, 0.034), 0.52, 0.56, 12.0, 0.04, 0.035
    )
    prop_mat = make_material(
        "MAT_Propeller_MutedMetal", (0.085, 0.095, 0.095), 0.72, 0.48, 5.0, 0.05, 0.045
    )

    legacy_sail = bpy.data.objects.get("Cylinder.003")
    if legacy_sail is None or legacy_sail.type != "MESH":
        raise RuntimeError("Expected existing sail mesh Cylinder.003 was not found")
    legacy_sail.name = "Legacy_Sail_Preserved"
    legacy_sail.hide_render = True
    legacy_sail.hide_set(True)
    legacy_sail["preservation_note"] = "Original sail retained but hidden; replaced visually by Prototype_Sail"

    propeller_names = {"Cylinder.001", "Plane.001", "Plane.002", "Plane.003", "Plane.004", "Plane.005"}
    preserved_meshes = []
    for obj in scene.objects:
        if obj.type != "MESH" or obj == legacy_sail:
            continue
        preserved_meshes.append(obj)
        assign_material(obj, prop_mat if obj.name in propeller_names else hull_mat)

    collection = bpy.data.collections.get("Prototype_External_Enhancements")
    if collection is None:
        collection = bpy.data.collections.new("Prototype_External_Enhancements")
        scene.collection.children.link(collection)

    fairing = create_scaled_uv_sphere(
        "Prototype_Sail_Fairing",
        (0.0, 2.30, 1.05),
        (1.52, 2.82, 0.46),
        sail_mat,
        collection,
    )
    fairing["prototype_role"] = "Blended-looking sail-to-hull connection"

    sail = create_tapered_rounded_sail(
        "Prototype_Sail",
        (0.0, 2.30, 1.80),
        sail_mat,
        collection,
    )
    sail["prototype_role"] = "Larger rounded visual sail"

    mast_objects = []
    mast_objects.append(create_cylinder("Mast_Visual_Center", (0.0, 2.30, 3.00), 0.055, 1.04, detail_mat, collection))
    mast_objects.append(create_cylinder("Mast_Visual_Antenna", (0.24, 2.12, 3.10), 0.034, 1.26, detail_mat, collection))
    mast_objects.append(create_cone("Mast_Visual_Snorkel", (-0.24, 2.42, 2.91), 0.065, 0.045, 0.82, detail_mat, collection))
    mast_objects.append(
        create_cylinder(
            "Mast_Visual_Periscopic_Cap",
            (0.0, 2.43, 3.49),
            0.052,
            0.28,
            detail_mat,
            collection,
            rotation=(math.radians(90.0), 0.0, 0.0),
        )
    )
    for mast in mast_objects:
        mast["prototype_role"] = "Simplified nonfunctional visual mast"

    enhancement_objects = [fairing, sail, *mast_objects]
    export_objects = preserved_meshes + enhancement_objects

    create_preview(PREVIEW_PNG)
    bpy.ops.wm.save_as_mainfile(filepath=OUTPUT_BLEND, check_existing=False)
    export_fbx(OUTPUT_FBX, export_objects)

    report = {
        "blender_version": bpy.app.version_string,
        "source_blend": SOURCE_BLEND,
        "output_blend": OUTPUT_BLEND,
        "output_fbx": OUTPUT_FBX,
        "source_overwritten": False,
        "unit_system": scene.unit_settings.system,
        "unit_scale": scene.unit_settings.scale_length,
        "preserved_mesh_count": len(preserved_meshes),
        "legacy_sail_preserved_hidden": legacy_sail.name,
        "new_objects": [obj.name for obj in enhancement_objects],
        "exported_mesh_objects": [obj.name for obj in export_objects],
        "materials": [hull_mat.name, sail_mat.name, detail_mat.name, prop_mat.name],
        "main_hull_bounds": world_bounds(bpy.data.objects["Cylinder.004"]),
        "new_sail_bounds": world_bounds(sail),
        "preview": PREVIEW_PNG,
    }
    with open(REPORT_JSON, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)

    print("SUBMARINE_BUILD_REPORT_BEGIN")
    print(json.dumps(report, indent=2))
    print("SUBMARINE_BUILD_REPORT_END")


if __name__ == "__main__":
    main()
