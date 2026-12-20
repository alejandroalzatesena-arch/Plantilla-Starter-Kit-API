from datetime import UTC, datetime, timedelta
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import get_settings

# Argon2 como esquema primario; bcrypt como fallback para compatibilidad.
pwd_context = CryptContext(schemes=["argon2", "bcrypt"], deprecated="auto")


class TokenError(ValueError):
    """Error de token inválido o expirado."""


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def _create_token(
    *,
    subject: str,
    token_type: str,
    expires_delta: timedelta,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": subject,
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def create_access_token(subject: str, *, role: str) -> str:
    settings = get_settings()
    return _create_token(
        subject=subject,
        token_type="access",
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
        extra_claims={"role": role},
    )


def create_refresh_token(subject: str) -> str:
    settings = get_settings()
    return _create_token(
        subject=subject,
        token_type="refresh",
        expires_delta=timedelta(days=settings.refresh_token_expire_days),
    )


def create_password_reset_token(subject: str) -> str:
    settings = get_settings()
    return _create_token(
        subject=subject,
        token_type="password_reset",
        expires_delta=timedelta(minutes=settings.password_reset_token_expire_minutes),
    )


def decode_token(token: str, *, expected_type: str | None = None) -> dict[str, Any]:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    except JWTError as exc:
        raise TokenError("Token inválido o expirado.") from exc

    token_type = payload.get("type")
    subject = payload.get("sub")
    if not subject or not token_type:
        raise TokenError("Token malformado.")
    if expected_type and token_type != expected_type:
        raise TokenError("Tipo de token inválido.")
    return payload
