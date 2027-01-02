# LUNAVIKO One-Week YouTube Creator MVP Sprint

## Goal

Finish a reliable first version of the original LUNAVIKO YouTube video creator: one original idea in, one reviewable Short or landscape story video out. Prioritise repeatability, clear storytelling, readable captions, usable audio, and a complete creator handoff. This is a working MVP target, not a promise of professional studio quality.

## Day 1 — Stabilise the one-prompt pipeline
- Keep story intake, format selection, narration, music, subtitles, rendering, metadata, and ZIP packaging in one predictable workflow.
- Validate every stage's inputs and outputs; make failures visible in pipeline_status.json.
- Ensure a fresh run cannot accidentally reuse stale assets.
- Acceptance: clean CI and a complete local sample run with all expected output files.

## Day 2 — Improve story quality
- Improve the story prompt and scene structure for a clear hook, rising interest, payoff, and ending.
- Check that every scene has a useful visual prompt and caption/narration.
- Keep reference-premise use high-level and require genuinely original story elements.
- Acceptance: several varied original premises produce coherent, reviewable scripts without copying existing works.

## Day 3 — Improve artwork and character continuity
- Strengthen reusable character descriptions, scene references, and visual prompt consistency.
- Add clear missing-artwork and quality warnings; keep the procedural fallback labelled as a fallback.
- Record asset provenance and licence notes where known.
- Acceptance: a sample story has complete scene artwork and a reviewer can identify continuity issues.

## Day 4 — Improve motion and editing
- Refine camera movement, transitions, caption animation, scene pacing, and phone-safe text placement.
- Keep rendering deterministic and provide a reliable still-artwork fallback if optional motion generation fails.
- Test both vertical 9:16 Shorts and horizontal landscape output.
- Acceptance: both formats render, decode, and have the expected dimensions and timing.

## Day 5 — Improve voice and sound
- Verify narration timing, voice selection, music levels, and audio mixing.
- Keep offline voice/music available by default and optional online services opt-in.
- Add checks for missing, silent, clipped, or badly timed audio where technically measurable.
- Acceptance: a complete sample export contains the intended audio streams and readable subtitles, with human listening still required.

## Day 6 — Creator handoff and quality review
- Validate MP4 dimensions, duration, audio streams, full-file decode, subtitles, thumbnail, metadata, and package contents.
- Make the review ZIP self-contained and include diagnostics, story, artwork, and pre-production manifests.
- Add a concise manual review checklist and clear known-limitations report.
- Acceptance: a clean run produces a complete review package and actionable QA report.

## Day 7 — End-to-end demo and handover
- Run a fresh environment smoke test and the full automated suite.
- Run the workflow in an available supported runtime; inspect the actual video and listen to the audio.
- Fix release-blocking issues and document setup, compute requirements, and fallback behaviour.
- Acceptance: one original Short is reproducibly generated, manually reviewed, and delivered as a review package.

## Deferred until after the YouTube MVP

- Full anime episodes, series bible tooling, and episode-scale production.
- Professional hand-drawn animation, rigged character animation, advanced lip-sync, and major-studio quality.
- Guaranteed identity consistency across arbitrary AI models.
- GPU-heavy generation where compatible hardware is unavailable.
- Automatic publishing, copyright clearance, monetization guarantees, contracts, or payment processing.

## Definition of done

A creator can enter an original idea, generate a coherent story and scene plan, create scene artwork, produce a vertical Short or landscape video with narration/music/subtitles where supported, run technical media checks, and receive a complete review package. A human must watch the video, listen to the audio, check rights and approve the final version. Nothing is uploaded automatically.
