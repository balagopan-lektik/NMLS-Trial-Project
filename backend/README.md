# FastAPI backend

## Configure and run

Install the backend dependencies from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Copy the repository's `.env.example` to `.env` and set `DATABASE_URL` to the existing PostgreSQL application database. `FRONTEND_ORIGINS` must contain the exact Vite origin. For local development:

```powershell
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m uvicorn lektik_api.main:app --app-dir backend --env-file .env --reload --port 8000
```

Before starting the API, apply `migrations/005_fastapi_sessions.sql` to the application database. The API uses the existing `users` and NMLS tables and stores its opaque, expiring sessions in `fastapi_sessions`. Configure `SESSION_COOKIE_SECURE=true` when serving the API over HTTPS.

## Seed an administrator

Set `DATABASE_URL`, `ADMIN_USERNAME`, and `ADMIN_PASSWORD` in a local, Git-ignored `.env.admin` file. From the repository root, run:

```powershell
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m dotenv -f .env.admin run -- .\.venv\Scripts\python.exe -m lektik_api.admin_seed
```

The seed stores a bcrypt hash, assigns the `admin` role, and does not change an existing account. Do not put credentials in source files or command arguments.

## Test

Set `TEST_DATABASE_URL` to the dedicated test database, then run:

```powershell
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m pytest backend\tests -q
```

The integration tests apply the FastAPI session migration to the test database and create uniquely named accounts for their cases.
