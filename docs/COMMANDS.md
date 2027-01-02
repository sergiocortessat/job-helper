# Comandos

The `make` commands run from the root of the repository and cover the backend and the web app. The rest run from `backend/`, and the paths in this document start there. From the root, a `uv` command also works as `uv --directory backend run pytest`. The step-by-step setup is in the [README](../README.md).

## Entorno

```bash
make install
```

Installs both parts, with the versions pinned in `uv.lock` and `frontend/pnpm-lock.yaml`, and downloads the Chromium of the end-to-end tests. It needs uv, Node 24 and pnpm 12. For the backend alone, `uv sync` is enough: it creates `.venv` and installs the `job_helper` package.

Agents may run it.

Building the web app downloads its three fonts from `fonts.googleapis.com` and `fonts.gstatic.com`, and so does the first `make dev`. Without network the build fails. `make test` builds the web app, so it needs network too.

## Servicios locales

```bash
docker compose up -d
```

Levanta Ollama en `127.0.0.1:11434`. Con Ollama nativo no se levanta el contenedor: los dos usan el mismo puerto.

```bash
scripts/start-chrome.sh
```

Abre tu Google Chrome con depuración remota en el puerto 9222 y un perfil dedicado. La sesión de LinkedIn se inicia a mano en esa ventana.

## API and database (v2)

The API needs Postgres 17. With Homebrew:

```bash
brew services start postgresql@17
```

Create the three databases once. `job_helper` holds your data. `job_helper_test` is emptied each time the backend tests run, and `job_helper_e2e` each time the end-to-end tests of the web app run.

```bash
$(brew --prefix postgresql@17)/bin/createdb job_helper
$(brew --prefix postgresql@17)/bin/createdb job_helper_test
$(brew --prefix postgresql@17)/bin/createdb job_helper_e2e
```

Add this line to `.env`:

```text
DATABASE_URL=postgresql://localhost/job_helper
```

| Command | What it does |
| --- | --- |
| `uv run alembic upgrade head` | Creates or updates the tables in the `DATABASE_URL` database. Run it after pulling a change that adds a migration. |
| `uv run python -m job_helper.main` | Starts the API at `http://127.0.0.1:8000`. Its documentation page is `/docs`. Stop it with Ctrl+C. |
| `make dev`, from the root | Starts that same API and the web app, at `http://localhost:3100`. Ctrl+C stops both. If one of them ends, the other stops too and a message says which one failed. |

Run only one copy of the API on the same database. When an API starts, even one that then fails because the port is busy, it marks the running search of the other one as interrupted. What was saved stays.

Starting a search from `/docs` calls the real job sources ([how](USAGE.md#searches-in-the-api-v2)), so only the person does it.

To make a backup, or to restore it into an empty database:

```bash
$(brew --prefix postgresql@17)/bin/pg_dump --format=custom --file=job_helper.dump job_helper
$(brew --prefix postgresql@17)/bin/pg_restore --dbname=job_helper job_helper.dump
```

The backup holds the whole database: the CV, the search profiles, the offers and the searches. Keep it out of the repository and delete it when it is no longer needed.

The person runs these commands, because they use the real database. An agent that needs to try them uses a temporary database.

Only two things use `DATABASE_URL`, the database with your data: the API, and the `alembic` command run from a terminal. Agents run neither against it. Code that runs the migrations from Python has to give them an open connection, or they refuse before reading `.env` or connecting. The tests give their own, and they fail if they try to read the address of the real `backend/.env`. This does not stop a program of your user from connecting to Postgres by itself ([security.md](security.md), T-14).

## Ejecutar

El día, los notebooks, `scripts/start-chrome.sh`, `docker compose up -d` y los subcomandos `mark`, `list`, `similar`, `forget` y `tailor` los lanza la persona, no un agente: usan su sesión de LinkedIn y sus datos de `data/`. `forget` borra datos y el borrado no se deshace; `notebooks/forget.ipynb` solo borra con `confirmar = True`.

| Comando | Qué hace |
| --- | --- |
| `uv run job-helper` | Comprueba el entorno y ejecuta el día. |
| `uv run python -m job_helper` | Lo mismo que `job-helper`. |
| `uv run job-helper mark applied\|rejected\|reopen REF` | Marca una oferta o la reabre. |
| `uv run job-helper list [estado]` | Lista las ofertas del histórico. |
| `uv run job-helper similar REF [--limit N]` | Lista las ofertas de la memoria parecidas a una guardada. |
| `uv run job-helper forget [--dry-run]` | Borra de los cinco almacenes de `data/` lo anterior a 365 días, entre ellos «Documentos adaptados»; con `--dry-run` solo lo cuenta. |
| `uv run job-helper tailor REF [--letter] [--letter-only] [--force]` | Adapta el CV y, si se pide, la carta a una oferta guardada; con `--letter-only`, solo la carta; escribe en `data/tailored/`. |
| `uv run jupyter lab notebooks/daily.ipynb` | Abre el notebook que ejecuta el día. |
| `uv run jupyter lab notebooks/mark.ipynb` | Abre el notebook de `mark`. |
| `uv run jupyter lab notebooks/list.ipynb` | Abre el notebook de `list`. |
| `uv run jupyter lab notebooks/similar.ipynb` | Abre el notebook de `similar`. |
| `uv run jupyter lab notebooks/forget.ipynb` | Abre el notebook de `forget`: cuenta lo que borraría y borra solo con `confirmar = True`. |
| `uv run jupyter lab notebooks/tailor.ipynb` | Abre el notebook de `tailor`. |

`--plain` imprime el markdown sin formato (ver [«Dos interfaces»](USAGE.md#dos-interfaces)); los códigos de salida y las salidas de cada subcomando están en [USAGE.md](USAGE.md).

## Calidad

From the root:

| Command | Backend | Web app |
| --- | --- | --- |
| `make lint` | Ruff | Biome and the TypeScript types |
| `make format` | Ruff, without rewriting | Biome, without rewriting |
| `make boundaries` | `lint-imports` | `dependency-cruiser` |
| `make test` | pytest | Vitest, and Playwright in a real browser |

The four have to pass before a change is good, and agents run them. Each one fails if either part fails. To check one part alone, add `-backend` or `-frontend`, as in `make test-frontend`. The boundaries are described in [ARCHITECTURE.md](ARCHITECTURE.md#verificación-de-fronteras).

The backend tests use fake pages, and open no browser and no network: a real HTTP request fails the test. The API of the end-to-end tests asks no real job source: its sources give the fictional offers of `backend/tests/e2e_offers.py` to job titles that carry `e2e`, and it saves one fictional closed offer when it starts. The end-to-end tests start their own API on port 8100 and their own web app on port 3101, so `make dev` can stay open. They stop with an error if one of those ports is busy. They empty `job_helper_e2e`, create fictional CVs, profiles and offers in it and refuse any other database; `E2E_DATABASE_URL` changes its address, not its name.

`pytest` needs Postgres running and the `job_helper_test` database. It empties that database and refuses any other. `TEST_DATABASE_URL` changes its address, not its name; `DATABASE_URL` is never read by the tests.

To fix the format and the imports of the backend instead of only checking them:

```bash
uv run ruff format .
uv run ruff check --fix .
```

The same for the web app, from the root:

```bash
pnpm --dir frontend exec biome check --write .
```

These commands change files. They fix only what is safe to fix, such as quotes, long lines, the order of the imports and imports that are no longer used in the backend. The rest is fixed by hand.

`openapi.json` is the contract of the API. Run this after a change to the routes or to the shapes of requests and responses, and commit the result:

```bash
uv run python -m job_helper.main --write-openapi
```

`pytest`, and so CI, fails while the file differs from the application. The command needs no database and no `.env`, and reads no personal data, so agents may run it.

After `openapi.json` changes, generate the client of the web app again, from the root, and commit the result:

```bash
make client
```

`make test` fails while the client is out of date. Agents may run this command too.

## Integración continua

`.github/workflows/ci.yml` runs on every push and every pull request, in a clean environment and with the pinned versions. It has two jobs, `backend` and `frontend` (the web app), with the same checks as the table above. Each one starts its own temporary Postgres 17.
