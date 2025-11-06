# Copilot Instructions for FreshScoop

## Project Overview
FreshScoop is a microservices-based news aggregation and analysis platform. It consists of:
- **Frontend**: Next.js (TypeScript, React, Tailwind CSS)
- **Backend**: FastAPI (Python, SQLAlchemy)
- **Database**: PostgreSQL (with pg_trgm extension)
- **Background Workers**: Python scripts for feed processing

## Key Directories
- `frontend/`: Next.js app. Main logic in `src/app/`, services in `src/services/`, UI in `public/` and `components/`.
- `backend/`: FastAPI app. API endpoints in `app/api/`, business logic in `app/services/`, schemas in `app/schemas/`, DB models in `app/database/`.
- `docker-compose.yml`: Orchestrates frontend, backend, and database for local/dev use.

## Developer Workflows
- **Start full stack (recommended):**
  - `docker-compose up -d` (from repo root)
- **Backend local dev:**
  - `cd backend && run_local.bat` (Windows) or `run_local.sh` (Linux/macOS)
- **Frontend local dev:**
  - `cd frontend && npm install && npm run dev`
- **Database setup:**
  - Ensure PostgreSQL is running, with `pg_trgm` enabled
  - Use `init-db.sql` for schema setup
- **Testing:**
  - Backend: `pytest` or run scripts in `backend/`
  - Frontend: Use built-in Next.js testing tools

## Patterns & Conventions
- **API communication:** Frontend uses Axios, endpoints configured via `NEXT_PUBLIC_API_URL`.
- **Error handling:** Frontend displays user-friendly errors, see `auth/login/page.tsx` for patterns.
- **Authentication:** JWT-based, handled in backend and via `authService` in frontend.
- **ML/Analysis:** ML models/scripts in `backend/app/ml/` and `scripts/`.
- **Environment variables:** Use `.env` for secrets/config, see Docker setup in README.

## Integration Points
- **Frontend <-> Backend:** REST API, documented at `/api/docs` (FastAPI Swagger UI)
- **Database:** SQLAlchemy ORM, migrations via `run_migrations.py`
- **Background jobs:** Python scripts for article analysis, feed updates

## Examples
- To add a new API endpoint: create in `backend/app/api/`, add schema in `schemas/`, logic in `services/`
- To add a new frontend page: create in `frontend/src/app/`, use services from `frontend/src/services/`
- To debug login: see error handling in `frontend/src/app/auth/login/page.tsx`

## Tips for AI Agents
- Always check for existing service, schema, and API patterns before adding new code
- Use Docker Compose for consistent local dev environment
- Reference README for setup and architecture details
- Prefer updating existing conventions over introducing new ones

---
For questions or unclear patterns, ask for feedback or clarification from maintainers.
