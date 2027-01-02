# LUNAVIKO One-Week Anime MVP Sprint

## Goal

Deliver a usable, local-first prototype that can turn an original short episode idea into a reviewable video package. This is a prototype milestone, not a claim of studio-grade animation or feature-length production.

## Day 1 — Reliable project and story intake
- Validate project JSON, character IDs, episode/scene/shot relationships and assets.
- Convert the existing one-prompt story format into a production shot list.
- Export CSV/JSON shot list, storyboard panel metadata and animatic timing.
- Acceptance: sample story produces all four planning exports; CI tests pass.

## Day 2 — Character and visual continuity
- Define reusable character sheets, visual descriptions, costume/palette notes and per-character speaker IDs.
- Add asset manifest and rights/licence fields.
- Add consistency checks that flag missing or conflicting references.
- Acceptance: two scenes can refer to the same character and shared asset IDs without duplication.

## Day 3 — Dialogue and sound
- Support multiple dialogue lines and speaker IDs per scene.
- Generate per-speaker offline voice tracks where supported; keep online TTS optional.
- Add ambience, music and cue manifests with safe default levels.
- Acceptance: generated dialogue timing and audio assets are packaged and inspectable.

## Day 4 — Storyboard and animatic
- Generate storyboard contact sheets from available scene artwork.
- Assemble a timed animatic from storyboard images, shot durations and audio.
- Add deterministic camera presets and transition metadata.
- Acceptance: a low-resolution animatic renders and its duration matches the manifest within tolerance.

## Day 5 — Episode assembly
- Connect the pre-production outputs to the existing FFmpeg video pipeline.
- Add subtitle timing, audio mixing, title/end cards and landscape/vertical output settings.
- Keep advanced GPU animation optional; still-image camera motion is the fallback.
- Acceptance: a short episode draft renders locally without paid services.

## Day 6 — Quality checks and creator handoff
- Validate video dimensions, duration, audio presence, decode integrity and subtitle timing.
- Package MP4, audio, subtitles, manifests, artwork and review reports.
- Add clear warnings for missing assets and incomplete animation.
- Acceptance: a fresh run produces a complete review ZIP and actionable QA report.

## Day 7 — Clean install and demo
- Run CI, sample-project validation and a clean-environment smoke test.
- Fix release-blocking issues and document hardware/software requirements.
- Produce one original short demo and a known-limitations list.
- Acceptance: reproducible demo, passing tests, clear manual-review checklist.

## Explicit exclusions from the one-week target

- Feature-length episodes or an entire multi-episode season.
- Studio-grade hand-drawn frame-by-frame animation or Blue Lock-equivalent production quality.
- Guaranteed character identity across arbitrary AI image/video models.
- GPU-heavy generative video on hardware that is not available.
- Automatic copyright clearance, publishing, monetization, contracts or payment processing.

## Definition of done

A user can enter an original premise, create a structured short story, generate a shot list/storyboard plan/animatic timing, produce narration and a draft video with sound where supported, run objective media checks, and export a review package. Human creative review remains required.
