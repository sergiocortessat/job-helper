# Comandos

Los comandos del proyecto se lanzan desde `backend/`, y las rutas de este documento parten de esa carpeta. Desde la raíz del repositorio también valen los de `uv` si se escriben como `uv --directory backend run pytest`; es la forma que usan los agentes. La puesta en marcha paso a paso está en el [README](../README.md).

## Entorno

```bash
uv sync
```

Crea `.venv` con las dependencias del proyecto y las de desarrollo, e instala el paquete `job_helper`. `uv.lock` fija las versiones.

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

Create the two databases once. `job_helper` holds your data; `job_helper_test` is emptied each time the tests run.

```bash
$(brew --prefix postgresql@17)/bin/createdb job_helper
$(brew --prefix postgresql@17)/bin/createdb job_helper_test
```

Add this line to `.env`:

```text
DATABASE_URL=postgresql://localhost/job_helper
```

| Command | What it does |
| --- | --- |
| `uv run alembic upgrade head` | Creates or updates the tables in the `DATABASE_URL` database. Run it after pulling a change that adds a migration. |
| `uv run python -m job_helper.main` | Starts the API at `http://127.0.0.1:8000`. Its documentation page is `/docs`. Stop it with Ctrl+C. |

To make a backup, or to restore it into an empty database:

```bash
$(brew --prefix postgresql@17)/bin/pg_dump --format=custom --file=job_helper.dump job_helper
$(brew --prefix postgresql@17)/bin/pg_restore --dbname=job_helper job_helper.dump
```

The backup holds the whole CV and the search profiles. Keep it out of the repository and delete it when it is no longer needed.

The person runs these commands, because they use the real database. An agent that needs to try them uses a temporary database.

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

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest
uv run lint-imports
```

Los cuatro tienen que terminar en verde antes de dar un cambio por bueno. `lint-imports` comprueba las fronteras entre capas que describe [ARCHITECTURE.md](ARCHITECTURE.md#verificación-de-fronteras). Los tests usan páginas falsas y no abren navegador ni red.

`pytest` needs Postgres running and the `job_helper_test` database. It empties that database and refuses any other. `TEST_DATABASE_URL` changes its address, not its name; `DATABASE_URL` is never read by the tests.

Para corregir el formato y las importaciones en lugar de solo comprobarlo:

```bash
uv run ruff format .
uv run ruff check --fix .
```

`ruff check --fix` arregla solo lo que sabe corregir sin riesgo. Al mover imports, lo más habitual es el orden de los imports (I001) o un import que ya no se usa (F401), y esos los resuelve él.
`ruff format .` reescribe el formato (comillas, saltos de línea, líneas largas). Sin `--check` modifica los ficheros, y con `--check` solo avisa.

`openapi.json` is the contract of the API. Run this after a change to the routes or to the shapes of requests and responses, and commit the result:

```bash
uv run python -m job_helper.main --write-openapi
```

`pytest`, and so CI, fails while the file differs from the application. The command needs no database and no `.env`, and reads no personal data, so agents may run it.

## Integración continua

`.github/workflows/ci.yml`, en la raíz del repositorio, ejecuta en `backend/` los cuatro comandos de calidad en cada push y cada pull request, con `uv sync --locked` en un entorno limpio. It starts a temporary Postgres 17 for the tests.
