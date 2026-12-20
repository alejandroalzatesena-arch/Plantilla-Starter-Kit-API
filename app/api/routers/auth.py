from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.auth import (
    AccessTokenResponse,
    LoginRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshTokenRequest,
    TokenResponse,
)
from app.schemas.common import ErrorResponse, MessageResponse
from app.schemas.user import UserCreate, UserRead
from app.services.auth_service import AuthService
from app.services.user_service import UserService

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Registro de usuario",
    description="Crea un usuario nuevo con rol `user`.",
    responses={
        201: {
            "description": "Usuario creado",
            "content": {
                "application/json": {
                    "example": {
                        "id": 1,
                        "email": "usuario@example.com",
                        "full_name": "Ada Lovelace",
                        "role": "user",
                        "is_active": True,
                        "created_at": "2026-05-08T10:00:00Z",
                        "updated_at": "2026-05-08T10:00:00Z",
                    }
                }
            },
        },
        409: {"model": ErrorResponse, "description": "Email ya registrado"},
        422: {"model": ErrorResponse, "description": "Datos inválidos"},
    },
)
def register(payload: UserCreate, db: Session = Depends(get_db)) -> UserRead:
    user = UserService(db).register_user(payload)
    return UserRead.model_validate(user)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login (JSON)",
    description="Autentica con email y contraseña y devuelve access + refresh tokens.",
    responses={
        200: {
            "description": "Login exitoso",
            "content": {
                "application/json": {
                    "example": {
                        "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.access",
                        "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.refresh",
                        "token_type": "bearer",
                    }
                }
            },
        },
        401: {"model": ErrorResponse, "description": "Credenciales inválidas"},
    },
)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    return AuthService(db).authenticate(email=payload.email, password=payload.password)


@router.post(
    "/login/form",
    response_model=TokenResponse,
    summary="Login (OAuth2 form)",
    description="Endpoint compatible con el flujo OAuth2PasswordBearer de Swagger.",
    include_in_schema=True,
    responses={401: {"model": ErrorResponse, "description": "Credenciales inválidas"}},
)
def login_form(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> TokenResponse:
    # OAuth2 usa "username"; en este proyecto corresponde al email.
    return AuthService(db).authenticate(email=form_data.username, password=form_data.password)


@router.post(
    "/refresh",
    response_model=AccessTokenResponse,
    summary="Refrescar access token",
    description="Recibe un refresh token válido y emite un nuevo access token.",
    responses={
        200: {
            "description": "Token renovado",
            "content": {
                "application/json": {
                    "example": {
                        "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.new_access",
                        "token_type": "bearer",
                    }
                }
            },
        },
        401: {"model": ErrorResponse, "description": "Refresh token inválido"},
    },
)
def refresh_token(
    payload: RefreshTokenRequest, db: Session = Depends(get_db)
) -> AccessTokenResponse:
    tokens = AuthService(db).refresh_tokens(refresh_token=payload.refresh_token)
    # Devuelve solo access token; para rotación completa usar /refresh/full.
    return AccessTokenResponse(access_token=tokens.access_token, token_type=tokens.token_type)


@router.post(
    "/refresh/full",
    response_model=TokenResponse,
    summary="Refrescar tokens (access + refresh)",
    description="Rota refresh token y devuelve un nuevo par access/refresh.",
    responses={401: {"model": ErrorResponse, "description": "Refresh token inválido"}},
)
def refresh_token_full(
    payload: RefreshTokenRequest, db: Session = Depends(get_db)
) -> TokenResponse:
    return AuthService(db).refresh_tokens(refresh_token=payload.refresh_token)


@router.post(
    "/password-reset/request",
    response_model=MessageResponse,
    summary="Solicitar recuperación de contraseña",
    description=(
        "Genera un token de recuperación con expiración. Por seguridad responde siempre OK "
        "aunque el email no exista. En desarrollo el token se imprime en logs."
    ),
    responses={
        200: {
            "description": "Solicitud aceptada",
            "content": {
                "application/json": {
                    "example": {
                        "message": "Si el correo existe, se ha generado un token de recuperación."
                    }
                }
            },
        }
    },
)
def password_reset_request(
    payload: PasswordResetRequest, db: Session = Depends(get_db)
) -> MessageResponse:
    AuthService(db).request_password_reset(email=payload.email)
    return MessageResponse(
        message="Si el correo existe, se ha generado un token de recuperación."
    )


@router.post(
    "/password-reset/confirm",
    response_model=MessageResponse,
    summary="Confirmar recuperación de contraseña",
    description="Valida el token de recuperación y establece una nueva contraseña.",
    responses={
        200: {
            "description": "Contraseña actualizada",
            "content": {
                "application/json": {
                    "example": {"message": "Contraseña actualizada correctamente."}
                }
            },
        },
        400: {"model": ErrorResponse, "description": "Token inválido o expirado"},
    },
)
def password_reset_confirm(
    payload: PasswordResetConfirm, db: Session = Depends(get_db)
) -> MessageResponse:
    AuthService(db).reset_password(token=payload.token, new_password=payload.new_password)
    return MessageResponse(message="Contraseña actualizada correctamente.")
