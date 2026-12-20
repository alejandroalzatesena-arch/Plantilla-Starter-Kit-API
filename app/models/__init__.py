# Registrar modelos para Alembic/autogenerate y evitar imports circulares.
from app.models.user import User  # noqa: F401

__all__ = ["User"]
