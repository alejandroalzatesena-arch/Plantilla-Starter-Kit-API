import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Configurar entorno de test ANTES de importar la app.
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("APP_DEBUG", "false")
os.environ.setdefault("SECRET_KEY", "test-secret-key-change-me-1234567890")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")
os.environ.setdefault("FIRST_SUPERUSER_EMAIL", "")
os.environ.setdefault("FIRST_SUPERUSER_PASSWORD", "")
os.environ.setdefault("RATE_LIMIT_DEFAULT", "1000/minute")
os.environ.setdefault("RATE_LIMIT_AUTH", "1000/minute")

from app.db.base import Base  # noqa: E402
from app.db.session import get_db, reset_engine  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture()
def db_engine():
    # Engine SQLite en memoria compartido entre conexiones del mismo test.
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def db_session(db_engine) -> Generator[Session, None, None]:
    TestingSessionLocal = sessionmaker(
        bind=db_engine, autocommit=False, autoflush=False, class_=Session
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    # Aseguramos que la app no reutilice un engine global previo.
    reset_engine()
    app = create_app()

    # Desactivar rate limiting en tests para evitar flakiness por contador compartido.
    # (Se sobreescribe el middleware reconstruyendo la app con límites altos vía env;
    # además mantenemos dependencia de DB aislada por test.)
    def override_get_db() -> Generator[Session, None, None]:
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    reset_engine()


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
