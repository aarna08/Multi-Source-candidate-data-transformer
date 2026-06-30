"""
Output projection layer.

Applies a runtime config to reshape the canonical CandidateProfile into
a custom output dict.  Config schema (all keys optional):

{
  "fields": [
    {
      "path": "output_key",           -- key in output JSON
      "from": "canonical_path",       -- jmespath-like: "emails[0]", "skills[].name"
      "type": "string" | "string[]" | "number" | "boolean",
      "required": true | false,
      "normalize": "E164" | "canonical" | null
    }
  ],
  "include_confidence": true | false,
  "include_provenance": true | false,
  "on_missing": "null" | "omit" | "error"
}

If no config is provided, the full canonical profile is returned as-is.
"""
from __future__ import annotations
import logging
import re
from typing import Any, Optional

from src.models import CandidateProfile
from src.normalizers import normalize_phone, canonicalize_skill

logger = logging.getLogger(__name__)


def _resolve_path(profile: CandidateProfile, path: str) -> Any:
    """
    Resolve a simplified path against the profile dict.

    Supported patterns:
      - "full_name"             -> scalar
      - "emails[0]"             -> first email
      - "phones[0]"             -> first phone
      - "skills[].name"         -> list of skill names
      - "experience[0].company" -> nested scalar
    """
    d = profile.model_dump()
    parts = _tokenize_path(path)
    return _resolve_parts(d, parts)


def _tokenize_path(path: str) -> list:
    tokens = []
    for part in re.split(r"\.", path):
        m = re.match(r"^(\w+)\[(\d+|\*|)\]$", part)
        if m:
            tokens.append(("key", m.group(1)))
            idx = m.group(2)
            if idx == "" or idx == "*":
                tokens.append(("iter",))
            else:
                tokens.append(("index", int(idx)))
        else:
            tokens.append(("key", part))
    return tokens


def _resolve_parts(data: Any, tokens: list) -> Any:
    if not tokens:
        return data
    tok = tokens[0]
    rest = tokens[1:]

    if tok[0] == "key":
        if not isinstance(data, dict):
            return None
        val = data.get(tok[1])
        return _resolve_parts(val, rest)

    if tok[0] == "index":
        if not isinstance(data, list) or tok[1] >= len(data):
            return None
        return _resolve_parts(data[tok[1]], rest)

    if tok[0] == "iter":
        if not isinstance(data, list):
            return None
        if not rest:
            return data
        return [_resolve_parts(item, rest) for item in data]

    return None


def _apply_normalize(value: Any, normalize: Optional[str]) -> Any:
    if normalize is None or value is None:
        return value
    norm = normalize.upper()
    if norm == "E164":
        if isinstance(value, list):
            return [normalize_phone(v) or v for v in value]
        return normalize_phone(str(value)) or value
    if norm == "CANONICAL":
        if isinstance(value, list):
            return [canonicalize_skill(v) if isinstance(v, str) else v for v in value]
        if isinstance(value, str):
            return canonicalize_skill(value)
    return value


def _coerce_type(value: Any, type_hint: Optional[str]) -> Any:
    if value is None or type_hint is None:
        return value
    if type_hint == "string":
        return str(value) if value is not None else None
    if type_hint in ("string[]", "array"):
        if isinstance(value, list):
            return [str(v) for v in value if v is not None]
        return [str(value)]
    if type_hint == "number":
        try:
            return float(value)
        except (TypeError, ValueError):
            return None
    if type_hint == "boolean":
        return bool(value)
    return value


def project(profile: CandidateProfile, config: Optional[dict] = None) -> dict:
    """
    Apply config projection.  Returns output dict.
    Raises ValueError if on_missing='error' and a required field is missing.
    """
    if config is None:
        # No projection: return full canonical profile including provenance/confidence
        return profile.model_dump()

    fields = config.get("fields", [])
    include_confidence = config.get("include_confidence", True)
    include_provenance = config.get("include_provenance", False)
    on_missing = config.get("on_missing", "null")

    output: dict[str, Any] = {}

    for field_spec in fields:
        out_key = field_spec.get("path")
        src_path = field_spec.get("from", out_key)
        type_hint = field_spec.get("type")
        required = field_spec.get("required", False)
        normalize = field_spec.get("normalize")

        if not out_key:
            continue

        value = _resolve_path(profile, src_path or out_key)
        value = _apply_normalize(value, normalize)
        value = _coerce_type(value, type_hint)

        is_missing = value is None or value == [] or value == ""

        if is_missing:
            if required and on_missing == "error":
                raise ValueError(f"Required field '{out_key}' is missing and on_missing=error")
            if on_missing == "omit":
                continue
            # on_missing == "null" or not required
            output[out_key] = None
        else:
            output[out_key] = value

    if include_confidence:
        output["overall_confidence"] = profile.overall_confidence
    if include_provenance:
        output["provenance"] = [p.model_dump() for p in profile.provenance]

    return output
