# Migration baseline

Recorded 2026-12-16 before implementation work on branch `feat/fastapi-postgres-foundation`.

## Repository state

- Existing worktree contained staged changes: none observed.
- Existing worktree contained modified tracked files: `.gitignore`, frontend package manifest/lockfile, and the frontend root shell/API/auth files.
- Existing worktree contained deleted tracked Express/Mongoose backend files. Their source remains available in Git history and is retained as reference.
- The worktree contained many untracked FastAPI and frontend migration files. Inspection found the new backend modules, route-group pages, hooks, services, and replacement root shell files to be zero bytes. They are preserved and will be populated as implementation proceeds.
- An untracked file named `how HEADpackage.json` is present; contents resemble a package manifest and it is left untouched pending confirmation that it is an accidental artifact.
- No historical MongoDB data migration is planned, per the product decision.

## Versions and local tools

- Frontend manifest: Next.js 16.2.2, React 19.2.4, Tailwind CSS 4, Axios, React Hook Form, Zod, Lucide React.
- Backend `requirements.txt` was empty. `requirements-lock.txt` lists FastAPI, SQLAlchemy, Alembic, asyncpg, pgvector, Pydantic, PyJWT, Argon2, PDF/DOCX parsers, pytest, and Ruff.
- `backend/.venv` exists but its Python executable resolves to an inaccessible Python 3.13 installation, so its `python -m pip check` could not run.
- PostgreSQL 18 `psql.exe` is available. The service/database readiness and pgvector extension have not been verified in this phase.
- Frontend lint was run and failed at `src/app/login/page.jsx:183` for an unescaped apostrophe.

## Known migration risks

- Current active backend has no executable FastAPI code yet; historical Express backend files are deleted from the worktree.
- Frontend root layout, landing page, styles, API client, and auth helper are empty.
- Route groups duplicate existing `/login` and `/dashboard` URLs if both are populated.
- Historical Express implementation had authentication and resource-ownership defects documented in the audit; it is not the target implementation.
- `frontend/src/lib/config.js` hardcodes the historical Render backend URL.
- Ignored `frontend/.env` contains a `MONGODB_URI` variable name. Its value was not inspected or copied.
- No CI workflows, Docker Compose file, or populated migrations were found.

## Baseline scope

No project source was modified during this baseline inspection. Implementation will proceed on this branch, preserving the existing worktree and avoiding destructive database operations.
