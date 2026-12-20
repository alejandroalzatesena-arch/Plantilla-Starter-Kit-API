from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.schemas.common import ErrorResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    summary="Health check",
    description="Verifica que la API esté viva y que la conexión a PostgreSQL responda.",
    responses={
        200: {
            "description": "Servicio saludable",
            "content": {
                "application/json": {
                    "example": {
                        "status": "ok",
                        "service": "Starter Kit API",
                        "version": "0.1.0",
                        "checks": {"database": "ok"},
                    }
                }
            },
        },
        503: {"model": ErrorResponse, "description": "Servicio no disponible"},
    },
)
def health_check(db: Session = Depends(get_db)):
    settings = get_settings()
    payload = {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "checks": {"database": "ok"},
    }
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        payload["status"] = "degraded"
        payload["checks"]["database"] = "error"
        return JSONResponse(status_code=503, content=payload)

    return payload
