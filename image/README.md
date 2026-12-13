# OpenRouter image generation scripts

Command-line scripts that generate (or edit) images through the OpenRouter Images API.
They mirror the request bodies of the TypingMind plugins for Krea 2, Krea K3 Edit,
Seedream 4.5, FLUX.2 Pro and Grok Imagine, plus a few extra options the plugins left out that were
confirmed against OpenRouter's image models list (marked "extra" below). Python 3.9+, standard library only (no pip installs).

All requests go to `POST https://openrouter.ai/api/v1/images`.

## Setup: API key

The key is never stored in the scripts. It is read from the first of these that has one:

1. Environment variable `OPENROUTER_API_KEY`
2. `~/.config/openrouter/config.json` containing `{"api_key": "..."}`
3. A `.env` file in this folder containing `OPENROUTER_API_KEY=...`

If none is found, the script exits with an error that says where to put the key.
`.env`, config files and `outputs/` are in `.gitignore`.

## Quick reference

| CLI name (for `gen.py`) | Script | OpenRouter model ID(s) | Parameters (default first) | Reference images |
|---|---|---|---|---|
| `krea2` | `krea2.py` | `krea/krea-2-medium` (`--tier medium`), `krea/krea-2-large` (`large`), `krea/krea-2-medium-turbo` (`turbo`) | `--tier`: medium, large, turbo · `--aspect-ratio`: 1:1, 4:3, 3:2, 16:9, 2.35:1 (extra), 4:5, 3:4 (extra), 2:3, 9:16 · `--seed`: integer, optional · resolution fixed to 1K | 0-1 style reference (`--ref`) |
| `krea-k3-edit` | `krea_k3_edit.py` | `krea/k3-edit` | `--resolution`: 1K, 2K · `--aspect-ratio`: 1:1, 4:3, 3:2, 16:9, 4:5, 2:3, 9:16 · `--preserve-references`: flag · `--thinking-mode`: optional string | 1-8 required (`--ref`, repeatable) |
| `seedream-4.5` | `seedream45.py` | `bytedance-seed/seedream-4.5` | `--n`: 1-10 (default 1) · `--aspect-ratio`: 1:1, 1:2, 2:1, 2:3, 3:2, 3:4, 4:3, 4:5, 5:4, 9:16, 16:9, 9:19.5, 19.5:9, 9:20, 20:9, 9:21, 21:9, auto · `--resolution`: 4K, 2K (extra; 1K rejected by API) | 0-14 (`--ref`, repeatable; extra) |
| `flux-2-pro` | `flux2_pro.py` | `black-forest-labs/flux.2-pro` | `--output-format`: jpeg, png · `--aspect-ratio`: provider default (not sent), 1:1, 4:3, 3:4, 4:5, 3:2, 2:3, 16:9, 9:16, 21:9, auto (extra) | 0-8 (`--ref`, repeatable; extra) |
| `grok-imagine` | `grok_imagine.py` | `x-ai/grok-imagine-image-2.0` | `--resolution`: 2K, 1K · `--aspect-ratio`: 1:1, 3:4, 4:3, 9:16, 16:9, 2:3, 3:2, 9:19.5, 19.5:9, 9:20, 20:9, 1:2, 2:1, auto, 21:9 (extra), 5:2 (extra) · `--quality`: medium, low, auto (extra) · `--n`: 1-10 (default 1; extra) | 0-5 (`--ref`, repeatable; the Edit plugin uses 1-3) |

Common flags on every script: `--out-dir DIR`, `--json`, `--dry-run`, `-h/--help`.
`--ref` accepts a local file path, an `http(s)://` URL, or a `data:` URL. Local files and
downloaded URLs are converted to base64 data URLs, as the plugins do.

Multi-reference models (for combining several images): Krea K3 Edit (1-8, required),
Seedream 4.5 (0-14), FLUX.2 Pro (0-8) and Grok Imagine (0-5). Krea 2 takes at most 1 style reference.

Grok Imagine pricing per output image: low 1K $0.04, low 2K $0.06, medium 1K $0.06, medium 2K $0.08; each input reference image adds $0.01.

## Commands

Run from this folder. Replace `"your prompt here"` with the prompt.

```bash
# Krea 2
python3 gen.py krea2 "your prompt here"
python3 gen.py krea2 "your prompt here" --tier large --aspect-ratio 16:9 --seed 42
python3 gen.py krea2 "your prompt here" --tier turbo --ref path/to/style.png

# Krea K3 Edit (1-8 reference images)
python3 gen.py krea-k3-edit "your edit instruction here" --ref path/to/image1.png
python3 gen.py krea-k3-edit "your edit instruction here" --ref a.png --ref https://example.com/b.jpg --resolution 2K --preserve-references

# Seedream 4.5
python3 gen.py seedream-4.5 "your prompt here"
python3 gen.py seedream-4.5 "your prompt here" --n 4 --aspect-ratio 9:16 --resolution 2K
python3 gen.py seedream-4.5 "your instruction here" --ref a.png --ref b.png --resolution 2K

# FLUX.2 Pro
python3 gen.py flux-2-pro "your prompt here"
python3 gen.py flux-2-pro "your prompt here" --output-format png --aspect-ratio 16:9
python3 gen.py flux-2-pro "your instruction here" --ref a.png --ref b.png

# Grok Imagine (generation, or editing with --ref)
python3 gen.py grok-imagine "your prompt here"
python3 gen.py grok-imagine "your prompt here" --resolution 1K --quality low --aspect-ratio 16:9
python3 gen.py grok-imagine "your edit instruction here" --ref a.png --ref b.png

# Mashups / multi-reference: give several --ref images and describe how to combine them
python3 gen.py krea-k3-edit "your instruction here" --ref a.png --ref b.png --resolution 1K
python3 gen.py seedream-4.5 "your instruction here" --ref a.png --ref b.png --resolution 2K
python3 gen.py flux-2-pro "your instruction here" --ref a.png --ref b.png
```

Each model script can also be run directly, e.g. `python3 krea2.py "your prompt here" --tier turbo`.
`python3 gen.py --help` lists the model names and aliases; `python3 gen.py <model> --help` shows that model's flags.

## Checking a request without calling the API

`--dry-run` builds the request, prints the endpoint, headers (with the key shown as
`<redacted>`) and the JSON body, then exits without contacting OpenRouter. It works
without a key. Long base64 reference data is shortened in the printout.

```bash
python3 gen.py krea-k3-edit "your edit instruction here" --ref path/to/image1.png --dry-run
```

## Output

Images are saved to `outputs/` in this folder by default (change with `--out-dir DIR`).
Filenames are `<model>_<YYYYmmdd-HHMMSS-mmm>_<n>.<ext>`. Base64 results are decoded;
URL results are downloaded, and the remote URL is printed too.

Normal output, one line per item:

```
saved: /path/to/outputs/krea2-medium_20260101-120000-123_1.png
url:   https://...            (only when the API returned a URL)
cost:  $0.03                  (only when the API reports a cost)
```

### `--json` output

On success, stdout is one JSON object:

```json
{
  "model": "krea/krea-2-medium",
  "images": [
    {"index": 1, "path": "/path/to/outputs/krea2-medium_20260101-120000-123_1.png", "url": null}
  ],
  "usage": {"cost": 0.03}
}
```

- `images[].path`: saved file, or `null` if it could not be saved or downloaded.
- `images[].url`: remote URL if the API returned one, otherwise `null`.
- `images[].download_error`: present only if a download or decode failed.
- `usage`: present only if the API returned it.

With `--dry-run --json`, stdout is `{"dry_run": true, "method": "POST", "url": ..., "headers": {...redacted...}, "api_key": "found" | "not found", "body": {...}}`.

On error (bad parameters, missing key, API error), the exit code is non-zero and
`{"error": "..."}` is printed to stderr when `--json` is set (otherwise `error: ...`).
