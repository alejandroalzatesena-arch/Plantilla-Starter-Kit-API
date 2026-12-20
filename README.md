# Starter Kit API (FastAPI + PostgreSQL)

> Plantilla backend opinionada, lista para producción, pensada para proyectos freelance y equipos pequeños que necesitan entregar una API REST robusta sin repetir scaffolding.

## Índice

- [¿Qué es y para qué sirve?](#qué-es-y-para-qué-sirve)
- [Características principales](#características-principales)
- [Stack tecnológico](#stack-tecnológico)
- [Arquitectura por capas](#arquitectura-por-capas)
- [Modelo de datos](#modelo-de-datos)
- [Autenticación, roles y recuperación](#autenticación-roles-y-recuperación)
- [Seguridad y robustez](#seguridad-y-robustez)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Arranque rápido (Docker)](#arranque-rápido-docker)
- [Arranque local (sin Docker)](#arranque-local-sin-docker)
- [Variables de entorno clave](#variables-de-entorno-clave)
- [Endpoints principales](#endpoints-principales)
- [Ejemplos rápidos (cURL)](#ejemplos-rápidos-curl)
- [Cómo extender el starter](#cómo-extender-el-starter)
- [Pruebas y lint](#pruebas-y-lint)
- [Checklist de entrega al cliente](#checklist-de-entrega-al-cliente)
- [Notas de producción](#notas-de-producción)

---

## ¿Qué es y para qué sirve?

Este repositorio es un **punto de partida**, no un producto final. Resuelve las tareas que se repiten en casi todo proyecto backend: estructura de carpetas, conexión a base de datos, migraciones, autenticación, control de acceso, validación de datos, errores consistentes, pruebas, contenedores y CI.

En lugar de empezar desde cero en cada cliente, clonas la plantilla, ajustas la configuración y empiezas a escribir las reglas de negocio particulares del proyecto.

**Problemas que cubre desde el día 1**

| Problema habitual | Solución incluida |
|---|---|
| Cada desarrollador organiza el código de otra forma | Capas definidas: routers → services → repositories → models |
| Autenticación casera e insegura | JWT access + refresh, Argon2, expiraciones configurables |
| Usuarios_admin" vs "usuarios normales" sin control | RBAC con roles `admin` y `user` |
| Contraseñas olvidadas sin flujo | Token con expiración + log simulado en desarrollo |
| Errores con formatos distintos | Manejo global que siempre responde `{"error": {...}}` |
|"No sé si la BD está viva" | `/health` ejecuta `SELECT 1` contra PostgreSQL real |
|"No hay tests" | pytest de integración para los flujos críticos |
|"En mi máquina funciona" | Dockerfile + Compose con healthchecks y CI con lint/tests |

**Cuándo usarlo:** APIs REST con FastAPI que necesiten usuarios, roles y PostgreSQL.

**Cuándo no usarlo:** servicios event-driven puros, GraphQL,	o cuando el proyecto requiera una arquitectura distinta (hexagonal completa, CQRS, microservicios). La plantilla es deliberadamente simple y directa.

---

## Características principales

- **Arquitectura por capas** con dependencias en una sola dirección.
- **Autenticación JWT**: access token de corta duración y refresh token de larga duración.
- **Hashing seguro** con Argon2 (compatible con bcrypt para migrar usuarios existentes).
- **RBAC**: roles `admin` y `user` aplicados como dependencias reutilizables de FastAPI.
- **Recuperación de contraseña** con token firmado y expirado; envío simulado por logs en dev.
- **CORS estricto** configurado íntegramente por variables de entorno.
- **Rate limiting** básico por IP y ruta (global y más estricto para auth).
- **Errores uniformes** en JSON con `code`, `message` y `details`.
- **OpenAPI/Swagger** con descripciones y ejemplos en los endpoints.
- **Health check real** contra PostgreSQL, con `503` si la BD falla.
- **Alembic** para migraciones versionadas y bootstrap de admin inicial opcional.
- **Docker Compose** con API + Postgres, healthchecks y volumen persistente.
- **GitHub Actions** que ejecuta `ruff` y `pytest` en cada push/PR.

---

## Stack tecnológico

- **Python 3.12** + **FastAPI** (async, validación con Pydantic v2).
- **PostgreSQL 16** + **SQLAlchemy 2.0** + **Alembic**.
- **Auth**: `python-jose` (JWT HS256), `passlib[argon2]`, `argon2-cffi`.
- **Configuración**: `pydantic-settings` (variables de entorno / `.env`).
- **Calidad**: `pytest`, `httpx` (TestClient), `ruff`, GitHub Actions.
- **Infra**: `Dockerfile` (usuario no root) + `docker-compose.yml`.

---

## Arquitectura por capas

La regla de oro: **cada capa solo conoce a la inmediatamente inferior**. Así se puede cambiar PostgreSQL, el proveedor de email o el framework HTTP sin reescribir las reglas de negocio.

```text
   Cliente (HTTP)
        │
        ▼
  ┌──────────────┐   valida y documenta   ┌──────────────┐
  │   Routers    │ ◄────────────────────► │   Schemas    │  Pydantic
  │ (api/...)    │                        │ (schemas/)   │  request/response
  └──────┬───────┘                        └──────────────┘
         │  datos ya validados
         ▼
  ┌──────────────┐
  │   Services  │  reglas de negocio, tokens, RBAC, orquestación
  │ (services/) │
  └──────┬───────┘
         │  operaciones de datos
         ▼
  ┌──────────────┐        ┌──────────────┐
  │ Repositories│ ──────► │   Models    │  SQLAlchemy ORM
  │(repositories)│  SQL   │  (models/)  │
  └──────┬───────┘        └──────────────┘
         ▼
    PostgreSQL
```

| Capa | Responsabilidad | No debe hacer |
|---|---|---|
| `api/routers` | Exponer endpoints, validar con schemas, devolver respuestas HTTP | Contener reglas de negocio ni SQL |
| `api/deps.py` | Resolver usuario autenticado y verificar roles | Consultar datos directamente (usa repositories) |
| `schemas` | Definir contratos de entrada/salida y ejemplos OpenAPI | Acceder a BD |
| `services` | Orquestar casos de uso: login, registro, reset, permisos | Conocer `Request`/`Response` de FastAPI |
| `repositories` | Consultas concretas a la BD (`get_by_email`, `create`, etc.) | Tomar decisiones de negocio |
| `models` | Mapear tablas con SQLAlchemy | Contener lógica de aplicación |
| `core` | Config, seguridad, errores, rate limit, logging | Depender de routers o services |
| `db` | Engine y sesiones de SQLAlchemy | Contener reglas de negocio |

### Ciclo de una petición (ejemplo: login)

1. El cliente envía `POST /api/v1/auth/login` con email y contraseña.
2. El **router** valida el cuerpo con `LoginRequest` (Pydantic).
3. El router llama a `AuthService.authenticate(...)`.
4. El **service** pide el usuario al **repository** con `get_by_email`.
5. El service verifica la contraseña con Argon2 y comprueba `is_active`.
6. El service genera access + refresh tokens con `core/security.py`.
7. El router devuelve `TokenResponse` y FastAPI serializa la respuesta.
8. Si algo falla, el handler global convierte la excepción en JSON uniforme.

> El router no sabe *cómo* se verifica la contraseña; el service no sabe *cómo* se serializa la respuesta; el repository no sabe *qué* es un token.

---

## Modelo de datos

Tabla `users` (migración `0001_initial_users.py`):

| Columna | Tipo | Descripción |
|---|---|---|
| `id` | integer, PK, índice | Identificador autoincremental |
| `email` | varchar(320), único, índice | Correo normalizado en minúsculas |
| `full_name` | varchar(120), opcional | Nombre visible del usuario |
| `hashed_password` | varchar(1024) | Hash Argon2/bcrypt (nunca texto plano) |
| `role` | varchar(20) | `user` o `admin` (default `user`) |
| `is_active` | boolean | Permite deshabilitar cuentas sin borrarlas |
| `created_at` | timestamptz | Alta, `server_default=now()` |
| `updated_at` | timestamptz | Última modificación, `onupdate=now()` |

El modelo está en `app/models/user.py`; la migración inicial en `alembic/versions/0001_initial_users.py`.

---

## Autenticación, roles y recuperación

### Tokens

| Token | Contenido (`claims`) | Expiración típica | Uso |
|---|---|---|---|
| Access | `sub` (user id), `type=access`, `role`, `iat`, `exp` | 30 min | Autorizar llamadas (`Authorization: Bearer ...`) |
| Refresh | `sub`, `type=refresh`, `iat`, `exp` | 7 días | Obtener un nuevo access token |
| Password reset | `sub`, `type=password_reset`, `iat`, `exp` | 30 min | Cambiar contraseña olvidada |

Los JWT son **stateless**: no se guardan en BD. El `type` evita que un refresh token se use como access token o que un token de reset autorice una llamada.

### Flujo típico

```mermaid
sequenceDiagram
    participant C as Cliente
    participant A as API
    participant DB as PostgreSQL

    C->>A: POST /auth/register
    A->>DB: INSERT usuario (password hasheado)
    A-->>C: 201 UserRead (rol user)

    C->>A: POST /auth/login
    A->>DB: SELECT por email
    A->>A: verifica Argon2 + is_active
    A-->>C: access_token + refresh_token

    C->>A: GET /users/me (Bearer access)
    A->>A: decodifica JWT y carga usuario
    A-->>C: perfil del usuario

    C->>A: GET /users (Bearer access)
    A-->>C: 403 si el rol no es admin

    C->>A: POST /auth/refresh (refresh_token)
    A-->>C: nuevo access_token

    C->>A: POST /auth/password-reset/request
    A->>A: genera token + log simulado
    C->>A: POST /auth/password-reset/confirm
    A->>DB: UPDATE hashed_password
```

### RBAC

| Endpoint | `user` | `admin` |
|---|---|---|
| `GET /api/v1/users/me` | ✅ | ✅ |
| `GET /api/v1/users` | ❌ 403 | ✅ |
| `GET /api/v1/users/{id}` | ❌ 403 | ✅ |

La verificación se aplica con `Depends(require_roles("admin"))` en `app/api/routers/users.py`. Para añadir otro rol basta con usarlo en la dependencia.

### Recuperación de contraseña en desarrollo

1. `POST /api/v1/auth/password-reset/request` con el email.
2. La API responde **siempre** `200` con un mensaje genérico (no revela si el correo existe).
3. En los logs aparece el token simulado: `PASSWORD RESET TOKEN (simulado) | email=... | token=...`.
4. `POST /api/v1/auth/password-reset/confirm` con ese token y la nueva contraseña.

En producción, sustituye el `logger.info` de `app/services/auth_service.py` por un envío real de email/SMS.

---

## Seguridad y robustez

| Mecanismo | Dónde está | Qué hace |
|---|---|---|
| CORS estricto | `app/main.py` + `CORS_ALLOW_ORIGINS` | Solo orígenes explícitos; sin `*` por defecto |
| Rate limiting | `app/core/rate_limit.py` | Ventana deslizante por IP+ruta; límite más bajo en auth |
| Hashing | `app/core/security.py` | Argon2 como esquema principal, verificación bcrypt |
| JWT firmados | `app/core/security.py` | HS256 con `SECRET_KEY`; valida firma, `exp` y `type` |
| Errores uniformes | `app/core/exceptions.py` | Captura HTTP, validación y excepciones no controladas |
| Health real | `app/api/routers/health.py` | `SELECT 1`; devuelve `503` si la BD no responde |
| Secrets fuera del código | `.env` + `.gitignore` | `.env` nunca se commitea |

Formato de error estándar:

```json
{
  "error": {
    "code": "INSUFFICIENT_ROLE",
    "message": "No tienes permisos para realizar esta acción.",
    "details": { "required_roles": ["admin"], "current_role": "user" }
  }
}
```

---

## Estructura del proyecto

```text
starter-kit-api/
├── .github/workflows/ci.yml          # CI: ruff + pytest
├── alembic/                          # Migraciones
│   ├── versions/0001_initial_users.py
│   ├── env.py
│   └── script.py.mako
├── app/
│   ├── api/
│   │   ├── deps.py                   # Auth bearer + require_roles (RBAC)
│   │   └── routers/                  # Capa HTTP (controllers)
│   │       ├── auth.py
│   │       ├── health.py
│   │       └── users.py
│   ├── core/                         # Config, seguridad, errores, rate limit, logs
│   │   ├── config.py
│   │   ├── exceptions.py
│   │   ├── logging.py
│   │   ├── rate_limit.py
│   │   └── security.py
│   ├── db/                           # Base declarativa y sesiones
│   │   ├── base.py
│   │   └── session.py
│   ├── models/                       # Modelos ORM
│   │   └── user.py
│   ├── repositories/                 # Acceso a datos
│   │   └── user_repository.py
│   ├── schemas/                      # Contratos Pydantic
│   │   ├── auth.py
│   │   ├── common.py
│   │   └── user.py
│   ├── services/                     # Reglas de negocio
│   │   ├── auth_service.py
│   │   └── user_service.py
│   └── main.py                       # App FastAPI, CORS, middlewares, routers, OpenAPI
├── tests/
│   ├── conftest.py                   # BD en memoria y TestClient
│   ├── integration/test_api.py       # Flujos críticos
│   └── test_import_order.py          # Regresión de import circular
├── .env.example
├── alembic.ini
├── docker-compose.yml                # API + Postgres + healthchecks
├── Dockerfile
├── pyproject.toml
└── README.md
```

---

## Arranque rápido (Docker)

1. **Entrar al proyecto**
   ```bash
   cd starter-kit-api
   ```

2. **Crear el archivo de entorno**
   ```bash
   cp .env.example .env
   ```
   > Windows PowerShell: `Copy-Item .env.example .env`

   **Importante:** cambia `SECRET_KEY` por un valor largo y aleatorio antes de producción.

3. **Levantar API + PostgreSQL**
   ```bash
   docker compose up --build
   ```

4. **Verificar**
   - Health: http://localhost:8000/health
   - Swagger: http://localhost:8000/docs
   - OpenAPI JSON: http://localhost:8000/openapi.json

El contenedor aplica migraciones automáticamente (`alembic upgrade head`) antes de iniciar Uvicorn.

Comandos útiles:

```bash
docker compose logs -f api     # ver logs (incluye tokens de reset simulados)
docker compose ps              # estado y healthchecks
docker compose stop            # detener sin borrar contenedores/volumen
docker compose start           # volver a iniciar
docker compose down -v         # borrar contenedores y volumen (¡pierde datos!)
```

---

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

---

## Variables de entorno clave

| Variable | Descripción |
|---|---|
| `SECRET_KEY` | Secreto para firmar JWT (**obligatorio**, cambiar en prod) |
| `APP_ENV` | `development`, `test` o `production` |
| `DATABASE_URL` | URL SQLAlchemy (ej. `postgresql+psycopg://user:pass@host:5432/db`) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Expiración del access token (min) |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Expiración del refresh token (días) |
| `PASSWORD_RESET_TOKEN_EXPIRE_MINUTES` | Expiración del token de recuperación |
| `CORS_ALLOW_ORIGINS` | Orígenes permitidos separados por coma (sin `*` en prod) |
| `RATE_LIMIT_DEFAULT` | Límite global (ej. `100/minute`) |
| `RATE_LIMIT_AUTH` | Límite para endpoints de auth (ej. `10/minute`) |
| `FIRST_SUPERUSER_EMAIL/PASSWORD` | (Opcional) bootstrap de admin al iniciar |

---

## Endpoints principales

Base URL: `http://localhost:8000`

### Health
- `GET /health` — verifica conexión real a PostgreSQL (`SELECT 1`). Devuelve `503` si falla.

### Auth (`/api/v1/auth`)
- `POST /register` — registro (rol `user` por defecto).
- `POST /login` — login JSON → `access_token` + `refresh_token`.
- `POST /login/form` — login compatible con OAuth2 form (botón "Authorize" de Swagger).
- `POST /refresh` — renueva el access token desde un refresh token.
- `POST /refresh/full` — rota y devuelve un nuevo par access + refresh.
- `POST /password-reset/request` — solicita reset (respuesta genérica; token en logs en dev).
- `POST /password-reset/confirm` — confirma reset con token + nueva contraseña.

### Users (`/api/v1/users`)
- `GET /me` — perfil del usuario autenticado (requiere Bearer token).
- `GET /` — lista de usuarios (**solo admin**).
- `GET /{user_id}` — detalle de usuario (**solo admin**).

La documentación interactiva con ejemplos está en `/docs`.

---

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

Usar el access token:

```bash
curl http://localhost:8000/api/v1/users/me \
  -H "Authorization: Bearer <ACCESS_TOKEN>"
```

Refrescar:

```bash
curl -X POST http://localhost:8000/api/v1/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{"refresh_token":"<REFRESH_TOKEN>"}'
```

---

## Cómo extender el starter

### Añadir una nueva entidad (ej. `Project`)

1. **Modelo:** `app/models/project.py` con `Base`.
2. **Migración:** `alembic revision --autogenerate -m "add projects"` → revisa y aplica con `alembic upgrade head`.
3. **Schemas:** `app/schemas/project.py` (`ProjectCreate`, `ProjectRead`).
4. **Repository:** `app/repositories/project_repository.py` con las consultas.
5. **Service:** `app/services/project_service.py` con las reglas de negocio.
6. **Router:** `app/api/routers/projects.py` y regístralo en `app/main.py` con `prefix="/api/v1"`.
7. **Tests:** añade casos en `tests/integration/`.

> Regla práctica: si el router empieza a tener `if` de negocio o consultas SQL, esa lógica debe bajar al service/repository.

### Añadir un nuevo rol

1. Amplía el `Literal` en `app/schemas/user.py` (`Role = Literal["admin", "user", "manager"]`).
2. Usa `Depends(require_roles("admin", "manager"))` en el endpoint correspondiente.
3. Actualiza la migración si el valor se persiste con un `Enum` real (aquí es `String`, no hace falta).

### Reemplazar el email simulado

Edita `AuthService.request_password_reset` en `app/services/auth_service.py`: sustituye `logger.info(...)` por tu proveedor (SMTP, SendGrid, etc.) y guarda el token en la BD si necesitas un solo uso.

### Rate limiting distribuido

El incluido es en memoria. Para varias réplicas, cambia `InMemoryRateLimiter` por un backend Redis y usa la IP como clave.

---

## Pruebas y lint

```bash
# Lint
ruff check .

# Tests de integración
pytest -q
```

Los tests usan SQLite en memoria y sobreescriben la dependencia de DB, por lo que **no requieren PostgreSQL** para ejecutarse. `tests/test_import_order.py` verifica además que `uvicorn app.main:app` funcione incluso cuando `app.main` es el primer módulo importado (regresión de import circular).

El workflow `.github/workflows/ci.yml` ejecuta ambos comandos en cada push y pull request.

---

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

---

## Notas de producción

- **Rate limiting:** en memoria, apto para una instancia. Usa Redis si tendrás múltiples réplicas.
- **JWT stateless:** no se pueden revocar individualmente. Si necesitas revocación inmediata, añade una denylist o tabla de sesiones.
- **Health check:** úsalo como liveness/readiness según tu orquestador. Comprueba la BD real, no solo que el proceso esté vivo.
- **Migraciones:** siempre revisa el diff de Alembic antes de aplicarlo en producción.
- **Errores:** las excepciones no controladas se loguean en servidor pero responden con un mensaje genérico (sin stacktrace al cliente).
- **Usuarios:** `is_active` permite deshabilitar cuentas sin perder el historial; no borres filas de `users` salvo que sea necesario.
