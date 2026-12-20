from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserCreate


class UserService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = UserRepository(db)

    def register_user(self, payload: UserCreate) -> User:
        existing = self.repo.get_by_email(payload.email)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "EMAIL_ALREADY_REGISTERED",
                    "message": "El correo electrónico ya está registrado.",
                    "details": {"email": payload.email},
                },
            )

        return self.repo.create(
            email=payload.email,
            full_name=payload.full_name,
            hashed_password=hash_password(payload.password),
            role="user",
            is_active=True,
        )

    def get_by_id_or_404(self, user_id: int) -> User:
        user = self.repo.get_by_id(user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "code": "USER_NOT_FOUND",
                    "message": "Usuario no encontrado.",
                    "details": {"user_id": user_id},
                },
            )
        return user

    def ensure_initial_superuser(self) -> User | None:
        """Crea un admin inicial si se configuró por entorno y aún no existe."""
        settings = get_settings()
        email = (settings.first_superuser_email or "").strip().lower()
        password = settings.first_superuser_password
        if not email or not password:
            return None

        existing = self.repo.get_by_email(email)
        if existing:
            return existing

        return self.repo.create(
            email=email,
            full_name="Administrador",
            hashed_password=hash_password(password),
            role="admin",
            is_active=True,
        )
