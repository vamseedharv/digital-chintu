from app.core.ws_origin import is_allowed_ws_origin


class TestIsAllowedWsOrigin:
    def test_allows_a_missing_origin(self) -> None:
        """Only a browser attaches Origin — a non-browser client is never
        subject to the same-origin policy this check enforces, so a
        missing header must not be rejected."""
        assert is_allowed_ws_origin(None, ["http://localhost:5173"]) is True

    def test_allows_an_origin_present_in_the_allow_list(self) -> None:
        assert is_allowed_ws_origin("http://localhost:5173", ["http://localhost:5173"]) is True

    def test_rejects_an_origin_not_in_the_allow_list(self) -> None:
        assert is_allowed_ws_origin("http://evil.example", ["http://localhost:5173"]) is False

    def test_rejects_any_origin_when_the_allow_list_is_empty(self) -> None:
        assert is_allowed_ws_origin("http://localhost:5173", []) is False

    def test_is_case_and_scheme_sensitive_like_a_real_origin_comparison(self) -> None:
        """Origin comparison is exact-string, matching how CORSMiddleware
        itself compares against CORS_ORIGINS — a scheme or case mismatch
        is a different origin."""
        assert is_allowed_ws_origin("HTTP://localhost:5173", ["http://localhost:5173"]) is False
        assert is_allowed_ws_origin("https://localhost:5173", ["http://localhost:5173"]) is False
