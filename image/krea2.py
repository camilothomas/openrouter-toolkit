#!/usr/bin/env python3
"""Krea 2 image generation via OpenRouter (mirrors the 'Krea 2' TypingMind plugin)."""
import argparse
import sys

import or_common as oc

TIERS = {
    "large": "krea/krea-2-large",
    "medium": "krea/krea-2-medium",
    "turbo": "krea/krea-2-medium-turbo",
}
ASPECT_RATIOS = ["1:1", "4:3", "3:2", "16:9", "2.35:1", "4:5", "3:4", "2:3", "9:16"]
RESOLUTION = "1K"  # fixed by the plugin
MAX_REFS = 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="krea2.py",
        description="Generate images with Krea 2 via OpenRouter (POST /api/v1/images).",
    )
    p.add_argument("prompt", help="Text prompt.")
    p.add_argument("--tier", choices=list(TIERS), default="medium",
                   help="Model tier (default: medium).")
    p.add_argument("--aspect-ratio", choices=ASPECT_RATIOS, default="1:1",
                   help="Aspect ratio (default: 1:1).")
    p.add_argument("--seed", type=int, help="Optional seed for reproducible results.")
    oc.add_common_args(p, refs_help="Optional style-reference image, local path or URL (max 1).")
    return p


def build_body(args) -> dict:
    if not args.prompt.strip():
        raise oc.CliError("Prompt required.")
    if len(args.ref) > MAX_REFS:
        raise oc.CliError(f"Krea 2 accepts at most {MAX_REFS} style-reference image; got {len(args.ref)}.")
    body = {
        "model": TIERS[args.tier],
        "prompt": args.prompt,
        "resolution": RESOLUTION,
        "aspect_ratio": args.aspect_ratio,
    }
    if args.seed is not None:
        body["seed"] = args.seed
    if args.ref:
        body["input_references"] = oc.input_references(args.ref)
    return body


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        body = build_body(args)
    except oc.CliError as exc:
        return oc.fail(str(exc), args.json)
    return oc.run(args, body, f"krea2-{args.tier}")


if __name__ == "__main__":
    sys.exit(main())
