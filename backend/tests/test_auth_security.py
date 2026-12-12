from app.core.passwords import hash_password, verify_password
from app.core.tokens import hash_token, new_session_token, sign, unsign


def test_password_hash_verifies_only_the_same_password() -> None:
    encoded = hash_password("correct horse battery")

    assert encoded.startswith("scrypt$")
    assert verify_password("correct horse battery", encoded)
    assert not verify_password("correct horse battery!", encoded)


def test_password_hashes_are_salted() -> None:
    assert hash_password("same-password") != hash_password("same-password")


def test_malformed_hash_never_verifies() -> None:
    assert not verify_password("anything", "not-a-hash")
    assert not verify_password("anything", "bcrypt$1$2$3$c2FsdA==$aGFzaA==")


def test_session_tokens_are_random_and_hashed() -> None:
    token = new_session_token()

    assert token != new_session_token()
    assert len(token) >= 40
    assert hash_token(token) == hash_token(token)
    assert token not in hash_token(token)


def test_signed_values_round_trip() -> None:
    value = sign({"state": "abc", "exp": 10}, "secret")

    assert unsign(value, "secret") == {"state": "abc", "exp": 10}


def test_tampered_or_foreign_signed_values_are_rejected() -> None:
    value = sign({"state": "abc"}, "secret")
    payload, signature = value.split(".")
    forged = sign({"state": "evil"}, "secret").split(".")[0]

    assert unsign(value, "other-secret") is None
    assert unsign(f"{forged}.{signature}", "secret") is None
    assert unsign(payload, "secret") is None
    assert unsign("garbage", "secret") is None
