import bpy
import json
import math
import os
import sys
from mathutils import Matrix, Vector


TOOLS_DIR = r"C:\UE Projects\Submarine_Prototype\Tools\blender"
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
import build_escape_hatch as base


REQUESTED_SOURCE = r"C:\Users\menon\Downloads\Sub\Submarine_Prototype.blend"
HATCH_SOURCE = r"C:\Users\menon\Downloads\Sub\Improved\Hatch_Final\Submarine_With_Hatch.blend"
REFERENCE = r"C:\Users\menon\Downloads\Submarine Escape Hatch Blueprint Upgrade.png"
OUTPUT_DIR = r"C:\Users\menon\Downloads\Sub\Final_Prototype"
OUTPUT_BLEND = os.path.join(OUTPUT_DIR, "Submarine_Final_Prototype.blend")
OUTPUT_FBX = os.path.join(OUTPUT_DIR, "Submarine_Final_Prototype.fbx")
README = os.path.join(OUTPUT_DIR, "README.md")
REPORT = r"C:\UE Projects\Submarine_Prototype\Verification\Final_Prototype_Build_Report.json"

HATCH_Y = -1.65
SURFACE_Z = 1.14
HINGE_PIVOT = Vector((0.73, HATCH_Y, 1.31))

RENDERS = {
    "submarine": os.path.join(OUTPUT_DIR, "Submarine_ThreeQuarter.png"),
    "closed": os.path.join(OUTPUT_DIR, "Hatch_Closed.png"),
    "partial": os.path.join(OUTPUT_DIR, "Hatch_Partially_Open.png"),
    "open": os.path.join(OUTPUT_DIR, "Hatch_Fully_Open.png"),
    "hydraulic": os.path.join(OUTPUT_DIR, "Hatch_Hydraulic_Closeup.png"),
    "ladder": os.path.join(OUTPUT_DIR, "Hatch_TopDown_Ladder.png"),
}


def collection(name):
    scene = bpy.context.scene
    result = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if result.name not in scene.collection.children:
        scene.collection.children.link(result)
    return result


def archive_object(obj, backup):
    obj.name = obj.name + "_PreUpgrade"
    base.link_only(obj, backup)
    obj.hide_viewport = True
    obj.hide_render = True


def add_uv_sphere(name, location, radius, mat, target_collection, segments=20, rings=10):
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=segments,
        ring_count=rings,
        radius=radius,
        location=location,
    )
    obj = bpy.context.object
    obj.name = name
    base.link_only(obj, target_collection)
    base.assign_material(obj, mat)
    base.smooth(obj)
    return obj


def create_emissive_material():
    name = "MAT_Hatch_Interior_WarmLight"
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
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (1.0, 0.28, 0.035, 1.0)
    emission.inputs["Strength"].default_value = 4.0
    links.new(emission.outputs["Emission"], output.inputs["Surface"])
    return mat


def create_seal(mat, target_collection):
    return base.add_torus(
        "SM_EscapeHatch_WatertightSeal",
        (0.0, HATCH_Y, SURFACE_Z + 0.155),
        0.505,
        0.027,
        mat,
        target_collection,
        48,
        10,
    )


def create_clamps(mat, target_collection):
    parts = []
    for degrees in (45, 90, 135, 225, 270, 315):
        angle = math.radians(degrees)
        x = 0.69 * math.cos(angle)
        y = HATCH_Y + 0.69 * math.sin(angle)
        parts.append(base.add_box(
            "Hatch_Clamp_Block",
            (x, y, SURFACE_Z + 0.19),
            (0.085, 0.052, 0.035),
            mat,
            target_collection,
            (0.0, 0.0, angle),
        ))
        tangent = Vector((-math.sin(angle), math.cos(angle), 0.0))
        center = Vector((x, y, SURFACE_Z + 0.235))
        parts.append(base.cylinder_between(
            "Hatch_Clamp_Pin",
            center - tangent * 0.065,
            center + tangent * 0.065,
            0.018,
            mat,
            target_collection,
            12,
        ))
    return base.join_objects(parts, "SM_EscapeHatch_LockingClamps")


def create_lid_reinforcement(lid, lid_mat, hardware_mat, target_collection):
    frame = bpy.context.scene.frame_current
    bpy.context.scene.frame_set(1)
    ring = base.add_torus(
        "SM_EscapeHatch_Lid_ReinforcingRing",
        (0.0, HATCH_Y, SURFACE_Z + 0.315),
        0.57,
        0.028,
        lid_mat,
        target_collection,
        48,
        10,
    )
    bolts = []
    for i in range(12):
        angle = 2.0 * math.pi * i / 12
        bolts.append(base.add_cylinder(
            "Hatch_Lid_Bolt",
            0.022,
            0.028,
            (0.57 * math.cos(angle), HATCH_Y + 0.57 * math.sin(angle), SURFACE_Z + 0.345),
            hardware_mat,
            target_collection,
            10,
        ))
    bolts_obj = base.join_objects(bolts, "SM_EscapeHatch_Lid_Bolts")
    base.parent_keep_transform(ring, lid)
    base.parent_keep_transform(bolts_obj, lid)
    bpy.context.scene.frame_set(frame)
    return ring, bolts_obj


def create_extended_shaft(mat, target_collection):
    top = SURFACE_Z
    bottom = -0.90
    shaft = base.hollow_cylinder(
        "SM_EscapeHatch_AccessShaft",
        (0.0, HATCH_Y, (top + bottom) * 0.5),
        0.50,
        0.445,
        top - bottom,
        mat,
        target_collection,
        48,
    )
    return shaft


def create_deep_ladder(mat, target_collection):
    parts = []
    y = HATCH_Y + 0.34
    z0, z1 = -0.82, 0.92
    for x in (-0.18, 0.18):
        parts.append(base.cylinder_between(
            "Ladder_Rail", (x, y, z0), (x, y, z1), 0.022, mat, target_collection, 14
        ))
    for i in range(11):
        z = z0 + 0.12 + i * 0.145
        parts.append(base.cylinder_between(
            "Ladder_Rung", (-0.18, y, z), (0.18, y, z), 0.018, mat, target_collection, 12
        ))
    return base.join_objects(parts, "SM_EscapeHatch_Ladder")


def create_interior_lights(emissive_mat, target_collection, render_collection):
    panels = []
    for x in (-0.405, 0.405):
        panels.append(base.add_box(
            "Hatch_Interior_LightPanel",
            (x, HATCH_Y, 0.25),
            (0.018, 0.11, 0.075),
            emissive_mat,
            target_collection,
        ))
        bpy.ops.object.light_add(type="POINT", location=(x * 0.70, HATCH_Y, 0.35))
        light = bpy.context.object
        light.name = "Hatch_Interior_WarmLight"
        light.data.energy = 55
        light.data.color = (1.0, 0.18, 0.035)
        light.data.shadow_soft_size = 0.22
        base.link_only(light, render_collection)
    return base.join_objects(panels, "SM_EscapeHatch_InteriorLights")


def create_handrails(mat, target_collection):
    parts = []
    posts = [
        (-1.35, -2.48),
        (1.35, -2.48),
        (-1.35, -0.92),
        (1.35, -0.92),
    ]
    for index, (x, y) in enumerate(posts):
        parts.append(base.add_cylinder(
            "Handrail_MountPlate",
            0.13,
            0.035,
            (x, y, SURFACE_Z + 0.025),
            mat,
            target_collection,
            24,
        ))
        parts.append(base.cylinder_between(
            "Handrail_Post",
            (x, y, SURFACE_Z + 0.045),
            (x, y, 2.05),
            0.038,
            mat,
            target_collection,
            18,
        ))
        for bolt_index in range(4):
            angle = 2.0 * math.pi * bolt_index / 4
            parts.append(base.add_cylinder(
                "Handrail_MountBolt",
                0.016,
                0.025,
                (x + 0.09 * math.cos(angle), y + 0.09 * math.sin(angle), SURFACE_Z + 0.055),
                mat,
                target_collection,
                10,
            ))

    segments = [
        ((-1.35, -2.48, 2.05), (1.35, -2.48, 2.05)),
        ((-1.35, -2.48, 1.62), (1.35, -2.48, 1.62)),
        ((-1.35, -2.48, 2.05), (-1.35, -0.92, 2.05)),
        ((1.35, -2.48, 2.05), (1.35, -0.92, 2.05)),
        ((-1.35, -2.48, 1.62), (-1.35, -0.92, 1.62)),
        ((1.35, -2.48, 1.62), (1.35, -0.92, 1.62)),
    ]
    for start, end in segments:
        parts.append(base.cylinder_between(
            "Handrail_Tube", start, end, 0.038, mat, target_collection, 18
        ))
    for x, y in posts:
        parts.append(add_uv_sphere("Handrail_RoundedJoint", (x, y, 2.05), 0.04, mat, target_collection, 16, 8))
        parts.append(add_uv_sphere("Handrail_MidJoint", (x, y, 1.62), 0.04, mat, target_collection, 16, 8))

    handrails = base.join_objects(parts, "SM_EscapeHatch_ProtectiveHandrails")
    base.smooth(handrails)
    return handrails


def create_offset_cylinder(name, origin, length, radius, mat, target_collection):
    obj = base.add_cylinder(
        name,
        radius,
        length,
        Vector(origin) + Vector((0.0, 0.0, length * 0.5)),
        mat,
        target_collection,
        24,
    )
    bpy.context.scene.cursor.location = origin
    base.set_active(obj)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR", center="MEDIAN")
    obj.rotation_mode = "QUATERNION"
    return obj


def create_offset_cylinder_y(name, origin, length, radius, mat, target_collection):
    origin = Vector(origin)
    obj = base.add_cylinder(
        name,
        radius,
        length,
        origin + Vector((0.0, length * 0.5, 0.0)),
        mat,
        target_collection,
        24,
        (-math.radians(90), 0.0, 0.0),
    )
    bpy.context.scene.cursor.location = origin
    base.set_active(obj)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR", center="MEDIAN")
    obj.rotation_mode = "QUATERNION"
    return obj


def create_hydraulic_rig(lid, housing_mat, rod_mat, target_collection):
    scene = bpy.context.scene
    scene.frame_set(1)
    base_anchor_pos = Vector((0.88, HATCH_Y - 0.34, SURFACE_Z + 0.09))
    lid_anchor_pos = Vector((0.48, HATCH_Y - 0.22, SURFACE_Z + 0.37))

    base_anchor = bpy.data.objects.new("RIG_EscapeHatch_Hydraulic_BaseAnchor", None)
    target_collection.objects.link(base_anchor)
    base_anchor.location = base_anchor_pos
    lid_anchor = bpy.data.objects.new("RIG_EscapeHatch_Hydraulic_LidAnchor", None)
    target_collection.objects.link(lid_anchor)
    lid_anchor.parent = lid
    lid_anchor.matrix_parent_inverse = Matrix.Identity(4)
    lid_anchor.location = lid.matrix_world.inverted() @ lid_anchor_pos

    bracket_parts = [
        base.add_box(
            "Hydraulic_BaseBracket",
            base_anchor_pos + Vector((0.0, 0.0, -0.035)),
            (0.13, 0.10, 0.035),
            housing_mat,
            target_collection,
        ),
        base.add_cylinder(
            "Hydraulic_BasePivot",
            0.065,
            0.18,
            base_anchor_pos,
            housing_mat,
            target_collection,
            20,
            (math.radians(90), 0.0, 0.0),
        ),
    ]
    support = base.join_objects(bracket_parts, "SM_EscapeHatch_HydraulicSupport")

    housing = create_offset_cylinder(
        "SM_EscapeHatch_HydraulicCylinder",
        base_anchor_pos,
        0.22,
        0.065,
        housing_mat,
        target_collection,
    )
    housing_track = housing.constraints.new("DAMPED_TRACK")
    housing_track.name = "Track_Lid_Attachment"
    housing_track.target = lid_anchor
    housing_track.track_axis = "TRACK_Z"

    rod = create_offset_cylinder_y(
        "SM_EscapeHatch_HydraulicRod",
        base_anchor_pos,
        1.0,
        0.028,
        rod_mat,
        target_collection,
    )
    stretch = rod.constraints.new("STRETCH_TO")
    stretch.name = "Extend_To_Lid"
    stretch.target = lid_anchor
    stretch.rest_length = 1.0
    stretch.volume = "NO_VOLUME"

    top_joint = base.add_cylinder(
        "SM_EscapeHatch_HydraulicLidPivot",
        0.065,
        0.18,
        lid_anchor_pos,
        housing_mat,
        target_collection,
        20,
        (math.radians(90), 0.0, 0.0),
    )
    top_joint.parent = lid
    top_joint.matrix_parent_inverse = Matrix.Identity(4)
    top_joint.location = lid.matrix_world.inverted() @ lid_anchor_pos
    return support, housing, rod, top_joint, base_anchor, lid_anchor


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def setup_render(render_collection):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1100
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    if scene.world.use_nodes:
        background = scene.world.node_tree.nodes.get("Background")
        if background:
            background.inputs["Color"].default_value = (0.018, 0.026, 0.038, 1.0)
            background.inputs["Strength"].default_value = 0.38

    bpy.ops.object.camera_add(location=(4.0, -5.0, 3.5))
    camera = bpy.context.object
    camera.name = "Final_Validation_Camera"
    base.link_only(camera, render_collection)
    camera.data.lens = 55
    scene.camera = camera

    lighting = [
        ((3.8, -2.0, 6.2), 1300, 4.2),
        ((-4.2, -1.0, 4.0), 950, 3.6),
        ((0.0, 4.5, 5.0), 750, 3.0),
    ]
    for index, (position, energy, size) in enumerate(lighting):
        bpy.ops.object.light_add(type="AREA", location=position)
        light = bpy.context.object
        light.name = f"Final_Validation_Area_{index+1}"
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
        look_at(light, (0.0, HATCH_Y, 1.0))
        base.link_only(light, render_collection)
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


def write_readme(export_names, materials):
    text = f"""# P-75 Submarine Final Escape Hatch Prototype

## Source inspection

The path requested in the task, `{REQUESTED_SOURCE}`, contains the submarine but no `SM_EscapeHatch_*` objects or hatch actions. To preserve the already working hatch instead of recreating it, this final upgrade uses `{HATCH_SOURCE}`, the existing hatch-bearing descendant of that submarine. Neither source file was overwritten.

The supplied attachment `{REFERENCE}` was used as a visual target. It is concept/reference imagery, not a certified mechanical design.

## Changes

- Retained the real circular hull opening, existing lid, rim, hinge, locking wheel, and 0°/45°/100° actions.
- Added a rubber watertight sealing ring and six distributed locking clamps.
- Added a lid reinforcement ring and twelve lid fasteners.
- Replaced the shallow shaft with a deeper 2.04 m hollow access shaft.
- Replaced the six-rung ladder with an eleven-rung descending ladder.
- Added warm emissive interior panels for visual depth.
- Added stainless protective handrails with four supports, mounting plates, fasteners, top rails, and mid rails.
- Replaced the static support with a constrained cylinder, extending piston rod, base bracket, and lid pivot.
- Refined hatch, hardware, stainless, rubber, shaft, ladder, and hydraulic PBR materials.

## Key object hierarchy

- `SM_Hull_Main`
- `SM_EscapeHatch_Rim`
  - stationary seal and clamps remain separately identifiable
- `SM_EscapeHatch_Lid`
  - `SM_EscapeHatch_LockingWheel`
  - `SM_EscapeHatch_LockingHandles`
  - `SM_EscapeHatch_Lid_ReinforcingRing`
  - `SM_EscapeHatch_Lid_Bolts`
  - `SM_EscapeHatch_HydraulicLidPivot`
- `SM_EscapeHatch_Hinge`
- `SM_EscapeHatch_HydraulicSupport`
- `SM_EscapeHatch_HydraulicCylinder`
- `SM_EscapeHatch_HydraulicRod`
- `SM_EscapeHatch_ProtectiveHandrails`
- `SM_EscapeHatch_AccessShaft`
- `SM_EscapeHatch_Ladder`
- `SM_EscapeHatch_InteriorLights`

## Animation

- `EscapeHatch_Open`: frame 1 = 0°, frame 30 = 45°, frame 60 = 100°.
- `EscapeHatch_Close`: frame 1 = 100°, frame 30 = 45°, frame 60 = 0°.
- The lid rotates around the actual hinge pivot at `(0.73, -1.65, 1.31)` metres.
- The wheel, handles, reinforcement, fasteners, and upper hydraulic pivot follow the lid.
- The hydraulic housing tracks the lid attachment. The piston uses a Stretch To constraint, so it remains connected and changes length throughout the motion.
- The FBX includes baked frame-by-frame animation samples because Unreal cannot reproduce Blender constraints directly.

## Materials

{os.linesep.join('- `' + name + '`' for name in materials)}

Procedural node variation remains in the `.blend`. Recreate subtle roughness/noise in Unreal materials because FBX transfers material slots and base properties, not the complete Blender shader graph.

## Unreal Engine 5.8.x import

1. Import `Submarine_Final_Prototype.fbx` with **Combine Meshes** disabled so the hull, hatch frame, lid, hydraulic parts, handrails, shaft, and ladder remain individually addressable.
2. Enable **Convert Scene** and **Convert Scene Unit**. Preserve source transforms and do not center the lid pivot.
3. For interactive VR control, use separate Static Mesh Components in `BP_Submarine_EscapeHatch` rather than relying only on the imported animation.
4. Drive `SM_EscapeHatch_Lid` local-Y rotation from 0° to 100° with a Timeline. Attach the wheel, handles, reinforcing ring, bolts, and upper pivot to the lid component.
5. Update the piston each Timeline tick using the distance between base and lid attachment points, or use the baked FBX animation as a visual reference.
6. Keep the rim, seal, clamps, handrails, access shaft, and ladder stationary.
7. Use simple collision around the rim, lid, and handrails. Avoid per-poly collision on bolts, clamps, ladder rungs, and hydraulic fittings.
8. Replace Blender point lights with restrained Unreal light components or emissive material instances inside the shaft.

## Export contents

The FBX contains {len(export_names)} exported scene nodes. Important mesh names remain separate and descriptive.

## Remaining limitations

- This is a visually plausible real-time training prototype, not an engineering-accurate P-75 hatch mechanism.
- The piston is represented as a single extendable rod inside a fixed housing; it does not simulate fluid pressure or mechanical stops.
- Blender light objects are not intended as final Unreal lighting. Use the emissive panels and Unreal lights after import.
- No submarine interior beyond the access shaft and ladder was created.

No Unreal Engine project files were modified.
"""
    with open(README, "w", encoding="utf-8") as handle:
        handle.write(text)


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.frame_set(1)

    lid = bpy.data.objects.get("SM_EscapeHatch_Lid")
    rim = bpy.data.objects.get("SM_EscapeHatch_Rim")
    hinge = bpy.data.objects.get("SM_EscapeHatch_Hinge")
    wheel = bpy.data.objects.get("SM_EscapeHatch_LockingWheel")
    handles = bpy.data.objects.get("SM_EscapeHatch_LockingHandles")
    hull = bpy.data.objects.get("SM_Hull_Main")
    sail = bpy.data.objects.get("SM_Sail")
    if not all((lid, rim, hinge, wheel, handles, hull, sail)):
        raise RuntimeError("The hatch-bearing source is missing required existing components")

    upgrade = collection("FINAL_HATCH_UPGRADE")
    backup = collection("FINAL_HATCH_UPGRADE_BACKUP")
    render_helpers = collection("FINAL_VALIDATION")
    backup.hide_render = True
    backup.hide_viewport = True

    for old_name in (
        "SM_EscapeHatch_HydraulicSupport",
        "SM_EscapeHatch_AccessShaft",
        "SM_EscapeHatch_Ladder",
    ):
        old = bpy.data.objects.get(old_name)
        if old:
            archive_object(old, backup)

    lid_mat = base.material("MAT_Final_Hatch_Lid", (0.045, 0.052, 0.060, 1.0), 0.28, 0.64, True)
    rim_mat = base.material("MAT_Final_Hatch_Rim", (0.055, 0.063, 0.070, 1.0), 0.52, 0.52, True)
    hardware_mat = base.material("MAT_Final_Hatch_Hardware", (0.16, 0.18, 0.19, 1.0), 0.62, 0.43, True)
    stainless_mat = base.material("MAT_Final_Stainless_Handrail", (0.12, 0.14, 0.15, 1.0), 0.70, 0.44, True)
    rubber_mat = base.material("MAT_Final_Watertight_Rubber", (0.008, 0.010, 0.012, 1.0), 0.0, 0.86)
    shaft_mat = base.material("MAT_Final_Shaft_Industrial", (0.025, 0.030, 0.034, 1.0), 0.25, 0.78, True)
    ladder_mat = base.material("MAT_Final_Ladder_Steel", (0.20, 0.22, 0.23, 1.0), 0.60, 0.50, True)
    hydraulic_mat = base.material("MAT_Final_Hydraulic_Housing", (0.10, 0.12, 0.13, 1.0), 0.72, 0.36, True)
    piston_mat = base.material("MAT_Final_Hydraulic_Piston", (0.28, 0.31, 0.32, 1.0), 0.80, 0.27)
    emissive_mat = create_emissive_material()

    base.assign_material(lid, lid_mat)
    base.assign_material(rim, rim_mat)
    base.assign_material(hinge, rim_mat)
    base.assign_material(wheel, hardware_mat)
    base.assign_material(handles, hardware_mat)

    seal = create_seal(rubber_mat, upgrade)
    clamps = create_clamps(hardware_mat, upgrade)
    lid_ring, lid_bolts = create_lid_reinforcement(lid, lid_mat, hardware_mat, upgrade)
    shaft = create_extended_shaft(shaft_mat, upgrade)
    ladder = create_deep_ladder(ladder_mat, upgrade)
    lights_mesh = create_interior_lights(emissive_mat, upgrade, render_helpers)
    handrails = create_handrails(stainless_mat, upgrade)
    support, cylinder, rod, lid_pivot, base_anchor, lid_anchor = create_hydraulic_rig(
        lid, hydraulic_mat, piston_mat, upgrade
    )

    camera = setup_render(render_helpers)
    render(camera, 60, RENDERS["submarine"], (8.6, -10.8, 6.6), (0.0, -0.2, 0.7), 52)
    render(camera, 1, RENDERS["closed"], (0.0, -0.45, 4.25), (0.0, HATCH_Y, 1.25), 60)
    render(camera, 30, RENDERS["partial"], (0.0, -0.45, 4.25), (0.0, HATCH_Y, 1.42), 60)
    render(camera, 60, RENDERS["open"], (0.0, -0.45, 4.25), (0.15, HATCH_Y, 1.52), 60)
    handrails.hide_render = True
    render(camera, 60, RENDERS["hydraulic"], (2.40, -3.20, 2.25), (0.76, HATCH_Y - 0.24, 1.48), 72)
    render(camera, 60, RENDERS["ladder"], (-1.55, -2.7, 3.75), (0.0, HATCH_Y + 0.12, 0.15), 60)
    handrails.hide_render = False

    improved = bpy.data.collections.get("IMPROVED_EXTERIOR")
    hatch = bpy.data.collections.get("ESCAPE_HATCH")
    export_objects = []
    for source_collection in (improved, hatch, upgrade):
        if source_collection:
            export_objects.extend(
                o for o in source_collection.objects
                if o.type in {"MESH", "EMPTY"} and not o.hide_render
            )

    render_helpers.hide_render = True
    render_helpers.hide_viewport = True
    backup.hide_render = True
    backup.hide_viewport = True
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=OUTPUT_BLEND, check_existing=False)
    export_fbx(export_objects)

    materials = [
        lid_mat.name,
        rim_mat.name,
        hardware_mat.name,
        stainless_mat.name,
        rubber_mat.name,
        shaft_mat.name,
        ladder_mat.name,
        hydraulic_mat.name,
        piston_mat.name,
        emissive_mat.name,
    ]
    write_readme([o.name for o in export_objects], materials)

    report = {
        "blender_version": bpy.app.version_string,
        "requested_source": REQUESTED_SOURCE,
        "requested_source_contains_hatch": False,
        "actual_upgrade_source": HATCH_SOURCE,
        "sources_overwritten": False,
        "reference": REFERENCE,
        "output_blend": OUTPUT_BLEND,
        "output_fbx": OUTPUT_FBX,
        "render_paths": RENDERS,
        "export_node_count": len(export_objects),
        "export_mesh_count": len([o for o in export_objects if o.type == "MESH"]),
        "hatch_position": [0.0, HATCH_Y, SURFACE_Z],
        "lid_hinge_pivot": [round(v, 5) for v in lid.location],
        "open_action": "EscapeHatch_Open" in bpy.data.actions,
        "close_action": "EscapeHatch_Close" in bpy.data.actions,
        "hydraulic_constraints": {
            "cylinder": [c.name for c in cylinder.constraints],
            "rod": [c.name for c in rod.constraints],
        },
        "materials": materials,
        "new_objects": [
            seal.name, clamps.name, lid_ring.name, lid_bolts.name,
            shaft.name, ladder.name, lights_mesh.name, handrails.name,
            support.name, cylinder.name, rod.name, lid_pivot.name,
        ],
    }
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
    print("FINAL_PROTOTYPE_BUILD_REPORT_BEGIN")
    print(json.dumps(report, indent=2))
    print("FINAL_PROTOTYPE_BUILD_REPORT_END")


if __name__ == "__main__":
    main()
