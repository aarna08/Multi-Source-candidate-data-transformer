"""Date normalisation utilities."""
from __future__ import annotations
from typing import Optional
from dateutil import parser as dateutil_parser
import re


def normalize_date_to_ym(raw: str) -> Optional[str]:
    """
    Parse a wide variety of date strings and return YYYY-MM.
    Returns None for unparseable input.
    """
    if not raw or not str(raw).strip():
        return None
    raw = str(raw).strip()

    # Already YYYY-MM
    if re.fullmatch(r"\d{4}-\d{2}", raw):
        return raw

    # Plain year e.g. "2020"
    if re.fullmatch(r"\d{4}", raw):
        return f"{raw}-01"

    # "Present" / "current" / "now"
    if raw.lower() in ("present", "current", "now", "ongoing", "-"):
        return None

    try:
        dt = dateutil_parser.parse(raw, default=dateutil_parser.parse("2000-01-01"))
        return dt.strftime("%Y-%m")
    except (ValueError, OverflowError):
        return None


def extract_year(raw: str) -> Optional[int]:
    """Return a 4-digit year integer from a string, or None."""
    if not raw:
        return None
    raw = str(raw).strip()
    m = re.search(r"\b(19|20)\d{2}\b", raw)
    if m:
        return int(m.group())
    return None
