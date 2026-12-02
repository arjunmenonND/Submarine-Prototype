import bpy
import json
import math
import os
from mathutils import Matrix, Vector


SOURCE_BLEND = r"C:\Users\menon\Downloads\Sub\Improved\Submarine_Improved.blend"
OUTPUT_DIR = r"C:\Users\menon\Downloads\Sub\Improved\Hatch_Final"
OUTPUT_BLEND = os.path.join(OUTPUT_DIR, "Submarine_With_Hatch.blend")
OUTPUT_FBX = os.path.join(OUTPUT_DIR, "Submarine_With_Hatch.fbx")
LID_FBX = os.path.join(OUTPUT_DIR, "SM_EscapeHatch_Lid.fbx")
BASE_FBX = os.path.join(OUTPUT_DIR, "SM_EscapeHatch_Base.fbx")
NOTES_PATH = os.path.join(OUTPUT_DIR, "Hatch_Implementation_Notes.md")
REPORT_PATH = r"C:\UE Projects\Submarine_Prototype\Verification\Escape_Hatch_Build_Report.json"

HATCH_X = 0.0
HATCH_Y = -1.65
SURFACE_Z = 1.14
HINGE_X = 0.73
HINGE_Z = 1.31

RENDERS = {
    "closed": os.path.join(OUTPUT_DIR, "Hatch_Closed.png"),
    "partial": os.path.join(OUTPUT_DIR, "Hatch_Partially_Open.png"),
    "open": os.path.join(OUTPUT_DIR, "Hatch_Fully_Open.png"),
    "ladder": os.path.join(OUTPUT_DIR, "Hatch_Ladder_Closeup.png"),
    "perspective": os.path.join(OUTPUT_DIR, "Submarine_With_Hatch_Perspective.png"),
}


def ensure_dir(path):
    os.makedirs(path, exist_ok=True)


def set_active(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def link_only(obj, collection):
    for current in list(obj.users_collection):
        current.objects.unlink(obj)
    collection.objects.link(obj)


def material(name, color, metallic, roughness, noise=False):
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old, do_unlink=True)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    for node in list(nodes):
        nodes.remove(node)
    output = nodes.new("ShaderNodeOutputMaterial")
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    if noise:
        tex = nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = 7.0
        tex.inputs["Detail"].default_value = 2.0
        tex.inputs["Roughness"].default_value = 0.55
        ramp = nodes.new("ShaderNodeValToRGB")
        darker = tuple(max(0.0, c * 0.72) for c in color[:3]) + (1.0,)
        lighter = tuple(min(1.0, c * 1.18) for c in color[:3]) + (1.0,)
        ramp.color_ramp.elements[0].color = darker
        ramp.color_ramp.elements[1].color = lighter
        links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    else:
        shader.inputs["Base Color"].default_value = color
    links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    return mat


def assign_material(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def bevel(obj, width=0.025, segments=2):
    mod = obj.modifiers.new("Edge_Soften", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    set_active(obj)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def smooth(obj):
    for polygon in obj.data.polygons:
        polygon.use_smooth = True


def smart_uv(obj):
    if obj.type != "MESH" or not obj.data.polygons:
        return
    set_active(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")


def apply_transforms(obj, location=False):
    set_active(obj)
    bpy.ops.object.transform_apply(location=location, rotation=True, scale=True)


def add_cylinder(name, radius, depth, location, mat, collection, vertices=32, rotation=None):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=radius,
        depth=depth,
        location=location,
        rotation=rotation or (0.0, 0.0, 0.0),
    )
    obj = bpy.context.object
    obj.name = name
    link_only(obj, collection)
    assign_material(obj, mat)
    apply_transforms(obj)
    smart_uv(obj)
    return obj


def add_box(name, location, scale, mat, collection, rotation=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    link_only(obj, collection)
    assign_material(obj, mat)
    apply_transforms(obj)
    bevel(obj, min(scale) * 0.22, 2)
    smart_uv(obj)
    return obj


def add_torus(name, center, major_radius, minor_radius, mat, collection, major_segments=40, minor_segments=10):
    bpy.ops.mesh.primitive_torus_add(
        align="WORLD",
        major_segments=major_segments,
        minor_segments=minor_segments,
        location=center,
        major_radius=major_radius,
        minor_radius=minor_radius,
    )
    obj = bpy.context.object
    obj.name = name
    link_only(obj, collection)
    assign_material(obj, mat)
    smooth(obj)
    smart_uv(obj)
    return obj


def cylinder_between(name, start, end, radius, mat, collection, vertices=20):
    start = Vector(start)
    end = Vector(end)
    delta = end - start
    obj = add_cylinder(name, radius, delta.length, (start + end) * 0.5, mat, collection, vertices)
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = delta.to_track_quat("Z", "Y")
    apply_transforms(obj)
    obj.rotation_mode = "XYZ"
    return obj


def join_objects(objects, name):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    objects[0].name = name
    return objects[0]


def hollow_cylinder(name, center, outer_radius, inner_radius, depth, mat, collection, segments=48):
    cx, cy, cz = center
    z0 = cz - depth * 0.5
    z1 = cz + depth * 0.5
    verts = []
    for z in (z0, z1):
        for radius in (outer_radius, inner_radius):
            for i in range(segments):
                angle = 2.0 * math.pi * i / segments
                verts.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle), z))
    faces = []
    ob, ib, ot, it = 0, segments, 2 * segments, 3 * segments
    for i in range(segments):
        n = (i + 1) % segments
        faces.extend([
            (ob + i, ob + n, ot + n, ot + i),
            (ib + n, ib + i, it + i, it + n),
            (ot + i, ot + n, it + n, it + i),
            (ob + n, ob + i, ib + i, ib + n),
        ])
    mesh = bpy.data.meshes.new(name + "_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    assign_material(obj, mat)
    smooth(obj)
    smart_uv(obj)
    return obj


def backup_and_cut_hull(hull, backup_collection):
    backup = hull.copy()
    backup.data = hull.data.copy()
    backup.name = "SM_Hull_Main_PreHatch_Backup"
    backup_collection.objects.link(backup)
    backup.hide_viewport = True
    backup.hide_render = True

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=64,
        radius=0.505,
        depth=1.75,
        location=(HATCH_X, HATCH_Y, 0.78),
    )
    cutter = bpy.context.object
    cutter.name = "TEMP_EscapeHatch_Cutter"
    modifier = hull.modifiers.new("EscapeHatch_RealOpening", "BOOLEAN")
    modifier.operation = "DIFFERENCE"
    modifier.solver = "EXACT"
    modifier.object = cutter
    set_active(hull)
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    smart_uv(hull)
    return backup


def create_rim(mat, collection):
    pieces = [add_torus(
        "EscapeHatch_Rim_Core",
        (HATCH_X, HATCH_Y, SURFACE_Z + 0.055),
        0.61,
        0.105,
        mat,
        collection,
        48,
        12,
    )]
    for i in range(14):
        a = 2.0 * math.pi * i / 14
        pieces.append(add_cylinder(
            f"EscapeHatch_Bolt_{i+1:02d}",
            0.035,
            0.055,
            (0.705 * math.cos(a), HATCH_Y + 0.705 * math.sin(a), SURFACE_Z + 0.135),
            mat,
            collection,
            12,
        ))
    rim = join_objects(pieces, "SM_EscapeHatch_Rim")
    smooth(rim)
    return rim


def create_lid(mat, collection):
    lid = add_cylinder(
        "SM_EscapeHatch_Lid",
        0.66,
        0.145,
        (HATCH_X, HATCH_Y, SURFACE_Z + 0.235),
        mat,
        collection,
        64,
    )
    bevel(lid, 0.035, 3)
    smooth(lid)
    bpy.context.scene.cursor.location = (HINGE_X, HATCH_Y, HINGE_Z)
    set_active(lid)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR", center="MEDIAN")
    lid.rotation_mode = "XYZ"
    return lid


def create_hinge(mat, collection):
    parts = []
    for offset in (-0.20, 0.20):
        parts.append(add_cylinder(
            "Hinge_Barrel",
            0.075,
            0.28,
            (HINGE_X, HATCH_Y + offset, HINGE_Z),
            mat,
            collection,
            24,
            (math.radians(90), 0.0, 0.0),
        ))
    parts.append(add_cylinder(
        "Hinge_Pin",
        0.036,
        0.74,
        (HINGE_X, HATCH_Y, HINGE_Z),
        mat,
        collection,
        20,
        (math.radians(90), 0.0, 0.0),
    ))
    for offset in (-0.22, 0.22):
        parts.append(add_box(
            "Hinge_Bracket",
            (HINGE_X - 0.09, HATCH_Y + offset, SURFACE_Z + 0.10),
            (0.13, 0.10, 0.06),
            mat,
            collection,
        ))
    return join_objects(parts, "SM_EscapeHatch_Hinge")


def create_locking_wheel(mat, collection):
    z = SURFACE_Z + 0.335
    parts = [
        add_torus("Wheel_Ring", (0.0, HATCH_Y, z), 0.20, 0.025, mat, collection, 32, 8),
        add_cylinder("Wheel_Hub", 0.055, 0.08, (0.0, HATCH_Y, z), mat, collection, 20),
    ]
    for i in range(6):
        a = 2.0 * math.pi * i / 6
        start = (0.045 * math.cos(a), HATCH_Y + 0.045 * math.sin(a), z)
        end = (0.19 * math.cos(a), HATCH_Y + 0.19 * math.sin(a), z)
        parts.append(cylinder_between("Wheel_Spoke", start, end, 0.012, mat, collection, 10))
    return join_objects(parts, "SM_EscapeHatch_LockingWheel")


def create_locking_handles(mat, collection):
    parts = []
    z = SURFACE_Z + 0.325
    for i in range(6):
        a = 2.0 * math.pi * i / 6
        parts.append(add_box(
            "Locking_Dog",
            (0.48 * math.cos(a), HATCH_Y + 0.48 * math.sin(a), z),
            (0.085, 0.035, 0.025),
            mat,
            collection,
            (0.0, 0.0, a),
        ))
    return join_objects(parts, "SM_EscapeHatch_LockingHandles")


def create_hydraulic(mat, collection):
    parts = [
        cylinder_between(
            "Hydraulic_Body",
            (0.80, HATCH_Y - 0.32, SURFACE_Z + 0.05),
            (0.58, HATCH_Y - 0.23, SURFACE_Z + 0.31),
            0.045,
            mat,
            collection,
            20,
        ),
        cylinder_between(
            "Hydraulic_Rod",
            (0.58, HATCH_Y - 0.23, SURFACE_Z + 0.31),
            (0.49, HATCH_Y - 0.19, SURFACE_Z + 0.40),
            0.024,
            mat,
            collection,
            16,
        ),
    ]
    return join_objects(parts, "SM_EscapeHatch_HydraulicSupport")


def create_ladder(mat, collection):
    parts = []
    y = HATCH_Y + 0.34
    z0, z1 = -0.04, 0.92
    for x in (-0.18, 0.18):
        parts.append(cylinder_between("Ladder_Rail", (x, y, z0), (x, y, z1), 0.022, mat, collection, 14))
    for i in range(6):
        z = z0 + 0.12 + i * 0.145
        parts.append(cylinder_between("Ladder_Rung", (-0.18, y, z), (0.18, y, z), 0.018, mat, collection, 12))
    return join_objects(parts, "SM_EscapeHatch_Ladder")


def parent_keep_transform(child, parent):
    world = child.matrix_world.copy()
    child.parent = parent
    child.matrix_world = world


def create_actions(lid):
    def action_fcurves(action):
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fcurve in bag.fcurves:
                        yield fcurve

    def key_state(frame, degrees):
        lid.rotation_euler = (0.0, math.radians(degrees), 0.0)
        lid.keyframe_insert(data_path="rotation_euler", index=1, frame=frame)

    if lid.animation_data:
        lid.animation_data_clear()
    key_state(1, 0.0)
    key_state(30, 45.0)
    key_state(60, 100.0)
    open_action = lid.animation_data.action
    open_action.name = "EscapeHatch_Open"
    open_action.use_fake_user = True
    for fcurve in action_fcurves(open_action):
        for point in fcurve.keyframe_points:
            point.interpolation = "BEZIER"

    lid.animation_data.action = None
    key_state(1, 100.0)
    key_state(30, 45.0)
    key_state(60, 0.0)
    close_action = lid.animation_data.action
    close_action.name = "EscapeHatch_Close"
    close_action.use_fake_user = True
    for fcurve in action_fcurves(close_action):
        for point in fcurve.keyframe_points:
            point.interpolation = "BEZIER"

    lid.animation_data.action = open_action
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 60
    bpy.context.scene.frame_set(1)
    return open_action, close_action


def look_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def setup_render(collection):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 640
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGBA"
    scene.world.color = (0.035, 0.045, 0.06)
    if scene.world.use_nodes:
        bg = scene.world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.035, 0.045, 0.06, 1.0)
            bg.inputs["Strength"].default_value = 0.45

    bpy.ops.object.camera_add(location=(3.4, -4.9, 3.4))
    camera = bpy.context.object
    camera.name = "Hatch_Validation_Camera"
    link_only(camera, collection)
    camera.data.lens = 55
    scene.camera = camera

    for index, (location, energy, size) in enumerate([
        ((3.5, -2.0, 6.0), 1250, 4.0),
        ((-4.0, -1.0, 3.5), 950, 3.5),
        ((0.0, 4.0, 5.0), 800, 3.0),
    ]):
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.object
        light.name = f"Hatch_Validation_Light_{index+1}"
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
        look_at(light, (0.0, HATCH_Y, 1.0))
        link_only(light, collection)
    return camera


def render_view(camera, path, frame, location, target, lens):
    scene = bpy.context.scene
    scene.frame_set(frame)
    camera.location = location
    camera.data.lens = lens
    look_at(camera, target)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def export_fbx(path, objects, animation=False):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.hide_set(False)
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.fbx(
        filepath=path,
        use_selection=True,
        object_types={"MESH"},
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z",
        axis_up="Y",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=animation,
        bake_anim_use_all_actions=animation,
        bake_anim_force_startend_keying=animation,
    )


def write_notes(component_data, opening_hit_z):
    text = f"""# Escape Hatch Implementation Notes

## Model inspection

The source improved submarine contains a clean active exterior collection and a hidden preserved-source collection. The active hull is approximately 16.66 m long with applied transforms, smooth shading, and a UV layer. The sail extends from approximately Y -0.31 to 2.81, so the hatch was placed aft of the sail to avoid the sail and mast envelope.

## Hatch placement and dimensions

- Center: X {HATCH_X:.2f} m, Y {HATCH_Y:.2f} m, upper casing Z approximately {SURFACE_Z:.2f} m.
- Clear opening diameter: approximately 1.01 m.
- Raised rim outside diameter: approximately 1.43 m.
- Lid diameter: approximately 1.32 m; thickness approximately 0.145 m.
- Access shaft: approximately 1.33 m deep with a visible six-rung ladder.
- The lid hinge axis runs fore/aft and the lid opens outboard, away from the sail.

The original active hull was duplicated to `SM_Hull_Main_PreHatch_Backup` in the hidden `HATCH_BACKUP` collection before the localized Boolean cut. The working hull contains a genuine circular opening. A downward centerline test hit the recessed cavity at Z {opening_hit_z:.3f} m rather than the former outer hull surface.

## Components

{os.linesep.join('- `' + name + '`' for name in component_data)}

The full Blender file also contains the original submarine components and the hidden hull backup.

## Animation

- `EscapeHatch_Open`: frame 1 = 0 degrees, frame 30 = 45 degrees, frame 60 = 100 degrees.
- `EscapeHatch_Close`: reverse sequence from 100 to 0 degrees.
- Smooth Bezier interpolation is used.
- The lid origin is located at the hinge pivot, not at the lid center.
- The locking wheel and locking handles are separate meshes parented to the lid.

The hydraulic support is a simplified visual support. It is not mechanically solved through the full animation and should be replaced by a two-part Blueprint-driven telescoping support if exact motion is required.

## Materials

- `MAT_Hatch_Lid_NavalGrey`: procedural dark naval grey, metallic 0.22, roughness 0.70.
- `MAT_Hatch_Rim_DarkMetal`: dark rim/hinge metal, metallic 0.42, roughness 0.62.
- `MAT_Hatch_Hardware_Metal`: muted locking hardware, metallic 0.55, roughness 0.48.
- `MAT_Hatch_Shaft_Industrial`: dark industrial shaft, metallic 0.22, roughness 0.76.
- `MAT_Hatch_Ladder_Steel`: muted steel ladder, metallic 0.55, roughness 0.58.

Procedural nodes remain in the `.blend`. FBX retains mesh material slots and base material properties, but Unreal materials should recreate the subtle noise/wear.

## FBX exports

- `Submarine_With_Hatch.fbx`: improved submarine plus the complete hatch assembly; Blender animation actions are included for reference.
- `SM_EscapeHatch_Lid.fbx`: lid, locking wheel, and locking handles. The lid object origin is the hinge pivot.
- `SM_EscapeHatch_Base.fbx`: stationary rim, hinge, support, shaft, and ladder.

## Unreal Engine 5.8.x setup

1. Import `Submarine_With_Hatch.fbx` with **Combine Meshes** disabled if each exterior component must remain selectable.
2. Import `SM_EscapeHatch_Lid.fbx` separately, preserving source transforms and pivot. Do not center the imported pivot.
3. Import `SM_EscapeHatch_Base.fbx` as the stationary hatch assembly.
4. Create `BP_Submarine_EscapeHatch` containing a base Static Mesh Component and a movable lid Static Mesh Component.
5. Attach or combine the locking wheel and handles with the lid component.
6. Add a Timeline from 0 to 1 and drive the lid's relative rotation around local Y from 0 to 100 degrees.
7. Add `Open` and `Close` functions and a VR interaction trigger. Reverse the Timeline for closing.
8. Use simple collision on the rim and lid; do not use the ladder rungs or small bolts as complex VR collision.
9. Rebuild the materials in Unreal using the supplied metallic/roughness values and subtle low-frequency noise.

No Unreal Engine project files were modified.
"""
    with open(NOTES_PATH, "w", encoding="utf-8") as handle:
        handle.write(text)


def main():
    ensure_dir(OUTPUT_DIR)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    hull = bpy.data.objects.get("SM_Hull_Main")
    sail = bpy.data.objects.get("SM_Sail")
    if not hull or not sail:
        raise RuntimeError("Expected improved hull and sail objects were not found")

    hatch_collection = bpy.data.collections.get("ESCAPE_HATCH") or bpy.data.collections.new("ESCAPE_HATCH")
    if hatch_collection.name not in scene.collection.children:
        scene.collection.children.link(hatch_collection)
    backup_collection = bpy.data.collections.get("HATCH_BACKUP") or bpy.data.collections.new("HATCH_BACKUP")
    if backup_collection.name not in scene.collection.children:
        scene.collection.children.link(backup_collection)
    render_collection = bpy.data.collections.get("HATCH_VALIDATION") or bpy.data.collections.new("HATCH_VALIDATION")
    if render_collection.name not in scene.collection.children:
        scene.collection.children.link(render_collection)

    backup_and_cut_hull(hull, backup_collection)

    lid_mat = material("MAT_Hatch_Lid_NavalGrey", (0.055, 0.065, 0.075, 1.0), 0.22, 0.70, True)
    rim_mat = material("MAT_Hatch_Rim_DarkMetal", (0.035, 0.042, 0.048, 1.0), 0.42, 0.62)
    hardware_mat = material("MAT_Hatch_Hardware_Metal", (0.15, 0.17, 0.18, 1.0), 0.55, 0.48)
    shaft_mat = material("MAT_Hatch_Shaft_Industrial", (0.045, 0.052, 0.055, 1.0), 0.22, 0.76)
    ladder_mat = material("MAT_Hatch_Ladder_Steel", (0.22, 0.24, 0.25, 1.0), 0.55, 0.58)

    rim = create_rim(rim_mat, hatch_collection)
    lid = create_lid(lid_mat, hatch_collection)
    hinge = create_hinge(rim_mat, hatch_collection)
    wheel = create_locking_wheel(hardware_mat, hatch_collection)
    handles = create_locking_handles(hardware_mat, hatch_collection)
    hydraulic = create_hydraulic(hardware_mat, hatch_collection)
    shaft = hollow_cylinder(
        "SM_EscapeHatch_AccessShaft",
        (HATCH_X, HATCH_Y, 0.50),
        0.50,
        0.445,
        1.28,
        shaft_mat,
        hatch_collection,
        48,
    )
    ladder = create_ladder(ladder_mat, hatch_collection)

    parent_keep_transform(wheel, lid)
    parent_keep_transform(handles, lid)
    open_action, close_action = create_actions(lid)

    hit, location, normal, face_index = hull.ray_cast(
        Vector((HATCH_X, HATCH_Y, 2.0)),
        Vector((0.0, 0.0, -1.0)),
        distance=4.0,
    )
    if not hit or location.z > 0.80:
        raise RuntimeError(f"Hull opening validation failed; center ray hit Z={location.z if hit else 'none'}")

    camera = setup_render(render_collection)
    render_view(camera, RENDERS["closed"], 1, (3.2, -4.5, 3.2), (0.0, HATCH_Y, 1.12), 58)
    render_view(camera, RENDERS["partial"], 30, (3.2, -4.5, 3.2), (0.0, HATCH_Y, 1.35), 58)
    render_view(camera, RENDERS["open"], 60, (3.2, -4.5, 3.2), (0.25, HATCH_Y, 1.45), 58)
    render_view(camera, RENDERS["ladder"], 60, (-1.8, -2.85, 3.45), (0.0, HATCH_Y + 0.12, 0.38), 58)
    render_view(camera, RENDERS["perspective"], 60, (8.4, -10.8, 6.4), (0.0, 0.0, 0.7), 52)

    hatch_meshes = [o for o in hatch_collection.objects if o.type == "MESH"]
    improved_collection = bpy.data.collections.get("IMPROVED_EXTERIOR")
    submarine_meshes = [o for o in improved_collection.objects if o.type == "MESH"]
    full_export = submarine_meshes + hatch_meshes
    lid_export = [lid, wheel, handles]
    base_export = [rim, hinge, hydraulic, shaft, ladder]

    render_collection.hide_render = True
    render_collection.hide_viewport = True
    backup_collection.hide_render = True
    backup_collection.hide_viewport = True
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=OUTPUT_BLEND, check_existing=False)

    export_fbx(OUTPUT_FBX, full_export, animation=True)
    export_fbx(LID_FBX, lid_export, animation=True)
    export_fbx(BASE_FBX, base_export, animation=False)

    component_names = [
        "SM_EscapeHatch_Rim",
        "SM_EscapeHatch_Lid",
        "SM_EscapeHatch_Hinge",
        "SM_EscapeHatch_LockingWheel",
        "SM_EscapeHatch_LockingHandles",
        "SM_EscapeHatch_HydraulicSupport",
        "SM_EscapeHatch_AccessShaft",
        "SM_EscapeHatch_Ladder",
    ]
    write_notes(component_names, location.z)

    report = {
        "blender_version": bpy.app.version_string,
        "source": SOURCE_BLEND,
        "source_overwritten": False,
        "output_blend": OUTPUT_BLEND,
        "output_fbx": OUTPUT_FBX,
        "lid_fbx": LID_FBX,
        "base_fbx": BASE_FBX,
        "hatch_center": [HATCH_X, HATCH_Y, SURFACE_Z],
        "opening_diameter_m": 1.01,
        "lid_diameter_m": 1.32,
        "hinge_pivot": [round(v, 5) for v in lid.location],
        "opening_center_ray_hit_z": round(location.z, 5),
        "hull_polygons_after_cut": len(hull.data.polygons),
        "components": component_names,
        "actions": [open_action.name, close_action.name],
        "renders": RENDERS,
        "full_export_mesh_count": len(full_export),
        "lid_export_mesh_count": len(lid_export),
        "base_export_mesh_count": len(base_export),
    }
    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
    print("ESCAPE_HATCH_BUILD_REPORT_BEGIN")
    print(json.dumps(report, indent=2))
    print("ESCAPE_HATCH_BUILD_REPORT_END")


if __name__ == "__main__":
    main()
