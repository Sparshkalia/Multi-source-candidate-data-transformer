"""
Pipeline Merger.

Merges multiple SourceRecord objects into a single CanonicalProfile.

Conflict resolution policy:
  - Scalar fields (name, headline, location): highest-weight source wins.
  - Array fields (emails, phones, skills, experience, education): union-merge,
    deduplicated; provenance is tracked for every value from every source.
  - years_experience: computed from merged experience list.
"""
from __future__ import annotations
import time
import re
from typing import Optional, Any

from pipeline.schema import (
    SourceRecord, CanonicalProfile, SkillModel, ExperienceModel,
    EducationModel, LocationModel, LinksModel, ProvenanceEntry
)
from pipeline.normalizer import compute_years_experience


def merge_records(records: list[SourceRecord]) -> CanonicalProfile:
    """
    Merge a list of SourceRecord objects into one CanonicalProfile.
    """
    if not records:
        raise ValueError("No source records to merge.")

    # Sort by descending weight so highest-trust sources are processed first
    records = sorted(records, key=lambda r: -r.weight)

    provenance: list[ProvenanceEntry] = []
    candidate_id = _generate_id()

    # ── candidate_id ─────────────────────────────────────────────────────────
    for rec in records:
        if rec.candidate_id:
            candidate_id = str(rec.candidate_id.value)
            _prov(provenance, "candidate_id", rec.candidate_id.source, rec.candidate_id.method)
            break

    # ── full_name (scalar — highest weight wins) ──────────────────────────────
    full_name = _pick_scalar(records, "full_name", provenance)

    # ── headline (scalar) ─────────────────────────────────────────────────────
    headline = _pick_scalar(records, "headline", provenance)

    # ── location (scalar) ─────────────────────────────────────────────────────
    location_dict = _pick_scalar(records, "location", provenance)
    location = None
    if location_dict:
        location = LocationModel(**{k: v for k, v in location_dict.items() if k in ("city", "region", "country")})

    # ── links (scalar — merge individual fields) ──────────────────────────────
    links = _merge_links(records, provenance)

    # ── emails (array — union, deduplicated) ─────────────────────────────────
    emails = _union_strings(records, "emails", provenance, "emails")

    # ── phones (array — union, deduplicated) ─────────────────────────────────
    phones = _union_strings(records, "phones", provenance, "phones")

    # ── skills (array — union by canonical name, sources tracked) ────────────
    skills = _merge_skills(records, provenance)

    # ── experience (array — union, deduplicated by company+title) ────────────
    experience_raw, experience = _merge_experience(records, provenance)

    # ── education (array — union, deduplicated by institution+degree) ─────────
    education = _merge_education(records, provenance)

    # ── years_experience (computed) ───────────────────────────────────────────
    years_exp = compute_years_experience(experience_raw)
    if years_exp is not None:
        _prov(provenance, "years_experience", "computed", "date_range_calculation")

    # ── overall_confidence ────────────────────────────────────────────────────
    confidence = _compute_confidence(records, full_name, emails, phones, skills, experience)

    return CanonicalProfile(
        candidate_id=candidate_id,
        full_name=full_name,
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
        overall_confidence=confidence,
    )


# ── Internal helpers ──────────────────────────────────────────────────────────

def _prov(provenance: list, field: str, source: str, method: str):
    provenance.append(ProvenanceEntry(field=field, source=source, method=method))


def _generate_id() -> str:
    return f"gen_{int(time.time() * 1000)}"


def _pick_scalar(records: list[SourceRecord], field: str, provenance: list) -> Optional[Any]:
    """Pick the value from the highest-weight record that has this field."""
    for rec in records:
        sf = getattr(rec, field, None)
        if sf and sf.value is not None:
            _prov(provenance, field, sf.source, sf.method)
            return sf.value
    return None


def _union_strings(
    records: list[SourceRecord], field: str, provenance: list, prov_prefix: str
) -> list[str]:
    """Collect all unique string values from all records for an array field."""
    seen: dict[str, str] = {}  # value -> first source
    methods: dict[str, str] = {}
    for rec in records:
        items = getattr(rec, field, [])
        for sf in items:
            val = str(sf.value).strip()
            if val and val not in seen:
                seen[val] = sf.source
                methods[val] = sf.method

    result = list(seen.keys())
    for i, val in enumerate(result):
        _prov(provenance, f"{prov_prefix}[{i}]", seen[val], methods[val])
    return result


def _merge_skills(records: list[SourceRecord], provenance: list) -> list[SkillModel]:
    """
    Union-merge skills across all sources.
    Each canonical skill name tracks all sources that mentioned it.
    Confidence = max source weight for that skill.
    """
    skill_map: dict[str, dict] = {}  # canonical_name -> {confidence, sources, method}

    for rec in records:
        for sf in rec.skills:
            skill_name = str(sf.value).strip().lower()
            if not skill_name:
                continue
            if skill_name not in skill_map:
                skill_map[skill_name] = {
                    "confidence": rec.weight,
                    "sources": [sf.source],
                    "method": sf.method,
                }
            else:
                # Boost confidence if multiple sources confirm
                skill_map[skill_name]["confidence"] = min(
                    1.0, skill_map[skill_name]["confidence"] + rec.weight * 0.1
                )
                if sf.source not in skill_map[skill_name]["sources"]:
                    skill_map[skill_name]["sources"].append(sf.source)

    result = []
    for i, (name, meta) in enumerate(skill_map.items()):
        result.append(SkillModel(
            name=name,
            confidence=round(meta["confidence"], 3),
            sources=meta["sources"],
        ))
        for source in meta["sources"]:
            _prov(provenance, f"skills[{i}]", source, meta["method"])

    return result


def _merge_experience(
    records: list[SourceRecord], provenance: list
) -> tuple[list[dict], list[ExperienceModel]]:
    """
    Union-merge experience entries, deduplicating by company+title.
    Returns both the raw dict list (for years_experience calculation) and ExperienceModel list.
    """
    seen_keys: set[str] = set()
    raw_list: list[dict] = []
    models: list[ExperienceModel] = []

    for rec in records:
        for sf in rec.experience:
            exp = sf.value
            if not isinstance(exp, dict):
                continue
            key = f"{(exp.get('company') or '').lower()}|{(exp.get('title') or '').lower()}"
            if key in seen_keys:
                continue
            seen_keys.add(key)
            raw_list.append(exp)
            idx = len(models)
            models.append(ExperienceModel(
                company=exp.get("company"),
                title=exp.get("title"),
                start=exp.get("start"),
                end=exp.get("end"),
                summary=exp.get("summary"),
            ))
            _prov(provenance, f"experience[{idx}]", sf.source, sf.method)

    return raw_list, models


def _merge_education(records: list[SourceRecord], provenance: list) -> list[EducationModel]:
    """Union-merge education entries, deduplicating by institution+degree."""
    seen_keys: set[str] = set()
    models: list[EducationModel] = []

    for rec in records:
        for sf in rec.education:
            edu = sf.value
            if not isinstance(edu, dict):
                continue
            key = f"{(edu.get('institution') or '').lower()}|{(edu.get('degree') or '').lower()}"
            if key in seen_keys:
                continue
            seen_keys.add(key)
            idx = len(models)
            models.append(EducationModel(
                institution=edu.get("institution"),
                degree=edu.get("degree"),
                field=edu.get("field"),
                end_year=edu.get("end_year"),
            ))
            _prov(provenance, f"education[{idx}]", sf.source, sf.method)

    return models


def _merge_links(records: list[SourceRecord], provenance: list) -> LinksModel:
    """
    Merge link objects across all sources. For each link type, first non-null wins.
    """
    merged = {"linkedin": None, "github": None, "portfolio": None, "other": []}
    other_seen: set[str] = set()

    for rec in sorted(records, key=lambda r: -r.weight):
        if not rec.links:
            continue
        links_val = rec.links.value
        if not isinstance(links_val, dict):
            continue
        for key in ("linkedin", "github", "portfolio"):
            if not merged[key] and links_val.get(key):
                merged[key] = links_val[key]
                _prov(provenance, f"links.{key}", rec.links.source, rec.links.method)
        for u in links_val.get("other", []):
            if u not in other_seen:
                other_seen.add(u)
                merged["other"].append(u)

    return LinksModel(
        linkedin=merged["linkedin"],
        github=merged["github"],
        portfolio=merged["portfolio"],
        other=merged["other"],
    )


def _compute_confidence(
    records: list[SourceRecord],
    full_name: Optional[str],
    emails: list,
    phones: list,
    skills: list,
    experience: list,
) -> float:
    """
    Compute overall_confidence as a weighted score:
    - Base: average weight of all sources
    - Bonuses for having required fields populated
    - Bonus for multi-source corroboration
    """
    if not records:
        return 0.0

    base = sum(r.weight for r in records) / len(records)

    field_score = 0.0
    field_score += 0.1 if full_name else 0.0
    field_score += 0.1 if emails else 0.0
    field_score += 0.05 if phones else 0.0
    field_score += 0.05 if skills else 0.0
    field_score += 0.05 if experience else 0.0

    # Bonus for multi-source corroboration
    corroboration_bonus = min(0.1, 0.05 * (len(records) - 1))

    raw = base * 0.65 + field_score + corroboration_bonus
    return round(min(1.0, raw), 3)
