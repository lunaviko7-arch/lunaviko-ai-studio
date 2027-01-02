# lunaviko-ai-studio
Free AI-powered YouTube video creation workflow for LUNAVIKO.
# LUNAVIKO AI STUDIO

## Mission
Build an AI-powered YouTube Shorts production workflow for LUNAVIKO.

**Tagline:** Stories Beyond Imagination.

## Channel Identity
- Original animated entertainment.
- 3D cartoon stories, comedy, fantasy and emotional adventures.
- English subtitles.
- Vertical video format: 9:16.
- No personal face or recorded voice.

## AI Agent Responsibilities
1. Research original story ideas.
2. Write engaging, original scripts.
3. Maintain consistent characters.
4. Generate animated scenes.
5. Add subtitles and suitable licensed music.
6. Assemble and edit videos.
7. Create titles, descriptions and thumbnails.
8. Prepare videos for YouTube Shorts.

## Rules
- Prefer free tools and services.
- Never purchase subscriptions or credits.
- Never use copyrighted characters or music without permission.
- Avoid repetitive, low-quality mass-produced videos.
- Check every finished video before publishing.
- Never publish without the owner's approval.
- Never expose passwords, API keys or private information.

## Goal
Minimise manual work while maintaining original, high-quality storytelling.

## Quick start

The default workflow is local-first and does not require a paid API.

```bash
python -m pip install -r studio/requirements.txt
python studio/run_studio.py --idea "A tiny robot helps a lost star find its way home"
```

Install the system eSpeak engine before running the default offline narration step. The GitHub Actions test environment installs `espeak-ng`; on your own computer, install the matching package for your operating system.

For a Google Colab setup, open `studio/LUNAVIKO_Colab.ipynb` and follow the notebook from top to bottom. The optional AI generation path requires a CUDA-enabled runtime and the packages in `studio/requirements-ai.txt`.

## Optional features

- `--format shorts` (default) or `--format landscape`
- `--length short` (default) or `--length long`
- `--ai` enables local model-based story/art/animation generation; it requires a CUDA GPU and model downloads.
- `--no-animation` skips the optional animation model stage and keeps camera-motion rendering.
- `--tts-provider edge` uses online Edge TTS; the default eSpeak voice is offline.
- `--whisper-check` enables optional local transcription review; its model may need to be downloaded.
- `--renderer hyperframes` tries the optional HyperFrames renderer. It needs Node.js 22.19+, FFmpeg, FFprobe, and the HyperFrames runtime. FFmpeg remains the default renderer.
- `--sculta-script path/to/prop.sculta` (with `--blender-3d`) optionally generates a strict-checked Sculta GLB and imports it into the Blender 3D Shorts scene. Sculta is an optional procedural prop/environment engine; Blender remains responsible for character animation and final rendering. See `studio/SCULTA_INTEGRATION.md`.

Example:

```bash
python studio/run_studio.py --idea "A brave little cloud learns to make rainbows" --format shorts --length short
```

## Character-aware voice casting

AI-generated stories can include a stable `speaker_id` and a fictional voice profile for each speaking character. The optional online Edge TTS provider selects a synthetic voice by age group and voice-gender presentation, then applies bounded rate and pitch adjustments. The offline eSpeak provider remains free and local: it applies pitch and speaking-rate direction per speaker while retaining the base voice selected with `--voice`. It does not provide the same gender-based voice catalogue as Edge TTS.

Supported fictional performance directions include vocal quality (warm, bright, soft, deep, raspy, clear or airy), delivery condition (natural, tired, hoarse, breathy, whispering or strained), and energy (low, medium or high). These are acting notes, not health assessments. The generated `narration_timing.json` records the profiles and the voice/delivery settings actually assigned to each speaker. Review the audio before publishing; synthetic voices can mispronounce names and may not convey every emotion naturally.

Use `--tts-provider edge` for character-specific Edge voices (internet required), or keep the default `espeak` provider for offline narration. If Edge TTS fails, the pipeline attempts the offline fallback.

## Creator business system

The local-first creator business record module is `studio/creator_business.py`. It provides reusable functions to:
- Track estimated income separately from received income, and planned expenses separately from paid expenses.
- Record views, watch time and subscriber changes by content item and platform.
- Keep an asset/source/licence/permission/attribution register for music, artwork, fonts and other media.
- Track creator programmes, competitions and sponsorship leads with explicit verification status.
- Save and load records as local JSON using an atomic write.

See `studio/CREATOR_BUSINESS.md` for the data model and safety boundaries. This is a record-keeping foundation, not a live YouTube analytics integration, payment processor, tax tool, legal adviser, or guaranteed earnings estimator. Do not store passwords, bank details, payment credentials, government IDs or private customer data. Keep opportunity leads marked `unverified` until checked against the organisation's official source. Contracts, payments and age-restricted account arrangements require appropriate adult involvement.

## Review outputs

The pipeline writes draft assets under `studio/output/`, including the MP4, subtitles, narration and timing, thumbnail, metadata draft, media validation, creative review, and a ZIP review package. Read `studio/REVIEW_CHECKLIST.md` and watch/listen to the complete export before making any publishing decision.

**Nothing is uploaded or published automatically.** Human review and explicit approval are required.

## Development checks

```bash
python -m pip install -r studio/requirements.txt
python -m unittest discover -s studio/tests -v
python -m py_compile studio/run_studio.py studio/render_hyperframes.py studio/package_output.py
```

The automated workflow runs notebook validation, compilation, the pipeline test suite, and sample-story validation on pushes and pull requests.
