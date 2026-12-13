#!/usr/bin/env python3
"""Dispatcher: python gen.py <model> "prompt" [flags]

Models: krea2 | krea-k3-edit | seedream-4.5 | flux-2-pro | grok-imagine
"""
import sys

import flux2_pro
import grok_imagine
import krea2
import krea_k3_edit
import seedream45

MODELS = {
    "krea2": (krea2, ["krea2", "krea-2", "krea"]),
    "krea-k3-edit": (krea_k3_edit, ["krea-k3-edit", "k3-edit", "krea-edit", "k3"]),
    "seedream-4.5": (seedream45, ["seedream-4.5", "seedream", "seedream45"]),
    "flux-2-pro": (flux2_pro, ["flux-2-pro", "flux2-pro", "flux", "flux.2-pro"]),
    "grok-imagine": (grok_imagine, ["grok-imagine", "grok", "grok-imagine-image", "grok-imagine-edit"]),
}
ALIASES = {alias: mod for mod, aliases in MODELS.values() for alias in aliases}


def usage() -> str:
    lines = ["usage: python gen.py <model> \"prompt\" [flags]", "", "models (aliases):"]
    for name, (_, aliases) in MODELS.items():
        lines.append(f"  {name:<14} {', '.join(aliases[1:]) or '-'}")
    lines += ["", "Run 'python gen.py <model> --help' for that model's flags."]
    return "\n".join(lines)


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(usage())
        return 0 if argv else 1
    name = argv[0].lower()
    mod = ALIASES.get(name)
    if mod is None:
        print(f"error: unknown model '{argv[0]}'\n\n{usage()}", file=sys.stderr)
        return 2
    return mod.main(argv[1:])


if __name__ == "__main__":
    sys.exit(main())
