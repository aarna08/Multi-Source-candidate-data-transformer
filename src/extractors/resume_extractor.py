"""
Resume extractor — supports PDF and DOCX.
Uses regex heuristics for section detection; no LLM dependency.
"""
from __future__ import annotations
import logging
import re
from pathlib import Path
from typing import Optional

from src.models import RawRecord, Experience, Education, Links
from src.normalizers import normalize_phone, parse_location_string, normalize_date_to_ym, extract_year

logger = logging.getLogger(__name__)

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"[\+\(]?[\d\s\-\(\)\.]{7,20}")
_URL_RE = re.compile(r"https?://[^\s]+", re.IGNORECASE)
_LINKEDIN_RE = re.compile(r"linkedin\.com/in/([^\s/]+)", re.IGNORECASE)
_GITHUB_RE = re.compile(r"github\.com/([^\s/]+)", re.IGNORECASE)

_SECTION_HEADERS = re.compile(
    r"^(experience|work experience|employment|education|skills|"
    r"technical skills|summary|objective|profile|projects|certifications|"
    r"achievements|languages|publications|references)\s*$",
    re.IGNORECASE | re.MULTILINE,
)

_DATE_RANGE_RE = re.compile(
    r"(\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s*\d{4}"
    r"|\d{4}[-/]\d{2}"
    r"|\d{4})"
    r"\s*[-–—to]+\s*"
    r"(\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s*\d{4}"
    r"|\d{4}[-/]\d{2}"
    r"|\d{4}"
    r"|[Pp]resent|[Cc]urrent|[Nn]ow)",
    re.IGNORECASE,
)


def _extract_text_pdf(path: Path) -> str:
    try:
        import fitz  # PyMuPDF
        doc = fitz.open(str(path))
        return "\n".join(page.get_text() for page in doc)
    except Exception as e:
        logger.warning("PDF extraction error %s: %s", path, e)
        return ""


def _extract_text_docx(path: Path) -> str:
    try:
        from docx import Document
        doc = Document(str(path))
        return "\n".join(para.text for para in doc.paragraphs)
    except Exception as e:
        logger.warning("DOCX extraction error %s: %s", path, e)
        return ""


def _first_name_line(text: str) -> Optional[str]:
    """Heuristic: the first non-empty line that looks like a person name."""
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        # Must not contain @ or digits, short-ish, title-ish
        if "@" in line or re.search(r"\d", line):
            continue
        words = line.split()
        if 2 <= len(words) <= 5 and all(w[0].isupper() for w in words if w):
            return line
    return None


def _parse_experience_block(block: str) -> list[Experience]:
    experiences: list[Experience] = []
    lines = [l.strip() for l in block.splitlines() if l.strip()]
    i = 0
    while i < len(lines):
        line = lines[i]
        date_match = _DATE_RANGE_RE.search(line)
        if date_match:
            start_str = date_match.group(1)
            end_str = date_match.group(2)
            title_company = line[:date_match.start()].strip() or (lines[i - 1] if i > 0 else "")
            parts = re.split(r"[,@|–—-]", title_company, maxsplit=1)
            title = parts[0].strip() if parts else None
            company = parts[1].strip() if len(parts) > 1 else None
            summary_lines = []
            j = i + 1
            while j < len(lines) and not _DATE_RANGE_RE.search(lines[j]):
                summary_lines.append(lines[j])
                j += 1
            experiences.append(Experience(
                company=company,
                title=title,
                start=normalize_date_to_ym(start_str),
                end=normalize_date_to_ym(end_str),
                summary=" ".join(summary_lines[:3]) or None,
            ))
            i = j
        else:
            i += 1
    return experiences


def _parse_education_block(block: str) -> list[Education]:
    education: list[Education] = []
    lines = [l.strip() for l in block.splitlines() if l.strip()]
    for line in lines:
        year = extract_year(line)
        if year or re.search(r"\b(bachelor|master|phd|b\.?s\.?|m\.?s\.?|b\.?e\.?|m\.?e\.?|mba)\b", line, re.I):
            parts = re.split(r"[,|–—-]", line, maxsplit=2)
            institution = parts[0].strip() if parts else None
            degree = parts[1].strip() if len(parts) > 1 else None
            field = parts[2].strip() if len(parts) > 2 else None
            education.append(Education(
                institution=institution,
                degree=degree,
                field=field,
                end_year=year,
            ))
    return education


def _extract_skills_from_text(text: str) -> list[str]:
    skills: list[str] = []
    # Common skill delimiters
    for line in text.splitlines():
        if re.search(r"(skills?|technologies|stack|tools|languages|frameworks)", line, re.I):
            # Skip header line itself, gather rest
            continue
        # Split on common delimiters
        parts = re.split(r"[,|•·\t]+", line)
        for p in parts:
            p = p.strip(" -–·•")
            if 2 <= len(p) <= 40 and not re.search(r"\d{4}", p):
                skills.append(p)
    return skills[:30]


def extract_from_resume(path: str | Path) -> Optional[RawRecord]:
    path = Path(path)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        text = _extract_text_pdf(path)
    elif suffix in (".docx", ".doc"):
        text = _extract_text_docx(path)
    elif suffix == ".txt":
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            logger.warning("Resume read error %s: %s", path, e)
            return None
    else:
        logger.warning("Unsupported resume format: %s", suffix)
        return None

    if not text.strip():
        logger.warning("Resume %s produced empty text", path)
        return None

    # ---- Extract contact info ----
    emails = list(dict.fromkeys(_EMAIL_RE.findall(text)))
    raw_phones = _PHONE_RE.findall(text)
    phones: list[str] = []
    for rp in raw_phones:
        e164 = normalize_phone(rp)
        if e164 and e164 not in phones:
            phones.append(e164)

    # ---- Links ----
    linkedin_m = _LINKEDIN_RE.search(text)
    github_m = _GITHUB_RE.search(text)
    links = Links(
        linkedin=f"https://linkedin.com/in/{linkedin_m.group(1)}" if linkedin_m else None,
        github=f"https://github.com/{github_m.group(1)}" if github_m else None,
    )

    # ---- Name ----
    name = _first_name_line(text)

    # ---- Section splitting ----
    sections: dict[str, str] = {}
    parts = _SECTION_HEADERS.split(text)
    headers = _SECTION_HEADERS.findall(text)
    # parts[0] = pre-header text, then alternating header+content
    if len(parts) > 1:
        for idx, header in enumerate(headers):
            sections[header.lower()] = parts[idx * 2 + 2] if (idx * 2 + 2) < len(parts) else ""

    exp_text = sections.get("experience") or sections.get("work experience") or sections.get("employment") or ""
    edu_text = sections.get("education") or ""
    skills_text = sections.get("skills") or sections.get("technical skills") or ""

    experience = _parse_experience_block(exp_text) if exp_text else []
    education = _parse_education_block(edu_text) if edu_text else []

    skills: list[str] = []
    if skills_text:
        skills = _extract_skills_from_text(skills_text)

    # Fallback: grab skills from full text if section not found
    if not skills:
        skills = _extract_skills_from_text(text)

    # ---- Location (look in first 5 lines) ----
    location = None
    for line in text.splitlines()[:10]:
        line = line.strip()
        if "," in line and not "@" in line and not re.search(r"\d{5}", line):
            candidate_loc = parse_location_string(line)
            if candidate_loc.city or candidate_loc.country:
                location = candidate_loc
                break

    return RawRecord(
        source_name="resume",
        source_label=str(path),
        full_name=name,
        emails=emails,
        phones=phones,
        location=location,
        links=links,
        skills=skills,
        experience=experience,
        education=education,
        confidence=0.75,
        raw={"text_preview": text[:500]},
    )
