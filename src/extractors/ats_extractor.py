"""ATS JSON blob extractor — field names do NOT match canonical schema."""
from __future__ import annotations
import json
import logging
from pathlib import Path
from typing import Any, Optional

from src.models import RawRecord, Experience, Education, Links
from src.normalizers import normalize_phone, parse_location_string, normalize_date_to_ym, extract_year

logger = logging.getLogger(__name__)


def _get(d: dict, *keys: str, default: Any = None) -> Any:
    """Cascade lookup across multiple key aliases."""
    for k in keys:
        if k in d:
            return d[k]
    return default


def extract_from_ats_json(path: str | Path) -> Optional[RawRecord]:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        logger.warning("ATS JSON error %s: %s", path, e)
        return None

    if not isinstance(data, dict):
        logger.warning("ATS JSON %s root is not an object", path)
        return None

    # ---- name ----
    name = _get(data, "applicant_name", "candidate_name", "name", "full_name")

    # ---- emails ----
    email_raw = _get(data, "contact_email", "email_address", "email")
    emails = [email_raw.strip()] if email_raw else []

    # ---- phones ----
    phone_raw = _get(data, "phone_number", "mobile", "phone", "contact_phone")
    phones: list[str] = []
    if phone_raw:
        e164 = normalize_phone(str(phone_raw))
        if e164:
            phones.append(e164)

    # ---- location ----
    loc_raw = _get(data, "address", "location", "city")
    loc = parse_location_string(str(loc_raw)) if loc_raw else None

    # ---- headline ----
    headline = _get(data, "current_title", "headline", "position_applied", "desired_role")

    # ---- skills (may be list or comma-string) ----
    skills_raw = _get(data, "skills", "skill_set", "competencies", "technologies", default=[])
    skills: list[str] = []
    if isinstance(skills_raw, str):
        skills = [s.strip() for s in skills_raw.split(",") if s.strip()]
    elif isinstance(skills_raw, list):
        skills = [str(s).strip() for s in skills_raw if s]

    # ---- experience ----
    exp_list = _get(data, "work_experience", "experience", "employment_history", default=[])
    experience: list[Experience] = []
    if isinstance(exp_list, list):
        for item in exp_list:
            if isinstance(item, dict):
                experience.append(Experience(
                    company=_get(item, "company", "employer", "organization"),
                    title=_get(item, "title", "role", "position", "job_title"),
                    start=normalize_date_to_ym(str(_get(item, "start_date", "start", default="") or "")),
                    end=normalize_date_to_ym(str(_get(item, "end_date", "end", default="") or "")),
                    summary=_get(item, "description", "summary", "responsibilities"),
                ))

    # ---- education ----
    edu_list = _get(data, "education", "education_history", "academic_background", default=[])
    education: list[Education] = []
    if isinstance(edu_list, list):
        for item in edu_list:
            if isinstance(item, dict):
                end_raw = _get(item, "graduation_year", "end_year", "year", "end_date")
                education.append(Education(
                    institution=_get(item, "institution", "university", "school", "college"),
                    degree=_get(item, "degree", "qualification"),
                    field=_get(item, "field_of_study", "field", "major", "subject"),
                    end_year=extract_year(str(end_raw)) if end_raw else None,
                ))

    # ---- links ----
    linkedin = _get(data, "linkedin_url", "linkedin")
    github = _get(data, "github_url", "github")
    links = Links(linkedin=linkedin, github=github) if (linkedin or github) else None

    return RawRecord(
        source_name="ats_json",
        source_label=str(path),
        full_name=name,
        emails=emails,
        phones=phones,
        location=loc,
        links=links,
        headline=headline,
        skills=skills,
        experience=experience,
        education=education,
        confidence=0.85,
        raw=data,
    )
