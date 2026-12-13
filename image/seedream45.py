#!/usr/bin/env python3
"""Seedream 4.5 image generation/editing via OpenRouter.

Mirrors the 'Seedream 4.5' TypingMind plugin, plus options confirmed by
OpenRouter's image models list: --resolution 2K/4K (1K rejected by API) and 0-14 reference
images (the repo's 'Seedream 4.5 Edit' plugin uses the same model with
1-14 references).
"""
import argparse
import sys

import or_common as oc

MODEL = "bytedance-seed/seedream-4.5"
RESOLUTIONS = ["4K", "2K"]  # default 4K; 1K is rejected by the API (min ~3.7MP output)
ASPECT_RATIOS = ["1:1", "1:2", "2:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4",
                 "9:16", "16:9", "9:19.5", "19.5:9", "9:20", "20:9", "9:21", "21:9", "auto"]
MIN_N, MAX_N = 1, 10
MAX_REFS = 14


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="seedream45.py",
        description="Generate or edit images with Seedream 4.5 via OpenRouter (POST /api/v1/images).",
    )
    p.add_argument("prompt", help="Text prompt or editing/mashup instruction.")
    p.add_argument("--n", type=int, default=1, help=f"Number of images, {MIN_N}-{MAX_N} (default: 1).")
    p.add_argument("--aspect-ratio", choices=ASPECT_RATIOS, default="1:1", help="Aspect ratio (default: 1:1).")
    p.add_argument("--resolution", choices=RESOLUTIONS, default="4K", help="Output resolution (default: 4K).")
    oc.add_common_args(p, refs_help=f"Optional reference image, local path or URL. Repeat --ref for up to {MAX_REFS} images.")
    return p


def build_body(args) -> dict:
    if not args.prompt.strip():
        raise oc.CliError("Prompt required.")
    if not (MIN_N <= args.n <= MAX_N):
        raise oc.CliError(f"--n must be between {MIN_N} and {MAX_N}; got {args.n}.")
    if len(args.ref) > MAX_REFS:
        raise oc.CliError(f"Seedream 4.5 accepts at most {MAX_REFS} reference images; got {len(args.ref)}.")
    body = {
        "model": MODEL,
        "prompt": args.prompt,
        "n": args.n,
        "resolution": args.resolution,
        "aspect_ratio": args.aspect_ratio,
    }
    if args.ref:
        body["input_references"] = oc.input_references(args.ref)
    return body


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        body = build_body(args)
    except oc.CliError as exc:
        return oc.fail(str(exc), args.json)
    return oc.run(args, body, "seedream-4.5", default_format="jpeg")


if __name__ == "__main__":
    sys.exit(main())
