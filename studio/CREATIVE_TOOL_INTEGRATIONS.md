# Optional creative-tool integrations

LUNAVIKO stays Blender-first for original Roblox-inspired 3D Shorts. These tools
are optional helpers around the existing story, Blender and FFmpeg pipeline.
They are not auto-installed, auto-enabled or allowed to publish content.

## What is integrated

| Tool | LUNAVIKO integration | What it does / does not do |
|---|---|---|
| [REA Video](https://github.com/JuneYaooo/rea-video) | Optional CLI adapter | Breaks down a permitted reference video into a report and shot evidence. The adapter uses deterministic mode; it does not enable a paid VLM or optional ASR. |
| [Video Shotcraft](https://github.com/Vincentwei1021/video-shotcraft) | Read-only recipe bridge | Searches recipe Markdown in a local checkout and exports a scene handoff. Its React/Remotion demos are not executed or substituted for Blender. |
| [HyperFrames](https://github.com/heygen-com/hyperframes) | Existing optional renderer, now enhanced | Builds the 2D overlay/caption composition and keeps an editable HTML project. |
| [GSAP](https://github.com/greensock/GSAP) | Active in HyperFrames compositions | Adds finite, seekable scene crossfades, scale easing and caption motion. It does not replace Blender's character rig animation. |
| [Earshot](https://github.com/Leonxlnx/earshot) | Optional CLI adapter | Makes procedural sound effects on CPU; it does not generate narration or a full music track. |

## Commands

Show local availability without installing anything:

```bash
python studio/creative_tool_adapters.py status
```

Analyse a reference video using REA Video's deterministic path (the source video
must be one you are allowed to use):

```bash
python studio/creative_tool_adapters.py rea-video --video reference.mp4 --out studio/output/reference_breakdown
```

The REA adapter uses `decompose --lang en --no-asr --no-moments --no-packaging`.
The optional REA CLI must already be installed. Its first analysis can download
its own local model files; this is not a paid VLM call and is never triggered by
a normal LUNAVIKO render.

Generate one sound effect:

```bash
python studio/creative_tool_adapters.py earshot --prompt "soft footsteps on grass" --out studio/output/sfx/footsteps.wav --duration 1.2
```

Earshot's optional base package is CPU-only and model-free, but adds a separate
Python dependency set. Install it only in an environment intended for optional
sound generation; it is not part of core requirements.

Search Video Shotcraft recipe cards from a local checkout:

```bash
python studio/creative_tool_adapters.py shotcraft-search --repo /path/to/video-shotcraft --query "camera reveal"
```

The adapter reads `references/shots/**/*.md` only. It never executes third-party
demo code. This is a reference/hand-off feature; its Remotion product-launch
renderer is not wired into Roblox scenes.

Render the optional HyperFrames composition:

```bash
python studio/render_hyperframes.py --story studio/story.json --out-dir studio/output
```

HyperFrames now loads the pinned GSAP browser script and registers a finite,
paused timeline as `window.__timelines.main`, allowing the renderer to seek
smooth scene fades and caption entrances/exits frame by frame. The HyperFrames
runtime, Node.js, FFmpeg, FFprobe and browser remain separate prerequisites.

## Safety and production boundaries

- Blender remains the main 3D character and environment renderer.
- All five tools remain disabled by default; a normal Blender render works
  without them.
- The adapters never install packages, clone repositories, or run arbitrary
  shell strings.
- REA Video is for analysis and shot planning. Use its findings to create
  original staging; do not reproduce another creator's footage shot for shot.
- Video Shotcraft's product-promo templates are reference material only.
  Adapt ideas to original story scenes; do not run its publish/upload workflows.
- Review licences for the tool, fonts, footage, sound assets and plugins
  independently before distributing a project commercially.
- Earshot SFX must be listened to and mixed appropriately in the final edit.
- No adapter uploads or publishes a video.

The registry in `creative_integrations.json` distinguishes implemented
adapters from installed runtimes. A ready adapter does not mean its optional
third-party dependency is present on every machine. Run the status command
before selecting an optional feature.
