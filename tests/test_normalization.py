import pytest

from app.services.normalization import normalize_domain, normalize_name


@pytest.mark.parametrize(
    "raw",
    ["HTTPS://WWW.Example.com/about", "example.com", " www.example.com/ ",
     "http://example.com:8080/a?b=1#c", "Example.COM.", "//example.com"],
)
def test_domain_variants_normalize(raw):
    assert normalize_domain(raw) == "example.com"


@pytest.mark.parametrize("raw", [None, "", "   ", "not a domain", "localhost", "http://", "a..com"])
def test_unusable_domain_is_none(raw):
    assert normalize_domain(raw) is None


def test_name_key_ignores_case_spacing_punctuation():
    assert normalize_name("  Example   Technologies. ") == normalize_name("example technologies")
