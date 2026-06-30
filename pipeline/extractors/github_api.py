"""
GitHub API extractor.
Fetches a public GitHub profile via the REST API.
Extracts: name, bio (headline), location, links, skills (from top languages).
"""
from __future__ import annotations
import os
import re
from typing import Optional

import requests

from pipeline.schema import SourceRecord, SourceField
from pipeline.normalizer import normalize_skill, normalize_country

SOURCE_NAME = "GitHub API"
SOURCE_WEIGHT = 0.75

GITHUB_API = "https://api.github.com"

# Map GitHub language names to our canonical skill names
LANGUAGE_SKILL_MAP = {
    "JavaScript": "javascript",
    "TypeScript": "typescript",
    "Python": "python",
    "Java": "java",
    "Go": "go",
    "Rust": "rust",
    "C++": "c++",
    "C": "c",
    "C#": "c#",
    "Kotlin": "kotlin",
    "Swift": "swift",
    "Scala": "scala",
    "Ruby": "ruby",
    "PHP": "php",
    "Dart": "dart",
    "Shell": "bash",
    "Jupyter Notebook": "python",
    "HTML": None,  # Not really a skill, skip
    "CSS": None,
    "Dockerfile": "docker",
}


def extract_github_profile(github_url_or_username: str) -> SourceRecord:
    """
    Fetch a GitHub profile and return a SourceRecord.
    Accepts either a full URL (https://github.com/username) or just a username.
    """
    username = _parse_username(github_url_or_username)
    if not username:
        raise ValueError(f"Could not extract GitHub username from: {github_url_or_username!r}")

    headers = {"Accept": "application/vnd.github.v3+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"token {token}"

    # Fetch user profile
    user_resp = _api_get(f"{GITHUB_API}/users/{username}", headers)
    user_data = user_resp.json()

    if user_resp.status_code == 404:
        raise ValueError(f"GitHub user not found: {username!r}")
    if user_resp.status_code == 403:
        raise RuntimeError("GitHub API rate limit exceeded. Set GITHUB_TOKEN env variable.")
    user_resp.raise_for_status()

    rec = SourceRecord(
        source_name=SOURCE_NAME,
        source_type="unstructured",
        weight=SOURCE_WEIGHT,
    )

    # candidate_id
    rec.candidate_id = SourceField(
        value=f"github_{user_data.get('id', username)}",
        method="api_id",
        source=SOURCE_NAME,
    )

    # full_name
    if name := user_data.get("name"):
        rec.full_name = SourceField(
            value=name.strip(), method="api_direct", source=SOURCE_NAME
        )

    # emails — GitHub may expose public email
    if email := user_data.get("email"):
        rec.emails.append(SourceField(
            value=email.lower(), method="api_direct", source=SOURCE_NAME
        ))

    # headline (bio)
    if bio := user_data.get("bio"):
        rec.headline = SourceField(
            value=bio.strip(), method="api_direct", source=SOURCE_NAME
        )

    # location
    if location_raw := user_data.get("location"):
        loc = _parse_github_location(location_raw)
        rec.location = SourceField(
            value=loc, method="api_direct", source=SOURCE_NAME
        )

    # links
    profile_url = user_data.get("html_url", f"https://github.com/{username}")
    blog = user_data.get("blog") or ""
    # Normalize blog URL
    if blog and not blog.startswith("http"):
        blog = f"https://{blog}"

    rec.links = SourceField(
        value={
            "linkedin": None,
            "github": profile_url,
            "portfolio": blog or None,
            "other": [],
        },
        method="api_direct",
        source=SOURCE_NAME,
    )

    # Skills from top languages across repos
    skills = _fetch_top_languages(username, headers)
    seen_skills: set[str] = set()
    for skill in skills:
        if skill not in seen_skills:
            seen_skills.add(skill)
            rec.skills.append(SourceField(
                value=skill, method="repo_language_analysis", source=SOURCE_NAME
            ))

    return rec


def _fetch_top_languages(username: str, headers: dict) -> list[str]:
    """Fetch top N repos and aggregate languages."""
    repos_resp = _api_get(
        f"{GITHUB_API}/users/{username}/repos?per_page=30&sort=pushed",
        headers
    )
    if repos_resp.status_code != 200:
        return []

    lang_bytes: dict[str, int] = {}
    for repo in repos_resp.json():
        lang = repo.get("language")
        if lang:
            lang_bytes[lang] = lang_bytes.get(lang, 0) + (repo.get("size", 1))

    # Sort by usage bytes, map to canonical skills
    sorted_langs = sorted(lang_bytes.items(), key=lambda x: -x[1])
    skills = []
    for lang, _ in sorted_langs[:10]:
        canonical = LANGUAGE_SKILL_MAP.get(lang, normalize_skill(lang.lower()))
        if canonical:
            skills.append(canonical)

    return list(dict.fromkeys(skills))  # dedupe


def _api_get(url: str, headers: dict) -> requests.Response:
    return requests.get(url, headers=headers, timeout=10)


def _parse_username(raw: str) -> Optional[str]:
    """Extract GitHub username from a URL or return the raw string if it looks like a username."""
    raw = raw.strip()
    # Match github.com/username
    m = re.search(r"github\.com/([a-zA-Z0-9\-]+)(?:/|$)", raw)
    if m:
        return m.group(1)
    # Otherwise treat as raw username
    if re.match(r"^[a-zA-Z0-9\-]+$", raw):
        return raw
    return None


def _parse_github_location(raw: str) -> dict:
    """Try to split 'City, Country' location string."""
    parts = [p.strip() for p in raw.split(",")]
    if len(parts) >= 2:
        country = normalize_country(parts[-1]) or parts[-1]
        city = ", ".join(parts[:-1])
        return {"city": city, "region": None, "country": country}
    return {"city": raw, "region": None, "country": None}
