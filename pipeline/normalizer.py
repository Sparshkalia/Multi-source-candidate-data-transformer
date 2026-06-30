"""
Normalizer — turns raw extracted strings into canonical formats.

Canonical formats:
  Phones  → E.164  (+14158938472)
  Dates   → YYYY-MM
  Skills  → lowercase canonical name
  Country → ISO-3166 alpha-2
"""
from __future__ import annotations
import re
from typing import Optional
from datetime import date
try:
    import phonenumbers
    from phonenumbers import PhoneNumberFormat
    HAS_PHONENUMBERS = True
except ImportError:
    HAS_PHONENUMBERS = False


# ── Phone normalization ──────────────────────────────────────────────────────

def normalize_phone(raw: str, default_region: str = "US") -> Optional[str]:
    """
    Convert any phone string to E.164 format.
    Returns None if unparseable (never crashes).
    """
    if not raw or not raw.strip():
        return None
    raw = raw.strip()
    if not HAS_PHONENUMBERS:
        # Fallback: strip non-digits and prefix +1 if 10 digits
        digits = re.sub(r"\D", "", raw)
        if len(digits) == 10:
            return f"+1{digits}"
        elif len(digits) == 11 and digits.startswith("1"):
            return f"+{digits}"
        return None
    try:
        parsed = phonenumbers.parse(raw, default_region)
        if phonenumbers.is_valid_number(parsed):
            return phonenumbers.format_number(parsed, PhoneNumberFormat.E164)
        return None
    except Exception:
        return None


# ── Date normalization ───────────────────────────────────────────────────────

def _parse_month_year(m: re.Match) -> Optional[str]:
    months = {
        "january": "01", "february": "02", "march": "03", "april": "04",
        "may": "05", "june": "06", "july": "07", "august": "08",
        "september": "09", "october": "10", "november": "11", "december": "12",
        "jan": "01", "feb": "02", "mar": "03", "apr": "04",
        "jun": "06", "jul": "07", "aug": "08",
        "sep": "09", "oct": "10", "nov": "11", "dec": "12",
    }
    month = months.get(m.group(1).lower())
    if month:
        return f"{m.group(2)}-{month}"
    return None


_DATE_PATTERNS = [
    (r"(\d{4})-(\d{2})-(\d{2})", lambda m: f"{m.group(1)}-{m.group(2)}"),
    (r"(\d{4})-(\d{2})", lambda m: f"{m.group(1)}-{m.group(2)}"),
    (r"(\w+)\s+(\d{4})", _parse_month_year),
    (r"(\d{4})", lambda m: f"{m.group(1)}-01"),
]


def normalize_date(raw: str) -> Optional[str]:
    """
    Normalize any date-like string to YYYY-MM.
    Returns None if unparseable.
    """
    if not raw:
        return None
    raw = raw.strip()
    if raw.lower() in ("present", "current", "now", "ongoing"):
        return "Present"
    for pattern, formatter in _DATE_PATTERNS:
        m = re.match(pattern, raw, re.IGNORECASE)
        if m:
            try:
                result = formatter(m)
                return result
            except Exception:
                continue
    return None


# ── Skill normalization ──────────────────────────────────────────────────────

# Canonical skill dictionary — maps aliases to the canonical name
SKILL_ALIASES: dict[str, str] = {
    # JavaScript ecosystem
    "js": "javascript",
    "javascript": "javascript",
    "node.js": "node",
    "nodejs": "node",
    "node js": "node",
    "react": "react",
    "react.js": "react",
    "reactjs": "react",
    "next.js": "next",
    "nextjs": "next",
    "typescript": "typescript",
    "ts": "typescript",
    "vue.js": "vue",
    "vuejs": "vue",
    "angular": "angular",
    "express.js": "express",
    "expressjs": "express",
    # Python
    "python": "python",
    "py": "python",
    "django": "django",
    "flask": "flask",
    "fastapi": "fastapi",
    "pandas": "pandas",
    "numpy": "numpy",
    "scikit-learn": "scikit-learn",
    "sklearn": "scikit-learn",
    "pytorch": "pytorch",
    "tensorflow": "tensorflow",
    # Java / JVM
    "java": "java",
    "spring": "spring-boot",
    "springboot": "spring-boot",
    "spring boot": "spring-boot",
    "kotlin": "kotlin",
    "scala": "scala",
    # Systems
    "c++": "c++",
    "cpp": "c++",
    "c": "c",
    "rust": "rust",
    "go": "go",
    "golang": "go",
    # Cloud & DevOps
    "aws": "aws",
    "amazon web services": "aws",
    "azure": "azure",
    "gcp": "gcp",
    "google cloud": "gcp",
    "docker": "docker",
    "kubernetes": "kubernetes",
    "k8s": "kubernetes",
    "terraform": "terraform",
    "ci/cd": "ci-cd",
    "cicd": "ci-cd",
    # Databases
    "sql": "sql",
    "mysql": "mysql",
    "postgresql": "postgresql",
    "postgres": "postgresql",
    "mongodb": "mongodb",
    "mongo": "mongodb",
    "redis": "redis",
    "elasticsearch": "elasticsearch",
    # ML / AI
    "machine learning": "machine-learning",
    "ml": "machine-learning",
    "deep learning": "deep-learning",
    "dl": "deep-learning",
    "nlp": "nlp",
    "natural language processing": "nlp",
    "computer vision": "computer-vision",
    "llm": "llm",
    "generative ai": "generative-ai",
    # Other
    "git": "git",
    "linux": "linux",
    "graphql": "graphql",
    "rest": "rest-api",
    "rest api": "rest-api",
    "restful": "rest-api",
    "microservices": "microservices",
    "agile": "agile",
    "scrum": "scrum",
}

# Skills known to appear in text — for keyword extraction
SKILL_KEYWORDS = set(SKILL_ALIASES.keys())


def normalize_skill(raw: str) -> Optional[str]:
    """Map a raw skill string to its canonical lowercase name."""
    if not raw:
        return None
    cleaned = raw.strip().lower()
    return SKILL_ALIASES.get(cleaned, cleaned if cleaned else None)


def extract_skills_from_text(text: str) -> list[str]:
    """
    Keyword-scan free text for known skills.
    Returns list of canonical skill names.
    """
    found = set()
    text_lower = text.lower()
    # Sort by length descending so "spring boot" matches before "spring"
    for alias in sorted(SKILL_KEYWORDS, key=len, reverse=True):
        # Build a safe regex — escape the alias, then apply word boundaries
        escaped = re.escape(alias)
        # Match whole-word occurrences (word boundaries accounting for . # + chars)
        pattern = r"(?:^|[\s,;|()\-/])" + escaped + r"(?:$|[\s,;|.()\-/])"
        if re.search(pattern, text_lower):
            canonical = SKILL_ALIASES[alias]
            found.add(canonical)
    return sorted(found)


# ── Location normalization ────────────────────────────────────────────────────

COUNTRY_CODES: dict[str, str] = {
    "united states": "US", "usa": "US", "us": "US", "america": "US",
    "india": "IN", "united kingdom": "GB", "uk": "GB", "canada": "CA",
    "australia": "AU", "germany": "DE", "france": "FR", "singapore": "SG",
    "japan": "JP", "china": "CN", "brazil": "BR", "netherlands": "NL",
    "sweden": "SE", "norway": "NO", "denmark": "DK", "finland": "FI",
    "ireland": "IE", "new zealand": "NZ", "israel": "IL", "uae": "AE",
}


def normalize_country(raw: str) -> Optional[str]:
    """Return ISO-3166 alpha-2 code or None."""
    if not raw:
        return None
    lookup = raw.strip().lower()
    # Already a 2-letter code
    if re.match(r"^[a-z]{2}$", lookup):
        return lookup.upper()
    return COUNTRY_CODES.get(lookup)


# ── Years of experience ──────────────────────────────────────────────────────

def compute_years_experience(experience_list: list[dict]) -> Optional[float]:
    """
    Compute total years of experience from a list of
    { start: YYYY-MM, end: YYYY-MM | "Present" } dicts.
    Handles overlapping date ranges by merging intervals.
    """
    intervals = []
    today = date.today()
    for exp in experience_list:
        start_raw = exp.get("start")
        end_raw = exp.get("end")
        if not start_raw:
            continue
        try:
            start = _ym_to_date(start_raw)
            if not start:
                continue
            if end_raw and str(end_raw).lower() in ("present", "current", "now"):
                end = today
            elif not end_raw:
                # If end date is completely missing, do not assume Present.
                # Assume 0 duration to prevent inflating years of experience.
                end = start
            else:
                end = _ym_to_date(end_raw) or start
            if start <= end:
                intervals.append((start, end))
        except Exception:
            continue

    if not intervals:
        return None

    # Merge overlapping intervals
    intervals.sort()
    merged = [intervals[0]]
    for start, end in intervals[1:]:
        if start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))

    total_days = sum((end - start).days for start, end in merged)
    years = round(total_days / 365.25, 1)
    return years if years > 0 else None


def _ym_to_date(ym: str) -> Optional[date]:
    """Parse YYYY-MM to a date object."""
    if not ym or ym == "Present":
        return None
    try:
        parts = str(ym).split("-")
        year = int(parts[0])
        month = int(parts[1]) if len(parts) > 1 else 1
        return date(year, month, 1)
    except Exception:
        return None
