"""
Canonical data models for the multi-source candidate profile transformer.
"""
from __future__ import annotations
from typing import Any, Optional
from pydantic import BaseModel, Field


class Location(BaseModel):
    city: Optional[str] = None
    region: Optional[str] = None
    country: Optional[str] = None  # ISO-3166 alpha-2


class Links(BaseModel):
    linkedin: Optional[str] = None
    github: Optional[str] = None
    portfolio: Optional[str] = None
    other: list[str] = Field(default_factory=list)


class Skill(BaseModel):
    name: str
    confidence: float = 1.0          # 0–1
    sources: list[str] = Field(default_factory=list)


class Experience(BaseModel):
    company: Optional[str] = None
    title: Optional[str] = None
    start: Optional[str] = None      # YYYY-MM
    end: Optional[str] = None        # YYYY-MM or null for current
    summary: Optional[str] = None


class Education(BaseModel):
    institution: Optional[str] = None
    degree: Optional[str] = None
    field: Optional[str] = None
    end_year: Optional[int] = None


class ProvenanceEntry(BaseModel):
    field: str
    source: str
    method: str


class CandidateProfile(BaseModel):
    candidate_id: str
    full_name: Optional[str] = None
    emails: list[str] = Field(default_factory=list)
    phones: list[str] = Field(default_factory=list)    # E.164
    location: Optional[Location] = None
    links: Optional[Links] = None
    headline: Optional[str] = None
    years_experience: Optional[float] = None
    skills: list[Skill] = Field(default_factory=list)
    experience: list[Experience] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)
    provenance: list[ProvenanceEntry] = Field(default_factory=list)
    overall_confidence: float = 0.0


class RawRecord(BaseModel):
    """Intermediate per-source extracted data before merging."""
    source_name: str                  # e.g. "csv", "github", "resume"
    source_label: str                 # human-readable path / URL
    full_name: Optional[str] = None
    emails: list[str] = Field(default_factory=list)
    phones: list[str] = Field(default_factory=list)
    location: Optional[Location] = None
    links: Optional[Links] = None
    headline: Optional[str] = None
    years_experience: Optional[float] = None
    skills: list[str] = Field(default_factory=list)   # raw skill strings
    experience: list[Experience] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)
    confidence: float = 1.0           # source-level reliability weight
    raw: dict[str, Any] = Field(default_factory=dict)
