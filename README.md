# Skillverse

Discover and browse AI agents, skills and agentic workflows published in public GitHub
repositories.

- `backend/`: Python 3.12 + FastAPI, backed by MongoDB. It has two blocks:
  - the **GitHub scanner** (`app/scan.py`, `app/services/indexer.py`, `app/integrations/github/`),
    a job started by hand that finds and indexes skills, agents and agentic workflows;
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

The scanner discovers public repositories with GitHub code search "dorks", which admins manage (see
[Scan queries](#scan-queries); a new site starts with `path:.claude/agents`, `filename:SKILL.md` and
`path:.github/workflows extension:md`), then reads each repository's tree at the head of its default branch and indexes:

- **skills**: every `SKILL.md` file;
- **agents**: Markdown files inside an `agents/` directory (e.g. `.claude/agents/*.md`,
  `.github/agents/*.md`) that have frontmatter with a `name` or `description`;
- **agentic workflows**: [GitHub Agentic Workflows](https://github.github.com/gh-aw/), Markdown
  files directly in `.github/workflows/` (next to the `.lock.yml` that `gh aw compile` makes from
  them) whose frontmatter declares `on:`. Their triggers, schedules, engine (`copilot`, `claude`,
  `codex`, `gemini`), tools, safe outputs and permissions are stored in a `workflow` field; their
  model family follows the engine (Copilot when none is set). Files in subfolders such as
  `shared/` are imports, not workflows, and are skipped.

Each enabled query may fill an equal part of `GITHUB_MAX_REPOSITORIES_PER_SCAN` (what one leaves unused
goes to the next), so a query with many results cannot crowd out the others.

Scans are small and frequent. Each one reads `GITHUB_SEARCH_MAX_PAGES` (default 2) pages of 50
results per query, continuing after the pages the previous scan read, and starts over after a
query's last result. GitHub returns at most 1,000 results per query, so a full pass takes ten
completed scans. When the time budget or the rate limit stops a scan, the next one first indexes the
repositories that were left, then moves on. The position is stored in `index_jobs` (`progress`).

Scans stay within [GitHub's rate
limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api):

| Limit | GitHub allows | What a scan does |
|---|---|---|
| Calls an hour, per token | 5,000 | stops when `GITHUB_RATE_LIMIT_RESERVE` (default 500) are left; downloads use the same token |
| Code searches a minute | 10 | waits for the next minute once they are used up |
| Calls a minute | 900 | makes 450 at most |
| Calls at the same time | 100 | makes one at a time |

When GitHub still refuses a call, the scan waits as long as GitHub asks (a minute, then two, if it
does not say) or, if that is more than `GITHUB_MAX_BACKOFF_SECONDS`, ends as `partial`.

One scan can read other results, without changing the configuration or deploying:

```bash
curl -X POST -H "Authorization: Bearer $CRON_SECRET" \
  "https://<site>/api/v1/index-jobs?start_page=1&pages=4&page_size=100"
```

Every parameter is optional: `start_page` (default: where the previous scan stopped; later scans
continue from there), `pages` per query (1 to 10) and `page_size` (1 to 100, default 50). GitHub
allows ten searches a minute, so many pages leave less of the time budget for indexing; what is
left waits for the next scan. `GITHUB_MAX_REPOSITORIES_PER_SCAN` still applies.

`queries` limits the scan to some of the enabled queries, by their id, shown at
`/admin/scan-queries`.
Repeat it to pick several: `?queries=<id>&queries=<id>`. The other queries keep their items and
their position.

Admins can start the same kind of scan, with the same parameters, from the **Start a scan** form at
`/admin/index-jobs`. It needs `GITHUB_TOKEN` but not `CRON_SECRET`. The API answers at once and the
scan runs in the background; it is refused while another scan runs.

Only files that match at least one query are indexed: each file path is checked against the
`path:`, `filename:` and `extension:` qualifiers of the queries (`-path:` excludes, `path:/x` is
anchored at the root). With `path:.claude/agents` as the only query, for example, only agents
under `.claude/agents/` are indexed, not the repository's other skills and agents. Terms that a
path cannot answer (free text, `language:`…) are ignored.

### Scan queries

Admins add, edit, disable and remove the queries at `/admin/scan-queries`. They are stored in
`scan_queries` and apply from the next scan on:

- **disabled** queries are not searched, but the items they found stay, and enabling one continues
  where it stopped;
- when a query is **edited or removed**, the next scan deletes the items that no query, enabled or
  not, matches any more, and the repositories left without items;
- when a query is **added, edited or removed**, the following scans re-index every repository as they
  find it.

A scan does not run without an enabled query. `GITHUB_SCAN_QUERIES`, which used to hold the queries,
is no longer read: migration `0011` copies it to the database when the API starts, or stores the
default queries if it is not set. Delete the variable after that. `python -m app.scan` does not apply
migrations, so start the API, or run `python -m app.migrate`, before the first scan of a new database.

The same definition is often committed once per tool (`.claude/skills/x/SKILL.md`,
`.cursor/skills/x/SKILL.md`, `.opencode/skills/x/SKILL.md`). Copies in the same repository with
the same name and body are listed as **one** item: the API returns its `variants` (every file,
with its tool and link) and the `model_families` it targets across them.

For each item it stores the full text, the frontmatter, the category, the tool it is written for (from the directory: `.claude` → Claude
Code, `.github` → GitHub Copilot, `.codex` → Codex, …) and the AI model family it targets (Claude,
GPT, Gemini, DeepSeek, Qwen, Llama, Mistral, Grok), inferred from the frontmatter `model` field or
else from the tool. Everything under a `.github/` folder is marked as GitHub Copilot (model family
`copilot`), everything under `.cursor/` as Cursor (`cursor`), everything under `.opencode/` as
opencode (`opencode`), everything under `.qoder/` as Qoder (`qoder`) and everything under
`antigravity/`, `.antigravity/` or `.agent/` (Antigravity's own workspace folder) as Google
Antigravity (`antigravity`), whatever model it names.
The category comes from the item's **name** alone, so every item lands in one fixed set of
categories (`testing`, `security`, `frontend`, `agent-workflows`, …; see
`backend/app/services/categories.py`). The name is split into words (any casing; common Italian,
Spanish, Portuguese and Turkish words are translated) and matched against each category's
keywords. When no category clearly wins, the item stays `uncategorized` rather than being guessed.
A `category:` key in the frontmatter is kept in `frontmatter` but no longer decides the category.

Large categories are divided further, again by name, into sub-categories (`testing` into
`unit-tests-tdd`, `end-to-end-browser`, …; see `backend/app/services/subcategories.py`). Items that fit
none go to `general`; categories without clear divisions, such as `games`, have no sub-categories.
After changing either list, add a migration that calls `refresh_categories`, as `0010` does.
Repositories whose head commit has not changed since the last scan are skipped, and items whose file was deleted are removed. Every run is recorded in `index_jobs`, with one trace per query (`query_traces`): its state (`pending`, `running`, `succeeded`, `partial` when the rate limit stopped it, `failed`, or `skipped` when the scan ended or had enough repositories before its turn), times, result pages read, matches on GitHub, new repositories and error. Traces are saved as each query starts and ends.

Code search requires a GitHub token (`GITHUB_TOKEN`, no scopes needed). Run one scan with:

```bash
cd backend && GITHUB_TOKEN=... uv run python -m app.scan          # --force re-indexes unchanged repositories too
# or, with Docker:
GITHUB_TOKEN=... docker compose run --rm indexer
```

Scans never start on their own. To repeat them on your own server, add a cron job, for example every
two hours:

```cron
0 */2 * * * cd /srv/skillverse && GITHUB_TOKEN=... docker compose run --rm indexer
```

## Web API

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/categories?kind=agent\|skill\|workflow` | Categories and their sub-categories, with item counts |
| `GET /api/v1/agents`, `GET /api/v1/skills`, `GET /api/v1/workflows` | Paginated list; filters `category`, `subcategory`, `model_family`, `q`; `sort`; `per_repo` spreads results so one repository cannot fill a page |
| `GET /api/v1/{agents,skills,workflows}/{id}` | One item with its full text (workflows also carry `workflow`: triggers, engine, tools…) |
| `GET /api/v1/{agents,skills,workflows}/{id}/download` | The item's file (a zip of a skill's folder) |
| `GET /api/v1/repositories/{owner}/{name}` | Project detail |
| `GET /api/v1/repositories/{owner}/{name}/agents` (or `/skills`, `/workflows`) | The project's items, by category |
| `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/logout` | Optional accounts: sign up / in with a username and password, sign out |
| `GET /api/v1/auth/me` | The signed-in user (401 for anonymous visitors) |
| `DELETE /api/v1/auth/me` | Deletes the signed-in user's account and ends all of its sessions |
| `GET /api/v1/auth/providers` | Configured social sign-in providers (Google) |
| `GET /api/v1/auth/oauth/{provider}/authorize?next=/path` | Starts a social sign-in (the browser navigates here) |
| `GET /api/v1/index-jobs` | Every scan with its status, counts, error and the trace of each query, newest first (admins only) |
| `GET /api/v1/index-jobs/options` | Queries, defaults and limits to start a scan with (admins only) |
| `POST /api/v1/index-jobs/manual` | Starts a scan in the background: `start_page`, `pages`, `page_size`, `queries` (admins only) |
| `GET /api/v1/scan-queries`, `POST /api/v1/scan-queries` | Lists the scan queries, or adds one: `query`, `enabled` (admins only) |
| `PATCH /api/v1/scan-queries/{id}`, `DELETE /api/v1/scan-queries/{id}` | Edits, enables or disables a scan query, or removes it (admins only) |
| `POST /api/v1/reports` | Reports a problem with an item: `kind`, `item_id`, `reason` (`malicious`, `broken`, `misleading`, `inappropriate`, `copyright`) and an optional `message` of up to 200 characters. Needs no account; 10 an hour per IP address |
| `GET /api/v1/reports` | Every report, last sent first (admins only) |
| `PUT /api/v1/reports/{id}/read`, `DELETE /api/v1/reports/{id}/read` | Marks a report as read, or as unread (admins only) |
| `GET /api/v1/stats` | Platform stats for the `/stats` page: totals per kind, top categories, models, tools, workflow engines, languages, recent activity, weekly catalog growth, most starred and largest repositories (cached for 5 minutes) |

## Reports

Visitors report an item with the **Report** button on its page, and admins read the reports at
`/admin/reports`. A report stays unread until an admin presses **Mark
as read**. A signed-in user has one report per item: sending another replaces it and makes it
unread again. Deleting the account deletes its reports.

As no account is needed, each IP address may send 10 reports an hour (`app/services/reports.py`).
The counters live in `rate_limits` under a hash of the address keyed with `AUTH_SECRET`, and a TTL
index deletes them when the hour ends. Set `AUTH_SECRET` even without social sign-in: without it,
the hash is easy to reverse. On Vercel the address comes from the `x-vercel-forwarded-for` header,
which Vercel sets itself. Behind another reverse proxy, set uvicorn's `FORWARDED_ALLOW_IPS` to the
proxy's address, or all visitors share one limit.

## Accounts and sign-in

Signing in is optional: every page and endpoint works anonymously. Accounts exist for the
user-only actions that will come later.

- **Username and password**: 3 to 32 letters, digits, `_` or `-` (unique regardless of case) and
  a password of 8 to 128 characters, hashed with scrypt. No email is collected, so there is no
  password reset yet.
- **Social sign-in** (Google today): OAuth 2.0 authorization code flow with PKCE and a signed,
  ten-minute state cookie. A first sign-in creates an account with a username derived from the
  email; the provider's account id (not the email) links it afterwards.
- **Sessions**: a random token in an HttpOnly, Secure, `SameSite=Lax` cookie
  (`skillverse_session`); MongoDB keeps only its SHA-256 hash in `sessions`, which a TTL index
  expires after `AUTH_SESSION_DAYS`. Signing out deletes the session.
- **Guarding an endpoint**: add `user: RequiredUserDep` to its parameters (or
  `dependencies=[Depends(require_user)]` to a router); anonymous calls get 401 `unauthorized`.
  `CurrentUserDep` gives the user or `None` where sign-in only changes the answer. In the web app,
  wrap a route's element in `<RequireAuth>` to send anonymous visitors to `/login`.
- **Roles**: every account is a `user`; an operator can make it an `admin`, who also sees every
  index job, and starts scans, at `/admin/index-jobs`, manages the scan queries at
  `/admin/scan-queries`, and reads reports at `/admin/reports`. They are sections of the admin page, `/admin` (linked in the account menu); its menu shows the ones
  the user's permissions allow, listed in `frontend/src/lib/admin.ts`. The role and its permissions are in
  `GET /api/v1/auth/me`. To change a role (it applies at once, no new sign-in needed), run this
  against the site's database:

  ```bash
  cd backend && uv run python -m app.set_role <username> admin   # or `user` to undo
  ```
- **Permissions**: `backend/app/core/permissions.py` lists the permissions and which role has them.
  Guard an endpoint with `dependencies=[Depends(require_permission(Permission.X))]`; users without
  the permission get 403 `forbidden`. Add a permission there first (admins get every permission).
- **Adding a provider** (e.g. GitHub, Facebook): subclass `OAuthProvider` in
  `backend/app/integrations/oauth/`, add its client id and secret to `Settings` and
  `.env.example`, and register it in `registry.py`. The web app shows a button for every provider
  `GET /api/v1/auth/providers` lists.

### Privacy and legal pages

Because accounts store personal data, the web app has a privacy policy (`/privacy`, including the
cookies used) and terms of use (`/terms`), linked from the footer and the sign-in pages, and a
private account page (`/account`) where users delete their account (GDPR right to erasure). The
operator's name and the contact email for privacy requests come from `VITE_LEGAL_CONTROLLER_NAME`
and `VITE_LEGAL_CONTACT_EMAIL` at build time. Update the pages (and `LEGAL_LAST_UPDATED` in
`frontend/src/lib/legal.ts`) whenever the data collected, the cookies or the providers change.
Only technical cookies are used, so there is no consent banner; adding analytics or other
optional cookies would require one.

### Setting up Google sign-in

1. In [Google Cloud Console](https://console.cloud.google.com/apis/credentials), configure the
   OAuth consent screen (External, scopes `openid`, `email`, `profile`), then create an
   *OAuth client ID* of type *Web application*.
2. Add the authorized redirect URI `https://<your-domain>/api/v1/auth/oauth/google/callback`
   (and `http://localhost:5173/api/v1/auth/oauth/google/callback` for local development with
   the Vite dev server). The host must be the one in `PUBLIC_SITE_URL` (or the Vercel
   production domain), so social sign-in does not work on Vercel preview URLs.
3. Set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` and `AUTH_SECRET` on the API.

## SEO and link previews

Every page has its own title, description, canonical URL, Open Graph and Twitter card tags, and
all of them share one preview image (`frontend/public/og-image.png`, 1200x630, about 115 KB, which
fits WhatsApp's 300 KB/600 KB limit and Telegram's large preview).

- `frontend/index.html` holds the home page defaults; `%SITE_URL%` is filled at build time from
  `VITE_SITE_URL`, or on Vercel from the production domain.
- In the browser, `usePageMeta` (`frontend/src/lib/usePageMeta.ts`) updates the tags on each route.
- Link preview crawlers (WhatsApp, Telegram, Slack, Facebook, X, LinkedIn, Discord…) do not run
  JavaScript, so the API answers the page URLs for them (`backend/app/api/pages.py`): on Vercel,
  `vercel.json` sends requests from those user agents for `/agents`, `/skills`, `/workflows`, `/stats`, category pages
  and project pages to the `api` service. A shared link to one item (`?kind=…&item=…`) previews
  that item. When the API serves the web app itself (`WEB_DIST_DIR`), every visitor gets the app's
  `index.html` with the page's tags filled in.
- `GET /robots.txt` and `GET /sitemap.xml` (home, kind and category pages, stats, every project) are
  served by the API.

Previews are cached by the apps: to refresh one, use Telegram's
[@WebpageBot](https://t.me/WebpageBot) or Facebook's
[Sharing Debugger](https://developers.facebook.com/tools/debug/); WhatsApp keeps previews on the device,
so a link shared again may show the old one for a while.

## Production image

```bash
docker build -t skillverse .
docker run -p 8000:8000 -e MONGODB_URI=mongodb://... skillverse
# web app and API both on http://localhost:8000
```

## Deploying to Vercel

`vercel.json` deploys the repository as one Vercel project with two
[services](https://vercel.com/docs/services) (a Beta feature):

- `web`: the Vite build of `frontend/`, served from the CDN, with an `index.html` fallback for
  client-side routes;
- `api`: the FastAPI app in `backend/` as a Python function, receiving every `/api/*` request.

Both share one domain, so leave `VITE_API_BASE_URL` unset. No scan is scheduled: start one from the
**Start a scan** form at `/admin/index-jobs`, or call `POST /api/v1/index-jobs` with
`Authorization: Bearer <CRON_SECRET>`. Both run the same scan as `python -m app.scan`. A function
may run for at most 300 s on Hobby, so set `GITHUB_SCAN_TIME_BUDGET_SECONDS` below that: the scan
then ends as `partial` and the next one you start continues, skipping repositories that did not
change.

MongoDB must be reachable from Vercel (e.g. MongoDB Atlas with network access open to
`0.0.0.0/0`, since Vercel functions have no fixed IPs).

Environment variables (Project Settings → Environment Variables):

| Variable | Required | Example |
|---|---|---|
| `MONGODB_URI` | yes | `mongodb+srv://user:pass@cluster0.abcde.mongodb.net/?retryWrites=true&w=majority` |
| `MONGODB_DB_NAME` | yes (defaults to `skillverse`) | `skillverse` |
| `GITHUB_TOKEN` | yes, for scans | `github_pat_...` (no scopes needed) |
| `CRON_SECRET` | only to start scans with `curl` | output of `openssl rand -hex 32` |
| `GITHUB_SCAN_TIME_BUDGET_SECONDS` | recommended | `240` |
| `GITHUB_MAX_BACKOFF_SECONDS` | recommended | `30` |
| `GITHUB_RATE_LIMIT_RESERVE` | no | `500` |
| `GITHUB_SEARCH_MAX_PAGES` | no | `2` |
| `GITHUB_MAX_REPOSITORIES_PER_SCAN` | no | `200` |
| `GITHUB_MAX_FILE_BYTES` | no | `262144` |
| `GITHUB_API_URL` | no | `https://api.github.com` |
| `AUTH_SECRET` | yes, for Google sign-in and to protect the IP hashes that limit reports | output of `openssl rand -hex 32` |
| `GOOGLE_CLIENT_ID` | for Google sign-in | `1234-abc.apps.googleusercontent.com` |
| `GOOGLE_CLIENT_SECRET` | for Google sign-in | `GOCSPX-...` |
| `AUTH_SESSION_DAYS` | no | `30` |
| `LOG_LEVEL` | no | `INFO` |
| `VITE_LEGAL_CONTACT_EMAIL` | yes (GDPR contact) | `privacy@skillverse.example` |
| `VITE_LEGAL_CONTROLLER_NAME` | no (defaults to `Alessandro Tornesello`) | `Alessandro Tornesello` |
| `PUBLIC_SITE_URL`, `VITE_SITE_URL` | no (default: the production domain) | `https://skillverse.example` |

Do not set `WEB_DIST_DIR` or `VITE_API_BASE_URL` on Vercel: the `web` service serves the app and
the API is on the same origin.

## Database migrations

Changes to the shape of stored documents come with a migration in `backend/migrations/`: a file
named `NNNN_description.py` that defines an idempotent `async def migrate(db)`.

The API applies pending migrations, in order, every time it starts (including each Vercel cold
start), so a deploy needs no manual step:

- applied migrations are recorded in the `schema_migrations` collection, so a start with nothing
  pending costs one small query;
- a lock in `migration_locks` (15-minute lease) makes sure only one process runs them; other
  processes that start meanwhile serve requests without waiting;
- a failed migration is logged and retried on the next start, while the API keeps serving the
  current data.

Set `RUN_MIGRATIONS_ON_STARTUP=false` to turn this off, and apply them by hand with:

```bash
cd backend && uv run python -m app.migrate
```

## Logging

The backend writes one JSON object per line to stderr. `LOG_LEVEL` (default `INFO`) applies to our own
code; libraries log only warnings and errors, at any level. What is logged:

- each request: method, route template (`/api/v1/skills/{item_id}`), status, duration, and the error
  code if it failed. Health checks and the web app's files only at `DEBUG`;
- unexpected errors, with their traceback but without the exception's message;
- accounts created and deleted, without saying whose, and failed OAuth sign-ins;
- scans: start, finish with counts and duration, and why one stopped early. `job_id` is the scan's
  `_id` in `index_jobs`;
- waits for GitHub's rate limits, downloads GitHub could not serve, and migrations.

Logs hold no personal data, so they need no handling for GDPR requests. **Never log** usernames, user
ids, emails, IP addresses, browsers, tokens, search terms, requested URLs, or repository names and
file paths (a repository's owner is often a person). Log a count, a status or an error code instead.
This covers the application's logs only: the hosting provider keeps its own request logs.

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

## Mutation testing

Mutation testing makes small changes ("mutants") to the code, such as flipping a `<` or dropping a
`not`, and reruns the tests against each one. A mutant the tests catch is *killed*; one they miss
*survives* and points at behaviour no test checks. It is slow, so it is not part of the quality gates
and no score is enforced yet.

Only business logic is mutated:

- **Backend** ([mutmut](https://github.com/boxed/mutmut)): `app/services/` and the GitHub
  `parsers.py` / `query.py`. Configured under `[tool.mutmut]` in `backend/pyproject.toml`.
  The MongoDB repository tests are left out, and so are `logger.*(...)` calls (log text is not
  behaviour the tests check).
- **Frontend** ([Stryker](https://stryker-mutator.io/) with its Vitest runner): `src/lib/` (minus
  data-only modules such as the logo maps) and hooks under `src/features/`. Configured in
  `frontend/stryker.config.json`. Static mutants (module-level constants, which force the
  whole suite to rerun) are skipped with `ignoreStatic` to keep runs around ten minutes.

```bash
# backend/  (working copy goes to backend/mutants/, git-ignored)
uv run mutmut run                 # takes a while; rerunning only retests what changed
uv run mutmut results             # list surviving mutants
uv run mutmut show <mutant-name>  # see the diff of one mutant
uv run mutmut browse              # interactive browser of the results
uv run mutmut run "app.services.grouping*"   # only mutants in one module

# frontend/  (HTML report at reports/mutation/index.html, git-ignored)
npm run test:mutation
npx stryker run --mutate src/lib/filters.ts  # only one file
```

The **Mutation testing** GitHub Actions workflow runs both every night and on demand (Actions >
Mutation testing > Run workflow, choosing backend, frontend or both). It never blocks a pull request;
the score is shown in the run summary. The backend job uses the
[mutmut dashboard](https://github.com/marketplace/actions/mutmut-dashboard) action: its
`backend-mutation-report` artifact holds a browsable HTML report of every mutant, and the summary
shows the change since the last report from `main`. The frontend's Stryker HTML report is the
`stryker-report` artifact.

Some surviving mutants are *equivalent*: they change nothing observable (for example a changed log
message). Mark those rather than chasing 100%: in Python add `# pragma: no mutate` to the line, in
TypeScript add a `// Stryker disable next-line <mutator>: <reason>` comment above it.
