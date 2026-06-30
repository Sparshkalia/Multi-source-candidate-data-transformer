"""
Recruiter free-text notes extractor (.txt unstructured source).
Uses regex heuristics + keyword scanning to extract structured fields.
"""
from __future__ import annotations
import re
from typing import Optional

from pipeline.schema import SourceRecord, SourceField
from pipeline.normalizer import (
    normalize_phone, normalize_skill, extract_skills_from_text
)


SOURCE_NAME = "Recruiter Notes"
SOURCE_WEIGHT = 0.5

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?1[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}(?!\d)"
)
LINKEDIN_RE = re.compile(r"https?://(?:www\.)?linkedin\.com/in/[\w\-/]+", re.IGNORECASE)
GITHUB_RE = re.compile(r"https?://(?:www\.)?github\.com/[\w\-]+(?:/[\w\-]+)?", re.IGNORECASE)
URL_RE = re.compile(r"https?://[^\s,>\"']+", re.IGNORECASE)


def extract_recruiter_notes(text: str) -> SourceRecord:
    """
    Parse free-text recruiter notes into a SourceRecord.
    """
    rec = SourceRecord(
        source_name=SOURCE_NAME,
        source_type="unstructured",
        weight=SOURCE_WEIGHT,
    )

    lines = [l.strip() for l in text.splitlines()]
    non_empty = [l for l in lines if l]

    # ── full_name heuristic ───────────────────────────────────────────────────
    # First non-empty line that looks like a name (2–4 words, title case, no digits)
    for line in non_empty[:5]:
        if _looks_like_name(line):
            rec.full_name = SourceField(
                value=line, method="heuristic_first_line", source=SOURCE_NAME
            )
            break

    # ── emails ────────────────────────────────────────────────────────────────
    seen_emails: set[str] = set()
    for email in EMAIL_RE.findall(text):
        email_lower = email.lower()
        if email_lower not in seen_emails:
            seen_emails.add(email_lower)
            rec.emails.append(SourceField(
                value=email_lower, method="regex_match", source=SOURCE_NAME
            ))

    # ── phones ────────────────────────────────────────────────────────────────
    seen_phones: set[str] = set()
    for phone_raw in PHONE_RE.findall(text):
        normalized = normalize_phone(phone_raw)
        if normalized and normalized not in seen_phones:
            seen_phones.add(normalized)
            rec.phones.append(SourceField(
                value=normalized, method="regex_match+E164", source=SOURCE_NAME
            ))

    # ── links ─────────────────────────────────────────────────────────────────
    linkedin_urls = LINKEDIN_RE.findall(text)
    github_urls = GITHUB_RE.findall(text)
    all_urls = URL_RE.findall(text)
    other_urls = [u for u in all_urls if u not in linkedin_urls and u not in github_urls]

    if linkedin_urls or github_urls or other_urls:
        rec.links = SourceField(
            value={
                "linkedin": linkedin_urls[0] if linkedin_urls else None,
                "github": github_urls[0] if github_urls else None,
                "portfolio": None,
                "other": other_urls[:5],
            },
            method="regex_match",
            source=SOURCE_NAME,
        )

    # ── location ──────────────────────────────────────────────────────────────
    loc = _extract_location(text)
    if loc:
        rec.location = SourceField(
            value=loc, method="heuristic_pattern", source=SOURCE_NAME
        )

    # ── skills — keyword scan ─────────────────────────────────────────────────
    canonical_skills = extract_skills_from_text(text)
    seen_skills: set[str] = set()
    for skill in canonical_skills:
        if skill not in seen_skills:
            seen_skills.add(skill)
            rec.skills.append(SourceField(
                value=skill, method="keyword_extraction", source=SOURCE_NAME
            ))

    # ── headline heuristic ────────────────────────────────────────────────────
    headline = _extract_headline(non_empty)
    if headline:
        rec.headline = SourceField(
            value=headline, method="heuristic_pattern", source=SOURCE_NAME
        )

    return rec


# ── Helpers ───────────────────────────────────────────────────────────────────

def _looks_like_name(text: str) -> bool:
    """Heuristic: a name has 2-4 words, all title-case-ish, no digits."""
    if re.search(r"\d", text):
        return False
    if "@" in text or "http" in text.lower():
        return False
    words = text.split()
    if not (2 <= len(words) <= 4):
        return False
    # At least 2 words should be capitalized
    capitalized = sum(1 for w in words if w and w[0].isupper())
    return capitalized >= 2


def _extract_location(text: str) -> Optional[dict]:
    """Try to extract a location from text."""
    # Look for "City, State" or "City, Country" patterns
    pattern = re.compile(r"\b([A-Z][a-z]+(?:\s[A-Z][a-z]+)*),\s*([A-Z][a-z]+(?:\s[A-Z][a-z]+)*)\b")
    m = pattern.search(text)
    if m:
        return {"city": m.group(1), "region": None, "country": None}

    # Look for area patterns like "Greater Delhi Area"
    area_pattern = re.compile(r"(?:Greater\s+)?([A-Z][a-z]+(?:\s[A-Z][a-z]+)*)\s+Area", re.IGNORECASE)
    m2 = area_pattern.search(text)
    if m2:
        return {"city": m2.group(1), "region": None, "country": None}

    return None


def _extract_headline(lines: list[str]) -> Optional[str]:
    """Look for a headline-like line (job title, company mention)."""
    headline_patterns = [
        r"\b(?:intern|engineer|developer|manager|analyst|designer|scientist|lead|senior|junior)\b",
        r"@[A-Za-z]",  # "intern @Indigo"
    ]
    for line in lines[:10]:
        for pattern in headline_patterns:
            if re.search(pattern, line, re.IGNORECASE):
                # Don't use very short or very long lines
                if 5 < len(line) < 200:
                    return line
    return None
