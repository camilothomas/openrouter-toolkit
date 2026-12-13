"""Shared helpers for the OpenRouter image-generation CLIs.

Standard library only. Handles API-key lookup, reference-image loading,
the HTTP request, and saving/printing results.
"""
from __future__ import annotations

import base64
import json
import mimetypes
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

API_URL = "https://openrouter.ai/api/v1/images"
PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_OUT_DIR = PROJECT_DIR / "outputs"
USER_CONFIG = Path.home() / ".config" / "openrouter" / "config.json"
DOTENV = PROJECT_DIR / ".env"
TIMEOUT_SECONDS = 300


class CliError(Exception):
    """User-facing error; printed without a traceback."""


# ---------------------------------------------------------------- auth

def _read_dotenv(path: Path) -> str | None:
    if not path.is_file():
        return None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        key, sep, value = line.partition("=")
        if sep and key.strip() == "OPENROUTER_API_KEY":
            return value.strip().strip('"').strip("'") or None
    return None


def get_api_key() -> tuple[str, str]:
    """Return (key, source). Order: env var, user config file, local .env."""
    env = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if env:
        return env, "environment variable OPENROUTER_API_KEY"
    if USER_CONFIG.is_file():
        try:
            data = json.loads(USER_CONFIG.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise CliError(f"Could not read {USER_CONFIG}: {exc}") from exc
        key = str(data.get("api_key", "") or "").strip()
        if key:
            return key, str(USER_CONFIG)
    key = _read_dotenv(DOTENV)
    if key:
        return key, str(DOTENV)
    raise CliError(
        "No OpenRouter API key found. Set the OPENROUTER_API_KEY environment "
        f"variable, or put {{\"api_key\": \"...\"}} in {USER_CONFIG}, or add "
        f"OPENROUTER_API_KEY=... to {DOTENV}."
    )


# ---------------------------------------------------------------- references

_EXT_MIME = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".webp": "image/webp", ".gif": "image/gif",
}


def _sniff_mime(data: bytes, name: str) -> str:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    ext = Path(name).suffix.lower()
    return _EXT_MIME.get(ext) or mimetypes.guess_type(name)[0] or "application/octet-stream"


def load_reference(ref: str) -> str:
    """Turn a local path, http(s) URL or data URL into a data URL.

    Mirrors the plugins, which download attached images and inline them as
    data URLs before sending input_references.
    """
    if ref.startswith("data:"):
        return ref
    if ref.startswith(("http://", "https://")):
        req = urllib.request.Request(ref, headers={"User-Agent": "openrouter-image-cli"})
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = resp.read()
                ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip()
        except urllib.error.HTTPError as exc:
            raise CliError(f"Could not download reference image {ref} (HTTP {exc.code}).") from exc
        except urllib.error.URLError as exc:
            raise CliError(f"Could not download reference image {ref}: {exc.reason}") from exc
        mime = ctype if ctype.startswith("image/") else _sniff_mime(data, ref)
    else:
        path = Path(ref).expanduser()
        if not path.is_file():
            raise CliError(f"Reference image not found: {ref}")
        data = path.read_bytes()
        mime = _sniff_mime(data, path.name)
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


def input_references(refs: list[str]) -> list[dict]:
    return [{"type": "image_url", "image_url": {"url": load_reference(r)}} for r in refs]


# ---------------------------------------------------------------- request

def post_images(body: dict, api_key: str) -> dict:
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        API_URL,
        data=data,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        text = exc.read().decode("utf-8", "replace")
        if exc.code == 401:
            raise CliError("Invalid OpenRouter API key (HTTP 401).") from exc
        msg = f"Request failed ({exc.code})"
        try:
            err = json.loads(text).get("error")
            if err:
                msg += f": {err.get('message', err) if isinstance(err, dict) else err}"
        except (json.JSONDecodeError, AttributeError):
            msg += f": {text[:500]}"
        raise CliError(msg) from exc
    except urllib.error.URLError as exc:
        raise CliError(f"Network error contacting OpenRouter: {exc.reason}") from exc
    except json.JSONDecodeError as exc:
        raise CliError("OpenRouter returned a non-JSON response.") from exc


# ---------------------------------------------------------------- output

_MIME_EXT = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif"}


def _ext_from_bytes(data: bytes, fallback: str) -> str:
    return _MIME_EXT.get(_sniff_mime(data, ""), fallback)


def _download(url: str) -> tuple[bytes, str | None]:
    req = urllib.request.Request(url, headers={"User-Agent": "openrouter-image-cli"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read(), (resp.headers.get("Content-Type") or "").split(";")[0].strip() or None


def save_results(result: dict, out_dir: Path, prefix: str, default_format: str = "png") -> list[dict]:
    """Save each returned image to out_dir. Returns one record per image."""
    items = result.get("data") or []
    if not items:
        raise CliError("No images returned.")
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{int(time.time() * 1000) % 1000:03d}"
    default_ext = "jpg" if default_format in ("jpeg", "jpg") else default_format
    records = []
    for i, img in enumerate(items, start=1):
        rec: dict = {"index": i, "path": None, "url": None}
        data: bytes | None = None
        ext = default_ext
        url = img.get("url")
        if url and url.startswith("data:"):
            header, _, payload = url.partition(",")
            mime = header[5:].split(";")[0]
            data = base64.b64decode(payload)
            ext = _MIME_EXT.get(mime, ext)
        elif url:
            rec["url"] = url
            try:
                data, ctype = _download(url)
                ext = _MIME_EXT.get(ctype or "", _ext_from_bytes(data, ext))
            except Exception as exc:  # keep the remote URL even if the download fails
                rec["download_error"] = str(exc)
        elif img.get("b64_json"):
            data = base64.b64decode(img["b64_json"])
            ext = _MIME_EXT.get(img.get("media_type") or "", _ext_from_bytes(data, ext))
        else:
            rec["download_error"] = "image entry had neither url nor b64_json"
        if data is not None:
            path = out_dir / f"{prefix}_{stamp}_{i}.{ext}"
            n = 1
            while path.exists():
                path = out_dir / f"{prefix}_{stamp}_{i}_{n}.{ext}"
                n += 1
            path.write_bytes(data)
            rec["path"] = str(path)
        records.append(rec)
    return records


# ---------------------------------------------------------------- dry run

_DATA_URL_RE = re.compile(r"^(data:[^;,]+;base64,)(.{40}).*$", re.S)


def redact_for_display(body: dict) -> dict:
    """Copy of body with long base64 data URLs shortened for printing."""
    def walk(v):
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items()}
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, str) and v.startswith("data:") and len(v) > 80:
            m = _DATA_URL_RE.match(v)
            return f"{m.group(1)}{m.group(2)}...<{len(v)} chars total>" if m else v[:80] + "..."
        return v
    return walk(body)


# ---------------------------------------------------------------- CLI glue

def add_common_args(parser, *, refs_help: str | None = None) -> None:
    if refs_help:
        parser.add_argument("--ref", action="append", default=[], metavar="PATH_OR_URL", help=refs_help)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR,
                        help="Directory to save images (default: outputs/ next to the scripts).")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON.")
    parser.add_argument("--dry-run", action="store_true",
                        help="Build and print the request body without calling the API (no key needed).")


def run(args, body: dict, prefix: str, default_format: str = "png") -> int:
    """Execute (or dry-run) a request and print results. Returns exit code."""
    try:
        if args.dry_run:
            key_status = "found"
            try:
                get_api_key()
            except CliError:
                key_status = "not found"
            out = {
                "dry_run": True,
                "method": "POST",
                "url": API_URL,
                "headers": {"Content-Type": "application/json", "Authorization": "Bearer <redacted>"},
                "api_key": key_status,
                "body": redact_for_display(body),
            }
            if args.json:
                print(json.dumps(out, indent=2))
            else:
                print(f"DRY RUN: POST {API_URL}")
                print("Authorization: Bearer <redacted>  (API key " + key_status + ")")
                print(json.dumps(out["body"], indent=2))
            return 0

        api_key, _ = get_api_key()
        result = post_images(body, api_key)
        records = save_results(result, Path(args.out_dir), prefix, default_format)
        usage = result.get("usage")
        if args.json:
            print(json.dumps({"model": body.get("model"), "images": records,
                              **({"usage": usage} if usage else {})}, indent=2))
        else:
            for rec in records:
                if rec["path"]:
                    print(f"saved: {rec['path']}")
                if rec["url"]:
                    print(f"url:   {rec['url']}")
                if rec.get("download_error"):
                    print(f"warning: {rec['download_error']}", file=sys.stderr)
            if usage and usage.get("cost") is not None:
                print(f"cost:  ${usage['cost']}")
        return 0
    except CliError as exc:
        return fail(str(exc), getattr(args, "json", False))


def fail(message: str, as_json: bool = False) -> int:
    if as_json:
        print(json.dumps({"error": message}), file=sys.stderr)
    else:
        print(f"error: {message}", file=sys.stderr)
    return 1
