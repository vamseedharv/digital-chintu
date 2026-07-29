import pytest

from app.api.v1.deps import extract_bearer_token


class TestExtractBearerToken:
    def test_returns_the_token_for_a_well_formed_header(self) -> None:
        assert extract_bearer_token("Bearer abc123") == "abc123"

    def test_is_case_insensitive_on_the_scheme_name(self) -> None:
        assert extract_bearer_token("bearer abc123") == "abc123"
        assert extract_bearer_token("BEARER abc123") == "abc123"

    def test_returns_none_for_a_missing_header(self) -> None:
        assert extract_bearer_token(None) is None

    def test_returns_none_for_the_wrong_scheme(self) -> None:
        assert extract_bearer_token("Basic abc123") is None

    def test_returns_none_for_a_blank_token(self) -> None:
        assert extract_bearer_token("Bearer ") is None

    def test_returns_none_for_a_header_with_no_scheme_at_all(self) -> None:
        assert extract_bearer_token("abc123") is None

    @pytest.mark.parametrize("value", ["", "Bearer", "   "])
    def test_returns_none_for_degenerate_input(self, value: str) -> None:
        assert extract_bearer_token(value) is None
