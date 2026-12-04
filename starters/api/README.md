# starter-api

A FastAPI starter template. Copy it to start a new
API — Supabase auth, SQLAlchemy, Alembic, structured logging, rate limiting,
and a full CI pipeline all pre-wired.

## Tech stack

| Layer | Choice |
|---|---|
| Framework | FastAPI |
| Language | Python 3.12 (strict mypy) |
| Database | Supabase (Postgres) |
| ORM | SQLAlchemy (async) |
| Migrations | Alembic |
| Auth | Supabase JWT middleware |
| Logging | structlog (JSON) |
| Rate limiting | slowapi |
| Testing | pytest + httpx + factory-boy |
| Linting | ruff |
| Deployment | DigitalOcean App Platform |

## Getting started

See `docs/HUMAN_GUIDE.md` for full setup instructions.

```bash
uv sync
cp .env.example .env   # fill in your Supabase credentials
uv run alembic upgrade head
uv run uvicorn src.main:app --reload
```

API: http://localhost:8000
Docs: http://localhost:8000/docs

## Project structure

```
src/
├── main.py           # App factory, middleware, routers
├── config.py         # Settings from environment
├── database.py       # SQLAlchemy engine + session
├── dependencies.py   # Shared dependency aliases (DB, RequireAuth)
├── middleware/       # Auth + logging middleware
├── routers/          # One file per resource
└── models/           # SQLAlchemy ORM models
tests/
alembic/              # Migrations
.do/app.yaml          # DigitalOcean App Platform spec
```

## Gates

`bash gates.sh` runs the convention tests and a secret scan. It does not need a database.

With the toolchain installed (`uv sync`), the full gate is:

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy src/
uv run pytest
```

`pytest` skips the database tests until `SUPABASE_TEST_URL` and `TEST_SCHEMA` are set. See `docs/HUMAN_GUIDE.md`.

Coordination for a change lives in the factory protocol (`../../protocol/signals.md` when this starter is still inside the factory), not in this service.

## Conventions

See `CLAUDE.md` for the full conventions guide used by both humans and
Claude Code agents.
