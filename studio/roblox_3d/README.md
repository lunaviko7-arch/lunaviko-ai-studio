# LUNAVIKO 3D Story Shorts (experimental)

This is the first dedicated 3D production path for original, block-style story Shorts. It is separate from the existing Stable Diffusion / AnimateDiff image pipeline.

## Current prototype

- Builds two original toy-like block characters from Blender primitives, with reusable RGB appearance profiles stored in `characters.json`.
- Creates a simple outdoor environment with trees, ground, materials and area lighting.
- Adds keyframed arm-waving gestures, simple alternating mouth-expression animation (not dialogue lip-sync), and three timed cinematic camera cuts (wide establishing shot, hero close-up, friend close-up).
- Renders a vertical 720 × 1280 H.264 MP4 at 24 fps.
- Uses Blender's FFmpeg output; no external asset downloads are required.
- Does not upload or publish anything.

This is a proof-of-workflow prototype, not a finished character animation system. Characters use primitive geometry and motion is basic. The camera cuts are fixed template shots; the story premise is currently logged rather than converted into a multi-shot screenplay. There is no voice, lip-sync, subtitles, advanced rigging, or guaranteed character continuity yet.

## Requirements

Install Blender and FFmpeg (including `ffprobe`) with their command-line executables available on PATH. The renderer uses Blender's `bpy` API and EEVEE Next; the launcher uses `ffprobe` to verify that the result is readable H.264, exactly 720 × 1280, and close to the requested duration. A GPU is helpful but not required for this small prototype.

## Run

From the repository root:

    python studio/generate_3d_short.py --idea "Two friends discover a glowing map in a forest" --duration 12 --output studio/output/lunaviko_3d_short.mp4

# Supply a different reusable character appearance profile JSON
python studio/generate_3d_short.py --idea "A new adventure" --characters-json studio/roblox_3d/characters.json

Duration must be between 5 and 30 seconds. The output directory is created automatically.

## Next development steps

1. Replace primitive-only characters with reusable rigged character assets; the initial JSON appearance-profile format is now in place.
2. Convert story beats into multiple camera shots and scene changes.
3. Add dialogue timing, voice tracks, subtitles and mouth-shape animation.
4. Add preview rendering and automated media validation.
5. Test the full workflow on the target Colab runtime and review the rendered MP4 before calling it ready.

Use only original or properly licensed models, textures, voices, music and other assets. "Roblox-inspired" describes the broad block-avatar storytelling aesthetic; this project does not use Roblox game assets or reproduce specific characters.
