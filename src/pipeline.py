"""
Top-level pipeline: parse source specs → extract → merge → project → validate.

Source spec format (passed per CLI argument):
  csv:<path>
  ats_json:<path>
  github:<url_or_username>
  resume:<path>
  notes:<path>

GitHub token is picked up from the env var GITHUB_TOKEN if set.
"""
from __future__ import annotations
import json
import logging
import os
from pathlib import Path
from typing import Any, Optional

from src.models import RawRecord, CandidateProfile
from src.extractors import (
    extract_from_csv,
    extract_from_ats_json,
    extract_from_github,
    extract_from_resume,
    extract_from_notes,
)
from src.merger import merge
from src.projector import project
from src.validator import validate_output

logger = logging.getLogger(__name__)


def _extract_source(spec: str) -> Optional[RawRecord]:
    """Dispatch a source spec to the right extractor."""
    if ":" not in spec:
        logger.warning("Unknown source spec (no type prefix): %s", spec)
        return None

    source_type, _, source_value = spec.partition(":")
    source_type = source_type.strip().lower()
    source_value = source_value.strip()

    try:
        if source_type == "csv":
            return extract_from_csv(source_value)
        if source_type in ("ats_json", "ats"):
            return extract_from_ats_json(source_value)
        if source_type == "github":
            token = os.environ.get("GITHUB_TOKEN")
            return extract_from_github(source_value, token=token)
        if source_type == "resume":
            return extract_from_resume(source_value)
        if source_type in ("notes", "txt"):
            return extract_from_notes(source_value)
        logger.warning("Unknown source type: %s", source_type)
    except Exception as e:
        logger.error("Extractor crashed for %s: %s", spec, e, exc_info=True)
    return None


def run_pipeline(
    source_specs: list[str],
    config: Optional[dict] = None,
    candidate_id: Optional[str] = None,
) -> dict[str, Any]:
    """
    Run the full pipeline.

    Args:
        source_specs: list of "type:value" strings.
        config: optional output config dict.
        candidate_id: override auto-generated ID.

    Returns:
        Output dict (projected or full canonical).

    Raises:
        ValueError if no valid sources could be extracted.
    """
    records: list[RawRecord] = []
    for spec in source_specs:
        record = _extract_source(spec)
        if record is not None:
            records.append(record)
        else:
            logger.warning("Source produced no data: %s", spec)

    if not records:
        raise ValueError("All sources failed or produced no data — cannot build profile")

    profile: CandidateProfile = merge(records)

    if candidate_id:
        profile = profile.model_copy(update={"candidate_id": candidate_id})

    output = project(profile, config)

    errors = validate_output(output, config)
    if errors:
        for e in errors:
            logger.warning("Validation warning: %s", e)
        output["_validation_warnings"] = errors

    return output


def load_config(path: str | Path) -> dict:
    """Load a JSON output config file."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)
