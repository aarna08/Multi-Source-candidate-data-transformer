"""
Merge multiple RawRecords into a single CandidateProfile.

Merge policy:
- Scalar fields (name, headline, years_experience): highest-confidence source wins.
- List fields (emails, phones, skills): union with dedup.
- Structured fields (location, links, experience, education): highest-confidence wins,
  with sub-field fallback from lower-confidence sources.
- Provenance: every field tagged with the winning source + method.
- Overall confidence: weighted average of contributing source confidences.
"""
from __future__ import annotations
import hashlib
import logging
from typing import Optional

from src.models import (
    CandidateProfile, RawRecord, Skill, ProvenanceEntry, Location, Links
)
from src.normalizers import canonicalize_skill

logger = logging.getLogger(__name__)


def _prov(field: str, source: str, method: str = "extracted") -> ProvenanceEntry:
    return ProvenanceEntry(field=field, source=source, method=method)


def _merge_location(records: list[RawRecord]) -> tuple[Optional[Location], Optional[str]]:
    """Return (best Location, source_name) picking the most complete entry."""
    best: Optional[Location] = None
    best_source: Optional[str] = None
    best_score = -1
    for r in records:
        if not r.location:
            continue
        score = sum([
            1 if r.location.city else 0,
            1 if r.location.region else 0,
            1 if r.location.country else 0,
        ]) * r.confidence
        if score > best_score:
            best = r.location
            best_score = score
            best_source = r.source_name

    # Sub-field fallback
    if best:
        for r in records:
            if not r.location:
                continue
            if not best.city and r.location.city:
                best = Location(city=r.location.city, region=best.region, country=best.country)
            if not best.region and r.location.region:
                best = Location(city=best.city, region=r.location.region, country=best.country)
            if not best.country and r.location.country:
                best = Location(city=best.city, region=best.region, country=r.location.country)
    return best, best_source


def _merge_links(records: list[RawRecord]) -> tuple[Optional[Links], Optional[str]]:
    linkedin = github = portfolio = None
    linkedin_src = github_src = None
    other: list[str] = []
    for r in records:
        if not r.links:
            continue
        if not linkedin and r.links.linkedin:
            linkedin = r.links.linkedin
            linkedin_src = r.source_name
        if not github and r.links.github:
            github = r.links.github
            github_src = r.source_name
        if not portfolio and r.links.portfolio:
            portfolio = r.links.portfolio
        for o in r.links.other:
            if o not in other:
                other.append(o)
    if linkedin or github or portfolio or other:
        return Links(linkedin=linkedin, github=github, portfolio=portfolio, other=other), (linkedin_src or github_src)
    return None, None


def _merge_skills(records: list[RawRecord]) -> list[Skill]:
    """Union all skills across sources, canonicalize, accumulate confidence."""
    skill_map: dict[str, Skill] = {}
    for r in records:
        for raw_name in r.skills:
            canonical = canonicalize_skill(raw_name)
            key = canonical.lower()
            if key in skill_map:
                existing = skill_map[key]
                # Boost confidence slightly for each additional source
                new_conf = min(1.0, existing.confidence + 0.1 * r.confidence)
                if r.source_name not in existing.sources:
                    skill_map[key] = Skill(
                        name=existing.name,
                        confidence=new_conf,
                        sources=existing.sources + [r.source_name],
                    )
            else:
                skill_map[key] = Skill(
                    name=canonical,
                    confidence=r.confidence * 0.8,
                    sources=[r.source_name],
                )
    return sorted(skill_map.values(), key=lambda s: -s.confidence)


def _candidate_id(records: list[RawRecord]) -> str:
    """Deterministic ID from sorted emails or name hash."""
    emails = sorted({e for r in records for e in r.emails})
    seed = emails[0] if emails else (records[0].full_name or "unknown")
    return "cand_" + hashlib.sha256(seed.encode()).hexdigest()[:12]


def merge(records: list[RawRecord]) -> CandidateProfile:
    if not records:
        raise ValueError("No records to merge")

    # Sort by descending confidence so high-trust wins in scalar selection
    sorted_recs = sorted(records, key=lambda r: -r.confidence)
    provenance: list[ProvenanceEntry] = []

    candidate_id = _candidate_id(records)

    # ---- full_name ----
    name = next((r.full_name for r in sorted_recs if r.full_name), None)
    if name:
        provenance.append(_prov("full_name", next(r.source_name for r in sorted_recs if r.full_name)))

    # ---- emails ----
    emails: list[str] = list(dict.fromkeys(e for r in sorted_recs for e in r.emails))
    if emails:
        provenance.append(_prov("emails", sorted_recs[0].source_name, "union"))

    # ---- phones ----
    phones: list[str] = list(dict.fromkeys(p for r in sorted_recs for p in r.phones))
    if phones:
        provenance.append(_prov("phones", sorted_recs[0].source_name, "union+E164"))

    # ---- location ----
    location, loc_src = _merge_location(sorted_recs)
    if location:
        provenance.append(_prov("location", loc_src or "unknown", "best-complete"))

    # ---- links ----
    links, link_src = _merge_links(sorted_recs)
    if links:
        provenance.append(_prov("links", link_src or "unknown", "union"))

    # ---- headline ----
    headline = next((r.headline for r in sorted_recs if r.headline), None)
    if headline:
        provenance.append(_prov("headline", next(r.source_name for r in sorted_recs if r.headline)))

    # ---- years_experience ----
    years_exp: Optional[float] = None
    for r in sorted_recs:
        if r.years_experience is not None:
            years_exp = r.years_experience
            provenance.append(_prov("years_experience", r.source_name))
            break
    # Fallback: derive from experience entries
    if years_exp is None:
        from src.normalizers import normalize_date_to_ym
        all_exp = [e for r in sorted_recs for e in r.experience]
        if all_exp:
            starts = [e.start for e in all_exp if e.start]
            if starts:
                earliest = min(starts)
                from dateutil.parser import parse as dp
                try:
                    delta = dp("today") - dp(earliest + "-01")
                    years_exp = round(delta.days / 365.25, 1)
                    provenance.append(_prov("years_experience", "derived", "experience-span"))
                except Exception:
                    pass

    # ---- skills ----
    skills = _merge_skills(sorted_recs)
    if skills:
        provenance.append(_prov("skills", "all-sources", "union+canonicalize"))

    # ---- experience ----
    # Pick source with most entries; break ties by confidence
    best_exp_rec = max(
        (r for r in sorted_recs if r.experience),
        key=lambda r: (len(r.experience), r.confidence),
        default=None,
    )
    experience = best_exp_rec.experience if best_exp_rec else []
    if experience:
        provenance.append(_prov("experience", best_exp_rec.source_name))

    # ---- education ----
    education = next((r.education for r in sorted_recs if r.education), [])
    if education:
        provenance.append(_prov("education", next(r.source_name for r in sorted_recs if r.education)))

    # ---- overall confidence ----
    confidences = [r.confidence for r in records]
    # Weighted average: more sources boost confidence up to a ceiling
    base = sum(confidences) / len(confidences)
    source_bonus = min(0.15, 0.05 * (len(records) - 1))
    overall_confidence = round(min(1.0, base + source_bonus), 3)

    return CandidateProfile(
        candidate_id=candidate_id,
        full_name=name,
        emails=emails,
        phones=phones,
        location=location,
        links=links,
        headline=headline,
        years_experience=years_exp,
        skills=skills,
        experience=experience,
        education=education,
        provenance=provenance,
        overall_confidence=overall_confidence,
    )
