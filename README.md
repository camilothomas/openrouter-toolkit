# openrouter-toolkit

Small, dependency-free command-line tools for calling [OpenRouter](https://openrouter.ai) models from a terminal or from an AI agent.

## Why this exists

Chat-app plugins are convenient, but they live inside one app. These scripts expose the same capabilities as plain CLIs, so any agent with shell access (for example Grok Bot, Claude Code, Cursor or a custom runner) can use them, and a fresh agent with no prior context can pick them up from this README alone.

## Built for agents

- **Self-describing.** Every script has `--help`, and each folder's README has a quick-reference table of models, parameters and limits.
- **Machine-readable output.** `--json` returns saved file paths, any remote URLs and the request's cost, so an agent can chain steps without parsing prose.
- **Safe previews.** `--dry-run` prints the exact request body (key redacted) without spending credits.
- **Opt-in settings.** All tuning flags (aspect ratio, resolution, quality tier, reference images, count, seed) are optional. Nothing is applied unless passed; otherwise the model's defaults are used.
- **Validated inputs.** Bad values and reference-count limits fail fast with clear errors instead of wasted API calls.
- **No secrets in code.** The API key is read from `OPENROUTER_API_KEY`, `~/.config/openrouter/config.json` or a gitignored `.env`.

## Tools

| Folder | What it does |
|---|---|
| [`image/`](image/) | Image generation and multi-reference editing: Krea 2, Krea K3 Edit, Seedream 4.5, FLUX.2 Pro, Grok Imagine |
| [`video/`](video/) | Video generation (text-to-video and image-to-video): Grok Imagine Video 1.5 |

More capabilities (text/LLM) can be added as sibling folders following the same conventions.

## Quick start

```bash
export OPENROUTER_API_KEY=...          # or use ~/.config/openrouter/config.json
cd image
python3 gen.py krea2 "your prompt here" --json
python3 gen.py krea-k3-edit "your instruction here" --ref a.png --ref b.png --json
```

Requires Python 3.9+. Standard library only.

## Checking your balance

```bash
curl -s -H "Authorization: Bearer $OPENROUTER_API_KEY" https://openrouter.ai/api/v1/credits
```
