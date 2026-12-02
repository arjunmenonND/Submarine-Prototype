import bpy
import json
import math
import os
from mathutils import Vector, Matrix


SOURCE_BLEND = r"C:\Users\menon\Downloads\Sub\Submarine_Prototype.blend"
OUTPUT_DIR = r"C:\Users\menon\Downloads\Sub\Improved"
OUTPUT_BLEND = os.path.join(OUTPUT_DIR, "Submarine_Improved.blend")
OUTPUT_FBX = os.path.join(OUTPUT_DIR, "Submarine_Improved.fbx")
REPORT_JSON = r"C:\UE Projects\Submarine_Prototype\Verification\Submarine_Improved_build_report.json"

RENDER_PATHS = {
    "Front": os.path.join(OUTPUT_DIR, "Front_View.png"),
    "Rear": os.path.join(OUTPUT_DIR, "Rear_View.png"),
    "Left": os.path.join(OUTPUT_DIR, "Left_View.png"),
    "Right": os.path.join(OUTPUT_DIR, "Right_View.png"),
    "Perspective": os.path.join(OUTPUT_DIR, "Perspective_View.png"),
}

HULL_PROFILE = [
    (-8.28, 0.16),
    (-8.00, 0.34),
    (-7.60, 0.58),
    (-7.05, 0.82),
    (-6.30, 1.03),
    (-5.35, 1.16),
    (-4.10, 1.22),
    (-2.50, 1.25),
    (-0.50, 1.27),
    (1.70, 1.27),
    (3.70, 1.25),
    (5.20, 1.19),
    (6.35, 1.05),
    (7.20, 0.83),
    (7.82, 0.53),
    (8.20, 0.25),
    (8.38, 0.07),
]


def clear_selection():
    for obj in bpy.context.selected_objects:
        obj.select_set(False)


def activate(obj):
    clear_selection()
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def link_only(obj, collection):
    for current in list(obj.users_collection):
        current.objects.unlink(obj)
    collection.objects.link(obj)


def apply_transforms(obj):
    activate(obj)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)


def smooth_mesh(obj):
    if obj.type == "MESH":
        for polygon in obj.data.polygons:
            polygon.use_smooth = True


def recalc_normals(obj):
    activate(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def smart_uv(obj, margin=0.025):
    if obj.type != "MESH" or not obj.data.polygons:
        return
    activate(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=margin)
    bpy.ops.object.mode_set(mode="OBJECT")


def assign_material(obj, material):
    obj.data.materials.clear()
    obj.data.materials.append(material)


def create_material(name, dark_color, light_color, metallic, roughness, noise_scale, bump_strength):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*dark_color, 1.0)
    mat.metallic = metallic
    mat.roughness = roughness
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (650, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (370, 0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness

    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-500, 0)
    noise.inputs["Scale"].default_value = noise_scale
    noise.inputs["Detail"].default_value = 2.2
    noise.inputs["Roughness"].default_value = 0.58

    color_ramp = nodes.new("ShaderNodeValToRGB")
    color_ramp.location = (-230, 110)
    color_ramp.color_ramp.elements[0].color = (*dark_color, 1.0)
    color_ramp.color_ramp.elements[1].color = (*light_color, 1.0)

    rough_ramp = nodes.new("ShaderNodeValToRGB")
    rough_ramp.location = (-210, -150)
    low = max(0.0, roughness - 0.055)
    high = min(1.0, roughness + 0.055)
    rough_ramp.color_ramp.elements[0].color = (low, low, low, 1.0)
    rough_ramp.color_ramp.elements[1].color = (high, high, high, 1.0)

    bump = nodes.new("ShaderNodeBump")
    bump.location = (90, -170)
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.018

    links.new(noise.outputs["Fac"], color_ramp.inputs["Fac"])
    links.new(noise.outputs["Fac"], rough_ramp.inputs["Fac"])
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(color_ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(rough_ramp.outputs["Color"], bsdf.inputs["Roughness"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def profile_radius(y):
    if y <= HULL_PROFILE[0][0]:
        return HULL_PROFILE[0][1]
    if y >= HULL_PROFILE[-1][0]:
        return HULL_PROFILE[-1][1]
    for index in range(len(HULL_PROFILE) - 1):
        y0, r0 = HULL_PROFILE[index]
        y1, r1 = HULL_PROFILE[index + 1]
        if y0 <= y <= y1:
            t = (y - y0) / (y1 - y0)
            t = t * t * (3.0 - 2.0 * t)
            return r0 * (1.0 - t) + r1 * t
    return 1.0


def create_hull(name, material, collection):
    longitudinal_segments = 68
    radial_segments = 64
    y_min = HULL_PROFILE[0][0]
    y_max = HULL_PROFILE[-1][0]
    vertices = []
    faces = []

    for iy in range(longitudinal_segments):
        t = iy / (longitudinal_segments - 1)
        y = y_min + (y_max - y_min) * t
        radius = profile_radius(y)
        vertical_radius = radius * 0.93
        for ir in range(radial_segments):
            angle = (2.0 * math.pi * ir) / radial_segments
            x = radius * math.cos(angle)
            z = vertical_radius * math.sin(angle) - 0.02
            vertices.append((x, y, z))

    for iy in range(longitudinal_segments - 1):
        for ir in range(radial_segments):
            nxt = (ir + 1) % radial_segments
            a = iy * radial_segments + ir
            b = iy * radial_segments + nxt
            c = (iy + 1) * radial_segments + nxt
            d = (iy + 1) * radial_segments + ir
            faces.append((a, b, c, d))

    faces.append(tuple(range(radial_segments - 1, -1, -1)))
    base = (longitudinal_segments - 1) * radial_segments
    faces.append(tuple(base + i for i in range(radial_segments)))

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    smooth_mesh(obj)
    recalc_normals(obj)
    smart_uv(obj, 0.012)
    assign_material(obj, material)
    obj["component"] = "Smooth elongated exterior pressure-hull silhouette"
    return obj


def create_tapered_sail(name, material, collection):
    bottom_x, bottom_y = 0.64, 1.58
    top_x, top_y = 0.56, 1.40
    z_bottom, z_top = 1.06, 2.48
    y_center = 1.25
    vertices = [
        (-bottom_x, y_center - bottom_y, z_bottom),
        (bottom_x, y_center - bottom_y, z_bottom),
        (bottom_x, y_center + bottom_y, z_bottom),
        (-bottom_x, y_center + bottom_y, z_bottom),
        (-top_x, y_center - top_y, z_top),
        (top_x, y_center - top_y, z_top),
        (top_x, y_center + top_y, z_top),
        (-top_x, y_center + top_y, z_top),
    ]
    faces = [
        (0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1),
        (1, 5, 6, 2), (2, 6, 7, 3), (4, 0, 3, 7),
    ]
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    activate(obj)
    bevel = obj.modifiers.new("Sail_Rounded_Edges", "BEVEL")
    bevel.width = 0.19
    bevel.segments = 8
    bevel.limit_method = "ANGLE"
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    smooth_mesh(obj)
    recalc_normals(obj)
    smart_uv(obj)
    assign_material(obj, material)
    obj["component"] = "Rounded tapered conning tower"
    return obj


def create_uv_sphere(name, location, dimensions, material, collection, segments=48, rings=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    apply_transforms(obj)
    smooth_mesh(obj)
    assign_material(obj, material)
    link_only(obj, collection)
    return obj


def create_cylinder(name, location, radius, depth, material, collection, rotation=(0.0, 0.0, 0.0), vertices=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    apply_transforms(obj)
    smooth_mesh(obj)
    assign_material(obj, material)
    link_only(obj, collection)
    return obj


def create_box(name, location, dimensions, material, collection, bevel=0.02):
    bpy.ops.mesh.primitive_cube_add(location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    apply_transforms(obj)
    if bevel > 0.0:
        modifier = obj.modifiers.new("Edge_Bevel", "BEVEL")
        modifier.width = bevel
        modifier.segments = 3
        activate(obj)
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    smooth_mesh(obj)
    assign_material(obj, material)
    link_only(obj, collection)
    return obj


def create_prism(name, points_2d, thickness, plane, material, collection):
    vertices = []
    half = thickness * 0.5
    if plane == "XY":
        vertices = [(a, b, -half) for a, b in points_2d] + [(a, b, half) for a, b in points_2d]
    elif plane == "YZ":
        vertices = [(-half, a, b) for a, b in points_2d] + [(half, a, b) for a, b in points_2d]
    else:
        raise ValueError(plane)

    count = len(points_2d)
    faces = [tuple(range(count - 1, -1, -1)), tuple(count + i for i in range(count))]
    for i in range(count):
        nxt = (i + 1) % count
        faces.append((i, nxt, count + nxt, count + i))

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    bevel = obj.modifiers.new("Fin_Edge_Bevel", "BEVEL")
    bevel.width = min(0.045, thickness * 0.35)
    bevel.segments = 3
    activate(obj)
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    smooth_mesh(obj)
    recalc_normals(obj)
    smart_uv(obj)
    assign_material(obj, material)
    return obj


def create_mirrored_horizontal_fin(name, y_center, root_x, tip_x, y_forward, y_back, z, material, collection):
    positive = [
        (root_x, y_center + y_forward),
        (tip_x, y_center + y_forward * 0.45),
        (tip_x * 0.94, y_center - y_back),
        (root_x * 0.92, y_center - y_back * 0.78),
    ]
    port = create_prism(f"{name}_Starboard", positive, 0.095, "XY", material, collection)
    port.location.z = z
    negative = [(-x, y) for x, y in reversed(positive)]
    starboard = create_prism(f"{name}_Port", negative, 0.095, "XY", material, collection)
    starboard.location.z = z
    return [port, starboard]


def create_propeller_blade(name, angle, y_center, material, collection):
    points = [
        (-0.10, 0.27),
        (0.10, 0.25),
        (0.25, 0.58),
        (0.16, 0.91),
        (-0.03, 1.08),
        (-0.18, 0.72),
    ]
    thickness = 0.085
    vertices = []
    for y_off in (-thickness * 0.5, thickness * 0.5):
        for x, z in points:
            vertices.append((x, y_center + y_off + 0.06 * z, z))
    count = len(points)
    faces = [tuple(range(count - 1, -1, -1)), tuple(count + i for i in range(count))]
    for index in range(count):
        nxt = (index + 1) % count
        faces.append((index, nxt, count + nxt, count + index))
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.rotation_euler[1] = angle
    apply_transforms(obj)
    bevel = obj.modifiers.new("Blade_Soft_Edges", "BEVEL")
    bevel.width = 0.035
    bevel.segments = 3
    activate(obj)
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    smooth_mesh(obj)
    recalc_normals(obj)
    smart_uv(obj)
    assign_material(obj, material)
    return obj


def create_torus_seam(name, y, radius, material, collection):
    bpy.ops.mesh.primitive_torus_add(
        align="WORLD",
        major_segments=64,
        minor_segments=6,
        location=(0.0, y, -0.02),
        rotation=(math.radians(90.0), 0.0, 0.0),
        major_radius=max(0.05, radius * 0.965),
        minor_radius=0.010,
    )
    obj = bpy.context.object
    obj.name = name
    apply_transforms(obj)
    assign_material(obj, material)
    link_only(obj, collection)
    return obj


def create_model(model_collection, materials):
    hull_mat, sail_mat, mast_mat, prop_mat, detail_mat, seam_mat = materials
    model = []

    hull = create_hull("SM_Hull_Main", hull_mat, model_collection)
    model.append(hull)

    fairing = create_uv_sphere(
        "SM_Sail_Fairing", (0.0, 1.25, 1.08), (1.52, 3.65, 0.52), sail_mat, model_collection
    )
    sail = create_tapered_sail("SM_Sail", sail_mat, model_collection)
    model.extend([fairing, sail])

    sail_planes = create_mirrored_horizontal_fin(
        "SM_SailPlane", 1.25, 0.46, 1.48, 0.38, 0.40, 1.75, hull_mat, model_collection
    )
    model.extend(sail_planes)

    bow_planes = create_mirrored_horizontal_fin(
        "SM_BowPlane", 5.05, 0.78, 1.72, 0.52, 0.50, 0.02, hull_mat, model_collection
    )
    stern_planes = create_mirrored_horizontal_fin(
        "SM_SternPlane", -6.55, 0.66, 2.12, 0.42, 0.68, -0.03, hull_mat, model_collection
    )
    model.extend(bow_planes + stern_planes)

    top_rudder_points = [(-6.30, 0.66), (-6.62, 1.95), (-7.35, 1.95), (-7.18, 0.48)]
    bottom_rudder_points = [(y, -z) for y, z in reversed(top_rudder_points)]
    top_rudder = create_prism("SM_Rudder_Upper", top_rudder_points, 0.12, "YZ", hull_mat, model_collection)
    bottom_rudder = create_prism("SM_Rudder_Lower", bottom_rudder_points, 0.12, "YZ", hull_mat, model_collection)
    model.extend([top_rudder, bottom_rudder])

    shaft = create_cylinder(
        "SM_Propeller_Shaft", (0.0, -8.33, -0.02), 0.16, 0.92, mast_mat, model_collection,
        rotation=(math.radians(90.0), 0.0, 0.0), vertices=40
    )
    hub = create_uv_sphere("SM_Propeller_Hub", (0.0, -8.78, -0.02), (0.52, 0.52, 0.52), prop_mat, model_collection, 32, 16)
    cone = create_uv_sphere("SM_Propeller_Cap", (0.0, -9.02, -0.02), (0.34, 0.46, 0.34), prop_mat, model_collection, 32, 16)
    model.extend([shaft, hub, cone])
    for index in range(6):
        blade = create_propeller_blade(
            f"SM_Propeller_Blade_{index + 1:02d}",
            index * math.tau / 6.0,
            -8.79,
            prop_mat,
            model_collection,
        )
        model.append(blade)

    mast_specs = [
        ("SM_Mast_Periscopic", (-0.18, 1.25, 3.12), 0.055, 1.28),
        ("SM_Mast_Antenna_A", (0.14, 1.38, 3.24), 0.038, 1.48),
        ("SM_Mast_Antenna_B", (0.32, 1.05, 3.05), 0.032, 1.10),
        ("SM_Mast_Snorkel", (-0.35, 1.02, 3.00), 0.070, 0.96),
    ]
    for mast_name, location, radius, depth in mast_specs:
        mast = create_cylinder(mast_name, location, radius, depth, mast_mat, model_collection, vertices=32)
        mast["component"] = "Simplified nonfunctional visual mast"
        model.append(mast)

    periscope_head = create_cylinder(
        "SM_Mast_Periscopic_Head",
        (-0.18, 1.40, 3.72),
        0.054,
        0.30,
        mast_mat,
        model_collection,
        rotation=(math.radians(90.0), 0.0, 0.0),
        vertices=32,
    )
    model.append(periscope_head)

    for index, y in enumerate((-5.75, -4.15, -2.35, -0.45, 1.60, 3.55, 5.25, 6.45), 1):
        seam = create_torus_seam(f"DTL_Hull_Ring_{index:02d}", y, profile_radius(y), seam_mat, model_collection)
        model.append(seam)

    for index, y in enumerate((-4.65, -2.85, -1.05, 3.65, 5.60), 1):
        radius = profile_radius(y)
        hatch = create_cylinder(
            f"DTL_Deck_Hatch_{index:02d}",
            (0.0, y, radius * 0.93 - 0.015),
            0.18 if index != 4 else 0.22,
            0.035,
            detail_mat,
            model_collection,
            vertices=32,
        )
        model.append(hatch)

    for side_index, side in enumerate((-1.0, 1.0)):
        side_name = "Port" if side < 0 else "Starboard"
        rail = create_box(
            f"DTL_Side_Recess_{side_name}",
            (side * 1.195, -0.15, -0.18),
            (0.035, 7.80, 0.085),
            seam_mat,
            model_collection,
            bevel=0.018,
        )
        model.append(rail)
        for vent_index, y in enumerate((-3.35, 0.15, 3.10), 1):
            vent = create_box(
                f"DTL_Vent_{side_name}_{vent_index:02d}",
                (side * 1.205, y, 0.28),
                (0.045, 0.33, 0.15),
                seam_mat,
                model_collection,
                bevel=0.025,
            )
            model.append(vent)

    for obj in model:
        obj["unreal_static_mesh"] = True
    return model


def point_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def setup_validation_rig(scene, validation_collection):
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.055, 0.06, 0.068, 1.0)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.65

    floor_mat = bpy.data.materials.new("MAT_Validation_Floor")
    floor_mat.diffuse_color = (0.10, 0.105, 0.115, 1.0)
    floor_mat.roughness = 0.92
    bpy.ops.mesh.primitive_plane_add(size=60.0, location=(0.0, 0.0, -1.24))
    floor = bpy.context.object
    floor.name = "Validation_Floor"
    assign_material(floor, floor_mat)
    link_only(floor, validation_collection)

    light_specs = [
        ("Validation_Key", (7.0, 3.0, 9.0), 1650, 7.0),
        ("Validation_Fill", (-6.5, 2.0, 5.0), 1050, 6.0),
        ("Validation_Rim", (1.0, -8.0, 7.0), 1350, 5.0),
    ]
    for name, location, energy, size in light_specs:
        data = bpy.data.lights.new(name, "AREA")
        data.energy = energy
        data.shape = "DISK"
        data.size = size
        light = bpy.data.objects.new(name, data)
        validation_collection.objects.link(light)
        light.location = location
        point_at(light, (0.0, 0.0, 0.3))

    camera_data = bpy.data.cameras.new("Validation_Camera")
    camera = bpy.data.objects.new("Validation_Camera", camera_data)
    validation_collection.objects.link(camera)
    scene.camera = camera
    return camera


def render_view(scene, camera, path, location, target, ortho_scale=None, lens=55.0, roll=0.0):
    camera.location = location
    point_at(camera, target)
    if roll:
        camera.rotation_euler.rotate_axis("Z", roll)
    if ortho_scale is not None:
        camera.data.type = "ORTHO"
        camera.data.ortho_scale = ortho_scale
    else:
        camera.data.type = "PERSP"
        camera.data.lens = lens
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def export_fbx(model_objects):
    clear_selection()
    for obj in model_objects:
        obj.hide_set(False)
        obj.select_set(True)
    bpy.context.view_layer.objects.active = model_objects[0]
    bpy.ops.export_scene.fbx(
        filepath=OUTPUT_FBX,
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


def write_readme(model_objects, materials):
    readme = f"""# Submarine Improved Exterior Model

## Overview

Visual-only exterior submarine model for a VR training prototype. The supplied concept sheet was used as a silhouette and proportion guide, not as an engineering specification.

## Geometry changes

- Rebuilt smooth elongated hull with rounded bow and tapered stern.
- Replaced the raised deck-heavy silhouette with a clean exterior hull.
- Added a rounded tapered sail with a separate blended fairing.
- Added separate simplified periscopic, antenna, and snorkel mast meshes.
- Added separate bow planes, sail planes, stern stabilizers, upper rudder, and lower rudder.
- Rebuilt a six-blade rear propeller with separate hub, cap, shaft, and blades.
- Added restrained geometric panel rings, deck hatches, side recess strips, and vents.
- Original prototype meshes remain in a hidden `SOURCE_PRESERVED` collection inside the `.blend` and are excluded from the FBX.

The improved export contains {len(model_objects)} mesh objects.

## Materials

- `MAT_Hull_NavalCharcoal`: slightly rough dark charcoal hull finish.
- `MAT_Sail_NavalCharcoal`: matching dark-grey sail finish.
- `MAT_Masts_DarkMetal`: muted dark metal masts and shaft.
- `MAT_Propeller_Bronze`: muted metallic bronze propeller.
- `MAT_Hull_Detail`: restrained tonal detail pieces.
- `MAT_Panel_Seam`: dark panel seams and recesses.

Procedural tonal and roughness variation is retained in the Blender file. FBX carries the material slots and base PBR values; procedural Blender nodes are not guaranteed to transfer to Unreal.

## FBX export settings

- Metric scene, unit scale `1.0`.
- Selected improved exterior meshes only.
- Forward axis `-Z`, up axis `Y`.
- Unit scale applied.
- Face smoothing exported.
- Animation and leaf bones disabled.

## Unreal Engine 5.8 import

1. Import `Submarine_Improved.fbx` into a dedicated exterior-model folder.
2. Keep **Combine Meshes** disabled if individual hull, sail, fins, masts, and propeller parts must remain selectable.
3. Enable **Convert Scene** and **Convert Scene Unit**.
4. Import normals and tangents, or allow Unreal to recompute if your project shading policy requires it.
5. Generate simple collision separately; do not use the detailed propeller or mast geometry as complex collision for VR interaction.
6. Recreate the Blender procedural material variation in Unreal materials using subtle noise in base color, roughness, and normal channels.
7. Verify the model at real-world scale before adding interaction points.

## Validation renders

- `Front_View.png`
- `Rear_View.png`
- `Left_View.png`
- `Right_View.png`
- `Perspective_View.png`
"""
    with open(os.path.join(OUTPUT_DIR, "README.md"), "w", encoding="utf-8") as handle:
        handle.write(readme)


def object_bounds(objects):
    corners = []
    for obj in objects:
        corners.extend(obj.matrix_world @ Vector(corner) for corner in obj.bound_box)
    return {
        "min": [round(min(c[i] for c in corners), 5) for i in range(3)],
        "max": [round(max(c[i] for c in corners), 5) for i in range(3)],
        "dimensions": [round(max(c[i] for c in corners) - min(c[i] for c in corners), 5) for i in range(3)],
    }


def main():
    if os.path.normcase(bpy.data.filepath) != os.path.normcase(SOURCE_BLEND):
        raise RuntimeError(f"Expected source {SOURCE_BLEND}, opened {bpy.data.filepath}")
    if os.path.normcase(OUTPUT_BLEND) == os.path.normcase(SOURCE_BLEND):
        raise RuntimeError("Output must not overwrite the source blend")
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(REPORT_JSON), exist_ok=True)

    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    source_collection = bpy.data.collections.get("SOURCE_PRESERVED") or bpy.data.collections.new("SOURCE_PRESERVED")
    if source_collection.name not in scene.collection.children:
        scene.collection.children.link(source_collection)

    for obj in list(scene.objects):
        if obj.type == "MESH":
            link_only(obj, source_collection)
            obj.hide_render = True
            obj.hide_set(True)
        else:
            bpy.data.objects.remove(obj, do_unlink=True)
    source_collection.hide_render = True
    source_collection.hide_viewport = True

    model_collection = bpy.data.collections.new("IMPROVED_EXTERIOR")
    validation_collection = bpy.data.collections.new("VALIDATION_RIG")
    scene.collection.children.link(model_collection)
    scene.collection.children.link(validation_collection)

    hull_mat = create_material("MAT_Hull_NavalCharcoal", (0.010, 0.014, 0.018), (0.026, 0.032, 0.038), 0.16, 0.64, 5.5, 0.055)
    sail_mat = create_material("MAT_Sail_NavalCharcoal", (0.008, 0.011, 0.014), (0.022, 0.027, 0.032), 0.18, 0.66, 6.5, 0.045)
    mast_mat = create_material("MAT_Masts_DarkMetal", (0.018, 0.022, 0.025), (0.038, 0.044, 0.050), 0.55, 0.48, 8.0, 0.025)
    prop_mat = create_material("MAT_Propeller_Bronze", (0.100, 0.070, 0.035), (0.245, 0.165, 0.072), 0.72, 0.40, 4.5, 0.035)
    detail_mat = create_material("MAT_Hull_Detail", (0.014, 0.018, 0.022), (0.034, 0.040, 0.046), 0.20, 0.60, 7.0, 0.025)
    seam_mat = create_material("MAT_Panel_Seam", (0.003, 0.005, 0.007), (0.009, 0.012, 0.015), 0.12, 0.72, 4.0, 0.01)
    materials = [hull_mat, sail_mat, mast_mat, prop_mat, detail_mat, seam_mat]

    model_objects = create_model(model_collection, materials)

    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGBA"

    camera = setup_validation_rig(scene, validation_collection)
    render_view(scene, camera, RENDER_PATHS["Front"], (0.0, 23.0, 0.45), (0.0, 0.0, 0.30), ortho_scale=6.5)
    render_view(scene, camera, RENDER_PATHS["Rear"], (0.0, -23.0, 0.35), (0.0, 0.0, 0.20), ortho_scale=6.5)
    render_view(scene, camera, RENDER_PATHS["Left"], (-24.0, 0.0, 0.60), (0.0, 0.0, 0.45), ortho_scale=19.2)
    render_view(scene, camera, RENDER_PATHS["Right"], (24.0, 0.0, 0.60), (0.0, 0.0, 0.45), ortho_scale=19.2)
    render_view(scene, camera, RENDER_PATHS["Perspective"], (12.5, 14.0, 7.6), (0.0, 0.0, 0.35), lens=58.0)

    validation_collection.hide_render = True
    validation_collection.hide_viewport = True
    bpy.ops.wm.save_as_mainfile(filepath=OUTPUT_BLEND, check_existing=False)
    export_fbx(model_objects)
    write_readme(model_objects, materials)

    report = {
        "blender_version": bpy.app.version_string,
        "source": SOURCE_BLEND,
        "source_overwritten": False,
        "output_blend": OUTPUT_BLEND,
        "output_fbx": OUTPUT_FBX,
        "mesh_count": len(model_objects),
        "materials": [mat.name for mat in materials],
        "bounds": object_bounds(model_objects),
        "polygon_count": sum(len(obj.data.polygons) for obj in model_objects if obj.type == "MESH"),
        "renders": RENDER_PATHS,
        "object_names": [obj.name for obj in model_objects],
    }
    with open(REPORT_JSON, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)

    print("SUBMARINE_IMPROVED_REPORT_BEGIN")
    print(json.dumps(report, indent=2))
    print("SUBMARINE_IMPROVED_REPORT_END")


if __name__ == "__main__":
    main()
