# Grok Imagine video generation script

Command-line script that generates videos with xAI Grok Imagine Video 1.5 through
OpenRouter's asynchronous video API. It mirrors the request body of the
"Generate Video (Grok Imagine)" TypingMind plugin. Python 3.9+, standard library only.

It reuses the shared helpers in [`../image/or_common.py`](../image/or_common.py)
(API-key lookup and reference-image loading).

## API key

Same as the image scripts: `OPENROUTER_API_KEY`, then
`~/.config/openrouter/config.json`, then a `.env` file in the `image/` folder.
The key is never stored in the script.

## How it works

1. `POST https://openrouter.ai/api/v1/videos` submits a job and returns a job ID.
2. `GET https://openrouter.ai/api/v1/videos/<job_id>` reports the status.
3. When the status is `completed`, `GET https://openrouter.ai/api/v1/videos/<job_id>/content?index=0`
   downloads the MP4. This URL requires the API key, so the script downloads it itself.

By default the script submits, polls until the job finishes, and saves the video.
`--no-wait` only submits and prints the job ID; `--job-id ID` polls and downloads an earlier job.

## Options

| Flag | Values (default first) |
|---|---|
| `--tier` | `standard` (`x-ai/grok-imagine-video-1.5`, supports first + last frame), `lite` (`x-ai/grok-imagine-video-1.5-lite`, cheaper, first frame only) |
| `--duration` | 6 seconds by default, range 1-15 |
| `--resolution` | `720p`, `480p`, `1080p` |
| `--aspect-ratio` | `16:9`, `9:16`, `1:1`, `4:3`, `3:4`, `3:2`, `2:3`, `21:9`, `5:2` |
| `--audio` / `--no-audio` | audio on by default |
| `--first-frame` | image for the first frame (image-to-video), local path, `http(s)://` URL or `data:` URL |
| `--last-frame` | image for the last frame; standard tier only, requires `--first-frame` |
| `--no-wait` | submit only |
| `--job-id ID` | resume/download an existing job |
| `--poll-interval` | seconds between checks (default 20) |
| `--timeout` | stop polling after N seconds (default 900); the job keeps running |

Common flags: `--out-dir DIR`, `--json`, `--dry-run`, `-h/--help`.

Pricing per second (from the plugin): standard $0.08 / $0.14 / $0.25 at 480p / 720p / 1080p;
lite $0.02 / $0.03 / $0.14. Each input frame image adds $0.01.
`--dry-run` prints the request body and an estimated cost without calling the API.

## Commands

```bash
# Text-to-video, wait for the result
python3 grok_imagine_video.py "your prompt here"

# Cheaper lite tier, vertical, no audio
python3 grok_imagine_video.py "your prompt here" --tier lite --aspect-ratio 9:16 --no-audio --duration 4

# Image-to-video (first frame), optionally with a last frame
python3 grok_imagine_video.py "your prompt here" --first-frame path/to/start.png
python3 grok_imagine_video.py "your prompt here" --first-frame start.png --last-frame end.png

# Submit now, collect later
python3 grok_imagine_video.py "your prompt here" --no-wait --json
python3 grok_imagine_video.py --job-id JOB_ID --json

# Preview the request
python3 grok_imagine_video.py "your prompt here" --dry-run
```

## Output

Videos are saved to `outputs/` in this folder by default as
`grok-imagine-video_<YYYYmmdd-HHMMSS>_<job_id>.mp4`.

Normal output:

```
saved: /path/to/video/outputs/grok-imagine-video_20260101-120000_abc123.mp4
cost:  $0.84                  (only when the API reports a cost)
```

Progress lines go to stderr. With `--json`, stdout is one JSON object such as
`{"job_id": "...", "status": "completed", "path": "...", "model": "...", "usage": {...}}`,
or with `--no-wait`: `{"job_id": "...", "status": "pending", "model": "...", "estimated_cost_usd": 0.84}`.
On error the exit code is non-zero (with `--json`, `{"error": "..."}` goes to stderr).
