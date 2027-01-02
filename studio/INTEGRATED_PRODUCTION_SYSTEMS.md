# LUNAVIKO Integrated Production Systems

This document defines how the ten production systems fit into one local-first Shorts pipeline. It is an implementation contract and roadmap, not a claim that every capability is already complete.

## Product target

One story idea should produce a review-ready, original 9:16 3D story short. The same project data must drive characters, scenes, dialogue, animation, rendering, editing, review, and export. Landscape episodes are a later format extension. Anime production remains deferred.

## Shared project contract

The canonical project is a versioned JSON document. All systems read and write through validated project data rather than inventing incompatible private formats.

Required top-level sections:
- `schema_version`: integer for migrations.
- `project`: stable project ID, title, target format, FPS, resolution, quality preset.
- `series`: series ID, episode number, continuity notes.
- `characters`: stable character IDs, appearance/profile references, voice profile IDs.
- `environments`: stable environment IDs and asset references.
- `scenes`: ordered scene IDs, duration, environment ID, shot list, cast, dialogue, action, camera and audio cues.
- `assets`: relative paths, type, origin/licence metadata, content hash where available.
- `outputs`: generated media paths and validation reports.

Existing `story.json`, `characters.json`, shot plans, narration timing, project memory and production-project validation should be adapted through explicit adapters. Do not silently change their current formats.

## Ten connected systems

| # | System | Existing foundation | Required completion |
|---|---|---|---|
| 1 | Character creation studio | `characters.json`, Blender primitive characters, project memory | Reusable rigged character assets, outfit variants, expression presets, stable IDs, preview and validation |
| 2 | Animation engine | Blender arm/leg pivots, motion presets, motion recipe catalogue | Reusable rig interface, root motion, locomotion/action blending, collision-aware blocking, retargeting-ready data |
| 3 | Facial and lip-sync engine | Blink/brow/mouth animation and text-derived dialogue cues | Audio/phoneme or forced-alignment timing, viseme tracks, emotion cues, speaker validation |
| 4 | Environment generator | Procedural Blender forest and depth layers | Reusable modular sets, lighting presets, asset manifests, scene dressing and camera-safe composition |
| 5 | Cinematic direction system | Shot planner, camera cuts/tracking, depth of field, color management | Story-aware shot selection, screen direction, continuity checks, shot transition rules and preview |
| 6 | Voice studio | eSpeak narration, optional Edge TTS, voice profiles | Per-character voice selection, dialogue segmentation, pronunciation controls, timing/alignment and voice QA |
| 7 | Automatic editing engine | FFmpeg assembly, subtitles, music and audio mux | Timeline as source of truth, beat-aware edits, loudness checks, caption-safe layout and deterministic re-render |
| 8 | Quality-control engine | MP4 review, FFprobe, full decode, silence and visual heuristics | Frame-by-frame diagnostics, continuity checks, audio/video sync checks, review report and manual approval gate |
| 9 | LUNAVIKO control studio | CLI, Colab notebook, assistant prototype, project files | Guided project creation, character/scene editor, render queue, progress, preview, logs and recovery |
| 10 | Creator/publishing toolkit | Thumbnail/metadata drafts, creator-business utilities | Export presets, rights manifest, thumbnail review, metadata checks, analytics import; publishing stays explicit/manual |

## Shared data flow

1. Story planner creates a validated episode and scene outline.
2. Character and environment registries resolve stable IDs and licensed/original assets.
3. Direction planner converts scenes into shot plans with camera, action, dialogue and timing.
4. Voice studio generates per-speaker audio and timing/alignment metadata.
5. Animation and facial systems consume the same shot and dialogue timelines.
6. Renderer produces scene clips and a deterministic edit timeline.
7. Editing engine assembles video, voice, music, effects and subtitles.
8. QC checks media integrity and reports heuristic findings; a human reviews the video and audio.
9. Control studio presents previews, logs and approval state.
10. Export toolkit creates review-ready files and metadata drafts. No upload or publishing without explicit user action.

## Cross-system invariants

- Stable IDs, not display names, link characters, environments, speakers and assets.
- All time values use seconds in project data and are converted to frames at render boundaries.
- Every asset records origin and licence status; unknown rights are flagged, not treated as cleared.
- Every generated file is written to a temporary path, validated, then atomically installed.
- Optional AI/GPU tools must have deterministic offline fallbacks where practical.
- A failed optional stage must be marked failed/skipped/fallback in pipeline status; never report false success.
- Render settings, seed, tool versions and asset manifest are recorded for reproducibility.
- QC automation cannot certify story quality, lip-sync quality or rights clearance. Human review remains required.
- No paid API is required for the baseline path. Optional integrations must be clearly identified.

## Delivery gates

### Gate A — Stable 3D vertical short
- Blender renderer works on the supported Colab/runtime version.
- At least two original characters appear across multiple shots.
- Output is valid 9:16 H.264 MP4 with expected duration and audio streams when requested.
- A reviewer can watch and listen to the full output.

### Gate B — Character performance
- Reusable character asset and rig contract.
- Walk/run/idle/gesture/reaction actions can blend and return to neutral.
- Dialogue timing is tied to generated audio; speaker and mouth cues are validated.

### Gate C — Full production integration
- One project document drives story, cast, sets, shot plan, voice, animation and edit.
- Interrupted stages recover safely and pipeline status is truthful.
- Re-running the same project/settings produces traceable outputs.

### Gate D — Creator-ready release
- Control studio can create, preview, render and inspect a project.
- Export package includes MP4, thumbnail, captions, metadata draft, asset/rights manifest and QC report.
- Manual approval is required before any external publication.

## Implementation order

1. Fix and repeatedly smoke-test the real Blender render path.
2. Define and validate the shared project contract and adapters.
3. Upgrade reusable character assets and animation controls.
4. Replace text-only mouth timing with audio-aligned visemes where supported.
5. Build modular environment and cinematic direction libraries.
6. Connect per-character dialogue and voice timing.
7. Make the edit timeline the single source for final assembly.
8. Expand QC to audio/video sync and continuity diagnostics.
9. Connect the control studio to project/render/status APIs.
10. Finish export, rights manifest and manual publishing review.

## Current truth

This repository already contains useful foundations for all ten areas, but many are prototypes, CLI tools or metadata workflows. This document does not mark them complete. A feature is complete only after implementation, automated tests, a real render where applicable, and a human review of the resulting video/audio.
