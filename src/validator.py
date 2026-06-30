"""Validate the output dict against the requested schema."""
from __future__ import annotations
import logging
from typing import Any

logger = logging.getLogger(__name__)

_TYPE_CHECKS = {
    "string": str,
    "number": (int, float),
    "boolean": bool,
}


def validate_output(output: dict[str, Any], config: dict | None) -> list[str]:
    """
    Returns a list of validation error messages (empty = valid).
    Checks:
      - required fields are present and non-null
      - type matches declared type hint
    """
    if not config or not config.get("fields"):
        return []

    errors: list[str] = []
    for field_spec in config.get("fields", []):
        key = field_spec.get("path")
        required = field_spec.get("required", False)
        type_hint = field_spec.get("type")

        if not key:
            continue

        value = output.get(key)

        if required and (value is None or value == [] or value == ""):
            errors.append(f"Required field '{key}' is missing or null")
            continue

        if value is None:
            continue

        if type_hint == "string[]":
            if not isinstance(value, list):
                errors.append(f"Field '{key}' expected string[] but got {type(value).__name__}")
            elif not all(isinstance(v, str) for v in value):
                errors.append(f"Field '{key}' contains non-string items")
        elif type_hint in _TYPE_CHECKS:
            expected = _TYPE_CHECKS[type_hint]
            if not isinstance(value, expected):
                errors.append(
                    f"Field '{key}' expected {type_hint} but got {type(value).__name__}"
                )

    return errors
