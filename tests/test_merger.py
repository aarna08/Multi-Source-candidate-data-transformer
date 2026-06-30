"""Tests for merge logic."""
import pytest
from src.models import RawRecord, Location, Links, Experience, Education
from src.merger import merge


def make_record(**kwargs) -> RawRecord:
    defaults = dict(source_name="test", source_label="test.csv", confidence=0.9)
    defaults.update(kwargs)
    return RawRecord(**defaults)


class TestMerge:
    def test_single_record(self):
        r = make_record(full_name="Alice Smith", emails=["alice@example.com"])
        profile = merge([r])
        assert profile.full_name == "Alice Smith"
        assert "alice@example.com" in profile.emails

    def test_email_union(self):
        r1 = make_record(source_name="csv", emails=["a@ex.com"])
        r2 = make_record(source_name="ats", emails=["b@ex.com", "a@ex.com"])
        profile = merge([r1, r2])
        assert "a@ex.com" in profile.emails
        assert "b@ex.com" in profile.emails
        assert profile.emails.count("a@ex.com") == 1  # deduped

    def test_highest_confidence_name_wins(self):
        r_low = make_record(source_name="notes", full_name="Jane X", confidence=0.5)
        r_high = make_record(source_name="csv", full_name="Jane Doe", confidence=0.9)
        profile = merge([r_low, r_high])
        assert profile.full_name == "Jane Doe"

    def test_skill_union_and_dedup(self):
        r1 = make_record(skills=["python", "react"])
        r2 = make_record(skills=["Python", "docker"])
        profile = merge([r1, r2])
        names = [s.name for s in profile.skills]
        assert "Python" in names
        assert "React" in names or "react" in names
        assert names.count("Python") == 1  # deduplicated

    def test_confidence_increases_with_sources(self):
        r1 = make_record(confidence=0.8)
        r2 = make_record(confidence=0.8)
        single = merge([r1])
        multi = merge([r1, r2])
        assert multi.overall_confidence >= single.overall_confidence

    def test_provenance_populated(self):
        r = make_record(full_name="Bob", emails=["bob@test.com"])
        profile = merge([r])
        fields = [p.field for p in profile.provenance]
        assert "full_name" in fields
        assert "emails" in fields

    def test_location_fallback(self):
        r1 = make_record(source_name="csv", location=Location(city="Austin"), confidence=0.9)
        r2 = make_record(source_name="ats", location=Location(country="US"), confidence=0.8)
        profile = merge([r1, r2])
        assert profile.location is not None
        assert profile.location.city == "Austin"
        assert profile.location.country == "US"

    def test_no_records_raises(self):
        with pytest.raises(ValueError):
            merge([])

    def test_deterministic_id(self):
        r1 = make_record(emails=["jane@test.com"])
        r2 = make_record(emails=["jane@test.com"])
        assert merge([r1]).candidate_id == merge([r2]).candidate_id

    def test_years_experience_from_record(self):
        r = make_record(years_experience=7.0)
        profile = merge([r])
        assert profile.years_experience == 7.0
