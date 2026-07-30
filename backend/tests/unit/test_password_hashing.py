from app.core.security.password_hashing import hash_password, verify_password


class TestHashPassword:
    def test_returns_the_expected_format(self) -> None:
        hashed = hash_password("hunter2")

        parts = hashed.split("$")
        assert len(parts) == 4
        assert parts[0] == "pbkdf2_sha256"
        assert parts[1].isdigit()

    def test_two_hashes_of_the_same_password_differ(self) -> None:
        # Different random salts each time.
        first = hash_password("hunter2")
        second = hash_password("hunter2")

        assert first != second


class TestVerifyPassword:
    def test_the_correct_password_verifies(self) -> None:
        hashed = hash_password("hunter2")

        assert verify_password("hunter2", hashed) is True

    def test_the_wrong_password_does_not_verify(self) -> None:
        hashed = hash_password("hunter2")

        assert verify_password("wrong", hashed) is False

    def test_an_empty_stored_hash_does_not_verify_and_does_not_raise(self) -> None:
        assert verify_password("hunter2", "") is False

    def test_a_malformed_stored_hash_does_not_verify_and_does_not_raise(self) -> None:
        assert verify_password("hunter2", "not-a-real-hash") is False

    def test_a_stored_hash_with_a_non_numeric_iteration_count_does_not_verify(self) -> None:
        assert verify_password("hunter2", "pbkdf2_sha256$abc$aa$bb") is False

    def test_a_stored_hash_with_non_hex_salt_does_not_verify(self) -> None:
        assert verify_password("hunter2", "pbkdf2_sha256$1000$not-hex$bb") is False

    def test_a_stored_hash_from_an_unrecognized_algorithm_does_not_verify(self) -> None:
        real = hash_password("hunter2")
        _, iterations, salt, digest = real.split("$")
        forged = f"md5${iterations}${salt}${digest}"

        assert verify_password("hunter2", forged) is False
