from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_password_reset_token, hash_password
from app.models.user import User
from tests.conftest import auth_headers


def _register_user(
    client: TestClient, email: str, password: str, full_name: str = "Test User"
) -> dict:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _login(client: TestClient, email: str, password: str) -> dict:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()


def _make_admin(db_session: Session, *, email: str, password: str) -> User:
    admin = User(
        email=email.lower(),
        full_name="Admin",
        hashed_password=hash_password(password),
        role="admin",
        is_active=True,
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)
    return admin


def test_health_ok(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["checks"]["database"] == "ok"
    assert "service" in body
    assert "version" in body


def test_register_user(client: TestClient) -> None:
    body = _register_user(client, "newuser@example.com", "Password123!")
    assert body["email"] == "newuser@example.com"
    assert body["role"] == "user"
    assert body["is_active"] is True
    assert "id" in body
    assert "hashed_password" not in body


def test_register_duplicate_email_returns_409(client: TestClient) -> None:
    _register_user(client, "dup@example.com", "Password123!")
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "dup@example.com", "password": "Password123!", "full_name": "Dup"},
    )
    assert response.status_code == 409
    body = response.json()
    assert body["error"]["code"] == "EMAIL_ALREADY_REGISTERED"
    assert "message" in body["error"]


def test_login_returns_access_and_refresh_tokens(client: TestClient) -> None:
    _register_user(client, "login@example.com", "Password123!")
    tokens = _login(client, "login@example.com", "Password123!")
    assert tokens["token_type"] == "bearer"
    assert isinstance(tokens["access_token"], str) and len(tokens["access_token"]) > 20
    assert isinstance(tokens["refresh_token"], str) and len(tokens["refresh_token"]) > 20


def test_login_invalid_credentials_returns_401(client: TestClient) -> None:
    _register_user(client, "badlogin@example.com", "Password123!")
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "badlogin@example.com", "password": "WrongPassword!"},
    )
    assert response.status_code == 401
    body = response.json()
    assert body["error"]["code"] == "INVALID_CREDENTIALS"


def test_refresh_token_returns_new_access_token(client: TestClient) -> None:
    _register_user(client, "refresh@example.com", "Password123!")
    tokens = _login(client, "refresh@example.com", "Password123!")

    response = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert isinstance(body["access_token"], str) and len(body["access_token"]) > 20

    # El nuevo access token debe permitir acceso a /me
    me = client.get("/api/v1/users/me", headers=auth_headers(body["access_token"]))
    assert me.status_code == 200
    assert me.json()["email"] == "refresh@example.com"


def test_refresh_with_invalid_token_returns_401(client: TestClient) -> None:
    response = client.post("/api/v1/auth/refresh", json={"refresh_token": "not-a-valid-token"})
    assert response.status_code == 401
    body = response.json()
    assert body["error"]["code"] == "INVALID_REFRESH_TOKEN"


def test_me_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/users/me")
    assert response.status_code == 401
    body = response.json()
    assert body["error"]["code"] == "NOT_AUTHENTICATED"


def test_role_based_access_denied_for_non_admin(client: TestClient) -> None:
    _register_user(client, "user@example.com", "Password123!")
    tokens = _login(client, "user@example.com", "Password123!")

    response = client.get("/api/v1/users", headers=auth_headers(tokens["access_token"]))
    assert response.status_code == 403
    body = response.json()
    assert body["error"]["code"] == "INSUFFICIENT_ROLE"
    assert body["error"]["details"]["current_role"] == "user"


def test_admin_can_list_users(client: TestClient, db_session: Session) -> None:
    _make_admin(db_session, email="admin@example.com", password="AdminPass123!")
    # Crear un usuario normal también
    _register_user(client, "member@example.com", "Password123!")

    tokens = _login(client, "admin@example.com", "AdminPass123!")
    response = client.get("/api/v1/users", headers=auth_headers(tokens["access_token"]))

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    emails = {u["email"] for u in body}
    assert "admin@example.com" in emails
    assert "member@example.com" in emails


def test_password_reset_flow(client: TestClient) -> None:
    # Este test valida el flujo end-to-end usando un token generado directamente,
    # ya que el envío es simulado por logs.
    user = _register_user(client, "reset@example.com", "OldPassword123!")
    # Solicitamos el reset (siempre 200 por seguridad)
    response = client.post(
        "/api/v1/auth/password-reset/request", json={"email": "reset@example.com"}
    )
    assert response.status_code == 200

    token = create_password_reset_token(str(user["id"]))
    confirm = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": token, "new_password": "NewPassword123!"},
    )
    assert confirm.status_code == 200

    # La contraseña vieja ya no funciona
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "reset@example.com", "password": "OldPassword123!"},
    )
    assert bad_login.status_code == 401

    # La nueva sí funciona
    ok_login = client.post(
        "/api/v1/auth/login",
        json={"email": "reset@example.com", "password": "NewPassword123!"},
    )
    assert ok_login.status_code == 200
