from pydantic import SecretStr

from app.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hashing_and_token_round_trip(monkeypatch) -> None:
    monkeypatch.setattr(
        settings,
        "secret_key",
        SecretStr("test-only-secret-with-at-least-thirty-two-bytes"),
    )

    hashed_password = hash_password("worker-password")
    assert hashed_password != "worker-password"
    assert verify_password("worker-password", hashed_password)
    assert not verify_password("wrong-password", hashed_password)

    token = create_access_token("worker-123")
    claims = decode_access_token(token)
    assert claims["sub"] == "worker-123"
    assert claims["iss"] == settings.jwt_issuer
    assert claims["aud"] == settings.jwt_audience
    assert "iat" in claims
    assert "exp" in claims
