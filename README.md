# Bangalore Stem Cell Foundation

Bilingual website for the [BSCF blueprint](website-plan.md). English starts at `/` and Arabic at `/ar/`. The 43 routes in each language render to static HTML. FastAPI handles enquiry submissions. Cloudflare serves the pages and sends only API traffic to its Python Worker.

## Run locally

From the project root with [uv](https://docs.astral.sh/uv/) installed, run

```sh
uv sync --locked
uv run uvicorn local:app --reload
```

Open [English](http://127.0.0.1:8000/) or [Arabic](http://127.0.0.1:8000/ar/). Startup generates `dist/` and creates `enquiries.sqlite3`. Set `BSCF_DB` for a different SQLite location. Use test data only. Run `uv run python build.py` after changing JSON, templates or static files and refresh the browser. The build replaces the generated directory. Keep source files outside it.

```sh
uv run python -m pytest -q
uv run ruff check build.py local.py src tests
```

Tests exercise validation, persistence, abuse controls, links, fragments, asset paths, metadata, sitemap and language parity. They use a temporary database and temporary build directory.

## Cloudflare Workers

Use Linux or WSL with a separate checkout in your Linux home directory. The uv Pyodide environment failed to initialise on native Windows during testing. The commands below use uv to provide Node and npm for Wrangler. If using an existing supported Node installation you can omit `--with nodejs-wheel`.

```sh
uv sync --locked
uv run python build.py
uv run --with nodejs-wheel pywrangler deploy --dry-run
uv run --with nodejs-wheel pywrangler d1 migrations apply bscf-enquiries --local
uv run --with nodejs-wheel pywrangler dev
```

Visit [the Worker preview](http://localhost:8787/) and check [/api/health](http://localhost:8787/api/health). The zero UUID in `wrangler.jsonc` is a local placeholder. The preview database is separate from SQLite and production. See Cloudflare’s [FastAPI integration](https://developers.cloudflare.com/workers/languages/python/packages/fastapi/) and [D1 migrations](https://developers.cloudflare.com/d1/reference/migrations/).

### Production setup

1. Complete the [launch checklist](docs/operations.md) and identify the Cloudflare account that will hold enquiries. Keep previews private while awaiting approval.
2. Run `uv run --with nodejs-wheel pywrangler login` and `uv run --with nodejs-wheel pywrangler d1 create bscf-enquiries`. Replace the placeholder database ID in the existing **DB** binding with the returned UUID. Avoid duplicate bindings. Keep credentials outside Git.
3. Confirm the canonical origin. It defaults to `https://bangalorestemcellfoundation.com`. Set `SITE_URL` before building if the production origin differs.
4. For an approved release, run the following from the Linux checkout.

```sh
uv run python -m pytest -q
uv run python build.py
uv run --with nodejs-wheel pywrangler deploy --dry-run
uv run --with nodejs-wheel pywrangler d1 migrations apply bscf-enquiries --remote
uv run --with nodejs-wheel pywrangler deploy
```

5. In the Worker dashboard connect the approved custom domain, check its TLS certificate, enforce HTTPS and verify the alternate hostname redirects. Verify both languages, the sitemap, a test enquiry and its D1 row. Remove test data. Git pushes do not automatically publish this site.

## Project guide

- [Content, approvals, enquiries and backups](docs/operations.md)
- [Design system](docs/design.md)
- [Generated imagery and prompts](docs/imagery.md)
- `content/` holds bilingual records and the shared route map. `.pages.yml` configures [Pages CMS](https://pagescms.org/docs/configuration/content/).
- `templates/`, `static/` and `build.py` produce the frontend. `uv.lock` locks local packages. `pylock.toml` records Worker packages.
- `src/main.py` defines FastAPI endpoints and the Worker entry point. `local.py` adds local storage and static serving. `migrations/` provides the SQL schema.
