"""Command line: inspect claims, check routing, or run the pipeline."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import claims as claims_mod
from . import pipeline, routing
from .config import load_config


def _cmd_extract(args) -> int:
    cfg = load_config(args.config)
    text = Path(args.transcript).read_text(errors="ignore")
    found = claims_mod.extract_claims(text, cfg)
    themes = claims_mod.extract_themes(text) if args.themes else []
    print(json.dumps({"claims": [c.as_dict() for c in found], "themes": themes},
                     indent=2))
    return 0


def _cmd_match(args) -> int:
    cfg = load_config(args.config)
    matched = routing.match_concepts(args.text, cfg)
    print(json.dumps({"concepts": matched, "best": routing.best_concept(args.text, cfg)},
                     indent=2))
    return 0


def _cmd_run(args) -> int:
    cfg = load_config(args.config)
    vault = Path(args.vault)
    if not (vault / "raw").is_dir():
        print(f"no raw/ directory under {vault}", file=sys.stderr)
        return 2
    summary = pipeline.run(vault, cfg, target=args.target, limit=args.limit,
                           force=args.force)
    print(json.dumps(summary, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="claim-synth",
        description="route methodology claims from transcripts into concept pages")
    sub = parser.add_subparsers(dest="command", required=True)

    extract = sub.add_parser("extract", help="print the claims a transcript yields")
    extract.add_argument("--transcript", required=True)
    extract.add_argument("--config", required=True)
    extract.add_argument("--themes", action="store_true",
                         help="also parse a '## Key themes' list from the file")
    extract.set_defaults(func=_cmd_extract)

    match = sub.add_parser("match", help="show which concepts a passage routes to")
    match.add_argument("--text", required=True)
    match.add_argument("--config", required=True)
    match.set_defaults(func=_cmd_match)

    run = sub.add_parser("run", help="process transcripts into concept pages")
    run.add_argument("--vault", required=True)
    run.add_argument("--config", required=True)
    run.add_argument("--target", help="process only this transcript stem")
    run.add_argument("--limit", type=int, default=5)
    run.add_argument("--force", action="store_true",
                     help="reprocess even if already recorded as done")
    run.set_defaults(func=_cmd_run)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
