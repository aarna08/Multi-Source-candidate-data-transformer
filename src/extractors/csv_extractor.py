"""Recruiter CSV extractor."""
from __future__ import annotations
import csv
import io
import logging
from pathlib import Path
from typing import Optional

from src.models import RawRecord, Location
from src.normalizers import normalize_phone, parse_location_string

logger = logging.getLogger(__name__)

# Flexible column name aliases → canonical key
_COL_MAP = {
    "name": "full_name", "full name": "full_name", "full_name": "full_name",
    "candidate name": "full_name", "candidate_name": "full_name",
    "email": "email", "email address": "email", "e-mail": "email",
    "phone": "phone", "phone number": "phone", "mobile": "phone",
    "telephone": "phone", "tel": "phone",
    "company": "current_company", "current company": "current_company",
    "current_company": "current_company", "employer": "current_company",
    "title": "title", "job title": "title", "position": "title",
    "location": "location", "city": "location",
    "linkedin": "linkedin", "linkedin url": "linkedin",
    "github": "github", "github url": "github",
}


def _normalise_header(h: str) -> str:
    return h.strip().lower().replace("-", "_")


def extract_from_csv(path: str | Path) -> Optional[RawRecord]:
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as e:
        logger.warning("CSV read error %s: %s", path, e)
        return None

    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel

    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    rows = list(reader)
    if not rows:
        logger.warning("CSV %s is empty", path)
        return None

    # Take first data row (single-candidate CSV)
    row = rows[0]
    mapped: dict[str, str] = {}
    for col, val in row.items():
        if col is None:
            continue
        canon = _COL_MAP.get(_normalise_header(col))
        if canon and val:
            mapped[canon] = val.strip()

    name = mapped.get("full_name")
    email_raw = mapped.get("email")
    phone_raw = mapped.get("phone")
    location_raw = mapped.get("location")
    linkedin_raw = mapped.get("linkedin")
    github_raw = mapped.get("github")
    title_raw = mapped.get("title")
    company_raw = mapped.get("current_company")

    from src.models import Experience, Links

    emails = [email_raw] if email_raw else []
    phones: list[str] = []
    if phone_raw:
        e164 = normalize_phone(phone_raw)
        if e164:
            phones.append(e164)

    loc = parse_location_string(location_raw) if location_raw else None

    experience: list[Experience] = []
    if company_raw or title_raw:
        experience.append(Experience(company=company_raw, title=title_raw))

    links = Links(
        linkedin=linkedin_raw or None,
        github=github_raw or None,
    )

    return RawRecord(
        source_name="csv",
        source_label=str(path),
        full_name=name,
        emails=emails,
        phones=phones,
        location=loc,
        links=links,
        experience=experience,
        confidence=0.9,
        raw=dict(row),
    )
