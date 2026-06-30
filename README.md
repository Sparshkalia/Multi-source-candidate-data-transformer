# Eightfold Candidate Profile Transformer v2

**Multi-source candidate data ingestion, deterministic conflict resolution, and canonical normalization — powered by Python.**

---

## The Problem

Eightfold ingests candidate data from many places at once. This tool turns messy, conflicting, multi-format inputs into one clean canonical profile per candidate — with full provenance tracking for every field.

---

## Architecture: 7-Stage Pipeline

```mermaid
graph TD
    subgraph "Data Sources"
        ATS[ATS JSON]
        CSV[Recruiter CSV]
        PDF[PDF Resumes]
        TXT[Recruiter Notes]
        API[GitHub API]
    end

    subgraph "1. Ingest & Dispatch"
        Router{File Router}
        ATS --> Router
        CSV --> Router
        PDF --> Router
        TXT --> Router
        API --> Router
    end

    subgraph "2. Extract & Parse"
        E_JSON[JSON Extractor]
        E_CSV[CSV Extractor]
        E_PDF[PDFplumber Extractor]
        E_TXT[NLP Regex Extractor]
        E_API[GitHub API Extractor]
    end
    
    Router --> E_JSON
    Router --> E_CSV
    Router --> E_PDF
    Router --> E_TXT
    Router --> E_API

    subgraph "3. Normalize"
        Norm[Normalizer Engine]
        Norm_Phone[E.164 Phones]
        Norm_Date[YYYY-MM Dates]
        Norm_Skill[Canonical Skills]
        Norm_Loc[ISO-3166 Countries]
    end
    
    E_JSON --> Norm
    E_CSV --> Norm
    E_PDF --> Norm
    E_TXT --> Norm
    E_API --> Norm
    Norm --> Norm_Phone & Norm_Date & Norm_Skill & Norm_Loc

    subgraph "4 & 5. Merge & Confidence"
        Merger{Deterministic Merger}
        Conflict[Weight-Based Resolution]
        Union[Array Union Merge]
        Prov[Provenance Tracking]
        Conf[Confidence Scoring]
    end

    Norm_Phone & Norm_Date & Norm_Skill & Norm_Loc --> Merger
    Merger --> Conflict & Union & Prov & Conf

    subgraph "6 & 7. Project & Validate"
        Projector[JSON Config Projector]
        Validator[Pydantic V2 Validation]
        Output((Final JSON))
    end

    Conflict & Union & Prov & Conf --> Projector
    Projector --> Validator
    Validator --> Output
```

| Stage | Description |
|---|---|
| **Ingest** | Dispatch by file type; detect structured vs. unstructured |
| **Parse** | Extract fields from each source into `SourceRecord` objects |
| **Normalize** | E.164 phones, YYYY-MM dates, ISO-3166 countries, canonical skill names |
| **Merge** | Weight-based conflict resolution; union-merge for arrays |
| **Confidence** | Compute `overall_confidence` from source weights + field coverage |
| **Project** | Config-driven output shaping (rename, remap, normalize, omit) |
| **Validate** | Pydantic v2 validation at canonical and projected stages |

---

## Sources Supported

| Source | Type | Format |
|---|---|---|
| ATS JSON blob | Structured | `.json` |
| Recruiter CSV export | Structured | `.csv` |
| PDF / DOCX Resume | Unstructured | `.pdf`, `.docx` |
| Recruiter notes | Unstructured | `.txt` |
| **GitHub Profile API** | Unstructured | URL or username |

---

## Canonical Output Schema

All 13 fields are covered:

| Field | Type | Notes |
|---|---|---|
| `candidate_id` | string | From ATS or generated |
| `full_name` | string | |
| `emails` | string[] | All unique emails from all sources |
| `phones` | string[] | **E.164 format** |
| `location` | `{city, region, country}` | **ISO-3166 alpha-2** country |
| `links` | `{linkedin, github, portfolio, other[]}` | |
| `headline` | string\|null | |
| `years_experience` | number\|null | Computed from experience dates |
| `skills` | `{name, confidence, sources[]}` | Canonical skill names |
| `experience` | `{company, title, start, end, summary}` | Dates as **YYYY-MM** |
| `education` | `{institution, degree, field, end_year}` | |
| `provenance` | `{field, source, method}[]` | Every field is traceable |
| `overall_confidence` | number | 0.0 – 1.0 |

### Example Output JSON Schema

```json
{
  "candidate_id": "gen_1782840120266",
  "full_name": "Sparsh Kalia",
  "emails": ["sparsh.kalia.ug23@nsut.ac.in"],
  "phones": ["+14155551234"],
  "location": {
    "city": "Dwarka",
    "region": null,
    "country": "IN"
  },
  "links": {
    "linkedin": null,
    "github": "https://github.com/Sparshkalia",
    "portfolio": null,
    "other": []
  },
  "headline": "B.Tech Mathematics & Computing @ NSUT",
  "years_experience": 0.5,
  "skills": [
    {
      "name": "python",
      "confidence": 0.81,
      "sources": ["GitHub API", "PDF Resume"]
    }
  ],
  "experience": [
    {
      "company": "LogiXjunction",
      "title": "Backend Developer Intern",
      "start": "2025-07",
      "end": "2025-12",
      "summary": "Selected for backend role..."
    }
  ],
  "education": [
    {
      "institution": "Netaji Subhas University of Technology (NSUT)",
      "degree": "B.Tech",
      "field": null,
      "end_year": 2027
    }
  ],
  "provenance": [
    {
      "field": "full_name",
      "source": "PDF Resume",
      "method": "heuristic_first_line"
    }
  ],
  "overall_confidence": 0.789
}
```

---

## Quick Start

### 1. Install

```bash
pip install -r requirements.txt
```

### 2. CLI Usage

```bash
# Basic multi-source merge
python cli.py -i sample_data/ats.json sample_data/recruiter.csv

# With PDF resume and recruiter notes
python cli.py -i sample_data/ats.json sample_data/recruiter.csv sample_data/notes.txt "resume.pdf"

# With GitHub profile
python cli.py -i sample_data/ats.json --github torvalds

# With custom projection config
python cli.py -i sample_data/ats.json sample_data/recruiter.csv -c sample_data/custom_config.json

# Save output to file
python cli.py -i sample_data/ats.json -o output.json
```

### 3. Web UI

```bash
uvicorn server:app --reload --port 3000
```
Then open **http://localhost:3000**

The UI provides:
- **Drag & drop** file upload for all supported formats
- **GitHub URL/username** input field
- **Visual Profile Card** with experience timeline and education
- **Hover Provenance Tooltips** — hover any field to see exactly which source it came from
- **Pipeline Trace** tab — full provenance audit trail in a table
- **JSON** tab — raw output with copy button
- **Interactive Swagger Docs** at http://localhost:3000/docs

### 4. Run Tests

```bash
pytest tests/ -v
```
**41 tests** covering normalizers, all 4 extractors, the merger, and end-to-end pipeline with gold profile comparison.

---

## Conflict Resolution Policy

| Priority | Source | Weight |
|---|---|---|
| 1 | ATS JSON | `1.00` |
| 2 | Recruiter CSV | `0.90` |
| 3 | GitHub API | `0.75` |
| 4 | PDF/DOCX Resume | `0.60` |
| 5 | Recruiter Notes | `0.50` |

- **Scalar fields** (name, headline, location): highest-weight source wins
- **Array fields** (emails, phones, skills, experience, education): union-merged, fully deduplicated
- **Skills**: confidence boosted when multiple sources confirm the same skill

---

## Custom Config Example

```json
{
  "fields": [
    { "path": "full_name", "type": "string", "required": true },
    { "path": "primary_email", "from": "emails[0]", "type": "string", "required": true },
    { "path": "phone", "from": "phones[0]", "type": "string", "normalize": "E164" },
    { "path": "skills", "from": "skills[].name", "type": "string[]", "normalize": "canonical" }
  ],
  "include_confidence": true,
  "include_provenance": true,
  "on_missing": "null"
}
```

---

## Edge Cases Handled

| Case | Behavior |
|---|---|
| Missing required field | `null` (or `error` / `omit` per config) |
| Malformed JSON input | Graceful error, other sources continue |
| Unreadable PDF | Error message, no crash |
| Duplicate emails/phones | Deduplicated in order of source priority |
| Conflicting names | Highest-weight source wins; all provenance recorded |
| GitHub API rate limit | Warning + continues with remaining sources |
| Unknown file extension | Warning logged, file skipped |
| Overlapping experience dates | Handled correctly in `years_experience` calculation |

---

## Project Structure

```
├── pipeline/
│   ├── schema.py          # Pydantic v2 models (CanonicalProfile, SourceRecord)
│   ├── normalizer.py      # Phone, date, skill, country normalization
│   ├── merger.py          # Multi-source conflict resolution engine
│   ├── projector.py       # Config-driven output projection
│   └── extractors/
│       ├── ats_json.py    # ATS JSON blob extractor
│       ├── csv_recruiter.py # CSV export extractor
│       ├── resume_pdf.py  # PDF/DOCX resume extractor (pdfplumber)
│       ├── recruiter_notes.py # Free-text notes extractor
│       └── github_api.py  # GitHub REST API extractor
├── cli.py                 # CLI entry point
├── server.py              # FastAPI server (Swagger docs at /docs)
├── public/                # Web UI (HTML/CSS/JS)
├── sample_data/           # Test input files
├── tests/
│   └── test_pipeline.py   # 41 pytest tests
└── requirements.txt
```
