"""Unit tests for normalizers."""
import pytest
from src.normalizers import normalize_phone, normalize_date_to_ym, canonicalize_skill, country_to_iso2


class TestPhoneNorm:
    def test_us_number(self):
        assert normalize_phone("+1 (415) 555-0199") == "+14155550199"

    def test_us_number_no_country(self):
        assert normalize_phone("415-555-0199") == "+14155550199"

    def test_e164_passthrough(self):
        assert normalize_phone("+14155550199") == "+14155550199"

    def test_garbage_returns_none(self):
        assert normalize_phone("000") is None

    def test_empty_returns_none(self):
        assert normalize_phone("") is None
        assert normalize_phone("   ") is None

    def test_international(self):
        result = normalize_phone("+44 20 7946 0958")
        assert result is not None
        assert result.startswith("+44")


class TestDateNorm:
    def test_ym_passthrough(self):
        assert normalize_date_to_ym("2021-03") == "2021-03"

    def test_year_only(self):
        assert normalize_date_to_ym("2018") == "2018-01"

    def test_verbose_date(self):
        assert normalize_date_to_ym("March 2021") == "2021-03"

    def test_present(self):
        assert normalize_date_to_ym("present") is None
        assert normalize_date_to_ym("Current") is None

    def test_garbage(self):
        assert normalize_date_to_ym("not a date at all xyz") is None

    def test_empty(self):
        assert normalize_date_to_ym("") is None


class TestSkillCanon:
    def test_known_alias(self):
        assert canonicalize_skill("python3") == "Python"
        assert canonicalize_skill("js") == "JavaScript"
        assert canonicalize_skill("k8s") == "Kubernetes"

    def test_unknown_title_cases(self):
        assert canonicalize_skill("some framework") == "Some Framework"

    def test_empty(self):
        assert canonicalize_skill("") == ""


class TestCountryIso:
    def test_full_name(self):
        assert country_to_iso2("United States") == "US"

    def test_alias(self):
        assert country_to_iso2("usa") == "US"
        assert country_to_iso2("uk") == "GB"

    def test_iso2_passthrough(self):
        assert country_to_iso2("US") == "US"

    def test_unknown(self):
        assert country_to_iso2("Narnia") is None
