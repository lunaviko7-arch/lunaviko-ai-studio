"""Blender-only procedural scene builder for original block-style 3D Shorts."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import shutil
import subprocess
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
    parser.add_argument("--shot-plan", default=None)
    parser.add_argument("--viseme-json", default=None)
    parser.add_argument("--environment-json", default=None)
    parser.add_argument("--project-file", default=None)
    parser.add_argument("--quality", choices=("preview", "premium"), default="premium")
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

def parent_keep_transform(obj, parent):
    """Parent an object without changing its world-space placement."""
    world = obj.matrix_world.copy()
    obj.parent = parent
    obj.matrix_world = world


def make_character(prefix, x, body_mat, accent_mat, skin_mat, eye_mat):
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(x, 0, 0))
    root = bpy.context.object
    root.name = prefix + "_root"

    body = cube(prefix + "_body", (x, 0, 1.65), (0.95, 0.52, 1.05), body_mat)
    head = cube(prefix + "_head", (x, -0.015, 2.55), (1.05, 0.62, 0.92), skin_mat, 0.13)

    # Limb pivots form a simple reusable hierarchy for gait and gestures.
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(x + 0.62, 0, 2.15))
    arm_pivot = bpy.context.object
    arm_pivot.name = prefix + "_right_arm_pivot"
    arm = cube(prefix + "_right_arm", (x + 0.62, 0, 1.72), (0.28, 0.34, 0.95), accent_mat)
    parent_keep_transform(arm, arm_pivot)

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(x - 0.62, 0, 2.15))
    left_arm_pivot = bpy.context.object
    left_arm_pivot.name = prefix + "_left_arm_pivot"
    left_arm = cube(prefix + "_left_arm", (x - 0.62, 0, 1.72), (0.28, 0.34, 0.95), accent_mat)
    parent_keep_transform(left_arm, left_arm_pivot)

    leg_pivots = []
    for side, offset in (("left", -0.24), ("right", 0.24)):
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(x + offset, 0.02, 1.15))
        pivot = bpy.context.object
        pivot.name = prefix + "_" + side + "_leg_pivot"
        leg = cube(prefix + "_" + side + "_leg", (x + offset, 0.02, 0.78), (0.32, 0.4, 0.8), accent_mat)
        parent_keep_transform(leg, pivot)
        leg_pivots.append(pivot)

    eyes = []
    brows = []
    for side, offset in (("left", -0.23), ("right", 0.23)):
        eye = sphere(prefix + "_" + side + "_eye", (x + offset, -0.337, 2.62), (0.075, 0.035, 0.105), eye_mat)
        eyes.append(eye)
        brow = cube(prefix + "_" + side + "_brow", (x + offset, -0.35, 2.79), (0.17, 0.045, 0.045), eye_mat, 0.018)
        brows.append(brow)
    mouth = cube(prefix + "_mouth", (x, -0.355, 2.34), (0.24, 0.045, 0.07), eye_mat, 0.025)
    tuft = cube(prefix + "_hair_tuft", (x, -0.02, 3.04), (0.22, 0.38, 0.18), accent_mat, 0.06)

    # Keep the body assembly under one movable character root.
    for obj in (body, head, *eyes, *brows, mouth, tuft):
        parent_keep_transform(obj, root)
    parent_keep_transform(arm_pivot, root)
    parent_keep_transform(left_arm_pivot, root)
    for pivot in leg_pivots:
        parent_keep_transform(pivot, root)
    root.location.z = -0.38  # Align feet with the ground plane at z=0.
    return root, arm_pivot, left_arm_pivot, leg_pivots, mouth, eyes, brows, tuft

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

def animate_dialogue_mouth(mouth, start_frame, end_frame, narration):
    """Approximate mouth-open cues across a narration line; not audio/phoneme sync."""
    words = str(narration or "").split()
    if not words or end_frame <= start_frame:
        return
    weights = [max(1, sum(char.isalnum() for char in word)) for word in words]
    total = sum(weights)
    span = end_frame - start_frame
    cursor = float(start_frame)
    mouth.scale.z = 0.75
    mouth.keyframe_insert(data_path="scale", index=2, frame=start_frame)
    for word, weight in zip(words, weights):
        word_end = cursor + span * weight / total
        mid = (cursor + word_end) / 2
        mouth.scale.z = 1.9
        mouth.keyframe_insert(data_path="scale", frame=max(start_frame, round(mid)))
        mouth.scale.z = 0.75
        mouth.keyframe_insert(data_path="scale", frame=max(start_frame, round(word_end)))
        cursor = word_end
    mouth.scale.z = 0.75
    mouth.keyframe_insert(data_path="scale", frame=end_frame)



def animate_viseme_events(mouth, events, start_frame, end_frame):
    """Apply timestamped viseme cues to the jaw channel without changing expression width."""
    shapes = {"rest": 0.72, "closed": 0.72, "teeth_lip": 0.9, "tongue": 1.0,
              "mid": 1.25, "round": 1.35, "wide": 1.45, "open": 1.85}
    for event in events:
        frame = max(start_frame, int(event.get("frame", start_frame)) + 1)
        stop = min(end_frame, max(frame + 1, int(event.get("end_frame", frame + 1))))
        if frame >= end_frame:
            continue
        scale = shapes.get(str(event.get("viseme", "mid")), shapes["mid"])
        mouth.scale.z = scale
        mouth.keyframe_insert(data_path="scale", index=2, frame=frame)
        mouth.scale.z = 0.75
        mouth.keyframe_insert(data_path="scale", index=2, frame=stop)


def apply_environment_keyframes(scene, sun, key, rim, data):
    """Apply bounded story environment changes to world and light energy."""
    if not isinstance(data, dict):
        raise ValueError("Environment keyframe file must contain an object.")
    fog_object = None
    fog_density_socket = None
    if data.get("keyframes"):
        fog_material = bpy.data.materials.new("LUNAVIKO_Atmosphere_Volume")
        fog_material.use_nodes = True
        nodes = fog_material.node_tree.nodes
        nodes.clear()
        volume = nodes.new("ShaderNodeVolumePrincipled")
        output = nodes.new("ShaderNodeOutputMaterial")
        fog_material.node_tree.links.new(volume.outputs["Volume"], output.inputs["Volume"])
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 5))
        fog_object = bpy.context.object
        fog_object.name = "LUNAVIKO_Atmosphere_Fog"
        fog_object.dimensions = (24, 24, 12)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        fog_object.data.materials.append(fog_material)
        fog_density_socket = volume.inputs["Density"]
        fog_density_socket.default_value = 0.0
    for item in data.get("keyframes", []):
        profile = item.get("profile", {})
        frame = max(1, int(item.get("frame", 1)) + 1)
        weather = profile.get("weather", "clear")
        time = profile.get("time_of_day", "day")
        palette = {
            "night": (0.025, 0.035, 0.09),
            "golden_hour": (0.22, 0.12, 0.06),
            "overcast": (0.12, 0.14, 0.18),
            "day": (0.08, 0.08, 0.08),
        }
        scene.world.color = palette.get(time, palette["day"])
        scene.world.keyframe_insert(data_path="color", frame=frame)
        ambient = float(profile.get("ambient_strength", 0.45))
        weather_factor = 0.55 if weather in {"storm", "rain", "mist"} else 1.0
        sun.data.energy = max(0.15, 2.2 * (0.35 + ambient) * weather_factor)
        sun.data.keyframe_insert(data_path="energy", frame=frame)
        key.data.energy = max(120.0, 950.0 * (0.35 + ambient))
        key.data.keyframe_insert(data_path="energy", frame=frame)
        rim.data.energy = max(100.0, 900.0 * (0.4 + ambient))
        rim.data.keyframe_insert(data_path="energy", frame=frame)
        if fog_density_socket is not None:
            fog_density_socket.default_value = min(0.025, max(0.0, float(profile.get("fog_density", 0.0)) * 0.025))
            fog_density_socket.keyframe_insert(data_path="default_value", frame=frame)


def animate_dialogue_expression(mouth, brows, start_frame, end_frame, emotion="neutral"):
    """Apply readable stylized expression cues during a dialogue line."""
    presets = {
        "neutral": (0.9, 0, 0),
        "happy": (1.35, 12, -12),
        "excited": (1.65, 18, -18),
        "surprised": (1.8, 24, -24),
        "worried": (0.8, -14, 14),
        "sad": (0.72, -10, 10),
        "curious": (1.05, 15, -5),
        "angry": (1.0, -18, 18),
    }
    mouth_scale, left_angle, right_angle = presets.get(str(emotion).lower(), presets["neutral"])
    mid = max(start_frame, (start_frame + end_frame) // 2)
    # Expression changes mouth width; dialogue animation owns jaw opening (scale.z).
    for frame, scale in ((start_frame, 1.0), (mid, mouth_scale), (end_frame, 1.0)):
        mouth.scale.x = scale
        mouth.keyframe_insert(data_path="scale", index=0, frame=frame)
    for brow, angle in zip(brows, (left_angle, right_angle)):
        for frame, value in ((start_frame, 0), (mid, angle), (end_frame, 0)):
            brow.rotation_euler[1] = math.radians(value)
            brow.keyframe_insert(data_path="rotation_euler", frame=frame)


def animate_face(prefix, mouth, eyes, brows, end_frame, start_frame=1):
    # Alternating mouth shapes are a stylized expression cue, not phoneme lip-sync.
    for frame, scale in ((start_frame, 0.75), (start_frame + 6, 1.8),
                         (start_frame + 12, 0.85), (start_frame + 18, 1.5),
                         (end_frame, 0.75)):
        mouth.scale.z = scale
        mouth.keyframe_insert(data_path="scale", frame=frame)
    # Repeat quick blinks through the shot instead of blinking only once.
    for eye_index, eye in enumerate(eyes):
        base = eye.scale.copy()
        blink_frame = start_frame + 18 + eye_index * 3
        while blink_frame + 3 < end_frame:
            for frame, factor in ((blink_frame, 1.0), (blink_frame + 1, 0.08),
                                  (blink_frame + 2, 0.08), (blink_frame + 3, 1.0)):
                eye.scale = base * factor
                eye.keyframe_insert(data_path="scale", frame=frame)
            blink_frame += 62 + (eye_index * 5)
        eye.scale = base
        eye.keyframe_insert(data_path="scale", frame=end_frame)
    for index, brow in enumerate(brows):
        for frame, angle in ((start_frame, 0), (start_frame + 10, 8 if index == 0 else -8),
                             (start_frame + 20, 0), (end_frame, 0)):
            brow.rotation_euler[1] = math.radians(angle)
            brow.keyframe_insert(data_path="rotation_euler", frame=frame)


def animate_character_action(root, right_arm, left_arm, leg_pivots, start_frame, end_frame, preset="walk", phase=0):
    """Animate reusable block-character pivots for locomotion and expressive story beats."""
    base_z = root.location.z
    preset = str(preset or "gentle_idle").lower().replace("-", "_").replace(" ", "_")
    if preset not in {"walk", "run", "point", "react", "wave", "celebrate", "gentle_idle", "idle"}:
        preset = "gentle_idle"
    if preset in {"walk", "run"}:
        stride = 24 if preset == "walk" else 38
        step = 12 if preset == "walk" else 8
        swing = 24 if preset == "walk" else 38
        frame = start_frame
        while frame <= end_frame:
            cycle = (frame - start_frame + phase) / step * math.tau
            leg_angle = math.sin(cycle) * math.radians(stride)
            arm_angle = math.sin(cycle + math.pi) * math.radians(swing)
            for pivot, angle in zip(leg_pivots, (leg_angle, -leg_angle)):
                pivot.rotation_euler[0] = angle
                pivot.keyframe_insert(data_path="rotation_euler", frame=frame)
            right_arm.rotation_euler[0] = arm_angle
            right_arm.keyframe_insert(data_path="rotation_euler", frame=frame)
            left_arm.rotation_euler[0] = -arm_angle
            left_arm.keyframe_insert(data_path="rotation_euler", frame=frame)
            # In-place gait with a subtle vertical bounce. Avoid cumulative
            # root translation, which can push characters out of the vertical frame
            # when several story shots are applied sequentially.
            root.location.z = base_z + math.sin(cycle * 2) * (0.035 if preset == "walk" else 0.055)
            root.keyframe_insert(data_path="location", frame=frame)
            frame += 3
        root.location.z = base_z
        root.keyframe_insert(data_path="location", frame=end_frame)
        for pivot in (right_arm, left_arm, *leg_pivots):
            pivot.rotation_euler = (0, 0, 0)
            pivot.keyframe_insert(data_path="rotation_euler", frame=end_frame)
    elif preset == "point":
        point_hold_frame = max(start_frame + 9, end_frame - 3)
        for frame, angle in ((start_frame, 0), (start_frame + 8, math.radians(-55)),
                             (point_hold_frame, math.radians(-55)), (end_frame, 0)):
            right_arm.rotation_euler[1] = angle
            right_arm.keyframe_insert(data_path="rotation_euler", frame=frame)
    elif preset == "react":
        for frame, angle in ((start_frame, 0), (start_frame + 5, math.radians(-24)),
                             (start_frame + 11, math.radians(12)), (end_frame, 0)):
            right_arm.rotation_euler[1] = angle
            left_arm.rotation_euler[1] = -angle
            right_arm.keyframe_insert(data_path="rotation_euler", frame=frame)
            left_arm.keyframe_insert(data_path="rotation_euler", frame=frame)
    elif preset == "wave":
        span = max(1, end_frame - start_frame)
        cues = ((0.0, 0), (0.22, -58), (0.46, -34), (0.70, -58), (1.0, 0))
        for fraction, angle in cues:
            frame = start_frame + round(span * fraction)
            right_arm.rotation_euler[1] = math.radians(angle)
            right_arm.keyframe_insert(data_path="rotation_euler", frame=frame)
    elif preset == "celebrate":
        span = max(1, end_frame - start_frame)
        cues = ((0.0, 0.0), (0.25, 0.16), (0.5, 0.0), (0.75, 0.13), (1.0, 0.0))
        for fraction, height in cues:
            frame = start_frame + round(span * fraction)
            root.location.z = base_z + height
            root.keyframe_insert(data_path="location", frame=frame)
            right_arm.rotation_euler[1] = math.radians(-62 if fraction < 1.0 else 0)
            left_arm.rotation_euler[1] = math.radians(62 if fraction < 1.0 else 0)
            right_arm.keyframe_insert(data_path="rotation_euler", frame=frame)
            left_arm.keyframe_insert(data_path="rotation_euler", frame=frame)
    else:
        # Subtle breathing/weight shift keeps idle characters from looking frozen.
        frame = start_frame
        while frame <= end_frame:
            cycle = (frame - start_frame + phase) / 30 * math.tau
            root.location.z = base_z + math.sin(cycle) * 0.018
            root.keyframe_insert(data_path="location", frame=frame)
            right_arm.rotation_euler[0] = math.sin(cycle) * math.radians(2.5)
            left_arm.rotation_euler[0] = -math.sin(cycle) * math.radians(2.5)
            right_arm.keyframe_insert(data_path="rotation_euler", frame=frame)
            left_arm.keyframe_insert(data_path="rotation_euler", frame=frame)
            frame += 6
        # Restore the character's original grounded height, not world z=0.
        root.location.z = base_z
        root.keyframe_insert(data_path="location", frame=end_frame)
        for pivot in (right_arm, left_arm):
            pivot.rotation_euler = (0, 0, 0)
            pivot.keyframe_insert(data_path="rotation_euler", frame=end_frame)


def apply_motion_easing():
    """Use clamped Bezier handles on keyed curves to reduce overshoot between poses."""
    for datablock in list(bpy.data.objects) + list(bpy.data.cameras) + list(bpy.data.lights) + list(bpy.data.worlds):
        animation_data = getattr(datablock, "animation_data", None)
        action = getattr(animation_data, "action", None) if animation_data else None
        curves = getattr(action, "fcurves", None) if action else None
        if curves is None:
            continue  # Blender versions using layered actions keep their native interpolation.
        for curve in curves:
            for point in curve.keyframe_points:
                point.interpolation = "BEZIER"
                point.handle_left_type = "AUTO_CLAMPED"
                point.handle_right_type = "AUTO_CLAMPED"


def animate_secondary_motion(tuft, end_frame, phase=0):
    """Loop a restrained accessory sway for the duration of the scene."""
    frame = 1 + phase
    while frame < end_frame:
        cycle = (frame - 1 + phase) / 18 * math.tau
        tuft.rotation_euler[1] = math.radians(math.sin(cycle) * 3.5)
        tuft.keyframe_insert(data_path="rotation_euler", frame=frame)
        frame += 6
    tuft.rotation_euler[1] = 0
    tuft.keyframe_insert(data_path="rotation_euler", frame=end_frame)


def add_tree(x, y, trunk_mat, leaf_mat, size=1.0):
    cube("Tree trunk", (x, y, 1.1 * size), (0.34 * size, 0.34 * size, 2.2 * size), trunk_mat)
    sphere("Tree crown", (x, y, 2.55 * size), (0.95 * size, 0.8 * size, 1.0 * size), leaf_mat)

def aim(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()


def animate_camera_move(camera, target, start_frame, end_frame, preset="wide", phase=0):
    """Add a restrained, eased camera move to a non-tracking story shot."""
    if end_frame <= start_frame:
        return
    # Keep a fixed home pose so repeated shots never accumulate camera drift.
    base_location = Vector(camera.get("lunaviko_base_location", list(camera.location)))
    camera["lunaviko_base_location"] = list(base_location)
    base_lens = float(camera.data.get("lunaviko_base_lens", camera.data.lens))
    camera.data["lunaviko_base_lens"] = base_lens
    preset = str(preset or "wide").lower()
    if preset in {"over_shoulder"}:
        offset = Vector((0.24 if phase % 2 == 0 else -0.24, 0.06, 0.025))
        lens_delta = 0.8
    elif preset in {"hero_close", "friend_close", "detail"}:
        offset = Vector((0.0, 0.18, 0.015))
        lens_delta = 1.2
    else:
        offset = Vector((0.0, 0.28, 0.025))
        lens_delta = 1.0
    camera.location = base_location
    aim(camera, target)
    camera.keyframe_insert(data_path="location", frame=start_frame)
    camera.keyframe_insert(data_path="rotation_euler", frame=start_frame)
    camera.data.lens = base_lens
    camera.data.keyframe_insert(data_path="lens", frame=start_frame)
    camera.location = base_location + offset
    aim(camera, target)
    camera.keyframe_insert(data_path="location", frame=end_frame)
    camera.keyframe_insert(data_path="rotation_euler", frame=end_frame)
    camera.data.lens = base_lens + lens_delta
    camera.data.keyframe_insert(data_path="lens", frame=end_frame)


def main():
    args = arguments()
    profile_path = Path(args.characters_json)
    profiles = json.loads(profile_path.read_text(encoding="utf-8"))
    hero_profile = profiles["hero"]
    friend_profile = profiles["friend"]
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.render.fps = 24
    scene.frame_end = args.duration * scene.render.fps
    scene.render.resolution_x, scene.render.resolution_y = (1080, 1920) if args.quality == "premium" else (720, 1280)
    scene.render.resolution_percentage = 100
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys() else "BLENDER_EEVEE"
    # Render PNG frames and encode with the system FFmpeg. Blender 5 removed
    # the legacy FFMPEG image-output enum, so this path works across Blender 4/5.
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    # Premium render settings are guarded for Blender-version compatibility.
    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 96 if args.quality == "premium" else 32
    if hasattr(scene, "eevee") and hasattr(scene.eevee, "use_gtao"):
        scene.eevee.use_gtao = True
        scene.eevee.gtao_distance = 3
        scene.eevee.gtao_factor = 1.25
    if hasattr(scene, "render") and hasattr(scene.render, "use_motion_blur"):
        scene.render.use_motion_blur = True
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
    hero_x = float(hero_profile.get("x", -0.85))
    friend_x = float(friend_profile.get("x", 1.05))
    hero_root, hero_pivot, hero_left_arm, hero_legs, hero_mouth, hero_eyes, hero_brows, hero_tuft = make_character(hero_id, hero_x, hero_body, hero_accent, hero_skin, dark)
    friend_root, friend_pivot, friend_left_arm, friend_legs, friend_mouth, friend_eyes, friend_brows, friend_tuft = make_character(friend_id, friend_x, friend_body, friend_accent, friend_skin, dark)
    animate_secondary_motion(hero_tuft, scene.frame_end, 0)
    animate_secondary_motion(friend_tuft, scene.frame_end, 4)

    # Golden-hour sun plus a broad soft fill and warm rim light.
    bpy.ops.object.light_add(type="SUN", location=(-6, -4, 8))
    sun = bpy.context.object
    sun.name = "Golden_Hour_Sun"
    sun.data.energy = 2.2
    sun.data.color = (1.0, 0.72, 0.43)
    sun.data.angle = math.radians(18)
    aim(sun, (0, 0, 0))
    bpy.ops.object.light_add(type="AREA", location=(0, -5, 8))
    key = bpy.context.object
    key.data.energy = 950
    key.data.shape = "DISK"
    key.data.size = 7
    aim(key, (0, 0, 1.5))
    bpy.ops.object.light_add(type="AREA", location=(4, 3, 5))
    rim = bpy.context.object
    rim.data.energy = 900
    rim.data.size = 5
    aim(rim, (0, 0, 1.8))
    if args.environment_json:
        environment_data = json.loads(Path(args.environment_json).read_text(encoding="utf-8"))
        apply_environment_keyframes(scene, sun, key, rim, environment_data)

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
    hero_camera = add_camera("Camera_Hero_CloseUp", (hero_x - 0.2, -7.0, 2.87), (hero_x, 0, 1.77), 55)
    friend_camera = add_camera("Camera_Friend_CloseUp", (friend_x + 0.15, -7.0, 2.87), (friend_x, 0, 1.77), 55)

    # A tracking camera drifts laterally while maintaining focus on the action.
    tracking_camera = add_camera("Camera_Tracking_Move", (hero_x - 0.55, -9.5, 3.22), (hero_x, 0, 1.37), 48)
    tracking_target = bpy.data.objects.new("Tracking_Focus_Target", None)
    scene.collection.objects.link(tracking_target)
    tracking_target.location = (hero_x, 0, 1.37)
    tracking_camera.data.dof.use_dof = True
    tracking_camera.data.dof.focus_object = tracking_target
    tracking_camera.data.dof.aperture_fstop = 5.6
    tracking_camera.data.dof.aperture_blades = 6
    for camera, focus_location in (
        (wide_camera, (0, 0, 1.17)),
        (hero_camera, (hero_x, 0, 1.77)),
        (friend_camera, (friend_x, 0, 1.77)),
    ):
        focus_target = bpy.data.objects.new(camera.name + "_Focus_Target", None)
        scene.collection.objects.link(focus_target)
        focus_target.location = focus_location
        camera.data.dof.use_dof = True
        camera.data.dof.focus_object = focus_target
        camera.data.dof.aperture_fstop = 4.0 if camera in (hero_camera, friend_camera) else 5.6
        camera.data.dof.aperture_blades = 6
    tracking_constraint = tracking_camera.constraints.new(type="TRACK_TO")
    tracking_constraint.name = "Follow_Action_Target"
    tracking_constraint.target = tracking_target
    tracking_constraint.track_axis = "TRACK_NEGATIVE_Z"
    tracking_constraint.up_axis = "UP_Y"
    tracking_camera.location = (hero_x - 0.55, -9.5, 3.22)
    aim(tracking_camera, tracking_target.location)
    # Tracking movement is keyed per tracking shot below, not across the whole
    # film. This prevents the camera drifting during unrelated close-ups.

    viseme_data = json.loads(Path(args.viseme_json).read_text(encoding="utf-8")) if args.viseme_json else {}
    viseme_events = viseme_data.get("events", []) if isinstance(viseme_data, dict) else []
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
            "tracking": tracking_camera,
        }
        for shot_index, shot in enumerate(shots, start=1):
            camera_id = shot.get("camera", {}).get("id", "wide")
            camera = camera_by_id.get(camera_id, wide_camera)
            frame = max(1, round(float(shot.get("start_seconds", 0)) * scene.render.fps) + 1)
            end_frame = min(scene.frame_end, max(frame + 1, round(float(shot.get("end_seconds", args.duration)) * scene.render.fps)))
            marker = scene.timeline_markers.new(f"{shot_index:02d}_{shot.get('shot_id', 'SHOT')}", frame=frame)
            marker.camera = camera
            motion = str(shot.get("motion_preset") or "gentle_idle").lower()
            description = str(shot.get("character_motion") or "").lower()
            if motion in {"", "gentle_idle", "idle"}:
                if "run" in description: motion = "run"
                elif "walk" in description: motion = "walk"
                elif "point" in description: motion = "point"
                elif "react" in description or "surprise" in description: motion = "react"
            target = str(shot.get("motion_target") or "both").strip().lower()
            # The AI story writer uses stable character_1 / character_2 speaker IDs.
            # Map those IDs to the reusable hero/friend rigs so dialogue animation
            # still targets the correct character in AI-generated episodes.
            hero_names = {
                hero_id.lower(), str(hero_profile.get("display_name", "")).lower(),
                "hero", "character_1", "character1", "speaker_1",
            }
            friend_names = {
                friend_id.lower(), str(friend_profile.get("display_name", "")).lower(),
                "friend", "character_2", "character2", "speaker_2",
            }
            if camera_id != "tracking":
                camera_target = {
                    "wide": (0, 0, 1.17),
                    "hero_close": (hero_x, 0, 1.77),
                    "friend_close": (friend_x, 0, 1.77),
                    "over_shoulder": (0, 0, 1.27),
                    "detail": (hero_x, 0, 1.87),
                }.get(camera_id, (0, 0, 1.65))
                animate_camera_move(camera, camera_target, frame, end_frame, camera_id, shot_index)
            if camera_id == "tracking":
                # Follow the selected performer during this shot only.
                focus_x = hero_x if target in hero_names else (friend_x if target in friend_names else (hero_x + friend_x) / 2)
                tracking_camera.location.x = focus_x - 0.55
                tracking_target.location.x = focus_x - 0.55
                tracking_camera.keyframe_insert(data_path="location", frame=frame)
                tracking_target.keyframe_insert(data_path="location", frame=frame)
                tracking_camera.location.x = focus_x + 0.55
                tracking_target.location.x = focus_x + 0.55
                tracking_camera.keyframe_insert(data_path="location", frame=end_frame)
                tracking_target.keyframe_insert(data_path="location", frame=end_frame)
                tracking_camera.data.lens = 48
                tracking_camera.data.keyframe_insert(data_path="lens", frame=frame)
                tracking_camera.data.lens = 52
                tracking_camera.data.keyframe_insert(data_path="lens", frame=end_frame)
            # Multiple dialogue lines use per-line timing and stable speaker IDs.
            # These cues are text-timed approximations, not phoneme-aligned lip-sync.
            dialogue_lines = shot.get("dialogue_lines") or []
            if not dialogue_lines and shot.get("narration"):
                dialogue_lines = [{
                    "text": shot.get("narration", ""),
                    "speaker_id": shot.get("speaker_id"),
                    "start_seconds": shot.get("start_seconds", 0),
                    "end_seconds": shot.get("end_seconds", args.duration),
                    "emotion": "neutral",
                }]
            for line in dialogue_lines:
                line_speaker = str(line.get("speaker_id") or "").strip().lower()
                speaker_events = [event for event in viseme_events
                                  if not event.get("speaker_id") or str(event.get("speaker_id")).lower() == line_speaker]
                speaker = str(line.get("speaker_id") or "").strip().lower()
                line_start = max(frame, round(float(line.get("start_seconds", shot.get("start_seconds", 0))) * scene.render.fps) + 1)
                line_end = min(end_frame, max(line_start + 1, round(float(line.get("end_seconds", shot.get("end_seconds", args.duration))) * scene.render.fps)))
                if line_start >= end_frame or line_end <= line_start:
                    continue
                if speaker in hero_names:
                    if speaker_events:
                        animate_viseme_events(hero_mouth, speaker_events, line_start, line_end)
                    else:
                        animate_dialogue_mouth(hero_mouth, line_start, line_end, line.get("text", ""))
                    animate_dialogue_expression(hero_mouth, hero_brows, line_start, line_end, line.get("emotion", "neutral"))
                elif speaker in friend_names:
                    if speaker_events:
                        animate_viseme_events(friend_mouth, speaker_events, line_start, line_end)
                    else:
                        animate_dialogue_mouth(friend_mouth, line_start, line_end, line.get("text", ""))
                    animate_dialogue_expression(friend_mouth, friend_brows, line_start, line_end, line.get("emotion", "neutral"))
            if target in hero_names:
                animate_character_action(hero_root, hero_pivot, hero_left_arm, hero_legs, frame, end_frame, motion, 0)
            elif target in friend_names:
                animate_character_action(friend_root, friend_pivot, friend_left_arm, friend_legs, frame, end_frame, motion, 6)
            else:
                animate_character_action(hero_root, hero_pivot, hero_left_arm, hero_legs, frame, end_frame, motion, 0)
                animate_character_action(friend_root, friend_pivot, friend_left_arm, friend_legs, frame, end_frame, motion, 6)
        print(f"[LUNAVIKO 3D] Applied {len(shots)} story-driven camera shots.")
    else:
        # Keep template wave/face cues out of story-driven shots so they cannot
        # overwrite dialogue mouth keyframes or intentional character actions.
        animate_wave(hero_pivot, scene.frame_end, 1)
        animate_wave(friend_pivot, scene.frame_end, 18)
        animate_face(hero_id, hero_mouth, hero_eyes, hero_brows, scene.frame_end, 1)
        animate_face(friend_id, friend_mouth, friend_eyes, friend_brows, scene.frame_end, 15)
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
    apply_motion_easing()
    # Cinematic depth layers: foreground foliage, mid-ground performers, distant forest.
    foreground_leaf = material("Foreground leaf", (0.16, 0.29, 0.10))
    for x, z, size in ((-3.2, 1.9, 1.0), (3.1, 2.3, 0.85)):
        leaf = sphere("Foreground_Depth_Frame", (x, -2.7, z), (0.75 * size, 0.22, 1.05 * size), foreground_leaf)
        leaf.name = "Foreground_Depth_Frame"
    # Warm filmic finish and gentle contrast.
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.camera = wide_camera if not args.shot_plan else scene.camera
    # Ease character and camera motion, then keep eyelid scale curves stepped.
    # Bezier easing on blinks makes eyelids drift slowly instead of closing crisply.
    for action in bpy.data.actions:
        for curve in getattr(action, "fcurves", []):
            for point in curve.keyframe_points:
                point.interpolation = "BEZIER"
                point.handle_left_type = "AUTO_CLAMPED"
                point.handle_right_type = "AUTO_CLAMPED"
    for obj in bpy.data.objects:
        if not (obj.name.endswith("_left_eye") or obj.name.endswith("_right_eye")):
            continue
        animation = getattr(obj, "animation_data", None)
        action = getattr(animation, "action", None) if animation else None
        for curve in getattr(action, "fcurves", []) if action else []:
            if curve.data_path == "scale":
                for point in curve.keyframe_points:
                    point.interpolation = "CONSTANT"
    scene.frame_set(1)
    print("[LUNAVIKO 3D] Story premise:", args.idea)
    print(f"[LUNAVIKO 3D] Quality preset: {args.quality} ({scene.render.resolution_x}x{scene.render.resolution_y}); cinematic lighting, tracking camera, smooth keyframes and motion blur enabled.")
    output_path = Path(args.output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg is required to encode the rendered PNG frames into an MP4.")
    frame_count = scene.frame_end - scene.frame_start + 1
    frame_dir = output_path.with_suffix(output_path.suffix + ".frames")
    frame_dir.mkdir(parents=True, exist_ok=True)
    signature_data = {
        "idea": args.idea, "duration": args.duration, "quality": args.quality,
        "renderer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "characters_sha256": hashlib.sha256(Path(args.characters_json).read_bytes()).hexdigest(),
        "shot_plan_sha256": hashlib.sha256(Path(args.shot_plan).read_bytes()).hexdigest()
            if args.shot_plan else "default-template",
        "viseme_sha256": hashlib.sha256(Path(args.viseme_json).read_bytes()).hexdigest()
            if args.viseme_json else "no-viseme-cues",
        "environment_sha256": hashlib.sha256(Path(args.environment_json).read_bytes()).hexdigest()
            if args.environment_json else "default-environment",
        "blender_version": bpy.app.version_string,
        "render_engine": scene.render.engine,
        "resolution": [scene.render.resolution_x, scene.render.resolution_y],
        "resolution_percentage": scene.render.resolution_percentage,
        "image_format": scene.render.image_settings.file_format,
        "fps": scene.render.fps, "frame_start": scene.frame_start, "frame_end": scene.frame_end,
    }
    signature = hashlib.sha256(json.dumps(signature_data, sort_keys=True).encode("utf-8")).hexdigest()
    manifest = frame_dir / "render_manifest.json"
    previous_signature = ""
    if manifest.is_file():
        try:
            previous_signature = json.loads(manifest.read_text(encoding="utf-8")).get("signature", "")
        except (OSError, json.JSONDecodeError, AttributeError):
            previous_signature = ""
    if previous_signature != signature:
        for stale in frame_dir.glob("frame_*.png"):
            stale.unlink()
        temporary_manifest = manifest.with_suffix(manifest.suffix + ".tmp")
        temporary_manifest.write_text(
            json.dumps({"signature": signature, "settings": signature_data}, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary_manifest.replace(manifest)
        print("[LUNAVIKO 3D] Render settings changed; cleared incompatible frame checkpoints.", flush=True)
    scene.render.filepath = str(frame_dir / "frame_")
    if args.project_file:
        project_file = Path(args.project_file).resolve()
        project_file.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(project_file))
        print(f"[LUNAVIKO 3D] Editable Blender project saved: {project_file}", flush=True)
    print(f"[LUNAVIKO 3D] Rendering/resuming {frame_count} PNG frames at {scene.render.resolution_x}x{scene.render.resolution_y}.", flush=True)
    for frame in range(scene.frame_start, scene.frame_end + 1):
        frame_path = frame_dir / f"frame_{frame:04d}.png"
        valid_png = frame_path.is_file() and frame_path.stat().st_size > 1024
        if valid_png:
            try:
                with frame_path.open("rb") as checkpoint:
                    valid_png = checkpoint.read(8) == b"\x89PNG\r\n\x1a\n"
                    checkpoint.seek(-12, 2)
                    valid_png = valid_png and checkpoint.read(12) == b"\x00\x00\x00\x00IEND\xaeB`\x82"
            except (OSError, ValueError):
                valid_png = False
        if valid_png:
            continue
        frame_path.unlink(missing_ok=True)
        scene.frame_set(frame)
        bpy.ops.render.render(write_still=True)
    frame_pattern = str(frame_dir / "frame_%04d.png")
    encode = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-framerate", str(scene.render.fps), "-start_number", str(scene.frame_start),
        "-i", frame_pattern, "-frames:v", str(frame_count),
        "-an", "-c:v", "libx264",
        "-preset", "veryfast" if args.quality == "preview" else "medium",
        "-crf", "22" if args.quality == "preview" else "19",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(output_path),
    ]
    subprocess.run(encode, check=True)
    if not output_path.is_file() or output_path.stat().st_size == 0:
        raise RuntimeError(f"FFmpeg did not create the expected MP4: {output_path}")
    print("[LUNAVIKO 3D] Encoded MP4:", output_path, flush=True)

if __name__ == "__main__":
    main()
