#!/usr/bin/env python3
"""
Multi-Source Candidate Data Transformer — CLI entry point.

Usage examples:
  # Default schema (full canonical profile)
  python cli.py --source csv:sample_inputs/candidate.csv \
                --source github:torvalds \
                --out output/profile.json

  # Custom config
  python cli.py --source csv:sample_inputs/candidate.csv \
                --source ats_json:sample_inputs/ats.json \
                --config sample_configs/minimal.json \
                --out output/minimal_profile.json

  # Multiple sources, print to stdout
  python cli.py --source csv:sample_inputs/candidate.csv \
                --source resume:sample_inputs/resume.pdf \
                --source notes:sample_inputs/recruiter_notes.txt
"""
from __future__ import annotations
import json
import logging
import sys
from pathlib import Path
from typing import Optional

import click

from src.pipeline import run_pipeline, load_config

logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s %(name)s: %(message)s",
    stream=sys.stderr,
)


@click.command()
@click.option(
    "--source", "-s",
    multiple=True,
    required=True,
    help=(
        "Source spec as TYPE:VALUE. Can be repeated.\n"
        "Types: csv, ats_json, github, resume, notes\n"
        "Examples: csv:path/to/file.csv  github:username  resume:resume.pdf"
    ),
)
@click.option(
    "--config", "-c",
    default=None,
    type=click.Path(exists=True, dir_okay=False),
    help="Path to a JSON output-config file (optional; defaults to full canonical schema).",
)
@click.option(
    "--out", "-o",
    default=None,
    type=click.Path(dir_okay=False, writable=True),
    help="Output file path (JSON). Defaults to stdout.",
)
@click.option(
    "--candidate-id",
    default=None,
    help="Override the auto-generated candidate_id.",
)
@click.option("--pretty/--compact", default=True, help="Pretty-print output JSON.")
def main(
    source: tuple[str, ...],
    config: Optional[str],
    out: Optional[str],
    candidate_id: Optional[str],
    pretty: bool,
) -> None:
    """Transform multi-source candidate data into a clean canonical profile."""
    cfg = load_config(config) if config else None

    try:
        output = run_pipeline(list(source), config=cfg, candidate_id=candidate_id)
    except ValueError as e:
        click.echo(f"ERROR: {e}", err=True)
        sys.exit(1)

    indent = 2 if pretty else None
    json_str = json.dumps(output, indent=indent, default=str)

    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(json_str, encoding="utf-8")
        click.echo(f"Output written to {out}", err=True)
    else:
        click.echo(json_str)


if __name__ == "__main__":
    main()
