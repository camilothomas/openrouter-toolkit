#!/usr/bin/env python3
"""FLUX.2 Pro image generation/editing via OpenRouter.

Mirrors the 'FLUX.2 Pro' TypingMind plugin, plus options confirmed by
OpenRouter's image models list: --aspect-ratio and 0-8 reference images.
"""
import argparse
import sys

import or_common as oc

MODEL = "black-forest-labs/flux.2-pro"
OUTPUT_FORMATS = ["jpeg", "png"]
ASPECT_RATIOS = ["1:1", "4:3", "3:4", "4:5", "3:2", "2:3", "16:9", "9:16", "21:9", "auto"]
MAX_REFS = 8


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="flux2_pro.py",
        description="Generate or edit images with FLUX.2 Pro via OpenRouter (POST /api/v1/images).",
    )
    p.add_argument("prompt", help="Text prompt or editing/mashup instruction.")
    p.add_argument("--output-format", choices=OUTPUT_FORMATS, default="jpeg",
                   help="Output format (default: jpeg). png is lossless.")
    p.add_argument("--aspect-ratio", choices=ASPECT_RATIOS,
                   help="Aspect ratio (default: provider default; not sent unless given).")
    oc.add_common_args(p, refs_help=f"Optional reference image, local path or URL. Repeat --ref for up to {MAX_REFS} images.")
    return p


def build_body(args) -> dict:
    if not args.prompt.strip():
        raise oc.CliError("Prompt required.")
    if len(args.ref) > MAX_REFS:
        raise oc.CliError(f"FLUX.2 Pro accepts at most {MAX_REFS} reference images; got {len(args.ref)}.")
    body = {"model": MODEL, "prompt": args.prompt, "output_format": args.output_format}
    if args.aspect_ratio:
        body["aspect_ratio"] = args.aspect_ratio
    if args.ref:
        body["input_references"] = oc.input_references(args.ref)
    return body


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        body = build_body(args)
    except oc.CliError as exc:
        return oc.fail(str(exc), args.json)
    return oc.run(args, body, "flux2-pro", default_format=args.output_format)


if __name__ == "__main__":
    sys.exit(main())
