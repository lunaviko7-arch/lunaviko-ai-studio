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

The reviewer writes `studio/output/claude_review.md`. To run it as part of the full video workflow, add `--claude-review` to `studio/run_studio.py`; the report is then included in the review ZIP. The normal pipeline does not call Claude. You can also provide a focused task:

```bash
python studio/claude_reviewer.py --task "Look for memory leaks and Colab GPU compatibility risks" --files studio/generate_ai_animation.py studio/create_video.py
```

## Guardrails

- Claude receives only the explicitly selected project files, with basic secret-pattern redaction and size limits. Redaction is best-effort, not a guarantee; inspect the allowlisted files before enabling a review. Selected source text is sent to Anthropic for processing.
- Environment files and key/certificate files are refused.
- Claude is asked for findings and suggestions only. The script does not execute Claude-provided commands or apply patches.
- A human/developer must verify each suggestion and run tests before integrating it.
- The default model is `claude-sonnet-5-6`; override it with `CLAUDE_MODEL` only if your API account supports another model. API availability, model names, and charges depend on the Anthropic account and current service terms. See the [official API key documentation](https://platform.claude.com/docs/en/manage-claude/api-keys) and [Python SDK documentation](https://platform.claude.com/docs/en/cli-sdks-libraries/sdks/python).
