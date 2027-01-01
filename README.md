# Bangalore Stem Cell Foundation

The [admin dashboard and Cloudflare Access setup](docs/admin-access.md) covers the protected `/admin` pages, identity configuration and enquiry workflow. Apply the admin migration before activating the dashboard.

Bilingual website for the [BSCF blueprint](website-plan.md). English starts at `/` and Arabic at `/ar/`. The 43 routes in each language render to static HTML. Cloudflare serves the public pages. Its Python Worker runs FastAPI for the dashboard, enquiries and the [GCC patient assistant](docs/assistant.md).

## Run locally

Install [uv](https://docs.astral.sh/uv/) and open a terminal in the project root (the folder containing `pyproject.toml`). The project requires Python 3.13 or newer. On first setup, run `uv sync --locked` to install the project dependencies.

Choose **one** of the commands below. Each starts the website, API and admin dashboard together on port 8000. Press **Ctrl+C** to stop the server before switching modes.

### Without `.dev.vars` — local guide

```sh
uv run uvicorn local:app --reload
```

Use this for site development and enquiry testing. The command skips `.dev.vars` but still uses any provider credentials already set in your shell. With no credentials, the assistant uses the **BSCF guide**. The dashboard shows **Not configured** for the provider and **Available** for the local guide.

### With `.dev.vars` — DeepSeek

Create or edit `.dev.vars` beside `pyproject.toml`. Replace the placeholder below with a dedicated test key. Git ignores this file. Keep it private. Cloudflare Worker secrets are separate and do not load into Uvicorn.

```dotenv
DEEPSEEK_API_KEY=your-local-test-key
```

```sh
uv run --env-file .dev.vars uvicorn local:app --reload
```

Open the [AI assistant dashboard](http://127.0.0.1:8000/admin/assistant). Confirm that **Provider** shows **DeepSeek**, then click **Test connection** to verify the key. Live tests may incur charges. Use fictional questions in the playground. A guide response alone does not confirm that DeepSeek is connected.

If the provider still shows **Not configured**, check the filename and key name, then restart with the `--env-file` command. Restart after editing `.dev.vars` so the process reads the new values. See the [assistant guide](docs/assistant.md) for other providers and production configuration.

### Open the local site and dashboard

| Page            | Local URL                                                                     |
| --------------- | ----------------------------------------------------------------------------- |
| English website | [http://127.0.0.1:8000/](http://127.0.0.1:8000/)                               |
| Arabic website  | [http://127.0.0.1:8000/ar/](http://127.0.0.1:8000/ar/)                         |
| Admin dashboard | [http://127.0.0.1:8000/admin](http://127.0.0.1:8000/admin)                     |
| Enquiries       | [http://127.0.0.1:8000/admin/enquiries](http://127.0.0.1:8000/admin/enquiries) |
| Analytics       | [http://127.0.0.1:8000/admin/analytics](http://127.0.0.1:8000/admin/analytics) |
| AI assistant    | [http://127.0.0.1:8000/admin/assistant](http://127.0.0.1:8000/admin/assistant) |

The local dashboard opens without a password for direct connections from this computer. Keep the server private and use fictional data only. Cloudflare sign-in and MFA apply on the deployed site.

Submit a test enquiry on the [contact page](http://127.0.0.1:8000/contact/) and refresh **Enquiries** to see it. Startup applies migrations automatically. Both modes share `enquiries.sqlite3` and changes persist across restarts. Set `BSCF_DB` to use a different SQLite file.

### Check visitor statistics locally

1. Restart the local server to apply `0003_visitors.sql` to SQLite. Open the [public homepage](http://127.0.0.1:8000/) and choose **Visitor statistics → Allow** in the footer. The controls stay collapsed until opened. Browsers with Global Privacy Control or Do Not Track enabled skip collection.
2. Open another public page in the same browser, then open [Analytics](http://127.0.0.1:8000/admin/analytics). On a fresh database you should see one unique visitor and two page views. Admin pages do not count. Use a second browser profile and allow statistics to test a second visitor.
3. Enter a quantity and choose days, weeks, months or years. Click **Apply**, then select **Unique visitors**, **Page views** or **Enquiries**. Inspect bars or expand **View data table**. The selected period also filters the enquiry breakdowns. The overview workflow cards still cover all enquiries.

Periods end today in India. A week is seven days. Months and years use calendar arithmetic. The chart groups by calendar dates, with weeks starting on Monday and partial periods at the edges. **Auto** picks a grouping for long ranges. Manual groupings support up to 400 points. The maximum lookback is 100 years.

The visitor total counts distinct consenting browser IDs across the entire range. A returning browser may appear in several bars. Clearing browser data or switching devices can count someone again. Statistics start with the migration in each database. A dash means the period predates visitor collection. Older enquiries are still available.

### Rebuild and test

Startup generates `dist/`. Run `uv run python build.py` after changing JSON, templates or static files and refresh the browser. The build replaces the generated directory. Keep source files outside it.

```sh
uv run python -m pytest -q
uv run ruff check build.py local.py src tests
```

Tests exercise validation, persistence, abuse controls, links, fragments, asset paths, metadata, sitemap, language parity and streaming chat. They use a temporary database, a temporary build directory and simulated provider responses.

## Cloudflare Workers

Use Linux or WSL with a separate checkout in your Linux home directory. The uv Pyodide environment failed to initialise on native Windows during testing. The commands below use uv to provide Node and npm for Wrangler. If using an existing supported Node installation you can omit `--with nodejs-wheel`.

```sh
uv sync --locked
uv run python build.py
uv run --with nodejs-wheel pywrangler deploy --dry-run
uv run --with nodejs-wheel pywrangler d1 migrations apply bscf-enquiries --local
uv run --with nodejs-wheel pywrangler dev
```

Visit [the Worker preview](http://localhost:8787/) and check [/api/health](http://localhost:8787/api/health). This repository already has a D1 binding. The local preview database is separate from SQLite and production. See Cloudflare’s [FastAPI integration](https://developers.cloudflare.com/workers/languages/python/packages/fastapi/) and [D1 migrations](https://developers.cloudflare.com/d1/reference/migrations/).

### Production setup

Complete the [launch checklist](docs/operations.md) and confirm the target Cloudflare account. Keep previews private while awaiting approval. Reuse the existing `DB` binding in `wrangler.jsonc`. For a new installation in a different account, create a separate D1 database and update the binding ID.

#### Cloudflare Workers Builds

Open **Workers & Pages → bangalore-stem-cell-foundation → Settings → Build**. Set the production branch to `main` and the root directory to the repository root, where `pyproject.toml` and `wrangler.jsonc` live. Enter each command in its own [Workers Builds configuration](https://developers.cloudflare.com/workers/ci-cd/builds/configuration/) field.

**Build command**

```sh
uv run --locked python -m pytest -q && uv run --locked python build.py && uv run --with nodejs-wheel pywrangler sync
```

Paste the entire line into **Build command**. The `&&` operators run the steps in order and stop the build if any step fails.

1. `uv run --locked python -m pytest -q` runs the test suite with the dependencies locked in `uv.lock`. A failing test stops the release before site generation.
2. `uv run --locked python build.py` generates the English and Arabic pages, static assets and sitemap in `dist/`.
3. `uv run --with nodejs-wheel pywrangler sync` makes Node.js available to Pywrangler and prepares the Python dependencies for the Workers runtime so Wrangler can bundle them during deployment.

The build uses `https://bangalorestemcellfoundation.com` for canonical links by default. If the production origin differs, set `SITE_URL` under **Build variables and secrets** before building.

**Deploy command**

```sh
npx wrangler deploy
```

After the build succeeds, Wrangler reads `wrangler.jsonc`, bundles the Python Worker from `src/main.py` with its prepared dependencies, and publishes it alongside the assets in `dist/`. Configure the [admin secrets](docs/admin-access.md) and [DeepSeek key](docs/assistant.md#enable-deepseek) in the Worker's runtime settings. Keep credentials out of the commands and Git.

Pushes to `main` trigger both commands automatically. They do not apply D1 migrations. For releases with new migrations, complete the database step below before pushing.

#### Production database migrations

From the Linux or WSL checkout, run `uv run --with nodejs-wheel pywrangler login` if needed. Check the account and pending migrations first.

```sh
uv run --with nodejs-wheel pywrangler whoami
uv run --with nodejs-wheel pywrangler d1 migrations list bscf-enquiries --remote
```

If migrations are pending, review them and confirm D1 recovery is available. Apply the approved migrations to production with

```sh
uv run --with nodejs-wheel pywrangler d1 migrations apply bscf-enquiries --remote
```

#### Manual release from Linux or WSL

Use this workflow when Workers Builds is disconnected. Sign in as described above, then test, build and check the deployment package without publishing.

```sh
uv run python -m pytest -q
uv run --locked python build.py
uv run --locked --with nodejs-wheel pywrangler deploy --dry-run
```

After the dry run succeeds and any pending migrations are applied, publish the approved release.

```sh
uv run --locked --with nodejs-wheel pywrangler deploy
```

#### Verify the release

Check `/`, `/ar/`, `/sitemap.xml` and `/api/health`. Verify [admin sign-in](docs/admin-access.md#verify-before-handling-real-enquiries), submit a fictional enquiry and confirm it appears in D1. Remove the test data. When using a custom domain, connect it in the Worker dashboard, check TLS, enforce HTTPS and verify the alternate hostname redirects.

## Project guide

- [Content, approvals, enquiries and backups](docs/operations.md)
- [Design system](docs/design.md)
- [Generated imagery and prompts](docs/imagery.md)
- `content/` holds bilingual records and the shared route map. `.pages.yml` configures [Pages CMS](https://pagescms.org/docs/configuration/content/).
- `templates/`, `static/` and `build.py` produce the frontend. `uv.lock` locks local packages. `pylock.toml` records Worker packages.
- `src/main.py` defines FastAPI endpoints and the Worker entry point. `local.py` adds local storage and static serving. `migrations/` provides the SQL schema.
