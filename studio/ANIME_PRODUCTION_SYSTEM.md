# LUNAVIKO Original Anime Production System

## Goal
Evolve LUNAVIKO from a short-video generator into a modular, locally runnable production pipeline for original animated series and feature-length projects. The target is professional storytelling, visual continuity, expressive character acting, deliberate cinematography, sound design and reliable episode delivery. Quality is an iterative target, not a claim that current outputs match a major studio.

Use broad production benchmarks: clear action geography, expressive acting, strong shot design, purposeful pacing and polished sound. Never reproduce a named series' characters, uniforms, logos, signature shots, dialogue, soundtrack, story beats or distinctive designs. Every project must own its world, cast, visual language and soundtrack.

## Production stages and deliverables
1. **Development and series bible:** original premise, genre, audience, themes, world rules, season arc, character biographies, motivations, relationships, silhouettes, turnarounds, expression sheets, costume variants and voice bibles. Episode outlines, scene cards, dialogue drafts and continuity ledger. Human review gates for story, age suitability, originality and rights.
2. **Pre-production:** script breakdown into scenes, shots, locations, cast, props, FX and audio cues. Storyboards, shot lists, animatics, timing sheets and camera plans. Character model sheets, background layouts, colour scripts and lighting references. Asset manifests with stable IDs, versions, ownership/licence and reference-image paths. Lock scripts and boards before expensive animation passes.
3. **Visual asset production:** character and environment reference packs; pose/expression libraries; props and reusable backgrounds. Optional local image generation and image-to-image/reference conditioning when compatible model weights and hardware are available. Consistency checks for face, costume, palette, proportions, screen direction and scale. Prompt-only generation does not guarantee identity consistency.
4. **Animation:** interchangeable 2D cut-out/rig, frame-by-frame, 3D and AI-assisted image/video motion backends. Layout/blocking, key poses, breakdowns, in-betweens, timing charts, effects animation, compositing and retakes. Action choreography establishes geography, anticipation, readable key pose, movement/contact, reaction, follow-through and recovery. Camera language includes establishing, wide, medium, close-up, inserts, tracking, pans, pushes, pulls, orbit and motivated transitions. Controlled speed ramps, impact holds, smear/impact frames, particles and kinetic typography only when they improve readability. Review jitter, flicker, morphing, anatomy and continuity.
5. **Voice and audio:** cast-specific voice profiles and dialogue per speaker, including scene-level multi-speaker turns. Local TTS by default; optional online neural voices with disclosure and network fallback. Actor direction notes: intent, emotion, pace, pauses, emphasis and pronunciation. Dialogue timing, ambience, Foley, designed effects, original music, stems, ducking, loudness and final mix. No voice cloning or imitation of real people without appropriate rights and consent.
6. **Editorial and finishing:** animatic-to-final edit, scene transitions, titles, credits, captions, localisation and accessibility. Colour management, compositing, motivated finishing, audio mix, QC and versioned exports. Deliver episode master, preview, vertical promotional cutdowns, subtitle files, project manifest and QC report.
7. **Quality assurance and delivery:** automated checks for missing assets, corrupt frames, resolution/FPS, duration, audio streams, clipping/silence, subtitle timing, black frames and decode errors. Human review for story clarity, character continuity, animation appeal, lip-sync, sound mix, pacing, originality and rights. Render queue only after local single-shot and short-sequence tests are stable. Keep editable source files and provenance; never overwrite approved masters.

## Modular implementation architecture
- series_bible/: world, cast, relationships, season and continuity data.
- scripts/: episode scripts, scene breakdowns and dialogue.
- storyboards/: panels, shot lists, timing and animatics.
- assets/: character, background, prop, FX and audio assets with manifests.
- animation/: 2D, 3D and AI-assisted adapters; shared shot contract.
- audio/: dialogue casting, TTS, Foley, music, mix and subtitle timing.
- editor/: timeline, transitions, titles, credits and cutdown assembly.
- qc/: automated technical checks and human review checklist.
- exports/: versioned masters and delivery packages.

Each backend must be optional and capability-checked. The core project schema and validation must work without a GPU or paid API. AI model inference is an optional accelerator, not a hard requirement for project management or conventional animation.

## Tool strategy: free/local first
- 2D drawing/animation: Krita, OpenToonz, Blender Grease Pencil.
- 3D/layout/rigging: Blender.
- Compositing/editing: Blender compositor and Kdenlive; FFmpeg for deterministic media operations.
- Audio: Audacity and local audio utilities.
- Motion graphics: internal motion recipes; optional GSAP only for a supported web timeline, not a substitute for character animation.
- Speech: eSpeak NG offline; optional Edge TTS online; optional Whisper transcription.
- AI: local compatible image/video models only after checking licence, VRAM, model availability and reproducibility.
Tools are adapters, not mandatory dependencies. Missing capabilities must be reported clearly while preserving a usable offline workflow.

## Delivery milestones
- **M0 — Production foundation:** project schema, series/episode/shot manifests, asset registry, continuity metadata, validation, example project and tests.
- **M1 — Script-to-preproduction:** series bible, episode/scene/shot breakdown, dialogue speakers, storyboard/animatic timing, exportable shot list.
- **M2 — Character and asset continuity:** reference sheets, asset versioning, approved references, per-shot character/prop/location requirements, visual review.
- **M3 — Shot production:** backend adapters for 2D/3D/AI; shot-level rendering, retakes, queues, cache and deterministic assembly.
- **M4 — Performance and sound:** multi-speaker dialogue, voice direction, lip-sync timing, Foley/ambience/music stems, mix and subtitle alignment.
- **M5 — Episode editorial:** timeline assembly, transitions, titles/credits, colour finishing, localisation and promotional cutdowns.
- **M6 — Production QC and release candidate:** automated technical QC plus human review gates, reproducible exports and complete source package.

## Current truth
LUNAVIKO already has story generation, scene art, optional AnimateDiff, FFmpeg-based rendering/audio mux, subtitles, optional HyperFrames, voice profiles, creative review, motion presets and output packaging. These are foundations, not a complete anime studio. Current gaps include robust series/episode/shot project management, storyboard/animatic workflow, true character-reference conditioning, rigged/frame-by-frame character animation, production-grade lip-sync, multi-speaker dialogue editing, full Foley/music stem mixing, collaborative review, render queue, localisation and a human-approved episode finishing workflow.

No full-length episode, GPU animation run or professional visual/audio review has yet been verified. First prove a reliable short sequence with locked character references, readable shot continuity, distinct dialogue, synchronized sound and repeatable QC. Scale episode length only after that passes.
