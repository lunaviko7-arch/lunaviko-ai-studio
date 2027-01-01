# Optional Claude code review

LUNAVIKO can request an independent, read-only code review from Claude. This is a separate optional step: the normal video pipeline does not need Claude, an Anthropic account, or an API key.

## Safe setup

1. Have a parent or guardian help with any account, API access, and billing decisions. API use may incur charges.
2. Configure `ANTHROPIC_API_KEY` as a private environment secret in the machine/session running the review. Never put it in a notebook cell, source file, GitHub commit, prompt, or screenshot.
3. Optionally set `CLAUDE_MODEL` to a model available to your API account. The default can be overridden without editing source code.

## Run a review

From the repository root:

```bash
python studio/claude_reviewer.py --files studio/run_studio.py studio/create_video.py studio/generate_ai_animation.py
```

The reviewer writes `studio/output/claude_review.md`. You can also provide a focused task:

```bash
python studio/claude_reviewer.py --task "Look for memory leaks and Colab GPU compatibility risks" --files studio/generate_ai_animation.py studio/create_video.py
```

## Guardrails

- Claude receives only the explicitly selected project files, with basic secret-pattern redaction and size limits.
- Environment files and key/certificate files are refused.
- Claude is asked for findings and suggestions only. The script does not execute Claude-provided commands or apply patches.
- A human/developer must verify each suggestion and run tests before integrating it.
- API availability, model names, and charges depend on the Anthropic account and current service terms. See the [official API key documentation](https://platform.claude.com/docs/en/manage-claude/api-keys) and [Python SDK documentation](https://platform.claude.com/docs/en/cli-sdks-libraries/sdks/python).
