# Optional Claude code review

LUNAVIKO can request an independent, read-only code review from Claude. This is a separate optional step: the normal video pipeline does not need Claude, an Anthropic account, or an API key.

## Safe setup

1. **Free-first default:** keep Claude API disabled. Anthropic states that the Claude API has no free tier or self-serve trial; new accounts do not include free credits. Do not purchase credits for this project.
2. The API path has a second safety switch, `LUNAVIKO_ALLOW_PAID_CLAUDE_API=1`, in addition to `ANTHROPIC_API_KEY`. It will not send a request unless both are deliberately configured. Leave the switch unset for free use.
3. If an adult independently chooses to review the paid service later, they should handle all account and billing decisions. Never put an API key in a notebook cell, source file, GitHub commit, prompt, or screenshot.

## Run a review

From the repository root:

```bash
python studio/claude_reviewer.py --files studio/run_studio.py studio/create_video.py studio/generate_ai_animation.py
```

The reviewer writes `studio/output/claude_review.md`. To request it as part of the full video workflow, add `--claude-review` to `studio/run_studio.py`; it is still blocked unless the separate paid-API switch and key are set. The normal pipeline does not call Claude. You can also provide a focused task:

```bash
python studio/claude_reviewer.py --task "Look for memory leaks and Colab GPU compatibility risks" --files studio/generate_ai_animation.py studio/create_video.py
```

## Guardrails

- Claude receives only the explicitly selected project files, with basic secret-pattern redaction and size limits. Redaction is best-effort, not a guarantee; inspect the allowlisted files before enabling a review. Selected source text is sent to Anthropic for processing.
- Environment files and key/certificate files are refused.
- Claude is asked for findings and suggestions only. The script does not execute Claude-provided commands or apply patches.
- A human/developer must verify each suggestion and run tests before integrating it.
- Model availability and charges depend on the Anthropic account and current service terms. The hosted API is not part of the free LUNAVIKO workflow. See the [official API key documentation](https://platform.claude.com/docs/en/manage-claude/api-keys) and [Python SDK documentation](https://platform.claude.com/docs/en/cli-sdks-libraries/sdks/python).
