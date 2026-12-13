#!/usr/bin/env python3
"""Krea K3 Edit via OpenRouter (mirrors the 'Krea K3 Edit' TypingMind plugin)."""
import argparse
import sys

import or_common as oc

MODEL = "krea/k3-edit"
RESOLUTIONS = ["1K", "2K"]
ASPECT_RATIOS = ["1:1", "4:3", "3:2", "16:9", "4:5", "2:3", "9:16"]
MIN_REFS, MAX_REFS = 1, 8


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="krea_k3_edit.py",
        description="Edit images with Krea K3 Edit via OpenRouter (POST /api/v1/images). Requires 1-8 --ref images.",
    )
    p.add_argument("prompt", help="Editing instruction.")
    p.add_argument("--resolution", choices=RESOLUTIONS, default="1K", help="Output resolution (default: 1K).")
    p.add_argument("--aspect-ratio", choices=ASPECT_RATIOS, default="1:1", help="Aspect ratio (default: 1:1).")
    p.add_argument("--preserve-references", action="store_true",
                   help="Hint the model to stay closer to the reference image(s).")
    p.add_argument("--thinking-mode", help="Optional model-specific passthrough value.")
    oc.add_common_args(p, refs_help="Reference image, local path or URL. Repeat --ref for 1-8 images (required).")
    return p


def build_body(args) -> dict:
    if not args.prompt.strip():
        raise oc.CliError("Prompt required.")
    if not (MIN_REFS <= len(args.ref) <= MAX_REFS):
        raise oc.CliError(f"Krea K3 Edit requires {MIN_REFS}-{MAX_REFS} reference images (--ref); got {len(args.ref)}.")
    body = {
        "model": MODEL,
        "prompt": args.prompt,
        "resolution": args.resolution,
        "aspect_ratio": args.aspect_ratio,
        "input_references": oc.input_references(args.ref),
    }
    if args.preserve_references:
        body["preserve_references"] = True
    if args.thinking_mode:
        body["thinking_mode"] = args.thinking_mode
    return body


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        body = build_body(args)
    except oc.CliError as exc:
        return oc.fail(str(exc), args.json)
    return oc.run(args, body, "krea-k3-edit")


if __name__ == "__main__":
    sys.exit(main())
