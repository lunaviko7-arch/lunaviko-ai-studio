# LUNAVIKO AI Studio — six-stage roadmap

This is the project's source-of-truth progress tracker. A stage is marked complete only when its acceptance checks are met.

| Stage | Current status | Acceptance criteria |
|---|---|---|
| 1 — Channel & Branding | Complete | Channel identity, name, tagline, and basic brand direction are defined. |
| 2 — Story & Characters | Basic completed | A repeatable story structure and starter character artwork exist. Consistent, reusable character sheets and richer story quality remain to be improved. |
| 3 — Video Production | Code + CI checks passing; Colab end-to-end review pending | Portrait/landscape rendering, scene transitions, caption overlays, optional narration/music mux, SRT subtitles, thumbnail, metadata draft, and ZIP review packaging are implemented and covered by passing automated tests. Still requires a complete Google Colab run and visual/audio quality review. |
| 4 — Automatic AI Generation | 3D-style AI art + AnimateDiff integration committed; runtime verification pending | Qwen 2.5 1.5B story generation, stylized 3D scene artwork with Stable Diffusion 1.5, and optional AnimateDiff motion clips are integrated in AI mode. The renderer supports animated clips, cinematic camera motion and active-word captions, with a still-image fallback. Still requires successful end-to-end Colab GPU execution, visual/audio quality review, and licence review before the stage can be marked complete. |
| 5 — One-Prompt Automation | Trend-aware feature committed; end-to-end verification pending | One story idea triggers the draft pipeline. Optional trend-aware mode collects public Google Trends India signals and optional YouTube Data API most-popular metadata, then uses broad themes as original story inspiration. Verify the feature in Colab and confirm graceful fallback when sources are unavailable. |
| 6 — Final Review & YouTube Upload | Pending | User reviews and approves the final video and metadata. Only then may a user-controlled upload flow be used. No automatic publishing. |

## Current implementation notes

- `studio/run_studio.py` is the one-prompt orchestration entry point and writes `output/pipeline_status.json` with per-stage running/completed/skipped/failed/fallback states. The review ZIP includes this report plus animation and trend diagnostics.
- `studio/discover_trends.py` collects public trend signals; trend-aware mode is opt-in in the CLI and enabled in the Colab notebook.
- `studio/LUNAVIKO_Colab.ipynb` asks for one story idea and previews the generated draft.
- The default local path remains template-based/procedural; `--ai` selects Qwen 2.5 1.5B story generation and Stable Diffusion 1.5 image generation.
- AI model execution requires a CUDA GPU and model downloads. AI mode now attempts prompt-generated AnimateDiff motion clips with 3D-style art direction; it falls back to camera animation on still images if clip generation fails. It does not yet provide rigged 3D character animation or guaranteed lip-sync.
- Narration and music are generated offline; narration may be unavailable if eSpeak cannot be installed.
- The workflow prepares a local review package only. It does not connect to or publish on YouTube.

## Verification still required

1. Latest GitHub Actions checks on the renderer-validation branch passed for camera-motion behavior, renderer regression coverage, animation story validation, subtitle timing, and review-package path safety. These automated checks do not prove a complete Colab session or visual quality.
2. Run the notebook in an actual Colab runtime and inspect the pipeline stage report, MP4, audio, subtitles, thumbnail, metadata, and ZIP.
3. Verify trend-aware mode obtains public India signals when available, records its sources, and gracefully falls back when a source is unavailable.
4. Fix issues found during that run before calling Stage 3 or Stage 5 complete.
5. Run the AI notebook in Colab with GPU enabled; verify Qwen story JSON, Stable Diffusion scene images, AnimateDiff clips on the available GPU, final video/audio, and review package. Confirm model licence conditions before monetisation.
6. Keep Stage 6 behind explicit user review and approval.
