# LUNAVIKO AI Studio — starter

This folder contains a local video-creation starter: turning a story idea and scene illustrations into a vertical Shorts or horizontal landscape MP4 with captions, gentle camera movement, optional narration, subtitles, and a review-only thumbnail/metadata package.

## Run in Google Colab

**Easiest option:** open the [LUNAVIKO Colab Quick Start notebook](https://colab.research.google.com/github/lunaviko7-arch/lunaviko-ai-studio/blob/main/studio/LUNAVIKO_Colab.ipynb), choose **Runtime → Change runtime type → GPU**, then run the cells in order. The notebook installs the optional AI dependencies, asks for one story idea, and runs the AI story-and-art pipeline. GPU availability is not guaranteed; if no GPU is allocated, the AI run stops with a clear error. The final review ZIP download is optional and must be started manually.


1. Open the Colab notebook linked above and run its cells in order.
2. Install dependencies with `!pip install -r studio/requirements.txt`.
3. Enter an original story idea and choose vertical Shorts or horizontal landscape format, plus a short or longer story draft.
4. In its current default AI mode, the notebook runs `studio/generate_ai_story.py` and `studio/generate_ai_art.py` to create the story and scene illustrations, then renders the video. The offline template/procedural path remains available by running `studio/run_studio.py` without `--ai`.
5. The result is saved to `studio/output/lunaviko_short.mp4`. The notebook also attempts to create free offline English narration with eSpeak and add it to the video; if speech setup is unavailable, it still creates a silent video.

To run manually after creating a story, use `python studio/generate_art.py` followed by `python studio/create_video.py`. You can replace the generated PNG files with your own licensed artwork at any time.

## Customize a story

Edit `story.json`. Each scene has:
- `image`: path to a scene image, relative to this folder.
- `caption`: original on-screen text.
- `visual_prompt`: a prompt you can use with an image tool to create matching original artwork.

Keep character descriptions consistent across all scene prompts. Use only artwork and audio you own or are licensed to use.

## Current limitations

- The offline fallback scene artwork is generated locally with Pillow as procedural 2D illustrations. AI mode instead uses Stable Diffusion 1.5 for scene images. Neither path creates 3D character animation.
- The renderer adds gentle Ken Burns-style zoom/pan motion and short scene fades to still illustrations. It can mux optional scene-aligned eSpeak narration into the MP4. This is basic 2D camera movement, not character animation or 3D animation. Landscape mode keeps the complete portrait illustration centered over a softly blurred widescreen background instead of cropping the characters. It can also mix a simple original ambient soundtrack synthesized locally; this is not a full music-generation model.
- It does not upload or publish anything to YouTube.
- Review every video for accuracy, quality, and rights before deciding whether to publish.
- No paid API, subscription, or secret key is required for this local assembly step.


## Stage 2: story draft generator

Run the Colab notebook and enter an original story idea when prompted. The new `studio/generate_story.py` creates either a five-scene short or twenty-scene longer story draft and matching visual prompts in `studio/story.json`. It uses a free, local template system: it does not call a generative AI model yet and needs no API key. The video assembly cell then uses that draft to make a captioned sample video.

You can also run it manually:

`python studio/generate_story.py --idea "A tiny robot helps a lost kitten" --format shorts` (use `--format landscape` for a horizontal 16:9 video).

The current output is a structured first draft, not a finished AI-written screenplay. Review and edit the story before production.


## Story validation

Before rendering, run:

`python studio/check_story.py`

This checks the story structure and reports missing scene images. Missing images are not fatal: the current renderer uses placeholder backgrounds for those scenes.


## Review package: thumbnail and YouTube details

After rendering, run:

`python studio/prepare_publish.py`

This creates `output/thumbnail_draft.jpg` using the first generated scene illustration as its background, plus `output/youtube_metadata_draft.json`. They are editable drafts only. The tool does not connect to YouTube, upload, or publish. Check all metadata and the thumbnail before using them.


## Offline illustrated scene generator

`studio/generate_art.py` creates original PNG illustrations for each scene without an API key, paid credits, or external service. The illustration generator selects simple recurring character designs from common story keywords (such as robot, kitten/cat, dog, bunny, dragon/dinosaur, or owl/bird), with a star-and-owl fallback for other ideas. This is a lightweight visual fallback while a genuinely generative image-model option is evaluated.


## Offline narration

The pipeline attempts to install/use the free open-source `espeak-ng` speech engine and runs:

`python studio/generate_narration.py`

This creates `output/narration.wav` and `output/narration_timing.json`. The renderer uses those timings so each scene stays on screen long enough for its spoken caption, then adds the narration track to the MP4. The synthetic voice can sound robotic; listen and review it. If eSpeak cannot be installed, the notebook continues and creates a silent video. No paid API, account, or voice recording is required.


## Subtitle export

Run `python studio/generate_subtitles.py` after generating narration. This creates `output/subtitles.srt`, a standard English SubRip subtitle file. When narration timing is available, subtitle timestamps match the scene-aligned narration; otherwise the script uses the default scene duration. Captions are also burned into the video frames.


## Automated checks

GitHub Actions runs pipeline tests on pushes and pull requests. The tests cover story formats, subtitle timestamps, thumbnail/metadata drafts, and a small MP4 render with an audio-track check. This automated check is separate from a full run in your personal Google Colab session.


## One-file review package

After the video, subtitles, thumbnail, and metadata draft are created, run:

`python studio/package_output.py`

This creates `output/lunaviko_review_package.zip` containing the MP4, SRT subtitles, thumbnail, YouTube metadata draft, story JSON, narration files, generated background music, and `REVIEW_CHECKLIST.md` when available. Use the checklist to review story quality, visuals, audio, subtitles, video playback, thumbnail, metadata, and asset rights. The Colab notebook offers this ZIP as the final optional download. It is a review bundle only; it does not publish anything.


Story length can be selected in Colab: **short** creates 5 scenes (about 20 seconds before narration expansion); **long** creates 20 scenes (about 2 minutes before narration expansion). Both are template-based first drafts and should be reviewed and edited.


## Original background music

The pipeline runs `python studio/generate_music.py` to create a gentle ambient music bed from simple synthesized tones. It is an original procedural soundtrack, not an existing song or AI music model. The renderer mixes it quietly beneath the narration when both tracks are available. Listen to the result and adjust or remove the music if you prefer a different sound.


## One-prompt pipeline (new)

For the fastest draft workflow, run one command from the repository root:

`python studio/run_studio.py --idea "A tiny robot helps a lost kitten"`

Optional settings:

- `--format shorts` or `--format landscape` (default: shorts)
- `--length short` or `--length long` (default: short)
- `--voice en-us` (optional eSpeak voice)

This runs story drafting, procedural 2D artwork, validation, optional offline narration, synthesized ambient music, subtitles, video rendering, thumbnail/metadata drafting, and ZIP packaging. It clears old output files first to avoid accidentally reusing stale audio or drafts. If eSpeak is unavailable, narration is skipped and the video can still be created.

This is one-prompt **pipeline automation**, not full AI generation: story and artwork are currently template/procedural, and the video uses still images with camera motion. A true AI story/image/animation model is a separate upgrade and may require a GPU or external service. The workflow remains review-only and never uploads or publishes.


## Stage 4: real AI generation (Colab GPU)

The one-prompt runner now has an opt-in AI mode:

`python studio/run_studio.py --idea "A tiny robot helps a lost kitten" --ai`

AI mode uses:
- **Story:** `Qwen/Qwen2.5-1.5B-Instruct` through Transformers.
- **Scene artwork:** `stable-diffusion-v1-5/stable-diffusion-v1-5` through Diffusers.
- Install optional dependencies with `pip install -r studio/requirements-ai.txt`.
- A CUDA GPU is required for AI mode. In Colab, choose **Runtime → Change runtime type → GPU** before running the notebook. Free GPU availability is not guaranteed, and model downloads may take time.
- The notebook uses the AI path by default and asks for one story idea. If the GPU is unavailable, it stops with a clear message rather than silently substituting procedural art.
- The existing non-AI path remains available by omitting `--ai`.

These are actual generative models, but they do not guarantee perfect character consistency, coherent text in images, or production-ready output. The generated MP4 still uses 2D scene images with pan/zoom transitions, not 3D character animation. Review the model cards and comply with their licences and usage restrictions, especially before monetising generated content. No paid inference API is used by this local model path; downloading/running models still uses internet, storage, compute and may be subject to Colab limits.
