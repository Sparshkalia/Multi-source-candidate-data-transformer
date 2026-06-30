"""
Recruiter CSV extractor.
Maps structured recruiter export rows to SourceRecord(s).
Each row is one candidate.
"""
from __future__ import annotations
import csv
import io
import re

from pipeline.schema import SourceRecord, SourceField
from pipeline.normalizer import normalize_phone, normalize_skill


SOURCE_NAME = "Recruiter CSV"
SOURCE_WEIGHT = 0.9


def extract_csv(raw: str) -> list[SourceRecord]:
    """
    Parse a CSV string and return one SourceRecord per candidate row.
    Gracefully handles missing columns.
    """
    reader = csv.DictReader(io.StringIO(raw.strip()))
    records = []
    for row in reader:
        row = {k.strip().lower(): v.strip() for k, v in row.items() if k}
        rec = _row_to_record(row)
        if rec:
            records.append(rec)
    return records


def _row_to_record(row: dict[str, str]) -> SourceRecord | None:
    if not any(row.values()):
        return None

    rec = SourceRecord(
        source_name=SOURCE_NAME,
        source_type="structured",
        weight=SOURCE_WEIGHT,
    )

    # candidate_id
    for key in ("candidate_id", "id", "applicant_id"):
        if val := row.get(key):
            rec.candidate_id = SourceField(value=val, method="direct_map", source=SOURCE_NAME)
            break

    # full_name
    name = (
        row.get("name") or row.get("full_name") or
        f"{row.get('first_name', '')} {row.get('last_name', '')}".strip()
    )
    if name:
        rec.full_name = SourceField(value=name, method="direct_map", source=SOURCE_NAME)

    # email
    EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
    for key in ("email", "email_address", "primary_email"):
        val = row.get(key, "")
        for email in EMAIL_RE.findall(val):
            rec.emails.append(SourceField(
                value=email.lower(), method="direct_map", source=SOURCE_NAME
            ))

    # phone
    for key in ("phone", "mobile", "telephone", "phone_number"):
        raw_phone = row.get(key, "")
        if raw_phone:
            normalized = normalize_phone(raw_phone)
            if normalized:
                rec.phones.append(SourceField(
                    value=normalized, method="direct_map+E164", source=SOURCE_NAME
                ))

    # headline = current title + company
    title = row.get("title") or row.get("job_title") or row.get("current_title")
    company = row.get("current_company") or row.get("company") or row.get("employer")
    if title or company:
        headline_parts = [p for p in [title, company] if p]
        headline = " at ".join(headline_parts) if len(headline_parts) > 1 else headline_parts[0]
        rec.headline = SourceField(
            value=headline, method="title_company_concat", source=SOURCE_NAME
        )

    # skills
    skills_raw = row.get("skills") or row.get("competencies") or row.get("technologies") or ""
    seen_skills: set[str] = set()
    for s in re.split(r"[,;|]", skills_raw):
        canonical = normalize_skill(s.strip())
        if canonical and canonical not in seen_skills:
            seen_skills.add(canonical)
            rec.skills.append(SourceField(
                value=canonical, method="direct_map", source=SOURCE_NAME
            ))

    # experience (single current role)
    if title or company:
        rec.experience.append(SourceField(
            value={
                "company": company,
                "title": title,
                "start": None,
                "end": "Present",
                "summary": None,
            },
            method="current_role_inference",
            source=SOURCE_NAME,
        ))

    # location
    city = row.get("city") or row.get("location")
    region = row.get("state") or row.get("region")
    country = row.get("country")
    if city or region or country:
        rec.location = SourceField(
            value={"city": city, "region": region, "country": country},
            method="direct_map",
            source=SOURCE_NAME,
        )

    # linkedin
    linkedin = row.get("linkedin") or row.get("linkedin_url")
    github = row.get("github") or row.get("github_url")
    if linkedin or github:
        rec.links = SourceField(
            value={"linkedin": linkedin, "github": github, "portfolio": None, "other": []},
            method="direct_map",
            source=SOURCE_NAME,
        )

    return rec
