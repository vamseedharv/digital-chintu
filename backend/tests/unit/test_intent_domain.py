from app.domain.intent import normalize_text, phrase_matcher


class TestNormalizeText:
    def test_lowercases(self) -> None:
        assert normalize_text("WHAT TIME IS IT") == "what time is it"

    def test_strips_punctuation(self) -> None:
        assert normalize_text("What time is it?!") == "what time is it"

    def test_collapses_whitespace(self) -> None:
        assert normalize_text("what   time    is it") == "what time is it"

    def test_strips_leading_and_trailing_whitespace(self) -> None:
        assert normalize_text("  hello  ") == "hello"

    def test_empty_string_stays_empty(self) -> None:
        assert normalize_text("") == ""


class TestPhraseMatcher:
    def test_matches_an_exact_phrase(self) -> None:
        matcher = phrase_matcher("what time is it")

        assert matcher("what time is it") is True

    def test_matches_a_phrase_as_a_substring(self) -> None:
        matcher = phrase_matcher("what time is it")

        assert matcher("Hey, what time is it right now?") is True

    def test_matches_case_and_punctuation_insensitively(self) -> None:
        matcher = phrase_matcher("what time is it")

        assert matcher("WHAT TIME IS IT?!") is True

    def test_does_not_match_unrelated_text(self) -> None:
        matcher = phrase_matcher("what time is it")

        assert matcher("turn on the lights") is False

    def test_matches_any_of_several_phrases(self) -> None:
        matcher = phrase_matcher("hello", "hi there")

        assert matcher("hi there!") is True
        assert matcher("hello") is True
        assert matcher("goodbye") is False

    def test_phrases_are_normalized_at_construction_time(self) -> None:
        matcher = phrase_matcher("What Time Is It?")

        assert matcher("what time is it") is True
