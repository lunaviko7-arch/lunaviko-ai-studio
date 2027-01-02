# LUNAVIKO AI Studio

Create a draft story video from one idea. The project supports portrait YouTube Shorts and landscape videos, with scene captions, camera movement, optional offline narration, original synthesized ambient music, SRT subtitles, a thumbnail draft, metadata draft, and a ZIP review package.

**This project creates drafts only. It never uploads or publishes to YouTube.** Watch the exported video and approve the exact version before taking any publishing step.

## LUNAVIKO AI Assistant foundation

The local-first creative assistant is being built as a separate module in `studio/assistant/`. It provides an offline planning fallback, an optional local Ollama provider, SQLite project memory, structured plan validation, and an explicit approval gate before it invokes the existing video pipeline. See [the architecture and phased build plan](AI_ASSISTANT_ARCHITECTURE.md) and [assistant setup notes](assistant/README.md). This is an early foundation; a conversational UI and complete end-to-end assistant workflow are still pending.

## Render validation

The review package's `media_validation.json` probes the MP4, attempts a full FFmpeg decode, checks that an audio stream exists, and (when story metadata and narration timing are available) compares the rendered dimensions and duration against the requested output. A mismatch is marked `needs_manual_review`; these technical checks do not replace watching and listening to the complete video.

## Video length targets

The offline story builder uses five scenes at four seconds each for a roughly 20-second Short draft. The long-form builder uses twenty scenes at eleven seconds each, targeting about 220 seconds (3 minutes 40 seconds) before any extra time needed for spoken narration. AI story generation uses its own shorter Shorts beats and the same eleven-second long-form target. Actual rendered duration follows the generated narration timing, so always confirm the MP4 duration in `media_validation.json` and review the finished video.

## Experimental block-style 3D Shorts renderer

A separate Blender-based prototype now creates original block-style 3D characters, a simple outdoor environment, basic keyframed waving gestures, and a vertical 720×1280 H.264 draft. It is independent of the Stable Diffusion / AnimateDiff image workflow and does not use Roblox game assets.

Install Blender and ensure its executable is on PATH, then run from the repository root:

    python studio/generate_3d_short.py --idea "Two friends discover a glowing map in a forest" --duration 12

See [the 3D Shorts notes](roblox_3d/README.md) for requirements and limitations. This is an early proof of workflow: primitive characters and simple gestures only. Multi-shot story adaptation, reusable rigged characters, dialogue, voice, lip-sync, subtitles, and Colab runtime verification are still pending. The existing image-based pipeline remains unchanged. Use `--blender-3d` with the one-prompt runner to also attempt the Blender render; this stage is optional and records a skip if Blender is unavailable. When narration/music files exist, the 3D launcher muxes them into the Blender MP4; available SRT subtitles are added as a selectable MP4 text track.

## Run in Google Colab (AI mode)

1. Open the [LUNAVIKO Colab notebook](https://colab.research.google.com/github/lunaviko7-arch/lunaviko-ai-studio/blob/feature/local-creative-review-motion-memory/studio/LUNAVIKO_Colab.ipynb).
2. In Colab, choose **Runtime → Change runtime type → GPU**. A free GPU is not guaranteed.
3. Run the notebook cells in order.
4. Enter one original story idea when prompted.
5. Wait for the story model and image model to download and generate the scenes. The first run may take a while, because the AnimateDiff motion adapter is an additional model download.
6. Preview the MP4 and thumbnail, inspect the metadata draft, and optionally download the review ZIP using the final notebook instructions.

The notebook uses the AI path by default:
- **Story writing:** `Qwen/Qwen2.5-1.5B-Instruct` via Transformers.
- **3D-style scene artwork:** `stable-diffusion-v1-5/stable-diffusion-v1-5` via Diffusers.
- **Scene motion:** `guoyww/animatediff-motion-adapter-v1-5-2` with AnimateDiff via Diffusers. It generates short 16-frame motion clips from each scene prompt. This stage is optional and falls back to still artwork with camera movement if the motion model cannot run.
- A CUDA GPU is required. If no GPU is available, AI mode stops with an error rather than silently substituting procedural artwork.

Install dependencies manually, if needed:

```bash
pip install -r studio/requirements.txt
pip install -r studio/requirements-ai.txt
```

## Run locally or use the offline fallback

The one-prompt runner is:

```bash
python studio/run_studio.py --idea "A tiny robot helps a lost kitten"
```

This default path uses a template-based story draft and procedural 2D illustrations. It does not use a generative AI model.

To select real AI story and image generation:

```bash
python studio/run_studio.py --idea "A tiny robot helps a lost kitten" --ai
```

Optional integrations (all opt-in; the offline eSpeak + FFmpeg path remains the default):

```bash
# Optional online Edge TTS (requires internet); eSpeak is attempted if Edge fails
pip install -r studio/requirements-optional.txt
python studio/run_studio.py --idea "A tiny robot helps a lost kitten" --tts-provider edge --edge-voice en-US-AriaNeural --edge-rate +0% --edge-timeout 45

# Optional local Whisper transcript check (first use may download the model)
python studio/run_studio.py --idea "A tiny robot helps a lost kitten" --whisper-check --whisper-model tiny --whisper-language en

# Optional HyperFrames scene-card renderer (audio is muxed into the alternate output)
python studio/run_studio.py --idea "A tiny robot helps a lost kitten" --renderer hyperframes

# Also run the experimental Blender 3D Shorts renderer (preview quality)
python studio/run_studio.py --idea "Two friends discover a glowing map" --blender-3d

# Premium 1080x1920 Blender render (higher compute requirement)
python studio/run_studio.py --idea "Two friends discover a glowing map" --blender-3d --3d-quality premium
```

Edge TTS is network-dependent and falls back to offline eSpeak if it fails. Whisper runs locally after its model is available; use `--whisper-language auto` for language detection. HyperFrames is pinned to CLI 0.10.85 by default (override deliberately with `LUNAVIKO_HYPERFRAMES_VERSION`). It requires Node.js 22.19+, FFmpeg, FFprobe, and a working Chrome/Chromium environment; its `doctor --json` preflight must report `renderReady=true`. The HyperFrames scene-card render is produced first, then available narration and background music are mixed into its MP4 with FFmpeg. The final file is checked for expected dimensions, duration, audio presence, and full-file decode; the standard FFmpeg render remains the default deliverable. The optional dependencies are kept separate from the core and AI requirements; compatibility with every AI dependency combination has not yet been runtime-tested.

Options:

- `--no-animation` skips the optional AnimateDiff stage when using `--ai`.
- `--format shorts` or `--format landscape` (default: `shorts`)
- `--length short` or `--length long` (default: `short`)
- `--voice en-us` (eSpeak voice; default: `en-us`)
- `--story-model MODEL_ID` and `--image-model MODEL_ID` (AI mode only)

The offline template path uses 5 scenes for a short story and 20 for a long story. In AI mode, short stories request 10 faster-paced scenes for more visual beats. The runner clears previous output files before starting so old video/audio drafts are not accidentally reused.


## Trend-aware story inspiration

The Colab notebook enables trend-aware mode. Before writing the story, the pipeline collects public Google Trends RSS signals for India. If you configure `YOUTUBE_DATA_API_KEY` in the Colab environment, it can also read YouTube's public most-popular video metadata through the official YouTube Data API. Without that optional key, Google Trends remains the available source.

Run the feature manually with:

```bash
python studio/run_studio.py --idea "A little robot helps a lonely kitten" --ai --trend-aware
```

Trend signals are passed to the story model as optional, high-level inspiration. Your original idea remains the priority; the model is instructed not to copy video titles, scripts, creators, characters, music, or distinctive styles. If trend sources are unavailable, the pipeline continues with your original idea. The feature does not scrape private accounts, comments, or restricted social feeds, and it is not a complete social-listening service. Trend popularity is not a guarantee of views. Review all ideas before production.

## Output files

The pipeline writes files under `studio/output/`:

- `lunaviko_short.mp4` — rendered video (the filename is retained for both formats).
- `subtitles.srt` — subtitle file.
- `thumbnail_draft.jpg` — editable thumbnail draft.
- `youtube_metadata_draft.json` — editable title/description/tags draft.
- `lunaviko_review_package.zip` — review bundle containing the video, referenced scene artwork and generated animation clips, subtitles, thumbnail, metadata, available audio assets, and stage/animation/trend diagnostic reports.
- `pipeline_status.json` — per-stage status report, including skipped optional steps and animation fallback information.
- `media_validation.json` — FFmpeg metadata checks plus a full-file decode check, audio-stream presence, and optional asset checks including Whisper and HyperFrames outputs; these are technical checks, not a visual or listening-quality assessment.
- `whisper_validation.json` — optional local transcription comparison report.
- `lunaviko_3d_short.mp4` — optional Blender 3D draft; narration and background music are muxed when available.
- `lunaviko_hyperframes.mp4` and `hyperframes_project/` — optional HyperFrames scene-card render with available narration/music muxed into the MP4, plus its source project.

Narration is generated offline with eSpeak NG when available. If it cannot be installed or run, the pipeline can continue without narration. Ambient music is synthesized locally; it is not an AI music-generation model. The renderer mixes available narration and music into the MP4.

## Technical notes and limitations

- AI mode now requests polished stylized 3D scene artwork and tries to generate short AnimateDiff motion clips for each scene. The renderer blends those clips into the final edit, adds moving word-highlight captions, camera motion and transitions. If AnimateDiff fails or is skipped, the renderer falls back to still artwork with pan/zoom. The current pipeline does not use rigged 3D characters, precise facial/lip-sync animation or guaranteed character continuity between generated clips.
- AI-generated images may have inconsistent characters, unwanted artifacts, or other quality issues. Inspect every scene and the complete exported video.
- The offline fallback artwork is procedural Pillow drawing, not AI artwork.
- Landscape artwork is arranged for a horizontal video; review composition and cropping.
- Model downloads require internet access, storage, and compute. Colab GPU availability and session limits can affect completion time.
- Review each model's current licence and usage restrictions before distributing or monetising generated content. Only use assets you own or are licensed to use.

## Manual review checklist

Use [REVIEW_CHECKLIST.md](REVIEW_CHECKLIST.md) before deciding whether a draft is ready. Check story coherence, character consistency, image quality, narration, music, subtitle timing, MP4 playback, aspect ratio, thumbnail, metadata, and asset/model rights.

## Current project status

See the repository-root [ROADMAP.md](../ROADMAP.md) for the six-stage progress tracker. Automated GitHub checks validate code and small pipeline tests; they do **not** prove that the full AI models have completed a real Colab run. Stages 3–5 remain subject to end-to-end runtime verification and output review. Stage 6 requires your explicit approval.

## Useful scripts

- `studio/generate_ai_story.py` — AI story generation.
- `studio/generate_ai_art.py` — AI scene image generation.
- `studio/generate_story.py` — offline template story draft.
- `studio/generate_art.py` — procedural fallback illustrations.
- `studio/create_video.py` — MP4 rendering and optional audio mux.
- `studio/generate_subtitles.py` — SRT subtitle export.
- `studio/prepare_publish.py` — review-only thumbnail and metadata drafts.
- `studio/package_output.py` — ZIP review package.
- `studio/run_studio.py` — one-prompt pipeline orchestration.
- `studio/discover_trends.py` — public trend signal collection for India.

## Original story inspiration and visual styles

Use a short, high-level premise as a creative seed without recreating the source work. The AI story writer is instructed to invent new characters, setting, world rules, relationships, conflicts, scene sequence, dialogue, visual motifs, and ending. Do not paste manhwa chapters, panels, dialogue, or character descriptions, and do not request a copy of a named creator's or franchise's distinctive style. Only use reference material you have the right to use.

Example:

```bash
python studio/run_studio.py \
  --idea "A quiet apprentice discovers a city that appears only during rain" \
  --reference-premise "A lonely student discovers a hidden world" \
  --visual-style anime_inspired --format shorts --length short --ai
```

Available broad visual treatments: `cinematic_3d`, `anime_inspired`, `manhwa_panel` (original webcomic-like composition, not copied artwork), `comic_ink`, `watercolor`, `stop_motion`, `claymation`, `pixel_art`, `paper_cutout`, `storybook_2d`, and `realistic_cinematic`.

The `--format` option selects vertical Shorts or horizontal landscape output; `--length` selects a short or longer story. AI mode uses the local story model to generate the new story. The offline template mode records the premise/style and supplies styled scene prompts, but is a deterministic fallback rather than a full story-rewriting model. Visual style labels are broad visual categories; they do not guarantee every scene will render perfectly consistently.

## Creative Director upgrades

The staged plan for character identity locking, emotion-aware acting, smart cinematography, advanced lip-sync, timed sound design, automated quality inspection, dynamic environments, and story-universe continuity is documented in [`CREATIVE_DIRECTOR_UPGRADES.md`](CREATIVE_DIRECTOR_UPGRADES.md). This is a staged implementation plan; features remain subject to their stated tests and render-review gates.

## Integrated production architecture

The ten connected production systems and their implementation gates are documented in [`INTEGRATED_PRODUCTION_SYSTEMS.md`](INTEGRATED_PRODUCTION_SYSTEMS.md). The shared versioned project contract and adapters live in `production_contract.py`; tests are in `tests/test_production_contract.py`. These are foundational architecture and validation components, not a claim that every production feature is complete.


## Creative Director tools (experimental foundations)

The separate `creative_director.py` module provides deterministic, offline-first helpers for professional motion metadata, scene-aware media ranking, frame-indexed audio cues, original procedural WAV effects, advisory creative review, and multi-track OpenTimelineIO-shaped JSON export. It does not silently download media, approve third-party licences, or publish projects.

Examples from the repository root:

```bash
# Generate an original short UI-style sound
python studio/creative_director_cli.py sfx --kind magic_chime --duration 0.4 --output studio/output/magic_chime.wav

# Convert animation frame cues to exact timeline timestamps
python studio/creative_director_cli.py audio-timeline --events studio/output/audio_events.json --fps 24 --output studio/output/audio_timeline.json

# Create an advisory review from a generated shot plan
python studio/creative_director_cli.py review --shot-plan studio/output/lunaviko_3d_short.shot_plan.json --output studio/output/creative_review.json

# Search Openverse metadata only; inspect each licence and attribution before use
python studio/creative_director_cli.py openverse --query "forest ambience" --output studio/output/openverse_candidates.json

# Export separate editable media tracks from a project descriptor
python studio/creative_director_cli.py export-otio --project studio/output/editable_project.json --output studio/output/lunaviko_project.otio
```

The media picker ranks candidate metadata supplied by a creator; Openverse results remain unapproved until rights are checked. Procedural sound effects are simple original tones, not substitutes for reviewed professional recordings. The OTIO export references separate media tracks and requires a target-editor reopen check; it does not convert a flattened MP4 into independently editable source layers. These helpers are experimental and must pass CI plus real project review before being treated as production-ready.


### Advanced Creative Director workflows

Generate word/phoneme-timed viseme cues from an aligned word JSON file (each word needs `text`, `start`, and `end`; local eSpeak NG can estimate phoneme sequences inside each word interval):

```bash
python studio/creative_director_cli.py visemes --words studio/output/whisper_words.json --duration 12 --fps 24 --phonemize --output studio/output/visemes.json
```

Create bounded environment keyframes (for example, begin in a clear day and transition to mist):

```bash
printf '[{"at_seconds":0,"profile":{"preset":"clear_day"}},{"at_seconds":5,"profile":{"preset":"night_mist","fog_density":0.4}}]' > studio/output/environment_changes.json
python studio/creative_director_cli.py environment --changes studio/output/environment_changes.json --fps 24 --duration 12 --output studio/output/environment_keyframes.json
```

Pass the generated cues and optional environment keyframes into the Blender launcher:

```bash
python studio/generate_3d_short.py --idea "Two friends discover a glowing map" --duration 12 --viseme-json studio/output/visemes.json --environment-json studio/output/environment_keyframes.json --output studio/output/lunaviko_3d_short.mp4
```

Save an editable native Blender scene alongside the rendered MP4:

```bash
python studio/generate_3d_short.py --idea "Two friends discover a glowing map" --duration 12 --save-blend --output studio/output/lunaviko_3d_short.mp4
```

This preserves the procedural 3D scene, character objects, lights, cameras, and animation curves in a `.blend` file. The exported MP4 is still a flattened video; external audio and captions remain separate timeline references in the OTIO project.

Inspect a completed render for full decode, black/frozen intervals, audio levels, stream presence, portrait dimensions and subtitle cue bounds:

```bash
python studio/creative_director_cli.py inspect-media --video studio/output/lunaviko_3d_short.mp4 --subtitles studio/output/subtitles.srt --output studio/output/creative_quality_report.json
```

Mix separate narration, ducked background music and timed SFX into a new MP4 (the source render is preserved):

```bash
python studio/creative_director_cli.py mix-audio --video studio/output/lunaviko_3d_short.mp4 --narration studio/output/narration.wav --music studio/output/background_music.wav --effects studio/output/audio_effects.json --output studio/output/lunaviko_mixed.mp4
```

Search image candidates for props/background references (metadata only; no downloads):

```bash
python studio/creative_director_cli.py openverse --media-type images --query "stylized forest clearing" --output studio/output/image_candidates.json
```

Character canon is stored with the series project memory. A changed appearance, ID, name, or removed canonical character is blocked unless the creator explicitly approves it:

```bash
python studio/apply_project_memory.py --seed-only
python studio/apply_project_memory.py --seed-only --approve-character-changes
```

Review an Openverse candidate's known licence restrictions before creator approval:

```bash
python studio/creative_director_cli.py rights-review --candidate studio/output/openverse_candidate.json --creator-approved --output studio/output/rights_review.json
```

Packaging now includes an OTIO-shaped separate-track timeline and an objective media-quality report when the standard package command runs. Word-level viseme intervals remain estimates unless the supplied timing came from a real forced aligner; eSpeak NG estimates phoneme order within each word, not exact phoneme boundaries. A flattened video remains a flattened picture track.
