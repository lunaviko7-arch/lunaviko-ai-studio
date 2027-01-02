# LUNAVIKO Creative System

This module adds free, local-first creative quality tools without a Claude or paid API dependency.

## Included

- `creative_tools.py`: local MP4 diagnostics using the project's bundled FFmpeg, Pillow, and Python standard library.
- `project_memory.json`: editable LUNAVIKO brand palette, font choices, caption placement, and liked/disliked design patterns.
- `MOTION_PRESETS`: 56 reusable original motion recipes for titles, subtitles, charts, explainers, scenes, characters, transitions, callouts, backgrounds, and end cards.

## Run a local video check

From the repository root:

```bash
python studio/creative_tools.py --video studio/output/lunaviko_short.mp4
```

The report is written to `studio/output/creative_review.json`. Change the sampling density with `--samples 12`. Print the motion recipe catalogue with `--print-motion-presets`.

## Review scope and limitations

The reviewer samples frames, checks for nearly black or low-detail samples, flags large visual changes for human inspection, checks for an audio stream, and reports long audio-silence regions. These are objective heuristics, not AI visual understanding. It does not reliably detect semantic story errors, character identity drift, incorrect lip sync, bad acting, subtitle spelling, or whether music sounds good. A person must watch and listen to the full MP4.

The motion recipes are a small internal catalogue, not an imported GSAP skills package. They describe animation intent and easing suggestions; they do not automatically add GSAP to the Python renderer. The existing renderer remains dependency-free and uses its own smooth camera easing.

## Project memory

Edit `project_memory.json` to adjust the palette, fonts, motion intensity, caption location, favourite design patterns, and things to avoid. The loader safely falls back to built-in defaults if the file is missing or invalid. The memory stores project design preferences only, not personal user data.

## Future extensions

A local vision-language model can be added behind an optional adapter after checking the available runtime hardware and model licence. It must remain opt-in because model downloads and inference can require substantial storage, RAM, and GPU time. No external video or audio service is called by this module.
