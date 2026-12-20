from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base declarativa para los modelos ORM."""


# Importa modelos para que Alembic los detecte al autogenerar.
# Los imports van al final para evitar ciclos.
from app.models.user import User  # noqa: E402,F401
