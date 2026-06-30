"""
Pipeline entry point — orchestrates ingestion, merging, and projection.
"""
from __future__ import annotations
import json
import os
from pathlib import Path
from typing import Optional

from pipeline.schema import SourceRecord, CanonicalProfile
from pipeline.extractors.ats_json import extract_ats_json
from pipeline.extractors.csv_recruiter import extract_csv
from pipeline.extractors.recruiter_notes import extract_recruiter_notes
from pipeline.extractors.resume_pdf import extract_resume_pdf
from pipeline.extractors.github_api import extract_github_profile
from pipeline.merger import merge_records
from pipeline.projector import project_profile


def ingest_file(file_path: str) -> list[SourceRecord]:
    """
    Ingest a single file and return list of SourceRecords.
    Dispatches by file extension.
    """
    path = Path(file_path)
    if not path.exists():
        print(f"[WARN] File not found: {file_path}")
        return []

    ext = path.suffix.lower()

    try:
        if ext == ".pdf" or ext in (".docx", ".doc"):
            return [extract_resume_pdf(file_path)]
        
        raw = path.read_text(encoding="utf-8", errors="ignore")

        if ext == ".json":
            rec = extract_ats_json(raw)
            return [rec] if rec else []
        elif ext == ".csv":
            return extract_csv(raw)
        elif ext == ".txt":
            return [extract_recruiter_notes(raw)]
        else:
            print(f"[WARN] Unsupported file extension: {ext}")
            return []
    except Exception as e:
        print(f"[ERROR] Failed to extract from {file_path}: {e}")
        return []


def run_pipeline(
    file_paths: list[str],
    github_url: Optional[str] = None,
    config: Optional[dict] = None,
) -> dict:
    """
    Full pipeline: ingest → merge → project.
    Returns the final projected output as a dict.
    """
    all_records: list[SourceRecord] = []

    for fp in file_paths:
        records = ingest_file(fp)
        all_records.extend(records)

    if github_url:
        try:
            gh_record = extract_github_profile(github_url)
            all_records.append(gh_record)
        except Exception as e:
            print(f"[WARN] GitHub extraction failed: {e}")

    if not all_records:
        raise ValueError("No valid data could be extracted from any input source.")

    canonical = merge_records(all_records)
    output = project_profile(canonical, config)
    return output
