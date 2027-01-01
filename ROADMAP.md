# LUNAVIKO AI Studio — six-stage roadmap

This is the project's source-of-truth progress tracker. A stage is marked complete only when its acceptance checks are met.

| Stage | Current status | Acceptance criteria |
|---|---|---|
| 1 — Channel & Branding | Complete | Channel identity, name, tagline, and basic brand direction are defined. |
| 2 — Story & Characters | Basic completed | A repeatable story structure and starter character artwork exist. Consistent, reusable character sheets and richer story quality remain to be improved. |
| 3 — Video Production | In progress | Render Shorts and landscape videos; add captions, optional narration/music, thumbnail, metadata, and review package. Complete an end-to-end run in Google Colab and review output quality. |
| 4 — Automatic AI Generation | Pending | Integrate and test actual generative models for story writing and scene artwork; clearly document model, access, quota, runtime, and cost requirements. Procedural templates/drawings do not count as AI generation. |
| 5 — One-Prompt Automation | Basic implementation committed; verification pending | One story idea should trigger the complete draft pipeline with sensible defaults. Verify the runner and the single-prompt Colab notebook end to end. |
| 6 — Final Review & YouTube Upload | Pending | User reviews and approves the final video and metadata. Only then may a user-controlled upload flow be used. No automatic publishing. |

## Current implementation notes

- `studio/run_studio.py` is the one-prompt orchestration entry point.
- `studio/LUNAVIKO_Colab.ipynb` asks for one story idea and previews the generated draft.
- Story generation is currently deterministic/template-based.
- Artwork is currently procedural 2D drawing; the renderer animates still images with camera movement and transitions. There is no 3D character animation yet.
- Narration and music are generated offline; narration may be unavailable if eSpeak cannot be installed.
- The workflow prepares a local review package only. It does not connect to or publish on YouTube.

## Verification still required

1. Confirm the latest GitHub Actions test run for the one-prompt runner and notebook changes.
2. Run the notebook in an actual Colab runtime and inspect the MP4, audio, subtitles, thumbnail, metadata, and ZIP.
3. Fix issues found during that run before calling Stage 3 or Stage 5 complete.
4. Evaluate a real generative-AI provider for Stage 4 without describing procedural fallback output as AI-generated.
5. Keep Stage 6 behind explicit user review and approval.
