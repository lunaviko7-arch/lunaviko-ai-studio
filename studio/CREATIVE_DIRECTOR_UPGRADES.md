# LUNAVIKO Creative Director Upgrade Plan

This plan extends the existing original Roblox-inspired 9:16 Shorts pipeline. It is deliberately staged: preserve the working renderer, add deterministic foundations and tests first, then introduce optional model-assisted features behind explicit settings. No hosted API, paid service, upload, or publish step is enabled by this plan.

## Existing foundations (do not duplicate)

- Reusable hero/friend character profiles in `roblox_3d/characters.json`.
- Story-to-shot conversion with timed shots, camera presets, motion presets, speaker IDs, dialogue intervals, and emotion labels.
- Blender facial cues, blink animation, secondary motion, camera cuts/tracking, render-frame checkpoints, and preview/premium presets.
- Project memory for character canon and episode continuity.
- Media probing, full-file decode checks, asset-rights review, and a manual review package.

Important current limitation: the Blender dialogue mouth cue is text/word-timed. It is not waveform-, phoneme-, or viseme-accurate lip-sync. Existing camera and emotion cues are stylized foundations, not a learned director or full facial rig.

## Initial implementation in this upgrade branch

- Added deterministic scene-emotion inference to the 3D shot-plan converter. Supported explicit scene emotion takes priority; otherwise conservative text cues select a supported expression, with neutral fallback.
- Dialogue lines inherit the inferred scene emotion when their own emotion is missing or unsupported; valid explicit line emotions remain authoritative.
- Added regression tests for inferred emotion, explicit override, and safe fallback.
- This is a foundation only: the Blender renderer still needs render-based review, and advanced audio/phoneme lip-sync is not implemented by this change.

## Upgrade workstreams and acceptance criteria

### 1. Character identity lock
- Treat stable character IDs and approved profile fields as canonical across episodes.
- Validate required appearance fields and reject accidental identity changes unless an explicit story update is approved.
- Add a two-episode regression fixture proving outfit, palette, proportions, and voice profile survive save/load and story generation.
- Keep per-episode temporary costume changes separate from permanent canon.

### 2. Emotion intelligence
- Normalize emotion labels to a small documented vocabulary and map story beats to expression cues.
- Preserve explicit author-provided emotion over inferred emotion.
- Add tests for inference, neutral fallback, invalid labels, and per-speaker targeting.
- Do not claim emotion is correctly performed until a rendered sample is visually reviewed.

### 3. Smart cinematography
- Choose framing from story intent: establishing, action, reaction, dialogue, reveal, and detail.
- Avoid repeating the same framing for adjacent shots unless continuity calls for it.
- Keep camera targets and focus points per shot so tracking does not disturb unrelated focus.
- Add deterministic shot-plan tests for camera intent, continuity, and vertical-safe framing.

### 4. Advanced lip-sync
- Keep current word-timed animation as a clearly labelled fallback.
- Add optional audio analysis that aligns phoneme/viseme events to actual narration timestamps.
- Support speaker-specific mouth tracks and preserve facial-expression channels independently from jaw movement.
- Test timestamp bounds, missing audio, silence, overlapping speakers, and fallback behaviour.
- Require a rendered audio/video sync review; metadata tests alone are insufficient.

### 5. Intelligent sound design
- Model ambience, foley, music, and dialogue as separate, timestamped audio events, each with source, attribution, licence, and provenance metadata.
- Add a procedural SFX generator for simple original sounds (for example, soft whooshes, footsteps, UI-style tones, and stylized impacts). Keep generation deterministic, parameter-bounded, and offline-capable; do not imitate a specific copyrighted recording.
- Add an Openverse discovery adapter for finding candidate sound effects. Treat search results as candidates only: retrieve and verify each asset's individual licence, attribution requirements, source URL, creator, and allowed-use conditions before it can enter a render package. Do not assume every Openverse result is free for every use.
- Add a frame-aware cue mapper that converts story/animation events into audio timestamps using the actual render frame rate and frame index. Support explicit offsets and duration, with deterministic tie-breaking for events on the same frame.
- Provide editable cue overrides so a creator can replace, mute, move, or adjust any generated sound.
- Duck background music under dialogue, manage fades, and prevent clipping or abrupt ends.
- Validate timeline coverage, audio/video duration alignment, sample rate, audio stream presence, and rights-manifest inclusion for every audio asset.
- Test frame-to-time conversion at multiple frame rates, event ordering, missing assets, invalid licences, overlapping cues, and audio mix limits.
- Keep external discovery optional; no automatic downloading or inclusion of an asset whose rights have not been checked.

### 6. AI quality inspector
- Produce an objective report for file integrity, full decode, portrait aspect ratio, duration, audio presence, subtitle timing, black/frozen frames, and audio silence/clipping where measurable.
- Separate machine-checkable failures from subjective review items such as acting, story clarity, and visual appeal.
- Never mark a video publish-ready solely because automated checks pass.
- Include sampled frames and timestamps in the review package when the inspection backend supports it.

### 7. Dynamic environments
- Add bounded, reusable environment profiles for time of day, weather, atmosphere, and story-driven lighting changes.
- Keep environment effects deterministic and optional so preview rendering remains reliable on limited hardware.
- Validate supported values and ensure environment changes do not break character readability or subtitle contrast.

### 8. Story universe memory
- Continue the existing structured continuity model for events, relationships, open threads, locations, and character canon.
- Add explicit canon-vs-episode-state handling, conflict detection, and a human-reviewable change log.
- Test two- and three-episode round trips, deduplication, and conflicting updates.

## Delivery order

1. Character identity lock and continuity regression tests.
2. Emotion normalization and smart shot selection.
3. Objective quality-inspection report.
4. Audio event timeline, procedural SFX, Openverse discovery with licence verification, and frame-accurate cue mapping.
5. Phoneme/viseme lip-sync prototype.
6. Environment profiles and lighting transitions.
7. Cross-episode canon conflict review.

## Release gates

- Run the full Python test suite and GitHub Actions checks.
- Render at least one complete 9:16 Blender story with the intended settings.
- Inspect the exported MP4 from beginning to end, including audio and subtitles.
- Test character continuity across two distinct episodes.
- Verify recovery after an interrupted render.
- Confirm all assets have reviewed rights evidence.
- Keep the result as a draft until a person approves that exact export.

This document is an implementation plan, not a claim that these upgrades are already complete.