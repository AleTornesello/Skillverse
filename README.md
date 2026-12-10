# Skillverse

Discover and browse AI agents and skills published in public GitHub repositories.

- `backend/`: Python 3.12 + FastAPI REST API (and, later, the GitHub indexer), backed by MongoDB.
- `frontend/`: React + TypeScript web app built with Vite.

## How the pieces fit

All API routes live under `/api/v1` (OpenAPI schema at `/api/v1/openapi.json`, docs at
`/api/v1/docs`). In production the backend also serves the built web app: when `WEB_DIST_DIR`
points to `frontend/dist`, every non-API path returns the matching static file or falls back to
`index.html` for client-side routing. In development, the Vite dev server serves the web app and
proxies `/api` to the backend.

## Local development

With Docker:

```bash
docker compose up --build
# web app: http://localhost:5173   API: http://localhost:8000/api/v1/health
```

Without Docker (needs a MongoDB on `localhost:27017`, [uv](https://docs.astral.sh/uv/) and Node 22+):

```bash
cd backend && cp .env.example .env && uv sync && uv run fastapi dev app/main.py
cd frontend && npm install && npm run dev
```

## Production image

```bash
docker build -t skillverse .
docker run -p 8000:8000 -e MONGODB_URI=mongodb://... skillverse
# web app and API both on http://localhost:8000
```

## Quality gates

```bash
# backend/
uv run ruff check . && uv run ruff format --check . && uv run mypy app && uv run pytest
# frontend/
npm run lint && npm run build && npm run test
npm run gen:api   # regenerate API types (backend must be running on :8000)
```
