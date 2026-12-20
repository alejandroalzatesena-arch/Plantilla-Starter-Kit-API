import logging

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    TokenError,
    create_access_token,
    create_password_reset_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.repositories.user_repository import UserRepository
from app.schemas.auth import TokenResponse

logger = logging.getLogger(__name__)


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = UserRepository(db)
        self.settings = get_settings()

    def authenticate(self, *, email: str, password: str) -> TokenResponse:
        user = self.repo.get_by_email(email)
        if not user or not verify_password(password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "code": "INVALID_CREDENTIALS",
                    "message": "Credenciales inválidas.",
                    "details": None,
                },
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "INACTIVE_USER",
                    "message": "El usuario está inactivo.",
                    "details": None,
                },
            )
        return self._issue_tokens_for_user(user_id=user.id, role=user.role)

    def refresh_tokens(self, *, refresh_token: str) -> TokenResponse:
        try:
            payload = decode_token(refresh_token, expected_type="refresh")
        except TokenError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "code": "INVALID_REFRESH_TOKEN",
                    "message": "Refresh token inválido o expirado.",
                    "details": None,
                },
            ) from exc

        user_id = self._parse_user_id(payload.get("sub"))
        user = self.repo.get_by_id(user_id)
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "code": "INVALID_REFRESH_TOKEN",
                    "message": "Refresh token inválido o expirado.",
                    "details": None,
                },
            )

        return self._issue_tokens_for_user(user_id=user.id, role=user.role)

    def request_password_reset(self, *, email: str) -> None:
        """Genera token de recuperación.

        Por seguridad no revela si el correo existe. El token se registra en logs
        (simulación de envío por email en entorno dev).
        """
        user = self.repo.get_by_email(email)
        if not user:
            logger.info(
                "Password reset requested for non-existing email. email=%s (no action taken)",
                email,
            )
            return

        token = create_password_reset_token(str(user.id))
        reset_link = f"https://example.com/reset-password?token={token}"  # placeholder
        # Log simulado (en producción se enviaría por email/SMS).
        logger.info("PASSWORD RESET TOKEN (simulado) | email=%s | token=%s", user.email, token)
        logger.info("PASSWORD RESET LINK (simulado)  | %s", reset_link)

    def reset_password(self, *, token: str, new_password: str) -> None:
        try:
            payload = decode_token(token, expected_type="password_reset")
        except TokenError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "INVALID_RESET_TOKEN",
                    "message": "Token de recuperación inválido o expirado.",
                    "details": None,
                },
            ) from exc

        user_id = self._parse_user_id(payload.get("sub"))
        user = self.repo.get_by_id(user_id)
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "INVALID_RESET_TOKEN",
                    "message": "Token de recuperación inválido o expirado.",
                    "details": None,
                },
            )

        self.repo.update_password(user, hash_password(new_password))
        logger.info("Password reset completed for user_id=%s", user.id)

    def _issue_tokens_for_user(self, *, user_id: int, role: str) -> TokenResponse:
        subject = str(user_id)
        return TokenResponse(
            access_token=create_access_token(subject, role=role),
            refresh_token=create_refresh_token(subject),
            token_type="bearer",
        )

    @staticmethod
    def _parse_user_id(subject: object) -> int:
        try:
            return int(str(subject))
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "code": "INVALID_TOKEN_SUBJECT",
                    "message": "Token inválido.",
                    "details": None,
                },
            ) from exc
