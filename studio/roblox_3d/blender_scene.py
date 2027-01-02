"""Blender-only procedural scene builder for original block-style 3D Shorts."""
from __future__ import annotations
import argparse
import json
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector

def arguments():
    values = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--idea", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--duration", type=int, default=12)
    parser.add_argument("--characters-json", required=True)
    return parser.parse_args(values)

def material(name, color, roughness=0.78):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.0)
    mat.use_nodes = True
    mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (*color, 1.0)
    mat.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value = roughness
    return mat

def cube(name, location, scale, mat, bevel=0.08):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if mat:
        obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new("Soft rounded edges", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return obj

def sphere(name, location, scale, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return obj

def make_character(prefix, x, body_mat, accent_mat, skin_mat, eye_mat):
    cube(prefix + "_body", (x, 0, 1.65), (0.95, 0.52, 1.05), body_mat)
    cube(prefix + "_head", (x, -0.015, 2.55), (1.05, 0.62, 0.92), skin_mat, 0.13)
    cube(prefix + "_left_arm", (x - 0.62, 0, 1.72), (0.28, 0.34, 0.95), accent_mat)
    arm = cube(prefix + "_right_arm", (x + 0.62, 0, 1.72), (0.28, 0.34, 0.95), accent_mat)
    cube(prefix + "_left_leg", (x - 0.24, 0.02, 0.78), (0.32, 0.4, 0.8), accent_mat)
    cube(prefix + "_right_leg", (x + 0.24, 0.02, 0.78), (0.32, 0.4, 0.8), accent_mat)
    for side, offset in (("left", -0.23), ("right", 0.23)):
        sphere(prefix + "_" + side + "_eye", (x + offset, -0.337, 2.62), (0.075, 0.035, 0.105), eye_mat)
    mouth = cube(prefix + "_mouth", (x, -0.355, 2.34), (0.24, 0.045, 0.07), eye_mat, 0.025)
    # A separate shoulder pivot gives a simple readable wave gesture.
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(x + 0.62, 0, 2.15))
    pivot = bpy.context.object
    pivot.name = prefix + "_wave_pivot"
    arm.parent = pivot
    arm.matrix_parent_inverse = pivot.matrix_world.inverted()
    return pivot, mouth

def animate_wave(pivot, end_frame, start_frame=1):
    for frame, angle in ((start_frame, 0), (start_frame + 12, -62),
                         (start_frame + 22, -45), (start_frame + 32, -62),
                         (end_frame, 0)):
        pivot.rotation_euler[1] = math.radians(angle)
        pivot.keyframe_insert(data_path="rotation_euler", frame=frame)

def animate_mouth(mouth, end_frame, start_frame=1):
    frame = start_frame
    opened = False
    while frame <= end_frame:
        mouth.scale.z = 2.1 if opened else 0.8
        mouth.keyframe_insert(data_path="scale", frame=frame)
        opened = not opened
        frame += 7
    mouth.scale.z = 0.8
    mouth.keyframe_insert(data_path="scale", frame=end_frame)

def add_tree(x, y, trunk_mat, leaf_mat, size=1.0):
    cube("Tree trunk", (x, y, 1.1 * size), (0.34 * size, 0.34 * size, 2.2 * size), trunk_mat)
    sphere("Tree crown", (x, y, 2.55 * size), (0.95 * size, 0.8 * size, 1.0 * size), leaf_mat)

def aim(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()

def main():
    args = arguments()
    profile_path = Path(args.characters_json)
    profiles = json.loads(profile_path.read_text(encoding="utf-8"))
    hero_profile = profiles["hero"]
    friend_profile = profiles["friend"]
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.render.fps = 24
    scene.frame_end = args.duration * scene.render.fps - 1
    scene.render.resolution_x = 720
    scene.render.resolution_y = 1280
    scene.render.resolution_percentage = 100
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys() else "BLENDER_EEVEE"
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.filepath = str(Path(args.output).resolve())
    scene.world.color = (0.08, 0.08, 0.08)

    ground = material("Forest floor", (0.12, 0.22, 0.13))
    bark = material("Tree bark", (0.22, 0.11, 0.06))
    green = material("Leaf green", (0.12, 0.34, 0.16))
    def profile_material(profile, key, fallback):
        color = profile.get(key, fallback)
        if not isinstance(color, list) or len(color) != 3:
            raise ValueError(f"Character profile {key} must be an RGB list of three values.")
        if any(not isinstance(channel, (int, float)) or not 0 <= channel <= 1 for channel in color):
            raise ValueError(f"Character profile {key} channels must be between 0 and 1.")
        return material(f"{profile.get('id', 'Character')} {key}", tuple(color))

    hero_body = profile_material(hero_profile, "body_color", (0.08, 0.42, 0.52))
    hero_accent = profile_material(hero_profile, "accent_color", (0.95, 0.62, 0.16))
    hero_skin = profile_material(hero_profile, "skin_color", (0.88, 0.62, 0.40))
    friend_body = profile_material(friend_profile, "body_color", (0.95, 0.62, 0.16))
    friend_accent = profile_material(friend_profile, "accent_color", (0.08, 0.42, 0.52))
    friend_skin = profile_material(friend_profile, "skin_color", (0.88, 0.62, 0.40))
    dark = material("Eyes", (0.025, 0.025, 0.03))
    cube("Ground", (0, 0, -0.15), (18, 18, 0.3), ground, 0.0)
    for x, y, size in ((-4, 2, 1.1), (3.8, 2.8, 1.25), (-3.5, -1.5, 0.8), (4.1, -1.2, 0.9)):
        add_tree(x, y, bark, green, size)

    hero_id = str(hero_profile.get("id", "LunaHero"))
    friend_id = str(friend_profile.get("id", "StoryFriend"))
    hero_pivot, hero_mouth = make_character(hero_id, float(hero_profile.get("x", -0.85)), hero_body, hero_accent, hero_skin, dark)
    friend_pivot, friend_mouth = make_character(friend_id, float(friend_profile.get("x", 1.05)), friend_body, friend_accent, friend_skin, dark)
    animate_wave(hero_pivot, scene.frame_end, 1)
    animate_wave(friend_pivot, scene.frame_end, 18)
    animate_mouth(hero_mouth, scene.frame_end, 1)
    animate_mouth(friend_mouth, scene.frame_end, 30)

    bpy.ops.object.light_add(type="AREA", location=(0, -5, 8))
    key = bpy.context.object
    key.data.energy = 1250
    key.data.shape = "DISK"
    key.data.size = 7
    aim(key, (0, 0, 1.5))
    bpy.ops.object.light_add(type="AREA", location=(4, 3, 5))
    rim = bpy.context.object
    rim.data.energy = 900
    rim.data.size = 5
    aim(rim, (0, 0, 1.8))

    # Three real camera cuts make the vertical short feel like a sequence,
    # rather than one static scene with a slow pan.
    def add_camera(name, location, target, lens):
        bpy.ops.object.camera_add(location=location)
        camera = bpy.context.object
        camera.name = name
        camera.data.lens = lens
        aim(camera, target)
        return camera

    wide_camera = add_camera("Camera_Wide_TwoShot", (0, -11.5, 4.2), (0, 0, 1.55), 42)
    hero_camera = add_camera("Camera_Hero_CloseUp", (-1.05, -7.0, 3.25), (-0.85, 0, 2.15), 55)
    friend_camera = add_camera("Camera_Friend_CloseUp", (1.2, -7.0, 3.25), (1.05, 0, 2.15), 55)

    # Use generated story timing and camera choices when a shot plan is supplied.
    # The fallback keeps the original three-shot template for prompt-only runs.
    scene.camera = wide_camera
    if args.shot_plan:
        shot_plan = json.loads(Path(args.shot_plan).read_text(encoding="utf-8"))
        shots = shot_plan.get("shots")
        if not isinstance(shots, list) or not shots:
            raise ValueError("Shot plan must contain a non-empty shots list.")
        camera_by_id = {
            "wide": wide_camera,
            "hero_close": hero_camera,
            "friend_close": friend_camera,
            "over_shoulder": wide_camera,
            "detail": hero_camera,
        }
        for shot_index, shot in enumerate(shots, start=1):
            camera_id = shot.get("camera", {}).get("id", "wide")
            camera = camera_by_id.get(camera_id, wide_camera)
            frame = max(1, round(float(shot.get("start_seconds", 0)) * scene.render.fps) + 1)
            marker = scene.timeline_markers.new(f"{shot_index:02d}_{shot.get('shot_id', 'SHOT')}", frame=frame)
            marker.camera = camera
        print(f"[LUNAVIKO 3D] Applied {len(shots)} story-driven camera shots.")
    else:
        total_frames = scene.frame_end
        shot_two = max(2, round(total_frames * 0.34))
        shot_three = max(shot_two + 1, round(total_frames * 0.68))
        for name, frame, camera in (
            ("01_WIDE_ESTABLISH", 1, wide_camera),
            ("02_HERO_REACTION", shot_two, hero_camera),
            ("03_FRIEND_REACTION", shot_three, friend_camera),
        ):
            marker = scene.timeline_markers.new(name, frame=frame)
            marker.camera = camera
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "Medium High Contrast"
    scene.frame_set(1)
    print("[LUNAVIKO 3D] Story premise:", args.idea)
    print("[LUNAVIKO 3D] Rendering vertical 720x1280 draft:", scene.render.filepath)
    bpy.ops.render.render(animation=True)

if __name__ == "__main__":
    main()
