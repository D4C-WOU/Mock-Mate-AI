# Architecture

## Current implementation milestone

The intended system is a Next.js App Router frontend, a FastAPI API, and PostgreSQL with pgvector. The active implementation is at the foundation stage: frontend root shell and landing page are restored, the API exposes a liveness endpoint, and environment-based API/CORS settings are present. Authentication, persistence, document processing, retrieval, interview orchestration, and reports are not yet implemented.

The historical Express/Mongoose application remains in Git history for reference. No data migration is planned.

## Runtime boundaries

- The browser calls FastAPI using `NEXT_PUBLIC_API_BASE_URL`.
- Database and model-provider credentials belong only in backend configuration.
- PostgreSQL and pgvector are the target persistence/retrieval layer; a live connection has not been established.
- OpenRouter is the planned chat gateway; missing credentials must result in an explicit unavailable state, never fabricated output.

## Current API

- `GET /health`: liveness response. It does not check database readiness.
- FastAPI Swagger UI: `/docs` when the application is running.

## Next implementation dependencies

1. Make a supported Python runtime available and validate dependencies.
2. Implement SQLAlchemy models, async session lifecycle, and Alembic migrations.
3. Add password hashing, login, short-lived access tokens, and owner-scoped queries.
4. Build resume and job ingestion before adding retrieval and interview generation.

This document describes the current repository state and does not claim the target system is complete.
