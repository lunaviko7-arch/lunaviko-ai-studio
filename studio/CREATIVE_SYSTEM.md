# LUNAVIKO Creative System

This module adds free, local-first creative quality tools without a Claude or paid API dependency.

## Included

- `creative_tools.py`: local MP4 diagnostics using the project's bundled FFmpeg, Pillow, and Python standard library.
- `project_memory.json`: editable LUNAVIKO brand palette, font choices, caption placement, and liked/disliked design patterns.
- `MOTION_PRESETS`: 56 reusable original motion recipes for titles, subtitles, charts, explainers, scenes, characters, transitions, callouts, backgrounds, and end cards. Five scene camera recipes are now connected to the Python renderer for generated template stories.
- Character-aware synthetic voice casting: per-character age group, selected voice gender, vocal quality, performance condition and energy can guide Edge TTS voice selection and eSpeak pitch/speed. Scene `speaker_id` keeps a character's voice consistent; narrator scenes use the default voice.
- `anime_action` visual treatment: optional high-energy anime action finish with animated radial speed accents, edge focus, and opt-in impact flashes plus a controlled camera jolt on scenes marked `action_beat`. AI story generation plans 2–3 decisive beats, and AnimateDiff prompts now follow the selected visual style instead of forcing every style into blocky 3D.

## Run a local video check

From the repository root:

```bash
python studio/creative_tools.py --video studio/output/lunaviko_short.mp4
```

The report is written to `studio/output/creative_review.json`. Change the sampling density with `--samples 12`. Print the motion recipe catalogue with `--print-motion-presets`.

## Review scope and limitations

The reviewer samples frames, checks for nearly black or low-detail samples, flags large visual changes for human inspection, checks for an audio stream, and reports long audio-silence regions. These are objective heuristics, not AI visual understanding. It does not reliably detect semantic story errors, character identity drift, incorrect lip sync, bad acting, subtitle spelling, or whether music sounds good. A person must watch and listen to the full MP4.

The motion recipes are original internal recipes, not an imported GSAP skills package. The template story generator assigns push-in, pan-left, orbit-soft, pull-back, and pan-right scene recipes; the renderer reads those scene fields and applies smooth camera movement to both generated artwork and still-art fallbacks. AI stories continue to use their natural-language camera directions. Title, chart, character-layer, and transition recipes remain a catalogue for future renderer integration; they are not yet animated as independent layers.

Select `--visual-style anime_action` to enable the high-energy anime action finish. Scene JSON may set `action_beat: true` for a key moment; that raises the speed accents and adds a short, timed impact flash. Keep this flag for a few decisive beats rather than every scene. The treatment is an original genre-level approach, not a recreation of Blue Lock shots, characters, logos, or designs. It is a 2D post-process treatment: it does not create new character poses, hand-drawn in-betweens, true 3D camera motion, or character-reference conditioning. AnimateDiff still uses text prompts rather than an image-reference identity adapter, so visual identity across independently generated scene clips is not guaranteed.

## Project memory

Edit `project_memory.json` to adjust the palette, fonts, motion intensity, caption location, favourite design patterns, and things to avoid. The loader safely falls back to built-in defaults if the file is missing or invalid. The memory stores project design preferences only, not personal user data.

## Future extensions

A local vision-language model can be added behind an optional adapter after checking the available runtime hardware and model licence. It must remain opt-in because model downloads and inference can require substantial storage, RAM, and GPU time. No external video or audio service is called by this module.

## Story inspiration and format choices

The story pipeline accepts a short high-level reference premise and a selectable broad visual treatment. The adaptation guardrails explicitly require new characters, settings, relationships, conflicts, dialogue, scene sequences, motifs and ending; source panels, dialogue, character designs and distinctive plot beats are not to be reproduced. The style catalogue includes cinematic 3D, anime-inspired, original webcomic-panel composition, ink comic, watercolor, stop-motion, claymation, pixel art, paper cutout, storybook 2D and stylized cinematic realism.

Use `--format shorts` for vertical 9:16 or `--format landscape` for horizontal 16:9, and `--length short|long` for the draft duration. The offline template path is a fallback and does not perform genuine semantic story adaptation; use the local AI story mode for generated transformation.

## Character voice casting

AI stories may return a `character_voice_profiles` list keyed by `speaker_id`; each scene can name its speaker. Edge TTS selects from a curated set of built-in neural voices by age group and voice gender, then adjusts rate and pitch for the requested fictional performance. Offline eSpeak uses bounded pitch and speed adjustments while retaining the selected base accent. Voice profiles are synthetic performance choices only: terms such as tired, hoarse or breathy describe a fictional delivery, not a medical assessment. Missing or invalid profiles safely fall back to the configured narrator voice. No voice cloning is used.
