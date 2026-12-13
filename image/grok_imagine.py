#!/usr/bin/env python3
"""Grok Imagine Image 2.0 image generation/editing via OpenRouter.

Mirrors the 'Grok Imagine' and 'Grok Imagine Edit' TypingMind plugins, which
use the same model and endpoint: defaults are resolution 2K, aspect ratio
1:1 and quality medium. Reference images (--ref) cover the Edit plugin.
OpenRouter's image models list also accepts quality 'auto', aspect ratios
21:9 and 5:2, --n (1-10) and up to 5 reference images (marked "extra").
"""
import argparse
import sys

import or_common as oc

MODEL = "x-ai/grok-imagine-image-2.0"
QUALITIES = ["low", "medium", "auto"]  # plugins offer low, medium
RESOLUTIONS = ["1K", "2K"]
ASPECT_RATIOS = ["1:1", "3:4", "4:3", "9:16", "16:9", "2:3", "3:2", "9:19.5", "19.5:9",
                 "9:20", "20:9", "1:2", "2:1", "auto", "21:9", "5:2"]
MIN_N, MAX_N = 1, 10
MAX_REFS = 5  # Edit plugin uses 1-3; OpenRouter accepts up to 5


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="grok_imagine.py",
        description="Generate or edit images with Grok Imagine Image 2.0 via OpenRouter (POST /api/v1/images).",
    )
    p.add_argument("prompt", help="Text prompt or editing instruction.")
    p.add_argument("--quality", choices=QUALITIES, default="medium",
                   help="Rendering quality (default: medium). 'auto' is extra.")
    p.add_argument("--resolution", choices=RESOLUTIONS, default="2K", help="Output resolution (default: 2K).")
    p.add_argument("--aspect-ratio", choices=ASPECT_RATIOS, default="1:1",
                   help="Aspect ratio (default: 1:1). 21:9 and 5:2 are extra.")
    p.add_argument("--n", type=int, default=1,
                   help=f"Number of images, {MIN_N}-{MAX_N} (default: 1; extra, not sent when 1).")
    oc.add_common_args(p, refs_help=f"Optional reference image for editing, local path or URL. Repeat --ref for up to {MAX_REFS} images.")
    return p


def build_body(args) -> dict:
    if not args.prompt.strip():
        raise oc.CliError("Prompt required.")
    if not (MIN_N <= args.n <= MAX_N):
        raise oc.CliError(f"--n must be between {MIN_N} and {MAX_N}; got {args.n}.")
    if len(args.ref) > MAX_REFS:
        raise oc.CliError(f"Grok Imagine Image 2.0 accepts at most {MAX_REFS} reference images; got {len(args.ref)}.")
    body = {
        "model": MODEL,
        "prompt": args.prompt,
        "resolution": args.resolution,
        "aspect_ratio": args.aspect_ratio,
        "quality": args.quality,
    }
    if args.n != 1:
        body["n"] = args.n
    if args.ref:
        body["input_references"] = oc.input_references(args.ref)
    return body


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        body = build_body(args)
    except oc.CliError as exc:
        return oc.fail(str(exc), args.json)
    return oc.run(args, body, "grok-imagine", default_format="jpeg")


if __name__ == "__main__":
    sys.exit(main())
