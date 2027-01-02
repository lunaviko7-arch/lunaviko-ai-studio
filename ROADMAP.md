# LUNAVIKO AI Studio — six-stage roadmap

This is the project's source-of-truth progress tracker. A stage is marked complete only when its acceptance checks are met.

| Stage | Current status | Acceptance criteria |
|---|---|---|
| 1 — Channel & Branding | Complete | Channel identity, name, tagline, and basic brand direction are defined. |
| 2 — Story & Characters | Basic completed | A repeatable story structure and starter character artwork exist. Consistent, reusable character sheets and richer story quality remain to be improved. |
| 3 — Video Production | Core code and CI passing (139 tests on the verified pipeline commit); real Colab render and human audio/visual review pending | Portrait/landscape rendering, scene transitions, caption overlays, optional narration/music mux, SRT subtitles, thumbnail, metadata draft, and ZIP review packaging are implemented and covered by passing automated tests. Still requires a complete Google Colab run and visual/audio quality review. |
| 4 — Advanced AI / Anime Production | Deferred until the YouTube-first workflow is complete; existing AI art and AnimateDiff code is retained for later validation | Qwen 2.5 1.5B story generation, stylized 3D scene artwork with Stable Diffusion 1.5, and optional AnimateDiff motion clips are integrated in AI mode. The renderer supports animated clips, cinematic camera motion and active-word captions, with a still-image fallback. Still requires successful end-to-end Colab GPU execution, visual/audio quality review, and licence review before the stage can be marked complete. |
| 5 — One-Prompt Automation | Integrated pipeline and pre-production manifests implemented; end-to-end Colab verification pending | One story idea triggers the draft pipeline. Optional trend-aware mode collects public Google Trends India signals and optional YouTube Data API most-popular metadata, then uses broad themes as original story inspiration. Verify the feature in Colab and confirm graceful fallback when sources are unavailable. |
| 6 — Final Review & YouTube Upload | Pending | User reviews and approves the final video and metadata. Only then may a user-controlled upload flow be used. No automatic publishing. |

## Current implementation notes

- `studio/run_studio.py` is the one-prompt orchestration entry point and writes `output/pipeline_status.json` with per-stage running/completed/skipped/failed/fallback states. The review ZIP includes this report plus animation and trend diagnostics.
- `studio/discover_trends.py` collects public trend signals; trend-aware mode is opt-in in the CLI and enabled in the Colab notebook.
- `studio/LUNAVIKO_Colab.ipynb` asks for one story idea and previews the generated draft.
- The default local path remains template-based/procedural; `--ai` selects Qwen 2.5 1.5B story generation and Stable Diffusion 1.5 image generation.
- AI model execution requires a CUDA GPU and model downloads. AI mode now attempts prompt-generated AnimateDiff motion clips with 3D-style art direction; it falls back to camera animation on still images if clip generation fails. It does not yet provide rigged 3D character animation or guaranteed lip-sync.
- Narration and music are generated offline; narration may be unavailable if eSpeak cannot be installed.
- The workflow prepares a local review package only. It does not connect to or publish on YouTube.

## YouTube-first verification and next work

1. GitHub Actions passed on the verified pipeline commit: Python compilation, the complete 139-test suite, and the sample story validation. A subsequent documentation-only update also passed CI. These checks do not prove a full Colab session or visual/audio quality.
2. Run the one-prompt workflow in an actual Colab or supported local runtime and inspect the MP4, narration, music, subtitles, thumbnail, metadata, pre-production manifests, and ZIP package.
3. Verify that the scene images are visually coherent, the narration is audible and correctly timed, the music does not overpower speech, captions are readable on a phone, and the finished video plays from beginning to end.
4. Verify trend-aware mode obtains public India signals when available, records sources, and gracefully falls back when sources are unavailable.
5. Fix issues found in the real render before marking Video Production or One-Prompt Automation complete.
6. Keep YouTube publishing behind explicit user review and approval. No automatic upload.
7. Defer advanced anime-specific work until the YouTube-first production workflow has passed its real-render review.

## Current 3D Shorts direction (Phase 1)

The immediate visual target is original, block-avatar 3D storytelling for vertical YouTube Shorts. Anime production is intentionally deferred. A separate experimental Blender renderer now exists at `studio/generate_3d_short.py` with a procedural two-character forest scene, simple waving gestures, lighting, and a vertical H.264 render path. The Colab notebook includes an opt-in cell (`ENABLE_BLOCK_3D_SHORT = True`) for trying it without replacing the existing AI-image workflow.

This 3D prototype is not yet a complete Shorts creator. Remaining acceptance work: render successfully in Colab, inspect the MP4, add reusable character profiles/rigs, improve movement and facial acting, create a story-to-shot system, integrate voice/audio/subtitles, validate video/audio streams, and complete a human review. CI passing covers syntax and automated tests, not the actual Blender render. The assistant foundation is paused while the user's friend builds their assistant; integrate only after both sides are reviewed.
