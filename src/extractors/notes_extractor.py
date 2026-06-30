"""Recruiter notes (.txt) free-text extractor."""
from __future__ import annotations
import logging
import re
from pathlib import Path
from typing import Optional

from src.models import RawRecord, Links
from src.normalizers import normalize_phone, parse_location_string

logger = logging.getLogger(__name__)

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"[\+\(]?[\d\s\-\(\)\.]{7,20}")
_LINKEDIN_RE = re.compile(r"linkedin\.com/in/([^\s/]+)", re.IGNORECASE)
_GITHUB_RE = re.compile(r"github\.com/([^\s/]+)", re.IGNORECASE)
_SKILL_MARKERS = re.compile(
    r"\b(python|java|javascript|typescript|react|node|django|flask|aws|gcp|azure|"
    r"docker|kubernetes|sql|golang|rust|c\+\+|machine learning|ml|ai|tensorflow|"
    r"pytorch|git|linux|redis|mongodb|postgresql)\b",
    re.IGNORECASE,
)
_YEARS_EXP_RE = re.compile(r"(\d+)\+?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:experience|exp)", re.IGNORECASE)


def extract_from_notes(path: str | Path) -> Optional[RawRecord]:
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        logger.warning("Notes read error %s: %s", path, e)
        return None

    if not text.strip():
        return None

    emails = list(dict.fromkeys(_EMAIL_RE.findall(text)))

    phones: list[str] = []
    for rp in _PHONE_RE.findall(text):
        e164 = normalize_phone(rp)
        if e164 and e164 not in phones:
            phones.append(e164)

    linkedin_m = _LINKEDIN_RE.search(text)
    github_m = _GITHUB_RE.search(text)
    links = Links(
        linkedin=f"https://linkedin.com/in/{linkedin_m.group(1)}" if linkedin_m else None,
        github=f"https://github.com/{github_m.group(1)}" if github_m else None,
    )

    skills = list(dict.fromkeys(m.group() for m in _SKILL_MARKERS.finditer(text)))

    years_m = _YEARS_EXP_RE.search(text)
    years_experience = float(years_m.group(1)) if years_m else None

    # Rough headline: first line that looks like a sentence
    headline = None
    for line in text.splitlines():
        line = line.strip()
        if len(line) > 20 and not _EMAIL_RE.search(line):
            headline = line[:200]
            break

    return RawRecord(
        source_name="notes",
        source_label=str(path),
        emails=emails,
        phones=phones,
        links=links,
        skills=skills,
        years_experience=years_experience,
        headline=headline,
        confidence=0.5,  # free text is least reliable
        raw={"text": text[:1000]},
    )
