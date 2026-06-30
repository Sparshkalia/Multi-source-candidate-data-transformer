"""
Pydantic v2 schema definitions for the canonical candidate profile.
All OA-required fields are covered here.
"""
from __future__ import annotations
from typing import Optional, List, Literal
from pydantic import BaseModel, Field


# ── Sub-models ──────────────────────────────────────────────────────────────

class LocationModel(BaseModel):
    city: Optional[str] = None
    region: Optional[str] = None
    country: Optional[str] = None  # ISO-3166 alpha-2


class LinksModel(BaseModel):
    linkedin: Optional[str] = None
    github: Optional[str] = None
    portfolio: Optional[str] = None
    other: List[str] = Field(default_factory=list)


class SkillModel(BaseModel):
    name: str
    confidence: float = Field(ge=0.0, le=1.0)
    sources: List[str] = Field(default_factory=list)


class ExperienceModel(BaseModel):
    company: Optional[str] = None
    title: Optional[str] = None
    start: Optional[str] = None   # YYYY-MM
    end: Optional[str] = None     # YYYY-MM or "Present"
    summary: Optional[str] = None


class EducationModel(BaseModel):
    institution: Optional[str] = None
    degree: Optional[str] = None
    field: Optional[str] = None
    end_year: Optional[int] = None


class ProvenanceEntry(BaseModel):
    field: str
    source: str
    method: str


# ── Main canonical profile ───────────────────────────────────────────────────

class CanonicalProfile(BaseModel):
    candidate_id: str
    full_name: Optional[str] = None
    emails: List[str] = Field(default_factory=list)
    phones: List[str] = Field(default_factory=list)    # E.164 format
    location: Optional[LocationModel] = None
    links: LinksModel = Field(default_factory=LinksModel)
    headline: Optional[str] = None
    years_experience: Optional[float] = None
    skills: List[SkillModel] = Field(default_factory=list)
    experience: List[ExperienceModel] = Field(default_factory=list)
    education: List[EducationModel] = Field(default_factory=list)
    provenance: List[ProvenanceEntry] = Field(default_factory=list)
    overall_confidence: float = Field(default=0.0, ge=0.0, le=1.0)


# ── Source record (intermediate representation) ──────────────────────────────

class SourceField(BaseModel):
    """A single extracted field value with its extraction metadata."""
    value: object
    method: str
    source: str   # source_name this came from


class SourceRecord(BaseModel):
    """Unified intermediate record before merging. One per input file."""
    source_name: str
    source_type: Literal["structured", "unstructured"]
    weight: float = Field(ge=0.0, le=1.0)

    candidate_id: Optional[SourceField] = None
    full_name: Optional[SourceField] = None
    emails: List[SourceField] = Field(default_factory=list)
    phones: List[SourceField] = Field(default_factory=list)
    location: Optional[SourceField] = None
    links: Optional[SourceField] = None
    headline: Optional[SourceField] = None
    years_experience: Optional[SourceField] = None
    skills: List[SourceField] = Field(default_factory=list)
    experience: List[SourceField] = Field(default_factory=list)
    education: List[SourceField] = Field(default_factory=list)
