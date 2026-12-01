# HelpDesk

Sistema multiusuario de tickets con backend **Flask + SQLAlchemy + JWT** y frontend **React 19 + TypeScript + Vite + Tailwind CSS**.

## Funcionalidad

- Registro y login con JWT; el registro público siempre crea usuarios `client`. El access token dura 15 minutos y el refresh vive en una cookie `HttpOnly`, con renovación silenciosa desde la SPA; cada refresh rota la cookie y el servidor puede revocar la sesión.
- Límites de peticiones por IP en login, registro y refresh (429 al excederse).
- Los admins pueden crear usuarios con rol y cambiar roles; no pueden degradarse a sí mismos.
- Roles `admin`, `agent` y `client` con permisos diferenciados.
- Tickets con estado, prioridad, filtros y paginación.
- Comentarios por ticket.
- Frontend SPA con contexto de autenticación, errores de validación, directorio de usuarios para admins y ruta 404.
- Migraciones con Flask-Migrate y despliegue con Docker Compose + PostgreSQL + Gunicorn.

## Estructura

```text
backend/            API Flask, modelos, servicios, migraciones y tests
frontend/           SPA React + Vite + Tailwind
docker-compose.yml  PostgreSQL + backend con Gunicorn
AGENTS.md           Instrucciones para asistentes y agentes del repositorio
```

## Requisitos

- Python 3.12
- Node.js 20+ (probado con Node 22)
- Docker Compose (opcional, para el despliegue con PostgreSQL)

## Backend local

```bash
source backend/venv/bin/activate
cp backend/.env.example backend/.env
pytest
cd backend
flask --app app db upgrade
flask --app app run --debug --port 5000
```

Antes del primer arranque, `flask db upgrade` crea `backend/instance/helpdesk.db` desde las migraciones. Para generar o aplicar cambios de esquema usa los comandos de la sección [Migraciones](#migraciones).

## Frontend local

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

El cliente HTTP usa `VITE_API_URL` (por defecto `http://localhost:5000/api`). El refresh viaja en una cookie `HttpOnly`, así que el SPA y la API deben compartir host (`localhost` o `127.0.0.1`) y `CORS_ORIGINS` debe listar el origen exacto del frontend; `*` no sirve con credenciales.

Para instalar el navegador de las pruebas E2E (requiere permisos de administrador para las bibliotecas del sistema):

```bash
npx playwright install --with-deps chromium
```

## Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

El compose levanta PostgreSQL 16 y el backend con Gunicorn en `http://localhost:5000`. Antes de arrancar Gunicorn aplica `flask db upgrade` automáticamente. El frontend puede ejecutarse en local con `npm run dev`; `CORS_ORIGINS` permite `http://localhost:5173` por defecto. Como el compose local sirve HTTP, usa `JWT_COOKIE_SECURE=false`; detrás de HTTPS cámbialo a `true`. El rate limiting usa memoria por worker por defecto; con los dos workers de Gunicorn configura `RATELIMIT_STORAGE_URI=redis://host:6379` para compartir los límites.

## Migraciones

El esquema versionado vive en `backend/migrations/versions/` y la revisión inicial es `ea26a6ef442b`.

```bash
cd backend
flask --app app db upgrade
flask --app app db migrate -m "descripción del cambio"
flask --app app db downgrade
```

En desarrollo y producción el esquema se aplica con `flask db upgrade`; solo los tests usan `db.create_all()` sobre una base SQLite en memoria. Si una base de desarrollo antigua tiene tablas pero no `alembic_version`, ejecuta una vez `flask db stamp head` antes de seguir usando migraciones.

## API

| Método | Ruta | Descripción |
| --- | --- | --- |
| POST | `/api/auth/register` | Registro (siempre rol `client`) |
| POST | `/api/auth/login` | Login; devuelve el access token y fija la cookie de refresh |
| POST | `/api/auth/refresh` | Nuevo access token y rotación de la cookie de refresh (requiere `X-CSRF-TOKEN`) |
| POST | `/api/auth/logout` | Revoca el refresh actual y elimina las cookies de sesión |
| GET | `/api/auth/me` | Usuario autenticado |
| GET | `/api/users/` | Listado de usuarios (admin) |
| POST | `/api/users/` | Creación de usuario con rol (admin) |
| PATCH | `/api/users/<id>` | Cambio de rol (admin) |
| GET | `/api/users/assignees` | Usuarios asignables (admin/agent) |
| GET/POST | `/api/tickets/` | Listado paginado / creación |
| GET/PATCH | `/api/tickets/<id>` | Detalle / actualización (`assignee_id: null` desasigna) |
| GET/POST | `/api/tickets/<id>/comments` | Listado / creación de comentarios |
| GET | `/health` | Healthcheck |

`/api/auth/login`, `/api/auth/register` y `/api/auth/refresh` están limitados por IP (10, 5 y 60 peticiones por minuto); al exceder el límite devuelven `429 {"error": "too many requests"}`.

Los JWT aceptan 10 segundos de desfase de reloj (`JWT_DECODE_LEEWAY`, configurable) para que un token recién emitido no se rechace si el host sincroniza su hora hacia atrás.

Cada refresh rota la cookie y guarda su `jti` en `refresh_tokens`; si un token ya rotado o cerrado se reutiliza, la API responde `401` y revoca todas las sesiones de ese usuario. `logout` revoca solo la sesión actual. Los refresh emitidos antes de existir esta tabla dejan de valer, así que tras desplegar el cambio cada usuario debe iniciar sesión una vez.

Los errores de validación devuelven `422` con `{"errors": {...}}`; el resto de errores usan `{"error": "..."}` (`400`, `401`, `403`, `404`, `409`, `500`). Un admin no puede cambiar su propio rol a `agent` o `client`: la respuesta es `400` con `{"error": "admins cannot demote themselves"}`.

## Tests y verificación

```bash
source backend/venv/bin/activate
pytest
pytest --cov=app --cov-report=term-missing

cd frontend
npm test
npm run lint
npm run build
npm run test:e2e
```

Actualmente pasan **67 tests** en el backend. El frontend tiene 18 tests unitarios con Vitest y React Testing Library, y una suite E2E con Playwright (42 pruebas: escritorio y móvil) que usa una copia desechable de la base de desarrollo y levanta sus propios servidores en los puertos 5001 y 5174; no modifica la base ni los servidores locales. La verificación del frontend es `npm test` + lint + build + E2E.

Las fechas de la API se serializan siempre como ISO 8601 en UTC (`+00:00`). Los valores antiguos sin zona se interpretan como UTC; la migración `c4f1a9b2d7e3` actualiza las filas existentes y las columnas pasan a `DateTime(timezone=True)`.
