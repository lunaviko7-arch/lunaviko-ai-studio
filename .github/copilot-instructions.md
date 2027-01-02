# GitHub Copilot instructions for LUNAVIKO AI Studio

## Project goal
Build a reliable pipeline that turns a story idea into an original, vertical, Roblox-inspired 3D animated YouTube Short. The immediate milestone is the first verifiable MP4, not adding more features.

## Priorities
- Prioritize reusable block-style characters and environments, expressive acting, dialogue/voice, lip-sync, camera work, captions, and sound effects.
- Keep the initial render small and testable (preview quality, vertical 720x1280).
- Prefer the existing procedural Blender pipeline and templates before introducing large models or new services.
- Defer anime-style production until a later planned upgrade.
- Keep DEV MIND separate from LUNAVIKO unless an integration is explicitly planned.

## Engineering rules
- Inspect existing code, tests, requirements, and workflow behavior before changing architecture.
- Make the smallest focused change that advances the first-short milestone.
- Add or update tests for behavior changes; run relevant tests and report exact results.
- Do not claim a render succeeded unless the MP4 exists and has been validated (codec, dimensions, duration).
- Keep rendering separate from lightweight CI if GitHub Actions queueing or runtime limits make it unreliable.
- Avoid adding paid services, API keys, or costly dependencies without explicit approval.
- Never hard-code secrets. Use documented environment variables and GitHub Secrets where appropriate.
- Preserve compatibility with the current Python and Blender versions used by the project; document version requirements.
- Do not silently replace working pipeline components or remove existing features.

## Git and review safety
- Work only on a dedicated feature branch and open a pull request for review.
- Never push directly to main, force-push, delete branches, cancel runs, or merge pull requests.
- Do not modify PR #26 or unrelated branches unless explicitly requested.
- Keep commits focused and explain changed files, tests run, and any remaining risks in the pull request.

## Privacy and scope
- Do not add phone/device scanning, private-data collection, or background access to the user's devices.
- Keep the system operating only on files and services the user explicitly provides or connects.
- Treat generated content and external inputs as untrusted; validate paths and avoid executing arbitrary user-provided commands.
