# LUNAVIKO 3D Story Shorts (experimental)

This is the dedicated Blender production path for original, block-style 3D story Shorts.

## Current prototype

- Reusable original block-style characters with appearance profiles in `characters.json`.
- Foreground, performer mid-ground and distant environment depth layers.
- Golden-hour sunlight, broad soft fill, warm rim light and AgX color grading.
- Tracking camera with a target-follow constraint, shot-scoped lateral camera movement, camera cuts and depth-of-field lens blur.
- Reusable character root, shoulder and hip pivots; walk/run gait cycles, pointing and reaction gestures can be driven by story motion fields, with optional `motion_target` values (`hero`, `friend`, or `both`) to direct an action to one character.\n- Facial expression cues (blinks and brows), speaker-targeted narration mouth cues, plus secondary hair/accessory sway.
- Story JSON conversion into timed camera shots, with optional per-scene duration alignment from `narration_timing.json`.
- Bezier-eased keyframes for smoother starts and stops; EEVEE motion blur and ambient occlusion where supported by the installed Blender version.
- Quality presets: automatic hardware-aware selection (default), premium 1080 × 1920 at 24 fps, and preview 720 × 1280. Auto mode is conservative: it selects premium only when a capable NVIDIA GPU and sufficient reported RAM/VRAM are detected; otherwise it selects preview.
- Blender stores PNG frames in a persistent `<output>.frames/` folder, validates a render-settings signature, resumes valid completed frames after interruption, then FFmpeg encodes an H.264 MP4; this avoids Blender 5's removed legacy FFMPEG output setting. The launcher validates the MP4 with ffprobe. Optional narration/music mux uses FFmpeg; available SRT subtitles are muxed as a selectable text track, and audio presence is checked when narration is supplied. No upload or publishing.

These are prototype cinematic techniques, not a guarantee of commercial studio quality. The characters still use primitive geometry, dialogue mouth timing is estimated from narration text and is not audio-waveform or phoneme-accurate lip-sync; optional scene-duration alignment follows the generated narration segment lengths but does not analyse speech phonemes, and story motion text selects a small set of reusable walk/run/point/react presets rather than full custom choreography. A real Blender render and full playback review are still required.

- When `--story-json` is supplied, the launcher adapts the story, character registry and timed shot plan into the shared validated production contract. It writes a sibling `.production_project.json` and a renderer-compatible `.shot_plan.json`; both are included in the review package when produced by the main pipeline.

- Story scenes may include `dialogue_lines`: an ordered list of `{text, speaker_id, start_offset_seconds, duration_seconds, emotion}`. If timing is omitted, lines are distributed evenly across the scene. Supported stylized expressions are `neutral`, `happy`, `excited`, `surprised`, `worried`, `sad`, `curious` and `angry`.
- The Blender scene animates each identified speaker's mouth and brows over the supplied line interval. This is text-timed stylized acting, not audio waveform or phoneme-accurate lip-sync. The current offline narration generator still has scene-level narration; multi-line per-speaker audio synthesis is a separate remaining integration.

## Requirements

Install Blender and FFmpeg (including `ffprobe`) with command-line executables on PATH. On headless Linux/Colab, also install the EGL/OpenGL runtime libraries (`libegl1` and `libgl1`) required by the Blender package. A GPU is recommended for the premium preset; preview is faster on limited hardware.

## Run

```bash
# Automatic hardware-aware quality (default)
python studio/generate_3d_short.py --idea "Two friends discover a glowing map" --duration 12

# Force premium 1080x1920 render
python studio/generate_3d_short.py --idea "Two friends discover a glowing map" --duration 12 --quality premium

# Faster 720x1280 preview
python studio/generate_3d_short.py --idea "Two friends discover a glowing map" --duration 12 --quality preview

# Use a generated story to drive shot timing and camera cuts
python studio/generate_3d_short.py --idea "Two friends discover a glowing map" --story-json studio/story.json

# Align scene lengths to the generated narration WAV segments
python studio/generate_3d_short.py --idea "Two friends discover a glowing map" --story-json studio/story.json --narration-timing studio/output/narration_timing.json --narration-audio studio/output/narration.wav --music-audio studio/output/background_music.wav
```

Duration must be between 5 and 30 seconds.

## Next development steps

1. Replace primitive-only characters with reusable rigged character assets.
2. Convert story action beats into character-specific choreography and scene changes.
3. Add audio-waveform/phoneme-based lip-sync and tighter audio-to-scene integration.
4. Render and review on the target Colab runtime; adjust premium sample settings to its GPU/VRAM budget.

Use only original or properly licensed models, textures, voices, music and other assets.


## Persistent project services (local JSON)

`studio/production_services.py` provides reusable local services for project memory and continuity, render-stage checkpoints, conservative hardware profiling, asset-rights completeness checks, and explicit opt-in for hosted providers. Store the project state and checkpoint JSON alongside a project, back them up, and pass the continuity brief into story planning when starting the next episode. The main pipeline supports `--resume` and reuses completed stages only when their expected outputs exist and the saved run signature matches the requested idea/settings. The Blender renderer also keeps frame-level PNG checkpoints and re-renders only missing or invalid frames; changing the idea, character profiles, shot plan, duration or quality invalidates the frame cache.

Asset checks block records with missing source/licence/use details, missing required attribution, or no explicit commercial-use confirmation. This is a metadata completeness gate, not a legal determination: verify each original licence and permission before publishing. Local mode is the default; a hosted provider is rejected unless `allow_external_services=true` is explicitly set.


### Project continuity and safe resume

The main pipeline stores project canon in `studio/output/project_memory.json`. Each run gets an episode ID (or accepts `--episode-id`) and records episode summaries plus character appearance/voice details. For AI story mode, the previous canon is included in the local model prompt; for all modes, the continuity brief is added to scene visual prompts before art generation. Keep this JSON with the project and back it up. To resume an interrupted run with the same idea and settings, rerun the same command with `--resume`; changed settings are rejected rather than reusing stale outputs.

### Asset rights manifest

Before publication, create `studio/output/asset_rights_manifest.json` with one record for every externally sourced or generated scene asset referenced by `story.json`. The `name` must exactly match the scene's `image` or `animation` path. Example:

```json
{
  "assets": [
    {
      "name": "assets/scenes/scene1.png",
      "source": "Created by LUNAVIKO procedural art generator",
      "license": "Original project-generated procedural artwork",
      "permitted_use": "Use in this project and its promotional outputs",
      "commercial_use": true,
      "attribution_required": false
    }
  ]
}
```

Unknown or unlisted assets, missing licence/use fields, unconfirmed commercial permission, or missing required credit text set `publish_allowed=false` in `asset_rights_review.json` and keep media review status at `needs_manual_review`. The ZIP remains a review package; this gate does not upload or publish anything. Verify actual model, source and licence terms yourself—the checker validates records, not legal rights.


## Optional Sculta prop/environment assets

The 3D Shorts launcher can generate a strict-validated Sculta GLB and import it into the Blender scene. This is intended for procedural props and hard-surface environment elements, not character rigging or animation.

See studio/SCULTA_INTEGRATION.md for installation, the one-prompt pipeline flag, MCP setup and validation boundaries. Sculta remains optional; omitting --sculta-script leaves the existing Blender scene path unchanged. The imported GLB hash is part of the render cache signature.
