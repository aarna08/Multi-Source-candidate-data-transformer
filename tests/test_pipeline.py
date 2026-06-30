"""End-to-end pipeline tests (no network)."""
import json
import pytest
from pathlib import Path

BASE = Path(__file__).parent.parent / "sample_inputs"
CONFIGS = Path(__file__).parent.parent / "sample_configs"


class TestPipelineE2E:
    def test_csv_plus_ats_default_schema(self):
        from src.pipeline import run_pipeline
        output = run_pipeline([
            f"csv:{BASE / 'candidate.csv'}",
            f"ats_json:{BASE / 'ats.json'}",
        ])
        assert output["full_name"] == "Jane Doe"
        assert isinstance(output["emails"], list)
        assert len(output["emails"]) >= 1
        assert isinstance(output["skills"], list)
        assert len(output["skills"]) >= 3
        assert output["overall_confidence"] > 0

    def test_csv_plus_ats_minimal_config(self):
        from src.pipeline import run_pipeline, load_config
        config = load_config(CONFIGS / "minimal.json")
        output = run_pipeline([
            f"csv:{BASE / 'candidate.csv'}",
            f"ats_json:{BASE / 'ats.json'}",
        ], config=config)
        assert "full_name" in output
        assert "primary_email" in output
        assert "overall_confidence" in output
        # Fields not in config should not be present
        assert "emails" not in output
        assert "experience" not in output

    def test_all_local_sources(self):
        from src.pipeline import run_pipeline
        output = run_pipeline([
            f"csv:{BASE / 'candidate.csv'}",
            f"ats_json:{BASE / 'ats.json'}",
            f"resume:{BASE / 'resume.txt'}",
            f"notes:{BASE / 'recruiter_notes.txt'}",
        ])
        assert output["full_name"] == "Jane Doe"
        assert output["overall_confidence"] > 0.8

    def test_malformed_source_does_not_crash(self):
        from src.pipeline import run_pipeline
        # malformed ATS + valid CSV — should degrade gracefully
        output = run_pipeline([
            f"csv:{BASE / 'candidate.csv'}",
            f"ats_json:{BASE / 'malformed_ats.json'}",
        ])
        assert output["full_name"] == "Jane Doe"

    def test_all_sources_fail_raises(self):
        from src.pipeline import run_pipeline
        with pytest.raises(ValueError):
            run_pipeline([
                "csv:/nonexistent/file.csv",
                "ats_json:/nonexistent/file.json",
            ])

    def test_output_is_json_serializable(self):
        from src.pipeline import run_pipeline
        output = run_pipeline([
            f"csv:{BASE / 'candidate.csv'}",
            f"ats_json:{BASE / 'ats.json'}",
        ])
        # Should not raise
        serialized = json.dumps(output, default=str)
        reloaded = json.loads(serialized)
        assert reloaded["full_name"] == "Jane Doe"

    def test_candidate_id_override(self):
        from src.pipeline import run_pipeline
        output = run_pipeline(
            [f"csv:{BASE / 'candidate.csv'}"],
            candidate_id="my_custom_id",
        )
        assert output["candidate_id"] == "my_custom_id"

    def test_omit_config(self):
        from src.pipeline import run_pipeline, load_config
        config = load_config(CONFIGS / "omit_missing.json")
        output = run_pipeline([
            f"csv:{BASE / 'candidate.csv'}",
            f"ats_json:{BASE / 'ats.json'}",
        ], config=config)
        # "on_missing": "omit" — no null values for non-required fields
        for v in output.values():
            assert v is not None, f"Unexpected null in omit config output: {output}"

    def test_provenance_config(self):
        from src.pipeline import run_pipeline, load_config
        config = load_config(CONFIGS / "full_with_provenance.json")
        output = run_pipeline([
            f"csv:{BASE / 'candidate.csv'}",
            f"ats_json:{BASE / 'ats.json'}",
        ], config=config)
        assert "provenance" in output
        assert isinstance(output["provenance"], list)
        assert len(output["provenance"]) > 0

    def test_determinism(self):
        from src.pipeline import run_pipeline
        sources = [
            f"csv:{BASE / 'candidate.csv'}",
            f"ats_json:{BASE / 'ats.json'}",
        ]
        out1 = run_pipeline(sources)
        out2 = run_pipeline(sources)
        assert out1 == out2
