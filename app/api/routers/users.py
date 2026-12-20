from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import ErrorResponse
from app.schemas.user import UserRead
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/me",
    response_model=UserRead,
    summary="Perfil del usuario autenticado",
    description="Devuelve los datos del usuario asociado al access token.",
    responses={
        200: {"description": "Perfil actual"},
        401: {"model": ErrorResponse, "description": "No autenticado"},
    },
)
def read_me(current_user: User = Depends(get_current_user)) -> UserRead:
    return UserRead.model_validate(current_user)


@router.get(
    "",
    response_model=list[UserRead],
    summary="Listar usuarios (solo admin)",
    description="Endpoint protegido por RBAC. Solo usuarios con rol `admin` pueden acceder.",
    responses={
        200: {"description": "Lista de usuarios"},
        401: {"model": ErrorResponse, "description": "No autenticado"},
        403: {"model": ErrorResponse, "description": "Sin permisos"},
    },
)
def list_users(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[UserRead]:
    users = UserService(db).repo.list_all()
    return [UserRead.model_validate(u) for u in users]


@router.get(
    "/{user_id}",
    response_model=UserRead,
    summary="Obtener usuario por ID (solo admin)",
    description="Consulta un usuario específico. Requiere rol `admin`.",
    responses={
        200: {"description": "Usuario encontrado"},
        401: {"model": ErrorResponse, "description": "No autenticado"},
        403: {"model": ErrorResponse, "description": "Sin permisos"},
        404: {"model": ErrorResponse, "description": "No encontrado"},
    },
)
def get_user(
    user_id: int,
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> UserRead:
    user = UserService(db).get_by_id_or_404(user_id)
    return UserRead.model_validate(user)
