from pydantic import BaseModel, EmailStr, Field

from app.schemas.user import UserRead


class LoginRequest(BaseModel):
    email: EmailStr = Field(..., examples=["usuario@example.com"])
    password: str = Field(..., min_length=1, max_length=128, examples=["MiPasswordSegura123!"])


class TokenResponse(BaseModel):
    access_token: str = Field(..., examples=["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."])
    refresh_token: str = Field(..., examples=["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."])
    token_type: str = Field(default="bearer", examples=["bearer"])


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., min_length=10)


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AuthResponse(BaseModel):
    user: UserRead
    tokens: TokenResponse


class PasswordResetRequest(BaseModel):
    email: EmailStr = Field(..., examples=["usuario@example.com"])


class PasswordResetConfirm(BaseModel):
    token: str = Field(..., min_length=10)
    new_password: str = Field(
        ..., min_length=8, max_length=128, examples=["NuevaPasswordSegura123!"]
    )
