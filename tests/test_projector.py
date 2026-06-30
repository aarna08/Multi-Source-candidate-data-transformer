"""Tests for the projection layer."""
import pytest
from src.models import CandidateProfile, Skill, Location, Links
from src.projector import project


def make_profile(**kwargs) -> CandidateProfile:
    defaults = dict(
        candidate_id="cand_abc123",
        full_name="Jane Doe",
        emails=["jane@example.com", "jane@work.com"],
        phones=["+14155550199"],
        location=Location(city="San Francisco", region="CA", country="US"),
        links=Links(linkedin="https://linkedin.com/in/janedoe", github="https://github.com/janedoe"),
        headline="Senior Software Engineer",
        years_experience=7.0,
        skills=[
            Skill(name="Python", confidence=0.95, sources=["csv"]),
            Skill(name="React", confidence=0.85, sources=["ats"]),
        ],
        overall_confidence=0.92,
    )
    defaults.update(kwargs)
    return CandidateProfile(**defaults)


class TestProject:
    def test_no_config_returns_full_profile(self):
        p = make_profile()
        output = project(p, None)
        assert output["full_name"] == "Jane Doe"
        assert "provenance" in output  # full dump includes it

    def test_field_selection(self):
        p = make_profile()
        config = {
            "fields": [
                {"path": "full_name", "type": "string"},
                {"path": "primary_email", "from": "emails[0]", "type": "string"},
            ],
            "include_confidence": False,
            "on_missing": "null",
        }
        output = project(p, config)
        assert output["full_name"] == "Jane Doe"
        assert output["primary_email"] == "jane@example.com"
        assert "emails" not in output
        assert "overall_confidence" not in output

    def test_skill_name_projection(self):
        p = make_profile()
        config = {
            "fields": [
                {"path": "skill_names", "from": "skills[].name", "type": "string[]"},
            ],
            "include_confidence": False,
            "on_missing": "null",
        }
        output = project(p, config)
        assert set(output["skill_names"]) == {"Python", "React"}

    def test_on_missing_null(self):
        p = make_profile(headline=None)
        config = {
            "fields": [{"path": "headline", "type": "string"}],
            "include_confidence": False,
            "on_missing": "null",
        }
        output = project(p, config)
        assert "headline" in output
        assert output["headline"] is None

    def test_on_missing_omit(self):
        p = make_profile(headline=None)
        config = {
            "fields": [{"path": "headline", "type": "string"}],
            "include_confidence": False,
            "on_missing": "omit",
        }
        output = project(p, config)
        assert "headline" not in output

    def test_on_missing_error_raises(self):
        p = make_profile(headline=None)
        config = {
            "fields": [{"path": "headline", "type": "string", "required": True}],
            "include_confidence": False,
            "on_missing": "error",
        }
        with pytest.raises(ValueError):
            project(p, config)

    def test_include_confidence(self):
        p = make_profile()
        config = {"fields": [], "include_confidence": True, "on_missing": "null"}
        output = project(p, config)
        assert "overall_confidence" in output
        assert output["overall_confidence"] == 0.92

    def test_include_provenance(self):
        from src.models import ProvenanceEntry
        p = make_profile()
        p = p.model_copy(update={"provenance": [
            ProvenanceEntry(field="full_name", source="csv", method="extracted")
        ]})
        config = {"fields": [], "include_confidence": False, "include_provenance": True, "on_missing": "null"}
        output = project(p, config)
        assert "provenance" in output
        assert output["provenance"][0]["field"] == "full_name"
