"""
PDF / DOCX Resume extractor.
Uses pdfplumber for section-aware structured extraction.
Falls back to recruiter_notes heuristics for unrecognized layouts.
"""
from __future__ import annotations
import re
from pathlib import Path
from typing import Optional

from pipeline.schema import SourceRecord, SourceField
from pipeline.normalizer import (
    normalize_phone, normalize_skill, normalize_date, extract_skills_from_text
)
from pipeline.extractors.recruiter_notes import extract_recruiter_notes

SOURCE_NAME = "PDF Resume"
SOURCE_WEIGHT = 0.6

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?1[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}(?!\d)"
)
LINKEDIN_RE = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w\-/]+", re.IGNORECASE)
GITHUB_RE = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[\w\-]+", re.IGNORECASE)

# Section header patterns
SECTION_HEADERS = {
    "experience": re.compile(
        r"^(work\s+experience|experience|employment|professional\s+experience|career\s+history)\s*$",
        re.IGNORECASE
    ),
    "education": re.compile(
        r"^(education|academic|academics|qualifications|educational\s+background)\s*$",
        re.IGNORECASE
    ),
    "skills": re.compile(
        r"^(skills|technical\s+skills|core\s+competencies|technologies|competencies|expertise)\s*$",
        re.IGNORECASE
    ),
    "summary": re.compile(
        r"^(summary|profile|about|objective|professional\s+summary|overview)\s*$",
        re.IGNORECASE
    ),
}


def extract_resume_pdf(file_path: str) -> SourceRecord:
    """
    Extract structured data from a PDF or DOCX resume.
    """
    path = Path(file_path)
    suffix = path.suffix.lower()

    try:
        if suffix == ".pdf":
            text = _extract_pdf_text(file_path)
        elif suffix in (".docx", ".doc"):
            text = _extract_docx_text(file_path)
        else:
            raise ValueError(f"Unsupported resume format: {suffix}")
    except Exception as e:
        raise RuntimeError(f"Failed to read resume file: {e}")

    if not text or not text.strip():
        raise RuntimeError("Resume appears to be empty or unreadable.")

    return _parse_resume_text(text)


def _extract_pdf_text(file_path: str) -> str:
    """Extract text from PDF preserving line structure."""
    try:
        import pdfplumber
        pages = []
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text(x_tolerance=2, y_tolerance=2)
                if page_text:
                    pages.append(page_text)
        return "\n".join(pages)
    except ImportError:
        # Fallback to pdf2txt via subprocess
        import subprocess
        result = subprocess.run(
            ["python", "-m", "pdfminer.high_level", file_path],
            capture_output=True, text=True, timeout=30
        )
        return result.stdout


def _extract_docx_text(file_path: str) -> str:
    """Extract text from a DOCX file."""
    import docx
    doc = docx.Document(file_path)
    return "\n".join(para.text for para in doc.paragraphs)


def _parse_resume_text(text: str) -> SourceRecord:
    """
    Parse the raw resume text into a SourceRecord.
    Uses section-header detection, then falls back to heuristics.
    """
    rec = SourceRecord(
        source_name=SOURCE_NAME,
        source_type="unstructured",
        weight=SOURCE_WEIGHT,
    )

    lines = [l.rstrip() for l in text.splitlines()]
    non_empty = [l for l in lines if l.strip()]

    # ── Name: typically the very first line ─────────────────────────────────
    for line in non_empty[:3]:
        stripped = line.strip()
        if _looks_like_name(stripped):
            rec.full_name = SourceField(
                value=stripped, method="heuristic_first_line", source=SOURCE_NAME
            )
            break

    # ── Emails ────────────────────────────────────────────────────────────────
    seen_emails: set[str] = set()
    for email in EMAIL_RE.findall(text):
        e = email.lower()
        if e not in seen_emails:
            seen_emails.add(e)
            rec.emails.append(SourceField(
                value=e, method="regex_match", source=SOURCE_NAME
            ))

    # ── Phones ────────────────────────────────────────────────────────────────
    seen_phones: set[str] = set()
    for phone_raw in PHONE_RE.findall(text):
        normalized = normalize_phone(phone_raw)
        if normalized and normalized not in seen_phones:
            seen_phones.add(normalized)
            rec.phones.append(SourceField(
                value=normalized, method="regex_match+E164", source=SOURCE_NAME
            ))

    # ── Links ─────────────────────────────────────────────────────────────────
    linkedin_urls = LINKEDIN_RE.findall(text)
    github_urls = GITHUB_RE.findall(text)
    if linkedin_urls or github_urls:
        rec.links = SourceField(
            value={
                "linkedin": linkedin_urls[0] if linkedin_urls else None,
                "github": github_urls[0] if github_urls else None,
                "portfolio": None,
                "other": [],
            },
            method="regex_match",
            source=SOURCE_NAME,
        )

    # ── Section detection ─────────────────────────────────────────────────────
    sections = _detect_sections(lines)

    # ── Skills ────────────────────────────────────────────────────────────────
    skills_text = sections.get("skills", "") or text
    canonical_skills = extract_skills_from_text(skills_text)
    seen_skills: set[str] = set()
    for skill in canonical_skills:
        if skill not in seen_skills:
            seen_skills.add(skill)
            rec.skills.append(SourceField(
                value=skill, method="keyword_extraction", source=SOURCE_NAME
            ))

    # ── Summary / headline ────────────────────────────────────────────────────
    if summary_text := sections.get("summary", ""):
        first_sentence = summary_text.strip().split("\n")[0].strip()
        if first_sentence:
            rec.headline = SourceField(
                value=first_sentence[:300],
                method="section_extraction",
                source=SOURCE_NAME,
            )

    # ── Experience ────────────────────────────────────────────────────────────
    if exp_text := sections.get("experience", ""):
        experiences = _parse_experience_section(exp_text)
        for exp in experiences:
            rec.experience.append(SourceField(
                value=exp, method="section_extraction", source=SOURCE_NAME
            ))

    # ── Education ─────────────────────────────────────────────────────────────
    if edu_text := sections.get("education", ""):
        educations = _parse_education_section(edu_text)
        for edu in educations:
            rec.education.append(SourceField(
                value=edu, method="section_extraction", source=SOURCE_NAME
            ))

    return rec


def _detect_sections(lines: list[str]) -> dict[str, str]:
    """Detect section boundaries in the resume and collect text per section."""
    sections: dict[str, list[str]] = {}
    current_section: Optional[str] = None

    for line in lines:
        stripped = line.strip()
        matched_section = None
        for section_name, pattern in SECTION_HEADERS.items():
            if pattern.match(stripped):
                matched_section = section_name
                break

        if matched_section:
            current_section = matched_section
            sections[current_section] = []
        elif current_section and stripped:
            sections[current_section].append(stripped)

    return {k: "\n".join(v) for k, v in sections.items()}


def _parse_experience_section(text: str) -> list[dict]:
    """
    Parse experience section text into structured jobs.
    Looks for date patterns to identify job boundaries.
    """
    experiences = []
    # Split on date-like lines
    DATE_RE = re.compile(
        r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|\d{4})[\w\s,\-–]+(?:present|current|\d{4})",
        re.IGNORECASE
    )

    # Try to find company/title pairs followed by date ranges
    job_pattern = re.compile(
        r"^([A-Z][^\n]{2,60})\n([A-Z][^\n]{2,80})\n"
        r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|\d{4})[^\n]*)",
        re.IGNORECASE | re.MULTILINE
    )

    seen = set()
    for m in job_pattern.finditer(text):
        company = m.group(1).strip()
        title = m.group(2).strip()
        date_str = m.group(3).strip()
        key = f"{company}|{title}"
        if key in seen:
            continue
        seen.add(key)
        date_range = _parse_date_range(date_str)
        experiences.append({
            "company": company,
            "title": title,
            "start": date_range[0],
            "end": date_range[1],
            "summary": None,
        })

    if not experiences:
        # Fallback: just grab the first few lines as a single experience block
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        if len(lines) >= 2:
            date_range = _parse_date_range(lines[2] if len(lines) > 2 else "")
            experiences.append({
                "company": lines[0] if len(lines) > 0 else None,
                "title": lines[1] if len(lines) > 1 else None,
                "start": date_range[0],
                "end": date_range[1],
                "summary": " ".join(lines[3:])[:300] if len(lines) > 3 else None,
            })

    return experiences


def _parse_education_section(text: str) -> list[dict]:
    """Parse education section into structured degrees."""
    educations = []
    lines = [l.strip() for l in text.splitlines() if l.strip()]

    DEGREE_RE = re.compile(
        r"\b(b\.?tech|b\.?e\.?|m\.?tech|m\.?s\.?|m\.?b\.?a|ph\.?d|bachelor|master|doctorate|b\.?sc|m\.?sc)\b",
        re.IGNORECASE
    )
    YEAR_RE = re.compile(r"\b(20\d\d|19\d\d)\b")

    i = 0
    while i < len(lines):
        line = lines[i]
        edu: dict = {"institution": None, "degree": None, "field": None, "end_year": None}

        # Check if this line has a degree keyword
        if DEGREE_RE.search(line):
            edu["degree"] = line
            if i + 1 < len(lines):
                edu["institution"] = lines[i + 1]
                i += 1
        elif i + 1 < len(lines) and DEGREE_RE.search(lines[i + 1]):
            edu["institution"] = line
            edu["degree"] = lines[i + 1]
            i += 1
        else:
            edu["institution"] = line

        # Look for a year in this block
        for check_line in lines[max(0, i-1):i+3]:
            year_match = YEAR_RE.search(check_line)
            if year_match:
                edu["end_year"] = int(year_match.group(1))
                break

        if edu["institution"] or edu["degree"]:
            educations.append(edu)

        i += 1

    return educations[:5]  # Cap at 5 education entries


def _parse_date_range(text: str) -> tuple[Optional[str], Optional[str]]:
    """Parse a date range string like 'Jan 2020 - Present' into (start, end)."""
    # Try ISO date ranges
    RANGE_RE = re.compile(
        r"(\d{4}[-/]\d{2}|\w+\s+\d{4}|present|current)"
        r"\s*[-–—to]+\s*"
        r"(\d{4}[-/]\d{2}|\w+\s+\d{4}|present|current)",
        re.IGNORECASE
    )
    m = RANGE_RE.search(text)
    if m:
        start = normalize_date(m.group(1))
        end = normalize_date(m.group(2))
        return start, end

    # Single year
    year_m = re.search(r"\b(20\d\d|19\d\d)\b", text)
    if year_m:
        return f"{year_m.group(1)}-01", None

    return None, None


def _looks_like_name(text: str) -> bool:
    """Heuristic: 2-4 words, mostly capitalized, no digits/URLs."""
    if not text or re.search(r"[\d@]", text) or "http" in text.lower():
        return False
    # Reject lines that look like headers or section titles
    if text.isupper() and len(text) > 20:
        return False
    words = text.split()
    return 2 <= len(words) <= 4 and sum(1 for w in words if w and w[0].isupper()) >= 2
