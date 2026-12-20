# Starter Kit API (FastAPI + PostgreSQL)

Plantilla de API lista para producción y proyectos freelance. Incluye autenticación JWT (access + refresh), RBAC por roles, recuperación de contraseña, migraciones con Alembic, Docker Compose y pruebas de integración.

## Stack

- **Python 3.12** + **FastAPI**
- **PostgreSQL** + **SQLAlchemy 2.0** + **Alembic**
- **Auth**: JWT (access/refresh), hashing con **Argon2** (passlib) y soporte de verificación bcrypt
- **Seguridad**: CORS estricto por entorno, rate limiting básico, manejo global de errores en JSON uniforme
- **Calidad**: pytest (integración), ruff (lint), GitHub Actions CI
- **Infra**: Dockerfile + docker-compose (API + Postgres con healthcheck)

## Estructura del proyecto

```text
starter-kit-api/
├── .github/workflows/ci.yml          # CI: lint + tests
├── alembic/                          # Migraciones
│   ├── versions/0001_initial_users.py
│   ├── env.py
│   └── script.py.mako
├── app/
│   ├── api/
│   │   ├── deps.py                   # Dependencias (auth/RBAC)
│   │   └── routers/                  # Routers (controllers)
│   │       ├── auth.py
│   │       ├── health.py
│   │       └── users.py
│   ├── core/                         # Config, seguridad, errores, rate limit
│   │   ├── config.py
│   │   ├── exceptions.py
│   │   ├── logging.py
│   │   ├── rate_limit.py
│   │   └── security.py
│   ├── db/                           # Base y sesión SQLAlchemy
│   │   ├── base.py
│   │   └── session.py
│   ├── models/                       # Modelos ORM
│   │   └── user.py
│   ├── repositories/                 # Acceso a datos
│   │   └── user_repository.py
│   ├── schemas/                      # Schemas Pydantic (request/response)
│   │   ├── auth.py
│   │   ├── common.py
│   │   └── user.py
│   ├── services/                     # Lógica de negocio
│   │   ├── auth_service.py
│   │   └── user_service.py
│   └── main.py                       # App FastAPI + wiring
├── tests/
│   ├── conftest.py
│   └── integration/test_api.py
├── .env.example
├── alembic.ini
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
└── README.md
```

## Arranque rápido (Docker)

1. **Clonar y entrar al proyecto**
   ```bash
   cd starter-kit-api
   ```

2. **Crear el archivo de entorno**
   ```bash
   cp .env.example .env
   ```
   > En Windows PowerShell: `Copy-Item .env.example .env`

   **Importante:** cambia `SECRET_KEY` por un valor largo y aleatorio antes de producción.

3. **Levantar API + PostgreSQL**
   ```bash
   docker compose up --build
   ```

4. **Verificar salud**
   - Health: http://localhost:8000/health
   - Swagger: http://localhost:8000/docs
   - OpenAPI JSON: http://localhost:8000/openapi.json

La API aplica migraciones automáticamente al iniciar (`alembic upgrade head` en el contenedor).

## Arranque local (sin Docker)

Requisitos: Python 3.12 y una base PostgreSQL accesible.

```bash
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell
# .venv\Scripts\Activate.ps1

pip install -e ".[dev]"
cp .env.example .env
# Ajusta DATABASE_URL en .env para apuntar a tu Postgres local

alembic upgrade head
uvicorn app.main:app --reload
```

## Variables de entorno clave

| Variable | Descripción |
|---|---|
| `SECRET_KEY` | Secreto para firmar JWT (**obligatorio**, cambiar en prod) |
| `DATABASE_URL` | URL SQLAlchemy (ej. `postgresql+psycopg://user:pass@host:5432/db`) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Expiración access token (min) |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Expiración refresh token (días) |
| `CORS_ALLOW_ORIGINS` | Orígenes permitidos, separados por coma (sin `*` en prod) |
| `RATE_LIMIT_DEFAULT` | Límite global (ej. `100/minute`) |
| `RATE_LIMIT_AUTH` | Límite para endpoints de auth (ej. `10/minute`) |
| `FIRST_SUPERUSER_EMAIL/PASSWORD` | (Opcional) bootstrap de admin al iniciar |

## Endpoints principales

Base URL: `http://localhost:8000`

### Health
- `GET /health` — verifica conexión real a PostgreSQL (`SELECT 1`).

### Auth (`/api/v1/auth`)
- `POST /register` — registro (rol `user` por defecto)
- `POST /login` — login JSON → `access_token` + `refresh_token`
- `POST /login/form` — login compatible con OAuth2 form (Swagger "Authorize")
- `POST /refresh` — renueva access token desde refresh token
- `POST /refresh/full` — rota y devuelve nuevo par access/refresh
- `POST /password-reset/request` — solicita reset (respuesta genérica; token se **loguea en consola** en dev)
- `POST /password-reset/confirm` — confirma reset con token + nueva contraseña

### Users (`/api/v1/users`)
- `GET /me` — perfil del usuario autenticado (requiere Bearer token)
- `GET /` — lista usuarios (**solo admin**, RBAC)
- `GET /{user_id}` — detalle de usuario (**solo admin**, RBAC)

## Ejemplos rápidos (cURL)

Registrar:
```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"Password123!","full_name":"Usuario Demo"}'
```

Login:
```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"Password123!"}'
```

Usar access token:
```bash
curl http://localhost:8000/api/v1/users/me \
  -H "Authorization: Bearer <ACCESS_TOKEN>"
```

Refresh:
```bash
curl -X POST http://localhost:8000/api/v1/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{"refresh_token":"<REFRESH_TOKEN>"}'
```

## Recuperación de contraseña (flujo dev)

1. `POST /api/v1/auth/password-reset/request` con el email.
2. Revisa los logs de la API: se imprime el token (simulación de envío).
3. `POST /api/v1/auth/password-reset/confirm` con `token` y `new_password`.

> En producción, reemplaza el log simulado por un envío real (email/SMS) en `app/services/auth_service.py`.

## Formato de errores

Todas las respuestas de error siguen un formato JSON uniforme:

```json
{
  "error": {
    "code": "INVALID_CREDENTIALS",
    "message": "Credenciales inválidas.",
    "details": null
  }
}
```

## Pruebas y lint

```bash
# Lint
ruff check .

# Tests de integración
pytest -q
```

Los tests usan SQLite en memoria y sobreescriben la dependencia de DB, por lo que **no requieren PostgreSQL** para ejecutarse.

## Checklist de entrega al cliente

- [ ] Cambiar `SECRET_KEY` por un secreto fuerte y único (no usar el de `.env.example`).
- [ ] Configurar `CORS_ALLOW_ORIGINS` con los dominios reales del frontend (sin `*`).
- [ ] Definir credenciales seguras de Postgres y rotarlas si se compartieron.
- [ ] Revisar/ajustar `RATE_LIMIT_*` según el tráfico esperado.
- [ ] Configurar el envío real de emails para recuperación de contraseña (reemplazar log simulado).
- [ ] Configurar `FIRST_SUPERUSER_EMAIL/PASSWORD` o crear el admin por un proceso controlado.
- [ ] Ejecutar migraciones en el entorno destino (`alembic upgrade head`).
- [ ] Verificar `GET /health` en el entorno desplegado (DB en `ok`).
- [ ] Correr `ruff check .` y `pytest -q` en CI (workflow incluido).
- [ ] Habilitar HTTPS/TLS en el reverse proxy / plataforma de despliegue.
- [ ] Configurar backups de PostgreSQL y política de retención.
- [ ] Revisar logs y monitoreo (errores 5xx, latencia, salud del contenedor).
- [ ] Confirmar que no hay secretos commiteados (`.env` está en `.gitignore`).

## Notas de producción

- El rate limiting incluido es **en memoria** (apto para una instancia). Para múltiples réplicas usa un backend compartido (ej. Redis).
- Los tokens JWT son stateless. Si necesitas revocación inmediata, agrega una denylist/tabla de sesiones.
- El endpoint de health devuelve estado de la DB; para orquestadores puedes usarlo como liveness/readiness según tu plataforma.
