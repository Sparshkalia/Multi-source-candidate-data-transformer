"""
FastAPI server for the Candidate Profile Transformer.
Exposes the full Python pipeline via REST API.

Run: uvicorn server:app --reload --port 3000
"""
from __future__ import annotations
import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Optional, List

from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from pipeline import run_pipeline
from pipeline.schema import CanonicalProfile

app = FastAPI(
    title="Eightfold Candidate Profile Transformer",
    description="""
## Multi-Source Candidate Data Transformer

Ingests candidate data from multiple messy sources and produces one clean,
canonical profile per candidate — deduplicated, normalized, and with full 
provenance tracking for every field.

### Sources Supported
- **ATS JSON** (structured)
- **Recruiter CSV** (structured)  
- **PDF / DOCX Resume** (unstructured)
- **Recruiter Notes (.txt)** (unstructured)
- **GitHub Profile** (unstructured, via API)
    """,
    version="2.0.0",
)

# CORS — allow the browser frontend to call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health", tags=["Meta"])
def health():
    """Health check endpoint."""
    return {"status": "ok", "version": "2.0.0", "engine": "Python"}


@app.get("/api/schema", tags=["Meta"])
def get_schema():
    """Return the canonical profile JSON schema."""
    return CanonicalProfile.model_json_schema()


@app.post("/api/process", tags=["Pipeline"])
async def process_files(
    files: List[UploadFile] = File(default=[]),
    github: Optional[str] = Form(default=None),
    config: Optional[str] = Form(default=None),
):
    """
    Transform uploaded files into a canonical candidate profile.
    
    - Upload one or more files (.pdf, .docx, .json, .csv, .txt)
    - Optionally provide a GitHub URL/username  
    - Optionally provide a JSON projection config
    """
    if not files and not github:
        raise HTTPException(status_code=400, detail="No files or GitHub URL provided.")

    # Parse the config if provided
    projection_config = None
    if config:
        try:
            projection_config = json.loads(config)
        except json.JSONDecodeError as e:
            raise HTTPException(status_code=400, detail=f"Invalid config JSON: {e}")

    # Save uploaded files to a temp directory
    tmp_dir = tempfile.mkdtemp()
    saved_paths: list[str] = []
    try:
        for upload in files:
            if not upload.filename:
                continue
            safe_name = Path(upload.filename).name
            dest = os.path.join(tmp_dir, safe_name)
            with open(dest, "wb") as f:
                content = await upload.read()
                f.write(content)
            saved_paths.append(dest)

        # Run the pipeline
        try:
            result = run_pipeline(
                file_paths=saved_paths,
                github_url=github or None,
                config=projection_config,
            )
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Pipeline error: {e}")

        return JSONResponse(content=result)

    finally:
        # Always clean up temp files
        shutil.rmtree(tmp_dir, ignore_errors=True)


@app.post("/api/process/github", tags=["Pipeline"])
async def process_github(
    body: dict,
):
    """
    Transform a GitHub profile into a canonical candidate profile.
    Body: { "github": "username_or_url", "config": { ... } }
    """
    github_url = body.get("github")
    if not github_url:
        raise HTTPException(status_code=400, detail="'github' field is required.")

    config = body.get("config")
    try:
        result = run_pipeline(file_paths=[], github_url=github_url, config=config)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"GitHub extraction error: {e}")

    return JSONResponse(content=result)


# ── Serve the frontend static files ──────────────────────────────────────────
public_dir = Path(__file__).parent / "public"
if public_dir.exists():
    app.mount("/", StaticFiles(directory=str(public_dir), html=True), name="static")
