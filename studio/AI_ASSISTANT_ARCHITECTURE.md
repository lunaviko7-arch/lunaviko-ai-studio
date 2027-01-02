# LUNAVIKO AI Assistant — Architecture and Build Plan

## Product goal
Build a creative director and production assistant that controls the existing LUNAVIKO video pipeline through explicit, typed actions. It should help turn an original idea into a reviewed YouTube Shorts or landscape-video draft. It is not a general-purpose chatbot and must not replace the existing renderer.

## User experience
1. User describes a video idea in natural language.
2. Assistant creates a structured creative brief: audience, format, duration, hook, story arc, characters, scene plan, visual direction, voice direction, audio direction, and YouTube packaging.
3. User reviews and edits the brief.
4. Assistant validates the plan and shows a production checklist.
5. Only after explicit user approval does the orchestrator invoke the existing pipeline.
6. Assistant reports each stage, links the generated review assets, and presents a human-review checklist.
7. Publishing remains outside the assistant until a separate, adult-reviewed integration is deliberately designed. No automatic upload.

## Architecture
- **Conversation / UI:** begin with a small local interface or CLI; do not build a complex frontend before the workflow is stable.
- **Assistant API:** Python service boundary. Keep creative planning separate from video rendering.
- **Orchestrator:** deterministic state machine with named stages and resumable status. Avoid unconstrained agent loops.
- **Model provider:** adapter interface. First optional local provider is Ollama's local HTTP API. A deterministic offline planner is always available. Cloud providers are optional adapters, never required.
- **Structured output:** JSON-only creative plan validated in Python before any pipeline call. Reject malformed or incomplete plans and ask for revision or use a clearly labelled fallback.
- **Project memory:** SQLite for channel settings, approved character/series profiles, style preferences, previous project IDs, and task status. Store only project data; never store passwords or API keys.
- **Tools:** explicit allow-list wrapping the current `studio/run_studio.py` entry point and read-only QA/report functions. No arbitrary shell, file deletion, network scraping, or publishing tools.
- **Quality review:** use the existing technical media checks and local creative review. Explain that these are heuristics; a person must watch and listen to the final video.
- **Audit trail:** record plan version, selected provider, user approval, command arguments, timestamps, and stage outcomes. Do not log secrets.

## Assistant roles
These are responsibilities inside one controlled workflow, not separate autonomous agents:
1. Creative Director — clarify the premise, audience, hook, and emotional payoff.
2. Story Writer — produce original scripts, dialogue, and scene beats.
3. Character Keeper — maintain approved character bibles and consistent speaker IDs.
4. Scene Director — define framing, lighting, composition, and motion intent.
5. Voice Director — select synthetic voice profiles for fictional performance; no voice cloning.
6. Production Manager — prepare and run the approved pipeline.
7. Quality Reviewer — interpret technical checks and flag items for human review.
8. YouTube Packager — draft title, description, thumbnail concept, and tags; never publish.

## Local model strategy
- Default: offline deterministic mode so the app remains usable without downloads or a GPU.
- Optional: Ollama local model, configured by the user and running on the same machine. Model choice is configurable because hardware varies.
- Optional later: Transformers integration for users with capable GPUs.
- Cloud model support can be added through a provider interface, but must be opt-in, disclose data sent, and avoid paid calls by default.

## Approval and safety boundaries
- Creating a plan is non-destructive and can happen without approval.
- Rendering requires a clear, explicit approval action after showing the exact idea, format, duration, voice, visual style, and output location.
- Never auto-publish, purchase services, send messages, or upload assets to third parties.
- Never execute arbitrary commands returned by a model. Model output is data, not executable instructions.
- Keep generated stories original. Use broad premises only as inspiration; do not copy source dialogue, scenes, characters, panels, or distinctive sequences.
- Require human review of rights, factual claims, subtitles, audio, and the complete video.

## Build phases
### Phase A — Foundation
- [x] Define module boundaries and safety gates.
- [ ] Add local provider adapter and offline fallback.
- [ ] Add structured plan validation and project memory.
- [ ] Add tests with mocked model responses and no network dependency.

### Phase B — Existing pipeline integration
- [ ] Add explicit approval-gated invocation of `run_studio.py`.
- [ ] Map structured plans to existing CLI options.
- [ ] Return pipeline status and review-package locations.
- [ ] Add end-to-end smoke test in CI using offline mode.

### Phase C — Usable interface
- [ ] Add local UI with idea input, editable brief, production progress, and review screen.
- [ ] Add project/character library and history.
- [ ] Add cancellation and recovery for failed stages.

### Phase D — Better creative intelligence
- [ ] Add optional local vision/audio inspection adapters where supported.
- [ ] Improve story quality and character continuity.
- [ ] Add animation-specific director tools after the YouTube-first workflow is reliable.

## Definition of done
A user can enter one idea, receive an editable and valid production brief, explicitly approve it, generate a Shorts or landscape draft through the existing pipeline, inspect honest stage/QA reports, and export a review package. The workflow works offline with no paid API, while local AI is an optional enhancement.
