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

- Added deterministic scene-emotion inference to the 3D shot-plan converter. Supported explicit scene emotion takes priority; otherwise conservative text cues select a supported expression, with neutral fallback. Dialogue lines inherit scene emotion only when their own value is missing or unsupported.
- Added character registry validation for stable IDs, display names, RGB appearance palettes, and finite placement values. Added identity-diff and approval-gate helpers; scene-position-only changes do not count as identity changes. The 3D renderer validates the registry before rendering.
- Added story-intent camera selection, adjacent preset variation, and deterministic motion-polish metadata to generated shot plans.
- Added an offline-first Creative Director helper module for easing curves, motion-profile metadata, scene-aware candidate ranking, Openverse audio metadata discovery, frame-indexed audio cue timing, original procedural WAV effects, advisory creative review, and separate-track OTIO-shaped timeline export.
- Added a CLI for those helper workflows, unit tests for core functions, and README usage examples.
- Added bounded environment presets and frame-timed environment keyframes, plus a canon conflict detector and approval-gated snapshot update helper; both are exposed through the CLI and covered by tests.
- Added local eSpeak NG phonemization for timestamped words, IPA/ARPABET-to-viseme mapping, optional viseme JSON input to the Blender launcher, and mouth-jaw keyframe application. Phoneme order is estimated within each supplied word interval; exact phoneme boundaries still require a forced aligner.
- Added objective media inspection for full decode, portrait orientation, black/frozen intervals, audio levels, stream presence, and subtitle cue bounds; added sidechain-ducked narration/music/SFX mixing with a limiter.
- Added a known-licence constraint review for Openverse candidates, with explicit creator approval and manual source-page review gates.
- Integrated environment lighting/world-colour keyframes into Blender, optional viseme/environment files into the launcher, and OTIO editable-track plus media-quality reports into the review package.
- Added tests and CLI documentation for these workflows.
- Added persistent character-registry snapshots to project memory with approval gates for appearance/ID/name changes and removals; retired characters remain in episode history.
- Added clamped Bezier interpolation for keyed Blender motion curves and expanded Openverse metadata discovery to image as well as audio candidates.
- Added opt-in native `.blend` scene saving (objects, rigs, lights, cameras, and animation curves) and included the scene file in the editable review package when present; OTIO still represents the MP4 as a flattened picture clip with separate audio/caption references.
- Expanded creative review with explainable shot pacing, caption-density, emotional-range, motion-coverage, and camera-variety recommendations.
- These are foundations only. The new motion profiles do not yet drive a complete advanced Blender rig; Openverse results are not automatically downloaded or rights-approved; procedural SFX are simple synthesized tones; and OTIO output still requires validation in a target editor. Full multi-episode canon persistence, advanced phoneme/viseme lip-sync, and render-based quality review remain future work.
- GitHub Actions must pass, and rendered motion/audio/editable-project outputs must be reviewed before any feature is considered production-ready.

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

### 6. AI quality inspector and Creative Quality Director
- Produce an objective report for file integrity, full decode, portrait aspect ratio, duration, audio presence, subtitle timing, black/frozen frames, and audio silence/clipping where measurable.
- Add a creative review pass for motion smoothness, shot variety, visual hierarchy, character consistency, subtitle readability, sound timing, and story clarity.
- Separate measurable defects from subjective recommendations; show evidence, timestamps, confidence, and suggested fixes where possible.
- Offer safe, reversible correction suggestions and require creator approval before changing the project.
- Never mark a video publish-ready solely because automated checks pass; final approval remains human.

### 7. Dynamic environments
- Add bounded, reusable environment profiles for time of day, weather, atmosphere, and story-driven lighting changes.
- Keep environment effects deterministic and optional so preview rendering remains reliable on limited hardware.
- Validate supported values and ensure environment changes do not break character readability or subtitle contrast.

### 8. Story universe memory
- Continue the existing structured continuity model for events, relationships, open threads, locations, and character canon.
- Add explicit canon-vs-episode-state handling, conflict detection, and a human-reviewable change log.
- Test two- and three-episode round trips, deduplication, and conflicting updates.

### 9. Professional animation and motion polish
- Improve timing, spacing, anticipation, follow-through, easing, foot contact, body weight, and secondary motion while preserving the stylized Roblox-inspired character language.
- Select motion behaviours from story intent and character state rather than repeating generic idle/walk/gesture loops.
- Add continuity checks for position, facing, contact, and motion transitions between shots.
- Keep procedural motion deterministic and provide quality/performance presets for constrained GPUs.
- Test motion curves and transition metadata; require reviewed renders to assess whether movement actually looks natural.

### 10. Intelligent media picker
- Build a scene-aware asset search and selection layer for permitted footage, stills, textures, props, and sound assets.
- Rank candidates by story relevance, visual style, aspect ratio, resolution, technical quality, and licence suitability.
- Show source, creator, licence, attribution text, and usage restrictions before approval.
- Distinguish generated 3D scene assets from externally sourced media; do not silently mix incompatible visual styles.
- Require explicit approval before downloading or adding external assets to a project. Never bypass paywalls, access controls, or licence restrictions.

### 11. Creative taste engine
- Evaluate composition, visual hierarchy, subject readability, colour harmony, shot pacing, negative space, subtitle safe zones, and consistency across a Short.
- Provide explainable recommendations (for example, suggest a closer reaction shot or reduce competing background detail) with evidence and confidence.
- Use a consistent visual style guide for the series while allowing deliberate story-driven variation.
- Keep recommendations advisory and reversible; do not present subjective taste scores as objective truth.

### 12. Editable project export
- Export a portable project package alongside the final MP4, with separate timeline tracks for rendered video/shot segments, dialogue, music, ambience, foley, captions, and effect metadata where supported.
- Include source assets, rights manifest, project settings, shot plan, timing, and a human-readable README.
- Prefer an interchange format supported by common editors (for example, an OpenTimelineIO timeline plus media references) and document any editor-specific limitations.
- Preserve frame rate, resolution, audio sample rate, offsets, and track names; verify that the project reopens and media references resolve.
- Keep the rendered MP4 as a dependable fallback. Do not claim native editable layers if the package only contains a flattened video.

## Delivery order

1. Character identity lock and continuity regression tests.
2. Professional animation foundations and emotion-aware smart shot selection.
3. Creative taste guidance and objective/creative quality inspection.
4. Intelligent media picker with rights-aware approval.
5. Audio event timeline, procedural SFX, Openverse discovery with licence verification, and frame-accurate cue mapping.
6. Phoneme/viseme lip-sync prototype.
7. Environment profiles and lighting transitions.
8. Editable project export and reopen validation.
9. Cross-episode canon conflict review.

## Release gates

- Run the full Python test suite and GitHub Actions checks.
- Render at least one complete 9:16 Blender story with the intended settings.
- Inspect the exported MP4 from beginning to end, including motion, audio and subtitles.
- Test character continuity across two distinct episodes.
- Verify recovery after an interrupted render.
- Confirm all external assets have reviewed rights evidence.
- Reopen an exported editable project and verify that tracks and media references resolve.
- Keep the result as a draft until a person approves that exact export.

This document is an implementation plan, not a claim that these upgrades are already complete.