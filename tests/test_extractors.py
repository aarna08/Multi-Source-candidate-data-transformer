"""Integration tests for extractors against sample inputs."""
import json
import pytest
from pathlib import Path

BASE = Path(__file__).parent.parent / "sample_inputs"


class TestCsvExtractor:
    def test_basic_extraction(self):
        from src.extractors import extract_from_csv
        record = extract_from_csv(BASE / "candidate.csv")
        assert record is not None
        assert record.full_name == "Jane Doe"
        assert "jane.doe@example.com" in record.emails
        assert any("4155550199" in p for p in record.phones)
        assert record.location is not None
        assert record.location.city == "San Francisco"

    def test_missing_file_returns_none(self):
        from src.extractors import extract_from_csv
        record = extract_from_csv("/nonexistent/path.csv")
        assert record is None


class TestAtsExtractor:
    def test_basic_extraction(self):
        from src.extractors import extract_from_ats_json
        record = extract_from_ats_json(BASE / "ats.json")
        assert record is not None
        assert record.full_name == "Jane Doe"
        assert len(record.skills) >= 3
        assert len(record.experience) == 2
        assert record.experience[0].company == "Acme Corp"
        assert record.experience[0].start == "2021-03"
        assert len(record.education) == 1
        assert record.education[0].institution == "UC Berkeley"

    def test_malformed_graceful(self):
        from src.extractors import extract_from_ats_json
        record = extract_from_ats_json(BASE / "malformed_ats.json")
        # Should not crash; email will be kept as-is (not None just because malformed)
        assert record is not None

    def test_missing_file_returns_none(self):
        from src.extractors import extract_from_ats_json
        record = extract_from_ats_json("/nonexistent/path.json")
        assert record is None

    def test_invalid_json_returns_none(self, tmp_path):
        from src.extractors import extract_from_ats_json
        p = tmp_path / "bad.json"
        p.write_text("not json at all")
        assert extract_from_ats_json(p) is None


class TestResumeExtractor:
    def test_text_resume(self):
        from src.extractors import extract_from_resume
        record = extract_from_resume(BASE / "resume.txt")
        assert record is not None
        assert "jane.doe@example.com" in record.emails
        assert any("4155550199" in p for p in record.phones)
        assert len(record.skills) > 0

    def test_missing_file_returns_none(self):
        from src.extractors import extract_from_resume
        assert extract_from_resume("/nonexistent/resume.pdf") is None


class TestNotesExtractor:
    def test_notes_extraction(self):
        from src.extractors import extract_from_notes
        record = extract_from_notes(BASE / "recruiter_notes.txt")
        assert record is not None
        assert "jane.doe@example.com" in record.emails
        assert record.years_experience == 7.0
        assert len(record.skills) > 0

    def test_empty_file_returns_none(self, tmp_path):
        from src.extractors import extract_from_notes
        p = tmp_path / "empty.txt"
        p.write_text("")
        assert extract_from_notes(p) is None
