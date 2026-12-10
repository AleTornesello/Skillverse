# Skillverse

Discover and browse AI agents and skills published in public GitHub repositories.

- `backend/`: Python 3.12 + FastAPI, backed by MongoDB. It has two blocks:
  - the **GitHub scanner** (`app/scan.py`, `app/services/indexer.py`, `app/integrations/github/`),
    a job triggered by cron that finds and indexes skills and agents;
  - the **web API** (`app/api/`), read-only endpoints used by the web app.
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

## GitHub scanner

The scanner discovers public repositories with GitHub code search "dorks" (default:
`path:.claude/agents` and `filename:SKILL.md`, configurable with `GITHUB_SCAN_QUERIES`), then reads
each repository's tree at the head of its default branch and indexes:

- **skills**: every `SKILL.md` file;
- **agents**: Markdown files inside an `agents/` directory (e.g. `.claude/agents/*.md`,
  `.github/agents/*.md`) that have frontmatter with a `name` or `description`.

For each item it stores the full text, the frontmatter, the category (frontmatter `category`,
otherwise `uncategorized`), the tool it is written for (from the directory: `.claude` → Claude
Code, `.github` → GitHub Copilot, `.codex` → Codex, …) and the AI model family it targets (Claude,
GPT, Gemini, DeepSeek, Qwen, Llama, Mistral, Grok), inferred from the frontmatter `model` field or
else from the tool. Repositories whose head commit has not changed since the last scan are
skipped, and items whose file was deleted are removed. Every run is recorded in `index_jobs`.

Code search requires a GitHub token (`GITHUB_TOKEN`, no scopes needed). Run one scan with:

```bash
cd backend && GITHUB_TOKEN=... uv run python -m app.scan          # --force re-indexes everything
# or, with Docker:
GITHUB_TOKEN=... docker compose run --rm indexer
```

For now the trigger is a cron job, for example every six hours:

```cron
0 */6 * * * cd /srv/skillverse && GITHUB_TOKEN=... docker compose run --rm indexer
```

## Web API

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/categories?kind=agent\|skill` | Categories with item counts |
| `GET /api/v1/agents`, `GET /api/v1/skills` | Paginated list; filters `category`, `model_family`, `q`; `sort` |
| `GET /api/v1/agents/{id}`, `GET /api/v1/skills/{id}` | One item with its full text |
| `GET /api/v1/repositories/{owner}/{name}` | Project detail |
| `GET /api/v1/repositories/{owner}/{name}/agents` (or `/skills`) | The project's items, by category |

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
# Repository tests against MongoDB run only when one is reachable on MONGODB_URI (they use
# the `skillverse_test` database); start one with `docker compose up -d mongo`.
# frontend/
npm run lint && npm run build && npm run test
npm run gen:api   # regenerate API types (backend must be running on :8000)
```
