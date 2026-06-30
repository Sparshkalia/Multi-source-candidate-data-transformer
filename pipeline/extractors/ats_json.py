"""
ATS JSON extractor.
Maps a non-standard ATS JSON blob to a SourceRecord.
Handles nested contact, work_history, competencies fields
that do NOT match our canonical names.
"""
from __future__ import annotations
import json
import re
from typing import Any

from pipeline.schema import SourceRecord, SourceField
from pipeline.normalizer import (
    normalize_phone, normalize_skill, normalize_date, normalize_country,
    extract_skills_from_text
)


SOURCE_NAME = "ATS JSON"
SOURCE_WEIGHT = 1.0  # Highest trust — system-of-record data


def extract_ats_json(raw: str) -> SourceRecord:
    """
    Parse an ATS JSON string into a SourceRecord.
    Gracefully handles missing or malformed fields.
    """
    try:
        data: dict[str, Any] = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON: {e}")

    rec = SourceRecord(
        source_name=SOURCE_NAME,
        source_type="structured",
        weight=SOURCE_WEIGHT,
    )

    # ── candidate_id ─────────────────────────────────────────────────────────
    for key in ("id", "candidate_id", "applicant_id", "ats_id"):
        if cid := data.get(key):
            rec.candidate_id = SourceField(
                value=str(cid), method="direct_map", source=SOURCE_NAME
            )
            break

    # ── full_name ─────────────────────────────────────────────────────────────
    name_candidates = [
        data.get("name"),
        data.get("full_name"),
        data.get("candidate_name"),
        f"{data.get('first_name', '')} {data.get('last_name', '')}".strip() or None,
    ]
    for name in name_candidates:
        if name and name.strip():
            rec.full_name = SourceField(
                value=name.strip(), method="direct_map", source=SOURCE_NAME
            )
            break

    # ── contact block (ATS uses nested object) ────────────────────────────────
    contact = data.get("contact", {}) or {}

    # Emails — check top-level and contact block
    for email_raw in _collect_emails(data, contact):
        rec.emails.append(SourceField(
            value=email_raw.lower(), method="direct_map", source=SOURCE_NAME
        ))

    # Phones
    phone_raws = _collect_values(data, contact, ("phone", "mobile", "telephone", "phone_number"))
    for phone_raw in phone_raws:
        normalized = normalize_phone(str(phone_raw))
        if normalized:
            rec.phones.append(SourceField(
                value=normalized, method="direct_map+E164", source=SOURCE_NAME
            ))

    # Location
    city = contact.get("city") or data.get("city")
    region = contact.get("state") or contact.get("region") or data.get("region")
    country_raw = contact.get("country") or data.get("country")
    country = normalize_country(str(country_raw)) if country_raw else None

    if any([city, region, country]):
        rec.location = SourceField(
            value={"city": city, "region": region, "country": country},
            method="direct_map",
            source=SOURCE_NAME,
        )

    # Links
    links: dict[str, Any] = {"linkedin": None, "github": None, "portfolio": None, "other": []}
    for key in ("linkedin", "linkedin_url"):
        if v := data.get(key) or contact.get(key):
            links["linkedin"] = str(v)
    for key in ("github", "github_url"):
        if v := data.get(key) or contact.get(key):
            links["github"] = str(v)
    if any([links["linkedin"], links["github"], links["portfolio"]]):
        rec.links = SourceField(value=links, method="direct_map", source=SOURCE_NAME)

    # ── headline / summary ────────────────────────────────────────────────────
    for key in ("headline", "summary", "bio", "about", "overview"):
        if v := data.get(key):
            rec.headline = SourceField(
                value=str(v).strip(), method="direct_map", source=SOURCE_NAME
            )
            break

    # ── skills ────────────────────────────────────────────────────────────────
    # ATS uses "competencies", "skills", "tags" etc.
    raw_skills: list[str] = []
    for key in ("skills", "competencies", "tags", "technologies"):
        val = data.get(key)
        if isinstance(val, list):
            raw_skills.extend(str(s) for s in val)
        elif isinstance(val, str):
            raw_skills.extend(re.split(r"[,;|]", val))

    seen_skills: set[str] = set()
    for raw_skill in raw_skills:
        canonical = normalize_skill(raw_skill.strip())
        if canonical and canonical not in seen_skills:
            seen_skills.add(canonical)
            rec.skills.append(SourceField(
                value=canonical, method="direct_map", source=SOURCE_NAME
            ))

    # ── work history / experience ─────────────────────────────────────────────
    work_history = data.get("work_history") or data.get("experience") or data.get("employment") or []
    for job in (work_history if isinstance(work_history, list) else []):
        exp = {
            "company": job.get("company_name") or job.get("company") or job.get("employer"),
            "title": job.get("job_title") or job.get("title") or job.get("position"),
            "start": normalize_date(str(job.get("start_date", "") or "")),
            "end": normalize_date(str(job.get("end_date", "") or "")) or (
                "Present" if job.get("current") else None
            ),
            "summary": job.get("description") or job.get("summary"),
        }
        if exp["company"] or exp["title"]:
            rec.experience.append(SourceField(
                value=exp, method="direct_map", source=SOURCE_NAME
            ))

    # ── education ─────────────────────────────────────────────────────────────
    education = data.get("education") or data.get("academics") or []
    for edu in (education if isinstance(education, list) else []):
        end_year = edu.get("end_year") or edu.get("graduation_year")
        if isinstance(end_year, str) and end_year.isdigit():
            end_year = int(end_year)
        ed = {
            "institution": edu.get("institution") or edu.get("school") or edu.get("university"),
            "degree": edu.get("degree") or edu.get("degree_type"),
            "field": edu.get("field") or edu.get("major") or edu.get("field_of_study"),
            "end_year": end_year,
        }
        if ed["institution"] or ed["degree"]:
            rec.education.append(SourceField(
                value=ed, method="direct_map", source=SOURCE_NAME
            ))

    return rec


# ── Helpers ───────────────────────────────────────────────────────────────────

def _collect_emails(data: dict, contact: dict) -> list[str]:
    EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
    found = []
    for key in ("email", "email_address", "primary_email", "emails"):
        val = data.get(key) or contact.get(key)
        if isinstance(val, str):
            found.extend(EMAIL_RE.findall(val))
        elif isinstance(val, list):
            for v in val:
                found.extend(EMAIL_RE.findall(str(v)))
    return list(dict.fromkeys(found))  # dedupe, preserve order


def _collect_values(data: dict, contact: dict, keys: tuple) -> list[str]:
    found = []
    for key in keys:
        val = data.get(key) or contact.get(key)
        if val:
            found.append(str(val))
    return found
