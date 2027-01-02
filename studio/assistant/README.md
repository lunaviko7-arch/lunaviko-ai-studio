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
