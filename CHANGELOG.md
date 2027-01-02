# Historial de cambios

## Sin publicar

### Añadido

- Base of the v2 API: Postgres connection, Alembic migrations and FastAPI with a health route, only on `127.0.0.1`.
- CV in the v2 API: import preview from the `.md` format, save, read and edit, with ids that stay the same.
- Search profiles in the v2 API: save, list, read and edit, each with its job titles, filters, places and saved CV. It needs the new database migration.
- `backend/openapi.json`, the contract of the v2 API, written by `python -m job_helper.main --write-openapi` and checked by a test.
- The `/docs` page of the API loads its scripts from this machine.
- First version of the web app in `frontend/`: a page that lists the saved CVs, with its loading, empty and error states. The API accepts requests from its address, `http://localhost:3100`.
- CVs in the web app: import a `.md` file or start with an empty form, review, edit and save, open a saved CV from the list, and a question before unsaved changes are lost.
- Search profiles in the web app: list, create and edit them, each with its job titles, filters, places and saved CV. The country you work from is optional, and it can be removed after choosing it. The database needs the new migration: `uv run alembic upgrade head`, from `backend/`.
- Job offers in the v2 API: list the offers of a search profile, open one and mark it as new, saved, applied, interview, offer, rejected or "Not for me" (`dismissed`). The database needs the new migration: `uv run alembic upgrade head`, from `backend/`.
- Reading job offers from Himalayas and Jobicy in the v2 backend, which sends them only job titles, synonyms and places.
- Rules in the v2 backend that filter offers without AI by title, profile filters and location, and join duplicates.
- Searches in the v2 API: start one with a saved profile, follow its progress and read the last one. It reads Jobicy and Himalayas and saves the offers as they are found. The web app cannot start one yet. The database needs the new migration: `uv run alembic upgrade head`, from `backend/`.
- Each link of a job offer keeps its own places, text and closing date, and the v2 API gives the best one for a search profile first. The database needs the new migration: `uv run alembic upgrade head`, from `backend/`.
- A search that did not end goes on where it stopped, says what is missing and waits as long as a job source asks.
- The offer list of the v2 API shows the ads of one job in several places as one row, and `POST /offers/mark` dismisses them or undoes it. New ads of a dismissed group arrive dismissed.
- Delete a whole saved CV or search profile, from the web app and the v2 API, after a question. A CV that a search profile uses is not deleted, and the web app names those profiles.
- The Jobs page in the web app, now its first page: the offers of a search profile by status, each one with its text and links, filters by country and status, marks and "Undo". The offer text is shown as text, and its links open in a new tab.
- The v2 API says whether an offer is closed, the countries it is open to and the links of each ad of a group, and with `profile_id` an offer sent back to New goes to Saved when that profile would not list it as new.
- A theme button in the web app to choose System, Light or Dark. System is the default, and the choice stays in this browser.
- The look of the web app: light and dark, its own fonts, and a menu that moves to the bottom on the phone.
- `Makefile` in the root: `make dev` starts the API and the web app, and each check covers both. Continuous integration also checks the web app.
- Flujo del día con shortlist y subcomandos `mark`, `list`, `similar` y `forget`.
- Subcomando `tailor` para adaptar el CV y la carta a una oferta guardada, con modo de solo carta (`--letter`).
- Plantillas de ejemplo para los documentos adaptados.
- Documentación de compliance en `docs/` y ficheros de contribución en raíz (`CONTRIBUTING.md`, `NOTICE`).

### Cambiado

- The web app waits less to open a profile or a CV. One already seen opens at once from a copy in the memory of the browser tab, and the app then checks for changes. If there is a newer version, what you typed stays until you choose to load it.
- Todo lo de Python pasa a `backend/`: los comandos se lanzan desde ahí, y `config/`, `data/` y el `.env` de la aplicación se mueven a mano.
- La imagen de Ollama de `docker-compose.yml` se fija a `0.40.21`.
- El paquete APM `venturars/delivery-workflow` se actualiza a 4.5.0 y el CLI de APM a 0.41.0.
