# LUNAVIKO 3D Story Shorts (experimental)

This is the first dedicated 3D production path for original, block-style story Shorts. It is separate from the existing Stable Diffusion / AnimateDiff image pipeline.

## Current prototype

- Builds two original toy-like block characters from Blender primitives, with reusable RGB appearance profiles stored in `characters.json`.
- Creates an outdoor environment with separate foreground, character mid-ground and distant tree layers.
- Uses warm golden-hour sunlight, soft area fill, AgX color grading, and camera depth-of-field lens blur.
- Adds a moving tracking camera with a target-follow constraint; story shot plans can select it with tracking/follow camera directions.
- Adds arm-waving, blinking eyes, eyebrow expression changes, stylized mouth movement (not speech-accurate lip-sync), and secondary hair/accessory sway.
- Can convert an existing generated story JSON into a timed shot plan (`--story-json`); each story scene becomes a timed shot and its camera direction selects a matching available camera. Prompt-only runs retain the three-shot template.
- Renders a vertical 720 × 1280 H.264 MP4 at 24 fps.
- Uses Blender's FFmpeg output; no external asset downloads are required.
- Does not upload or publish anything.

This is a proof-of-workflow prototype, not a finished character animation system. Characters use primitive geometry and motion is basic. Facial motion is stylized expression animation, not speech-accurate lip-sync. The tracking camera and lens blur are basic presets; story action text is retained in the shot plan but is not yet converted into bespoke character choreography or new generated locations. There is no voice track or subtitle rendering in this Blender-only prototype.

## Requirements

Install Blender and FFmpeg (including `ffprobe`) with their command-line executables available on PATH. The renderer uses Blender's `bpy` API and EEVEE Next; the launcher uses `ffprobe` to verify that the result is readable H.264, exactly 720 × 1280, and close to the requested duration. A GPU is helpful but not required for this small prototype.

## Run

From the repository root:

```bash
python studio/generate_3d_short.py --idea "Two friends discover a glowing map in a forest" --duration 12 --output studio/output/lunaviko_3d_short.mp4

# Drive shot timing and camera cuts from an existing generated story JSON
python studio/generate_3d_short.py --idea "Two friends discover a glowing map" --story-json studio/story.json --output studio/output/story_driven_short.mp4

# Supply a different reusable character appearance profile JSON
python studio/generate_3d_short.py --idea "A new adventure" --characters-json studio/roblox_3d/characters.json
```

Duration must be between 5 and 30 seconds. The output directory is created automatically.

## Next development steps

1. Replace primitive-only characters with reusable rigged character assets; the initial JSON appearance-profile format is now in place.
2. Convert shot-plan action text into character-specific choreography and scene changes; basic tracking, depth, facial-expression and secondary-motion presets are now in place.
3. Add dialogue timing, voice tracks, subtitles and mouth-shape animation.
4. Add preview rendering and automated media validation.
5. Test the full workflow on the target Colab runtime and review the rendered MP4 before calling it ready.

Use only original or properly licensed models, textures, voices, music and other assets. "Roblox-inspired" describes the broad block-avatar storytelling aesthetic; this project does not use Roblox game assets or reproduce specific characters.
