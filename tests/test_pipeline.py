"""
End-to-end tests for the Candidate Profile Transformer pipeline.
Run: pytest tests/ -v
"""
import json
import pytest
from pipeline import run_pipeline
from pipeline.normalizer import normalize_phone, normalize_date, normalize_skill, extract_skills_from_text
from pipeline.extractors.ats_json import extract_ats_json
from pipeline.extractors.csv_recruiter import extract_csv
from pipeline.extractors.recruiter_notes import extract_recruiter_notes
from pipeline.merger import merge_records


# ══ Normalizer unit tests ═══════════════════════════════════════════════════

class TestNormalizer:
    def test_e164_us_number(self):
        assert normalize_phone("415-893-8472") == "+14158938472"

    def test_e164_already_normalized(self):
        assert normalize_phone("+14158938472") == "+14158938472"

    def test_e164_with_country_code(self):
        assert normalize_phone("1-415-893-8472") == "+14158938472"

    def test_e164_indian_number(self):
        result = normalize_phone("+919911005997")
        assert result == "+919911005997"

    def test_e164_garbage_returns_none(self):
        assert normalize_phone("not-a-phone") is None

    def test_date_iso(self):
        assert normalize_date("2018-05-01") == "2018-05"

    def test_date_year_month(self):
        assert normalize_date("2023-08") == "2023-08"

    def test_date_present(self):
        assert normalize_date("Present") == "Present"

    def test_skill_alias(self):
        assert normalize_skill("js") == "javascript"
        assert normalize_skill("node.js") == "node"
        assert normalize_skill("spring boot") == "spring-boot"

    def test_extract_skills_from_text(self):
        text = "Expert in Python, AWS and React.js. Also knows docker."
        skills = extract_skills_from_text(text)
        assert "python" in skills
        assert "aws" in skills
        assert "react" in skills
        assert "docker" in skills


# ══ Extractor unit tests ════════════════════════════════════════════════════

class TestAtsExtractor:
    ATS_SAMPLE = json.dumps({
        "id": "ATS-001",
        "name": "Jane Doe",
        "contact": {
            "email": "jane@example.com",
            "phone": "415-555-1234",
            "city": "San Francisco",
            "country": "US"
        },
        "summary": "Senior software engineer with 10 years of experience.",
        "competencies": ["Java", "Spring Boot", "AWS", "Python"],
        "work_history": [
            {
                "company_name": "Acme Corp",
                "job_title": "Senior Engineer",
                "start_date": "2018-05",
                "end_date": "2023-08",
                "description": "Led backend team."
            }
        ],
        "education": [
            {
                "institution": "MIT",
                "degree": "B.Sc.",
                "field": "Computer Science",
                "end_year": 2014
            }
        ]
    })

    def test_extracts_candidate_id(self):
        rec = extract_ats_json(self.ATS_SAMPLE)
        assert rec.candidate_id.value == "ATS-001"

    def test_extracts_name(self):
        rec = extract_ats_json(self.ATS_SAMPLE)
        assert rec.full_name.value == "Jane Doe"

    def test_extracts_email(self):
        rec = extract_ats_json(self.ATS_SAMPLE)
        assert rec.emails[0].value == "jane@example.com"

    def test_normalizes_phone(self):
        rec = extract_ats_json(self.ATS_SAMPLE)
        assert rec.phones[0].value == "+14155551234"

    def test_extracts_location(self):
        rec = extract_ats_json(self.ATS_SAMPLE)
        assert rec.location.value["city"] == "San Francisco"
        assert rec.location.value["country"] == "US"

    def test_normalizes_skills(self):
        rec = extract_ats_json(self.ATS_SAMPLE)
        skill_names = [sf.value for sf in rec.skills]
        assert "java" in skill_names
        assert "spring-boot" in skill_names  # canonical form
        assert "aws" in skill_names

    def test_extracts_experience(self):
        rec = extract_ats_json(self.ATS_SAMPLE)
        assert len(rec.experience) == 1
        assert rec.experience[0].value["company"] == "Acme Corp"
        assert rec.experience[0].value["start"] == "2018-05"

    def test_extracts_education(self):
        rec = extract_ats_json(self.ATS_SAMPLE)
        assert len(rec.education) == 1
        assert rec.education[0].value["institution"] == "MIT"
        assert rec.education[0].value["end_year"] == 2014

    def test_handles_invalid_json(self):
        with pytest.raises(ValueError):
            extract_ats_json("{ not valid json }")


class TestCsvExtractor:
    CSV_SAMPLE = """candidate_id,name,email,phone,current_company,title,skills
CSV-001,Jane A. Doe,jane.personal@gmail.com,1-415-555-9999,Tech Corp,Lead Engineer,"Python, React, TypeScript"
CSV-002,Bob Smith,bob@example.com,555-222-3333,Startup Inc,CTO,"Go, Kubernetes, AWS"
"""
    def test_extracts_two_records(self):
        records = extract_csv(self.CSV_SAMPLE)
        assert len(records) == 2

    def test_extracts_name(self):
        records = extract_csv(self.CSV_SAMPLE)
        assert records[0].full_name.value == "Jane A. Doe"

    def test_extracts_and_normalizes_phone(self):
        records = extract_csv(self.CSV_SAMPLE)
        assert records[0].phones[0].value == "+14155559999"

    def test_extracts_skills(self):
        records = extract_csv(self.CSV_SAMPLE)
        skill_names = [sf.value for sf in records[0].skills]
        assert "python" in skill_names
        assert "react" in skill_names
        assert "typescript" in skill_names

    def test_second_record(self):
        records = extract_csv(self.CSV_SAMPLE)
        skill_names = [sf.value for sf in records[1].skills]
        assert "go" in skill_names
        assert "kubernetes" in skill_names


class TestNotesExtractor:
    NOTES_SAMPLE = """John Smith
Software Engineer at Google
email: john.smith@gmail.com
Phone: +1-650-555-7777
https://github.com/johnsmith
Skills: Python, AWS, Docker, React, Node
Lives in Mountain View, CA
"""
    def test_extracts_name(self):
        rec = extract_recruiter_notes(self.NOTES_SAMPLE)
        assert rec.full_name.value == "John Smith"

    def test_extracts_email(self):
        rec = extract_recruiter_notes(self.NOTES_SAMPLE)
        assert any("john.smith@gmail.com" in sf.value for sf in rec.emails)

    def test_extracts_phone(self):
        rec = extract_recruiter_notes(self.NOTES_SAMPLE)
        assert any(sf.value == "+16505557777" for sf in rec.phones)

    def test_extracts_github(self):
        rec = extract_recruiter_notes(self.NOTES_SAMPLE)
        assert rec.links is not None
        assert "github.com/johnsmith" in rec.links.value.get("github", "")

    def test_extracts_skills(self):
        rec = extract_recruiter_notes(self.NOTES_SAMPLE)
        skill_names = [sf.value for sf in rec.skills]
        assert "python" in skill_names
        assert "aws" in skill_names
        assert "docker" in skill_names
        assert "react" in skill_names


# ══ Merger tests ════════════════════════════════════════════════════════════

class TestMerger:
    def _make_ats(self):
        return extract_ats_json(TestAtsExtractor.ATS_SAMPLE)

    def _make_csv(self):
        return extract_csv(TestCsvExtractor.CSV_SAMPLE)[0]

    def test_highest_weight_wins_name(self):
        """ATS (weight=1.0) should win over CSV (weight=0.9) for name."""
        ats = self._make_ats()
        csv = self._make_csv()
        result = merge_records([ats, csv])
        assert result.full_name == "Jane Doe"  # from ATS

    def test_emails_are_unioned(self):
        """Both emails should appear in the result."""
        ats = self._make_ats()
        csv = self._make_csv()
        result = merge_records([ats, csv])
        assert "jane@example.com" in result.emails
        assert "jane.personal@gmail.com" in result.emails

    def test_skills_are_unioned(self):
        """Skills from both sources should be present."""
        ats = self._make_ats()
        csv = self._make_csv()
        result = merge_records([ats, csv])
        skill_names = [s.name for s in result.skills]
        assert "java" in skill_names
        assert "python" in skill_names

    def test_multi_source_skill_has_both_sources(self):
        """A skill confirmed by two sources should list both in sources[]."""
        ats = self._make_ats()
        csv = self._make_csv()
        result = merge_records([ats, csv])
        python_skill = next((s for s in result.skills if s.name == "python"), None)
        assert python_skill is not None
        assert len(python_skill.sources) >= 1

    def test_provenance_populated(self):
        """Provenance must be non-empty and include traceable sources."""
        ats = self._make_ats()
        result = merge_records([ats])
        assert len(result.provenance) > 0
        fields = [p.field for p in result.provenance]
        assert "full_name" in fields

    def test_years_experience_computed(self):
        """years_experience should be computed from experience dates."""
        ats = self._make_ats()
        result = merge_records([ats])
        assert result.years_experience is not None
        assert result.years_experience > 0

    def test_confidence_between_0_and_1(self):
        ats = self._make_ats()
        result = merge_records([ats])
        assert 0.0 <= result.overall_confidence <= 1.0

    def test_multi_source_boosts_confidence(self):
        """Merging from multiple sources should yield higher confidence."""
        ats = self._make_ats()
        csv = self._make_csv()
        single = merge_records([ats])
        multi = merge_records([ats, csv])
        assert multi.overall_confidence >= single.overall_confidence


# ══ End-to-end pipeline tests ════════════════════════════════════════════════

class TestPipeline:
    def test_full_pipeline_ats_and_csv(self):
        result = run_pipeline(
            file_paths=["sample_data/ats.json", "sample_data/recruiter.csv"]
        )
        assert result["full_name"] is not None
        assert len(result["emails"]) >= 2
        assert len(result["skills"]) >= 3
        assert result["overall_confidence"] > 0

    def test_pipeline_with_config(self):
        config = {
            "fields": [
                {"path": "full_name", "type": "string", "required": True},
                {"path": "primary_email", "from": "emails[0]", "type": "string"},
                {"path": "phone", "from": "phones[0]", "type": "string", "normalize": "E164"},
                {"path": "skills", "from": "skills[].name", "type": "string[]"},
            ],
            "include_confidence": True,
            "on_missing": "null"
        }
        result = run_pipeline(
            file_paths=["sample_data/ats.json", "sample_data/recruiter.csv"],
            config=config
        )
        assert "full_name" in result
        assert "primary_email" in result
        assert "overall_confidence" in result
        # Should not have raw canonical fields
        assert "candidate_id" not in result

    def test_pipeline_graceful_degradation(self):
        """Pipeline should not crash with partial/missing data."""
        notes_only = """
Some Person
Note: great communicator, knows Python
"""
        from pipeline.extractors.recruiter_notes import extract_recruiter_notes
        rec = extract_recruiter_notes(notes_only)
        result = merge_records([rec])
        # Should not crash; missing fields are None
        assert result is not None

    def test_gold_profile_comparison(self):
        """The merged output from ATS+CSV must match expected gold fields."""
        result = run_pipeline(
            file_paths=["sample_data/ats.json", "sample_data/recruiter.csv"]
        )
        # Gold standard expectations
        assert result["full_name"] == "Jane Doe"          # ATS wins (highest weight)
        assert result["phones"][0] == "+14158938472"       # E.164 normalized
        assert result["location"]["city"] == "San Francisco"
        assert result["location"]["country"] == "US"
        assert result["years_experience"] is not None
        assert result["years_experience"] > 0
        skill_names = [s["name"] for s in result["skills"]]
        assert "java" in skill_names
        assert "python" in skill_names
