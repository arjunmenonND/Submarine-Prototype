import bpy
import json
import math
import os
import sys
import numpy as np
from mathutils import Vector


TOOLS_DIR = r"C:\UE Projects\Submarine_Prototype\Tools\blender"
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
import build_escape_hatch as base


SOURCE = r"C:\Users\menon\Downloads\Sub\Final_Prototype\NoRailing\Submarine_Final_Prototype_NoRailing.blend"
OUTPUT_DIR = r"C:\Users\menon\Downloads\Sub\Final_Prototype\PBR_Textured"
TEXTURE_DIR = os.path.join(OUTPUT_DIR, "Textures")
OUTPUT_BLEND = os.path.join(OUTPUT_DIR, "Submarine_Final_Prototype_PBR.blend")
OUTPUT_FBX = os.path.join(OUTPUT_DIR, "Submarine_Final_Prototype_PBR.fbx")
README = os.path.join(OUTPUT_DIR, "README.md")
REPORT = r"C:\UE Projects\Submarine_Prototype\Verification\PBR_Textured_Build_Report.json"

RENDERS = {
    "complete": os.path.join(OUTPUT_DIR, "Submarine_PBR_Complete.png"),
    "hatch_closeup": os.path.join(OUTPUT_DIR, "EscapeHatch_PBR_Closeup.png"),
    "hatch_open": os.path.join(OUTPUT_DIR, "EscapeHatch_PBR_Open.png"),
    "hatch_closed": os.path.join(OUTPUT_DIR, "EscapeHatch_PBR_Closed.png"),
}


def tile_noise(x, y, phase=0.0):
    return (
        0.38 * np.sin(2.0 * np.pi * (3.0 * x + phase)) * np.cos(2.0 * np.pi * (4.0 * y - phase))
        + 0.24 * np.sin(2.0 * np.pi * (11.0 * x + 7.0 * y + phase))
        + 0.18 * np.cos(2.0 * np.pi * (23.0 * x - 17.0 * y + phase * 0.5))
        + 0.11 * np.sin(2.0 * np.pi * (53.0 * x + 41.0 * y))
        + 0.07 * np.cos(2.0 * np.pi * (97.0 * x - 83.0 * y))
    )


def seam_pattern(x, y, columns=4, rows=3):
    fx = np.mod(x * columns, 1.0)
    fy = np.mod(y * rows, 1.0)
    dx = np.minimum(fx, 1.0 - fx)
    dy = np.minimum(fy, 1.0 - fy)
    vertical = np.exp(-np.square(dx / 0.016))
    horizontal = np.exp(-np.square(dy / 0.014))
    return np.clip(vertical + horizontal, 0.0, 1.0)


def normal_from_height(height, strength):
    gy, gx = np.gradient(height)
    nx = -gx * height.shape[1] * strength
    ny = -gy * height.shape[0] * strength
    nz = np.ones_like(height)
    length = np.sqrt(nx * nx + ny * ny + nz * nz)
    normal = np.stack((nx / length, ny / length, nz / length), axis=-1)
    return normal * 0.5 + 0.5


def save_map(filename, data, colorspace="Non-Color"):
    height, width = data.shape[:2]
    if data.ndim == 2:
        rgb = np.repeat(data[..., None], 3, axis=2)
    else:
        rgb = data
    rgba = np.empty((height, width, 4), dtype=np.float32)
    rgba[..., :3] = np.clip(rgb, 0.0, 1.0).astype(np.float32)
    rgba[..., 3] = 1.0
    image = bpy.data.images.new(filename, width=width, height=height, alpha=True, float_buffer=False)
    image.pixels.foreach_set(rgba.ravel())
    path = os.path.join(TEXTURE_DIR, filename)
    image.filepath_raw = path
    image.file_format = "PNG"
    image.save()
    if colorspace:
        try:
            image.colorspace_settings.name = colorspace
        except TypeError:
            pass
    image.filepath = path
    return image, path


def generate_hull_maps(size=2048):
    u = (np.arange(size, dtype=np.float32) + 0.5) / size
    x = u[None, :]
    y = u[:, None]
    noise = tile_noise(x, y, 0.17)
    seams = seam_pattern(x, y, 4, 3)
    fine_scratches = np.power(np.clip(np.sin(2.0 * np.pi * (181.0 * x + 3.0 * np.sin(2.0 * np.pi * y))), 0.0, 1.0), 18.0)
    streak_mask = np.power(np.clip(0.5 + 0.5 * np.sin(2.0 * np.pi * (13.0 * x + 0.6 * np.sin(2.0 * np.pi * y))), 0.0, 1.0), 5.0)
    streaks = streak_mask * np.square(np.clip(y - 0.45, 0.0, 0.55))

    luminance = 0.067 + 0.012 * noise - 0.020 * seams + 0.010 * streaks + 0.006 * fine_scratches
    base_color = np.stack((luminance * 0.88, luminance * 0.96, luminance * 1.02), axis=-1)
    base_image, base_path = save_map("Hull_BaseColor_2K.png", base_color, "sRGB")
    del base_color

    roughness = np.clip(0.73 + 0.055 * noise + 0.075 * streaks - 0.025 * seams, 0.60, 0.86)
    rough_image, rough_path = save_map("Hull_Roughness_2K.png", roughness)
    del roughness

    metallic = np.clip(0.24 + 0.035 * noise + 0.055 * seams, 0.16, 0.35)
    metal_image, metal_path = save_map("Hull_Metallic_2K.png", metallic)
    del metallic

    height = 0.010 * noise - 0.016 * seams + 0.0015 * fine_scratches + 0.002 * streaks
    normal = normal_from_height(height, 0.012)
    normal_image, normal_path = save_map("Hull_Normal_2K.png", normal)
    return {
        "BaseColor": (base_image, base_path),
        "Roughness": (rough_image, rough_path),
        "Metallic": (metal_image, metal_path),
        "Normal": (normal_image, normal_path),
    }


def generate_hatch_maps(size=1024):
    u = (np.arange(size, dtype=np.float32) + 0.5) / size
    x = u[None, :]
    y = u[:, None]
    noise = tile_noise(x, y, 0.43)
    scratches = np.power(np.clip(0.5 + 0.5 * np.sin(2.0 * np.pi * (137.0 * x + 5.0 * y)), 0.0, 1.0), 16.0)
    pits = np.power(np.clip(tile_noise(x, y, 1.1), 0.0, 1.0), 5.0)
    radial = np.sqrt(np.square(x - 0.5) + np.square(y - 0.5))
    edge_wear = np.exp(-np.square((radial - 0.44) / 0.035))

    base_l = 0.085 + 0.016 * noise + 0.045 * edge_wear + 0.008 * scratches - 0.012 * pits
    base_color = np.stack((base_l * 0.90, base_l * 0.98, base_l * 1.04), axis=-1)
    base_image, base_path = save_map("Hatch_BaseColor_1K.png", base_color, "sRGB")
    del base_color

    roughness = np.clip(0.62 + 0.075 * noise - 0.15 * edge_wear + 0.045 * pits, 0.38, 0.78)
    rough_image, rough_path = save_map("Hatch_Roughness_1K.png", roughness)
    del roughness

    metallic = np.clip(0.48 + 0.08 * noise + 0.30 * edge_wear, 0.34, 0.86)
    metal_image, metal_path = save_map("Hatch_Metallic_1K.png", metallic)
    del metallic

    height = 0.009 * noise + 0.0015 * scratches - 0.006 * pits + 0.002 * edge_wear
    normal_image, normal_path = save_map("Hatch_Normal_1K.png", normal_from_height(height, 0.018))
    return {
        "BaseColor": (base_image, base_path),
        "Roughness": (rough_image, rough_path),
        "Metallic": (metal_image, metal_path),
        "Normal": (normal_image, normal_path),
    }


def generate_hardware_maps(size=1024):
    u = (np.arange(size, dtype=np.float32) + 0.5) / size
    x = u[None, :]
    y = u[:, None]
    broad = tile_noise(x, y, 0.72)
    brushing = 0.55 * np.sin(2.0 * np.pi * 173.0 * y) + 0.25 * np.sin(2.0 * np.pi * 311.0 * y)
    wear = np.power(np.clip(0.5 + 0.5 * np.sin(2.0 * np.pi * (19.0 * x + 7.0 * y)), 0.0, 1.0), 10.0)

    base_l = 0.145 + 0.025 * broad + 0.014 * brushing + 0.020 * wear
    base_color = np.stack((base_l * 0.90, base_l * 0.97, base_l * 1.02), axis=-1)
    base_image, base_path = save_map("Hardware_BaseColor_1K.png", base_color, "sRGB")
    del base_color
    rough_image, rough_path = save_map("Hardware_Roughness_1K.png", np.clip(0.46 + 0.055 * broad + 0.035 * brushing, 0.34, 0.60))
    metal_image, metal_path = save_map("Hardware_Metallic_1K.png", np.clip(0.76 + 0.08 * broad, 0.62, 0.88))
    normal_image, normal_path = save_map("Hardware_Normal_1K.png", normal_from_height(0.007 * broad + 0.002 * brushing + 0.002 * wear, 0.012))
    return {
        "BaseColor": (base_image, base_path),
        "Roughness": (rough_image, rough_path),
        "Metallic": (metal_image, metal_path),
        "Normal": (normal_image, normal_path),
    }


def generate_propeller_maps(size=1024):
    u = (np.arange(size, dtype=np.float32) + 0.5) / size
    x = u[None, :]
    y = u[:, None]
    noise = tile_noise(x, y, 1.37)
    brushing = np.sin(2.0 * np.pi * (97.0 * x + 3.0 * np.sin(2.0 * np.pi * y)))
    darkening = np.power(np.clip(tile_noise(x, y, 2.2), 0.0, 1.0), 4.0)

    red = 0.23 + 0.025 * noise - 0.028 * darkening
    green = 0.135 + 0.018 * noise - 0.020 * darkening
    blue = 0.050 + 0.008 * noise - 0.006 * darkening
    base_color = np.stack((red, green, blue), axis=-1)
    base_image, base_path = save_map("Propeller_BaseColor_1K.png", base_color, "sRGB")
    del base_color
    rough_image, rough_path = save_map("Propeller_Roughness_1K.png", np.clip(0.52 + 0.055 * noise + 0.035 * darkening, 0.40, 0.66))
    metal_image, metal_path = save_map("Propeller_Metallic_1K.png", np.clip(0.82 + 0.055 * noise, 0.72, 0.90))
    normal_image, normal_path = save_map("Propeller_Normal_1K.png", normal_from_height(0.006 * noise + 0.002 * brushing, 0.012))
    return {
        "BaseColor": (base_image, base_path),
        "Roughness": (rough_image, rough_path),
        "Metallic": (metal_image, metal_path),
        "Normal": (normal_image, normal_path),
    }


def create_pbr_material(name, maps, normal_strength):
    old = bpy.data.materials.get(name)
    if old:
        bpy.data.materials.remove(old, do_unlink=True)
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    for node in list(nodes):
        nodes.remove(node)
    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (520, 0)
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.location = (260, 0)
    shader.inputs["Base Color"].default_value = (0.04, 0.045, 0.05, 1.0)
    shader.inputs["Roughness"].default_value = 0.65
    shader.inputs["Metallic"].default_value = 0.25
    links.new(shader.outputs["BSDF"], output.inputs["Surface"])

    y_positions = {"BaseColor": 300, "Roughness": 100, "Metallic": -100, "Normal": -300}
    texture_nodes = {}
    for map_type, (image, path) in maps.items():
        node = nodes.new("ShaderNodeTexImage")
        node.name = f"TEX_{map_type}"
        node.label = os.path.basename(path)
        node.image = image
        node.interpolation = "Linear"
        node.extension = "REPEAT"
        node.location = (-520, y_positions[map_type])
        texture_nodes[map_type] = node
    links.new(texture_nodes["BaseColor"].outputs["Color"], shader.inputs["Base Color"])
    links.new(texture_nodes["Roughness"].outputs["Color"], shader.inputs["Roughness"])
    links.new(texture_nodes["Metallic"].outputs["Color"], shader.inputs["Metallic"])
    normal_node = nodes.new("ShaderNodeNormalMap")
    normal_node.location = (-80, -260)
    normal_node.inputs["Strength"].default_value = normal_strength
    links.new(texture_nodes["Normal"].outputs["Color"], normal_node.inputs["Color"])
    links.new(normal_node.outputs["Normal"], shader.inputs["Normal"])
    return material


def geometry_signature(objects):
    return {
        obj.name: {
            "vertices": len(obj.data.vertices),
            "polygons": len(obj.data.polygons),
            "location": [round(v, 7) for v in obj.location],
            "rotation": [round(v, 7) for v in obj.rotation_euler],
            "scale": [round(v, 7) for v in obj.scale],
        }
        for obj in objects if obj.type == "MESH"
    }


def assign_material(obj, material):
    if obj.type != "MESH":
        return
    obj.data.materials.clear()
    obj.data.materials.append(material)


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def setup_render():
    scene = bpy.context.scene
    helpers = bpy.data.collections.new("PBR_VALIDATION")
    scene.collection.children.link(helpers)
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1100
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    if scene.world.use_nodes:
        background = scene.world.node_tree.nodes.get("Background")
        if background:
            background.inputs["Color"].default_value = (0.012, 0.018, 0.026, 1.0)
            background.inputs["Strength"].default_value = 0.30
    bpy.ops.object.camera_add(location=(8.5, -10.5, 6.4))
    camera = bpy.context.object
    camera.name = "PBR_Validation_Camera"
    camera.data.lens = 52
    base.link_only(camera, helpers)
    scene.camera = camera
    for index, (position, energy, size, color) in enumerate((
        ((5.0, -3.0, 7.0), 1500, 4.5, (0.78, 0.88, 1.0)),
        ((-4.0, -1.0, 4.5), 950, 3.5, (0.45, 0.62, 1.0)),
        ((0.0, 5.0, 5.5), 900, 3.2, (1.0, 0.68, 0.45)),
    )):
        bpy.ops.object.light_add(type="AREA", location=position)
        light = bpy.context.object
        light.name = f"PBR_Validation_Light_{index+1}"
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
        light.data.color = color
        look_at(light, (0.0, -0.8, 0.8))
        base.link_only(light, helpers)
    return camera, helpers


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
        path_mode="RELATIVE",
        embed_textures=False,
    )


def main():
    os.makedirs(TEXTURE_DIR, exist_ok=True)
    scene = bpy.context.scene
    export_objects = []
    for name in ("IMPROVED_EXTERIOR", "ESCAPE_HATCH", "FINAL_HATCH_UPGRADE"):
        collection = bpy.data.collections.get(name)
        if collection:
            export_objects.extend(
                obj for obj in collection.objects
                if obj.type in {"MESH", "EMPTY"} and not obj.hide_render
            )
    meshes = [obj for obj in export_objects if obj.type == "MESH"]
    before_signature = geometry_signature(meshes)
    missing_uvs = [obj.name for obj in meshes if len(obj.data.uv_layers) == 0]
    if missing_uvs:
        raise RuntimeError(f"Visible export meshes lack UVs; no destructive correction attempted: {missing_uvs}")

    # Establish the output blend location before assigning relative external paths.
    bpy.ops.wm.save_as_mainfile(filepath=OUTPUT_BLEND, check_existing=False)

    hull_maps = generate_hull_maps(2048)
    hatch_maps = generate_hatch_maps(1024)
    hardware_maps = generate_hardware_maps(1024)
    propeller_maps = generate_propeller_maps(1024)
    hull_material = create_pbr_material("M_PBR_Hull_2K", hull_maps, 0.18)
    hatch_material = create_pbr_material("M_PBR_Hatch_1K", hatch_maps, 0.22)
    hardware_material = create_pbr_material("M_PBR_Hardware_1K", hardware_maps, 0.15)
    propeller_material = create_pbr_material("M_PBR_Propeller_1K", propeller_maps, 0.15)

    groups = {"Hull": [], "Hatch": [], "Hardware": [], "Propeller": [], "PreservedSpecial": []}
    for obj in meshes:
        name = obj.name
        if name == "SM_EscapeHatch_WatertightSeal" or name == "SM_EscapeHatch_InteriorLights":
            groups["PreservedSpecial"].append(name)
        elif name.startswith("SM_Propeller_Blade_") or name in {"SM_Propeller_Hub", "SM_Propeller_Cap"}:
            assign_material(obj, propeller_material)
            groups["Propeller"].append(name)
        elif name.startswith("SM_Mast_") or name == "SM_Propeller_Shaft" or any(token in name for token in (
            "Hinge", "Locking", "Hydraulic", "Lid_Bolts", "Ladder"
        )):
            assign_material(obj, hardware_material)
            groups["Hardware"].append(name)
        elif name.startswith("SM_EscapeHatch_"):
            assign_material(obj, hatch_material)
            groups["Hatch"].append(name)
        else:
            assign_material(obj, hull_material)
            groups["Hull"].append(name)

    # Make all texture paths portable relative to the new blend.
    all_maps = [hull_maps, hatch_maps, hardware_maps, propeller_maps]
    texture_files = []
    for map_set in all_maps:
        for image, absolute_path in map_set.values():
            image.filepath = "//Textures/" + os.path.basename(absolute_path)
            texture_files.append(absolute_path)

    after_signature = geometry_signature(meshes)
    geometry_unchanged = before_signature == after_signature
    if not geometry_unchanged:
        raise RuntimeError("Geometry or transforms changed during material work")

    camera, helpers = setup_render()
    render(camera, 1, RENDERS["complete"], (8.6, -10.8, 6.6), (0.0, -0.2, 0.65), 52)
    render(camera, 1, RENDERS["hatch_closeup"], (3.2, -4.5, 3.0), (0.0, -1.45, 1.25), 65)
    render(camera, 60, RENDERS["hatch_open"], (3.45, -5.0, 3.35), (0.10, -1.20, 1.35), 54)
    render(camera, 1, RENDERS["hatch_closed"], (3.45, -5.0, 3.35), (0.0, -1.42, 1.25), 54)

    helpers.hide_viewport = True
    helpers.hide_render = True
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=OUTPUT_BLEND, check_existing=False)
    export_fbx(export_objects)

    readme = f"""# Textured Submarine Final Prototype

## Overview

The latest no-railing model was preserved and upgraded with external PBR texture sets based on the supplied hull and escape-hatch visual references. The reference showcase images were not applied directly.

## Texture sets

- `M_PBR_Hull_2K`: 2048 x 2048 Base Color, Roughness, Metallic, and tangent-space Normal maps.
- `M_PBR_Hatch_1K`: 1024 x 1024 gunmetal hatch maps.
- `M_PBR_Hardware_1K`: 1024 x 1024 brushed dark-metal maps for masts, hinge, locking hardware, ladder, and hydraulics.
- `M_PBR_Propeller_1K`: 1024 x 1024 muted bronze maps.
- The watertight rubber seal and emissive shaft lights retain their specialized procedural materials.

All PNG maps are external in the `Textures` folder and referenced through relative Blender paths. The maps contain restrained tileable tonal variation, panel seams, fine scratches, staining, brushed-metal detail, and normal information without heavy rust.

## Unreal Engine 5.8.x import

1. Import `Submarine_Final_Prototype_PBR.fbx` with **Combine Meshes** disabled if the hatch and other parts must remain independently controllable.
2. Import the PNG maps from the adjacent `Textures` folder.
3. Set Base Color textures to sRGB. Disable sRGB for Roughness, Metallic, and Normal maps.
4. Set Normal maps to **Normal Map** compression and connect RGB to the material Normal input.
5. Connect the grayscale Roughness and Metallic maps to their corresponding material inputs.
6. Preserve the lid source transform and hinge pivot; do not center imported pivots.
7. Use the baked Open/Close FBX actions only as references if the interactive hatch is driven by a Blueprint Timeline.

## Preservation

- Geometry, mesh names, transforms, dimensions, UVs, hatch pivot, hydraulic rig, opening, and Open/Close actions were preserved.
- No railing was recreated.
- No Unreal Engine files were modified.
"""
    with open(README, "w", encoding="utf-8") as handle:
        handle.write(readme)

    report = {
        "blender_version": bpy.app.version_string,
        "source": SOURCE,
        "source_overwritten": False,
        "output_blend": OUTPUT_BLEND,
        "output_fbx": OUTPUT_FBX,
        "texture_directory": TEXTURE_DIR,
        "texture_files": texture_files,
        "texture_count": len(texture_files),
        "materials": [hull_material.name, hatch_material.name, hardware_material.name, propeller_material.name],
        "object_groups": groups,
        "geometry_and_transforms_unchanged": geometry_unchanged,
        "missing_uvs": missing_uvs,
        "lid_pivot": [round(v, 5) for v in bpy.data.objects["SM_EscapeHatch_Lid"].location],
        "open_action_present": "EscapeHatch_Open" in bpy.data.actions,
        "close_action_present": "EscapeHatch_Close" in bpy.data.actions,
        "renders": RENDERS,
        "export_mesh_count": len(meshes),
    }
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
    print("PBR_TEXTURED_BUILD_REPORT_BEGIN")
    print(json.dumps(report, indent=2))
    print("PBR_TEXTURED_BUILD_REPORT_END")


if __name__ == "__main__":
    main()
