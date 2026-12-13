#!/usr/bin/env python3
"""Grok Imagine Video 1.5 generation via OpenRouter (async video API).

Mirrors the 'Generate Video (Grok Imagine)' TypingMind plugin:
  submit:  POST https://openrouter.ai/api/v1/videos
  poll:    GET  https://openrouter.ai/api/v1/videos/<job_id>
  fetch:   GET  https://openrouter.ai/api/v1/videos/<job_id>/content?index=0
           (the download needs the API key, so the script fetches it itself)

Tiers: standard = x-ai/grok-imagine-video-1.5 (first + last frame),
       lite     = x-ai/grok-imagine-video-1.5-lite (first frame only).

By default the script submits the job, polls until it finishes and saves the
MP4. Use --no-wait to only submit and print the job ID, and --job-id to poll
(and download) an earlier job.

The API key is read the same way as the image scripts (see ../image/or_common.py).
Standard library only.
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
_IMAGE_DIRS = [HERE.parent / "image", HERE.parent / "openrouter-image"]  # repo layout, then working-copy layout
sys.path[:0] = [str(d) for d in _IMAGE_DIRS if (d / "or_common.py").is_file()]
import or_common as oc  # noqa: E402

VIDEOS_URL = "https://openrouter.ai/api/v1/videos"
DEFAULT_OUT_DIR = HERE / "outputs"

TIERS = {
    "standard": {"model": "x-ai/grok-imagine-video-1.5",
                 "cents": {"480p": 8, "720p": 14, "1080p": 25}, "last_frame": True},
    "lite": {"model": "x-ai/grok-imagine-video-1.5-lite",
             "cents": {"480p": 2, "720p": 3, "1080p": 14}, "last_frame": False},
}
RESOLUTIONS = ["480p", "720p", "1080p"]
ASPECT_RATIOS = ["16:9", "9:16", "1:1", "4:3", "3:4", "3:2", "2:3", "21:9", "5:2"]
MIN_DURATION, MAX_DURATION = 1, 15
FINAL_STATUSES = {"completed", "failed", "cancelled", "expired"}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="grok_imagine_video.py",
        description="Generate videos with Grok Imagine Video 1.5 via OpenRouter (POST /api/v1/videos).",
    )
    p.add_argument("prompt", nargs="?", help="Text description of the video (not needed with --job-id).")
    p.add_argument("--job-id", help="Poll and download an existing job instead of submitting a new one.")
    p.add_argument("--tier", choices=list(TIERS), default="standard",
                   help="Model tier (default: standard). 'lite' is cheaper, first frame only.")
    p.add_argument("--duration", type=int, default=6,
                   help=f"Length in seconds, {MIN_DURATION}-{MAX_DURATION} (default: 6).")
    p.add_argument("--resolution", choices=RESOLUTIONS, default="720p", help="Output resolution (default: 720p).")
    p.add_argument("--aspect-ratio", choices=ASPECT_RATIOS, default="16:9", help="Aspect ratio (default: 16:9).")
    audio = p.add_mutually_exclusive_group()
    audio.add_argument("--audio", dest="audio", action="store_true", default=True,
                       help="Generate synchronized audio (default).")
    audio.add_argument("--no-audio", dest="audio", action="store_false", help="Disable generated audio.")
    p.add_argument("--first-frame", metavar="PATH_OR_URL",
                   help="Image for the first frame (image-to-video), local path or URL.")
    p.add_argument("--last-frame", metavar="PATH_OR_URL",
                   help="Image for the last frame, local path or URL (standard tier only; needs a first frame).")
    p.add_argument("--no-wait", action="store_true", help="Submit the job and exit without polling.")
    p.add_argument("--poll-interval", type=float, default=20.0,
                   help="Seconds between status checks (default: 20).")
    p.add_argument("--timeout", type=float, default=900.0,
                   help="Give up polling after this many seconds (default: 900). The job keeps running; "
                        "resume later with --job-id.")
    p.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR,
                   help="Directory to save the video (default: outputs/ next to this script).")
    p.add_argument("--json", action="store_true", help="Print machine-readable JSON.")
    p.add_argument("--dry-run", action="store_true",
                   help="Build and print the request body without calling the API (no key needed).")
    return p


def build_body(args) -> tuple[dict, float]:
    if not args.prompt or not args.prompt.strip():
        raise oc.CliError("Prompt required.")
    tier = TIERS[args.tier]
    if not (MIN_DURATION <= args.duration <= MAX_DURATION):
        raise oc.CliError(f"--duration must be between {MIN_DURATION} and {MAX_DURATION}; got {args.duration}.")
    if args.last_frame and not tier["last_frame"]:
        raise oc.CliError("--last-frame is only supported with --tier standard.")
    if args.last_frame and not args.first_frame:
        raise oc.CliError("--last-frame requires --first-frame.")
    frames = []
    if args.first_frame:
        frames.append({"type": "image_url", "image_url": {"url": oc.load_reference(args.first_frame)},
                       "frame_type": "first_frame"})
    if args.last_frame:
        frames.append({"type": "image_url", "image_url": {"url": oc.load_reference(args.last_frame)},
                       "frame_type": "last_frame"})
    body = {
        "model": tier["model"],
        "prompt": args.prompt,
        "duration": args.duration,
        "resolution": args.resolution,
        "aspect_ratio": args.aspect_ratio,
        "generate_audio": args.audio,
    }
    if frames:
        body["frame_images"] = frames
    est = (tier["cents"][args.resolution] * args.duration + len(frames)) / 100
    return body, est


def _request(url: str, api_key: str, body: dict | None = None, raw: bool = False):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Authorization": f"Bearer {api_key}"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method="POST" if data is not None else "GET", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=oc.TIMEOUT_SECONDS) as resp:
            payload = resp.read()
            return payload if raw else json.loads(payload.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        text = exc.read().decode("utf-8", "replace")
        if exc.code == 401:
            raise oc.CliError("Invalid OpenRouter API key (HTTP 401).") from exc
        if exc.code == 404:
            raise oc.CliError(f"Not found (HTTP 404): {url}") from exc
        msg = f"Request failed ({exc.code})"
        try:
            err = json.loads(text).get("error")
            if err:
                msg += f": {err.get('message', err) if isinstance(err, dict) else err}"
        except (json.JSONDecodeError, AttributeError):
            msg += f": {text[:500]}"
        raise oc.CliError(msg) from exc
    except urllib.error.URLError as exc:
        raise oc.CliError(f"Network error contacting OpenRouter: {exc.reason}") from exc
    except json.JSONDecodeError as exc:
        raise oc.CliError("OpenRouter returned a non-JSON response.") from exc


def _job_url(job_id: str) -> str:
    return f"{VIDEOS_URL}/{urllib.parse.quote(job_id, safe='')}"


def wait_for_job(job_id: str, api_key: str, interval: float, timeout: float, as_json: bool) -> dict:
    deadline = time.monotonic() + timeout
    while True:
        data = _request(_job_url(job_id), api_key)
        status = data.get("status")
        if status in FINAL_STATUSES:
            return data
        if not as_json:
            print(f"status: {status or 'unknown'} (job {job_id})", file=sys.stderr)
        if time.monotonic() + interval > deadline:
            raise oc.CliError(f"Timed out after {timeout:g}s waiting for job {job_id} "
                              f"(last status: {status}). Resume with --job-id {job_id}.")
        time.sleep(interval)


def download_video(job_id: str, api_key: str, out_dir: Path) -> Path:
    data = _request(f"{_job_url(job_id)}/content?index=0", api_key, raw=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    safe_id = "".join(c if c.isalnum() or c in "-_" else "_" for c in job_id)[:64]
    path = out_dir / f"grok-imagine-video_{stamp}_{safe_id}.mp4"
    n = 1
    while path.exists():
        path = out_dir / f"grok-imagine-video_{stamp}_{safe_id}_{n}.mp4"
        n += 1
    path.write_bytes(data)
    return path


def emit(args, result: dict, lines: list[str]) -> None:
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print("\n".join(lines))


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.job_id:
            if args.prompt:
                raise oc.CliError("Give either a prompt or --job-id, not both.")
            body, est = None, None
        else:
            body, est = build_body(args)

        if args.dry_run:
            if body is None:
                raise oc.CliError("--dry-run applies to submitting a new job.")
            try:
                oc.get_api_key()
                key_status = "found"
            except oc.CliError:
                key_status = "not found"
            shown = oc.redact_for_display(body)
            if args.json:
                print(json.dumps({"dry_run": True, "method": "POST", "url": VIDEOS_URL,
                                  "headers": {"Content-Type": "application/json",
                                              "Authorization": "Bearer <redacted>"},
                                  "api_key": key_status, "estimated_cost_usd": est, "body": shown}, indent=2))
            else:
                print(f"DRY RUN: POST {VIDEOS_URL}")
                print("Authorization: Bearer <redacted>  (API key " + key_status + ")")
                print(json.dumps(shown, indent=2))
                print(f"estimated cost: ~${est:.2f}")
            return 0

        api_key, _ = oc.get_api_key()
        submitted = None
        if body is not None:
            submitted = _request(VIDEOS_URL, api_key, body)
            job_id = submitted.get("id")
            if not job_id:
                raise oc.CliError("OpenRouter did not return a job ID.")
        else:
            job_id = args.job_id

        if args.no_wait and not args.job_id:
            emit(args, {"job_id": job_id, "status": submitted.get("status", "pending"),
                        "model": body["model"], "estimated_cost_usd": est},
                 [f"job_id: {job_id}", f"status: {submitted.get('status', 'pending')}",
                  f"estimated cost: ~${est:.2f}", f"check with: python3 {Path(__file__).name} --job-id {job_id}"])
            return 0

        data = wait_for_job(job_id, api_key, max(args.poll_interval, 1.0), args.timeout, args.json)
        status = data.get("status")
        if status != "completed":
            err = data.get("error")
            detail = f": {err if isinstance(err, str) else json.dumps(err)}" if err else ""
            raise oc.CliError(f"Video job {job_id} ended with status '{status}'{detail}")
        path = download_video(job_id, api_key, Path(args.out_dir))
        usage = data.get("usage") or {}
        result = {"job_id": job_id, "status": status, "path": str(path)}
        if body is not None:
            result["model"] = body["model"]
        if usage:
            result["usage"] = usage
        lines = [f"saved: {path}"]
        if usage.get("cost") is not None:
            lines.append(f"cost:  ${usage['cost']}")
        emit(args, result, lines)
        return 0
    except oc.CliError as exc:
        return oc.fail(str(exc), getattr(args, "json", False))


if __name__ == "__main__":
    sys.exit(main())
