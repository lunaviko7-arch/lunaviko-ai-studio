# LUNAVIKO Assistant foundation

This directory contains the assistant layer, kept separate from the existing video renderer.

The initial foundation is designed around three rules:

- Offline-first: planning remains usable without a model server.
- Structured and testable: model responses are validated as data.
- Approval-gated: rendering is a separate action and requires an explicit approval flag.

The first milestone is a working local planner and optional Ollama adapter. It is not yet a complete conversational UI or autonomous production agent. See [the architecture plan](../AI_ASSISTANT_ARCHITECTURE.md) for phases and boundaries.

## Planned local setup

1. Install the project's base requirements.
2. Optionally install and run Ollama locally, then pull a model that fits the machine.
3. Generate and review a creative plan.
4. Explicitly approve the exact plan before rendering.

No API key is required for offline mode. Do not put credentials in project memory or source files.

## Try the planner

From the repository root:

```bash
python studio/assistant_cli.py --idea "A tiny robot helps a lost kitten"
```

This creates a structured offline plan and saves it to the local SQLite history. To use a local Ollama model instead:

```bash
python studio/assistant_cli.py --idea "A tiny robot helps a lost kitten" --provider ollama --ollama-model qwen2.5:3b
```

The first command does not render a video. Rendering requires both explicit flags after reviewing the exact plan:

```bash
python studio/assistant_cli.py --idea "A tiny robot helps a lost kitten" --render --approve-render
```

The render command invokes only the existing `studio/run_studio.py` pipeline. It does not upload or publish anything. Ollama must already be installed, running locally, and have the selected model available.
