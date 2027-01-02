# Mapa de capas

Estas rutas son la única referencia válida para ubicar archivos. La plantilla se adapta al proyecto, nunca al revés.

All the Python code is in `backend/`, and the paths in this document start there, except `docs/`, `.github/`, `Makefile` and `scripts/dev.mjs`, which are in the root of the repository. The structure of the next version is in [ROADMAP.md](ROADMAP.md#repository-layout).

`Makefile` holds the commands for both parts, and `scripts/dev.mjs` is what `make dev` runs: it starts the API and the web app, and stops both when either one ends.

The web app has its own map, with paths from `frontend/`: see [Frontend](#frontend).

El proyecto es una herramienta local en Python 3.12 con layout `src/`. El paquete es `job_helper` y se organiza solo por capas, sin módulos. Los notebooks (uno por el día y uno por cada subcomando) y el comando `job-helper` son las dos interfaces de uso; Playwright (por CDP contra el Chrome real), Ollama (vía LangChain), la orquestación del día con LangGraph, la memoria semántica (Mem0 con Qdrant en fichero y embeddings de Ollama) y los ficheros de `config/` y `data/` son detalles de infraestructura.

```text
src/job_helper/
  shared/          piezas genéricas sin negocio: text, errors, dates, linkedin_urls, escaping
  domain/          lógica pura sin entrada/salida: models, criteria, languages, countries, workplace, exclusions, evidence, rubric, documents/ (subcarpeta: master, drafts, templates, cv, letter)
  application/     casos de uso y puertos (interfaces): ports, daily_result, run_record, offer_results, messages, candidate_filters, offer_scoring, marked_similarity, daily_outcome, mark_offer, reopen_offer, list_offers, find_similar_offers, forget_result, forget_old_data, tailor_result, tailor_documents
  infrastructure/  config_files, daily_graph, linkedin/, model_provider, provider_registry, ollama_provider, claude_provider, model_scorer, model_tailor, run_files, shortlist_files, offer_state_store, semantic_memory, tailored_files
  presentation/    helpers finos de los notebooks y del comando: shortlist_view, job_ref, tailor_view
  bootstrap.py     raíz de composición
  cli.py           comando de terminal (fuera de las capas)
  main.py          starts the v2 API (outside the layers)
  __main__.py      entrada de `python -m job_helper`
notebooks/       daily.ipynb y un notebook por subcomando: mark, list, similar, forget, tailor
tests/
```

| Rol | Ruta o glob | Notas |
| --- | --- | --- |
| Presentación | `notebooks/`, `src/job_helper/presentation/` | Los seis notebooks (`daily.ipynb` y uno por subcomando) tienen celdas delgadas: importan solo `bootstrap`, `presentation` y `shared.errors`, y llaman a `bootstrap` y a `presentation`. `shortlist_view` convierte en markdown los resultados, los avisos y los errores (código, mensaje y detalles, sin traza), `tailor_view` lista los ficheros escritos o conservados, el día de generación y el aviso de trazas, y `job_ref` lee la referencia de una oferta (id o URL de LinkedIn). Los errores de `tailor` los muestra `error_markdown` de `shortlist_view`. No contiene reglas de negocio ni importa `domain` ni `infrastructure`: lo que necesita del dominio lo toma de `application`. |
| Aplicación | `src/job_helper/application/` | Casos de uso y puertos. `ports` define los puertos; `mark_offer`, `reopen_offer`, `list_offers`, `find_similar_offers`, `forget_old_data` y `tailor_documents` son los casos de uso; `candidate_filters`, `offer_scoring`, `marked_similarity` y `daily_outcome` reúnen las reglas del día por sub-tema; `daily_result`, `run_record`, `offer_results`, `forget_result` y `tailor_result` son los resultados, dataclasses congeladas sin entidades de dominio (los borradores del modelo viven en `domain/documents/drafts`), y `messages` reúne los textos que comparten la vista y el escritor de la shortlist. `forget_old_data` recorre cinco almacenes de `data/`: `offers`, `memory`, `shortlists`, `runs` y `tailored`. `RunRecord` es la línea de `data/runs.jsonl` y `build_run_record` la construye a partir del resultado del día; sus campos están en [USAGE.md](USAGE.md#registro-de-ejecuciones). No contiene persistencia, Playwright ni protocolo. |
| Dominio | `src/job_helper/domain/` | Modelos y reglas del negocio, sin entrada/salida: `models` (oferta, notas, `OfferState`, `OfferRecord`), `criteria` (esquema de `criteria.yaml` y resolución de las búsquedas), `languages` (con un código ISO 639-1 por idioma), `countries` (códigos ISO 3166-1 alpha-2) y `workplace` (vocabularios), `exclusions` (reglas de descarte), `evidence` (verificación de las citas del modelo), `rubric` (total ponderado y ranking de las cinco notas) y `documents/` (maestro del CV y comprobación de ids, borradores del modelo y relleno de las plantillas de los documentos adaptados). Usa Pydantic (ver R-DOM-01). |
| Infraestructura | `src/job_helper/infrastructure/` | Implementa los puertos y es la única capa que habla con lo externo: `config_files` lee `config/` (criterios, perfil, maestro del CV y las dos plantillas); `linkedin/` implementa `JobSource` con Playwright; `model_scorer` implementa `Scorer` y `model_tailor` implementa `TailorModel`, los dos sobre el proveedor que reciben; `model_provider`, `provider_registry`, `ollama_provider` y `claude_provider` dan acceso al modelo; `daily_graph` orquesta el día con LangGraph; `run_files`, `shortlist_files`, `offer_state_store` y `tailored_files` implementan los puertos de `data/` (registro y bloqueo de ejecuciones, shortlists, estado de las ofertas y documentos adaptados); `semantic_memory` implementa `SemanticMemory`, incluida `load_text`. Ver «Adaptador de LinkedIn», «Grafo del día», «Proveedores de modelos» y «Memoria semántica». |
| Shared | `src/job_helper/shared/` | Piezas genéricas: `text`, `dates`, `linkedin_urls` (ver R-SHR-02), `escaping` (escapado para LaTeX y Markdown) y `errors` (catálogo de errores). Sin negocio ni entrada/salida, y no importa nada de `job_helper`. |
| Platform | No hay | La raíz de composición lee la configuración del entorno (`.env`) con `load_settings` y la entrega a las piezas que la necesitan. |
| Raíz de composición | `src/job_helper/bootstrap.py` | Crea las dependencias concretas, las conecta y cierra los almacenes al terminar. Comprueba el entorno (`check_environment`), ejecuta el día (`run_daily`, con Playwright y el grafo en un hilo aparte para no chocar con el bucle asyncio de Jupyter) y ofrece una función por subcomando; `run_tailor` apaga las trazas durante la generación y las restaura al terminar, y `forget_old_data` inyecta los cinco almacenes de `data/`. Define `MarkAction` y reexporta `OfferState` y los tipos de resultado que usa `cli.py`, para que `cli.py` y los notebooks no importen `application` ni `domain`; lo que a un notebook le falte, se reexporta desde aquí. |
| Comando de terminal | `src/job_helper/cli.py`, `src/job_helper/__main__.py` | Fuera de las capas, junto a la raíz de composición (ver R-FLU-02). `cli.main` lee `--plain` y los subcomandos `mark`, `list`, `similar`, `forget` y `tailor` con `argparse`, o ejecuta el día si no hay subcomando; llama a `bootstrap`, muestra el resultado con `presentation/` (`shortlist_view` o `tailor_view`) y devuelve el código de salida. Renderiza con `rich`, que solo se importa aquí. `__main__.py` solo llama a `main`. |
| Pruebas | `tests/` | Árbol paralelo al de `src/job_helper/`. |

Fuera de las capas: `scripts/` (arranque de Chrome), `templates/` (plantillas de configuración), `docker-compose.yml` (Ollama).

### API and database (v2)

| File | What it does |
| --- | --- |
| `main.py` | Builds the API and serves it on `127.0.0.1:8000`. With `--write-openapi` it writes the contract file instead. Outside the layers, like `cli.py`. |
| `openapi.json` | The contract of the API. Only that command writes it, and `tests/test_openapi_file.py` fails when it differs from the application. |
| `presentation/api/app.py` | `create_app` connects the routes, the error responses and the checks on who is calling. The checks run in this order: host name, origin, CORS. When the API starts, it marks as `interrupted` the searches left `running`; when it closes, it asks the running one to stop. |
| `presentation/api/services.py` | `ApiServices`: the use cases a route can call. `bootstrap.create_api_services` fills it. |
| `presentation/api/routes/`, `presentation/api/schemas/` | One file per topic: the routes, and the shapes of requests and responses. `schemas/text.py` has the free text type that the CV and the search profiles share. |
| `presentation/api/error_responses.py` | Turns each error into a status and a body with a stable code. |
| `presentation/api/origin_guard.py` | Rejects browser requests that do not come from the API's own address or the web app's. |
| `application/check_health.py` | Use case of the health route, through the `DatabaseProbe` port. |
| `application/resumes/` | Use cases of the CV: preview an import, save, list, load, revise and delete. `resume_content.py` has the shapes they receive and return. |
| `domain/resumes/` | `Resume`, and the rules about the items of a CV and their ids. The content is the `MasterCv` of `domain/documents/`. |
| `application/profiles/` | Use cases of the search profiles: save, list, load, revise and delete. `profile_content.py` has the shapes they receive and return, and the codes the API accepts. |
| `domain/profiles/` | `SearchProfile`, and the rules about what it may hold (`rules.py`). |
| `application/offers/` | Use cases of the saved offers: list those of a search profile, load one, mark its status and mark several at once (`mark_offers.py`). `status_change.py` has what both marks share: asked back to `new` with a profile, an offer gets `new` only if that profile would list it as new, and `saved` if not, from the stored evaluation. `offer_content.py` has the shapes they return. The list leaves out a `new` offer whose closing date is before today (UTC) and shows a group as one row. Loaded with a profile, an offer has its links in the order for that profile and the text of the first one. |
| `domain/offers/` | `Offer`, `OfferSource`, `Evaluation` and `FoundOffer` (an offer as a source gives it, not saved yet), and the codes of the statuses and salary periods. `CopyDetails` is what one link says: places, text and closing date; a link without it is unknown. `title_match.py` has `title_matches`: whether a title has all the words of a job title or synonym. `title_place.py` splits the place off a title (`split_place`), `text_similarity.py` compares the words of two texts, and `grouping.py` groups the ads of one job (`group_ads`) and says whether a new one arrives dismissed (`arrives_dismissed`). |
| `domain/regions.py` | The countries of each region a search profile can choose. The file names its source and the differences. |
| `domain/place_names.py` | The names of countries and regions in English and Spanish. |
| `domain/search/` | The [rules without AI](ROADMAP.md#rules-without-ai). `evaluation.py` has `evaluate_offer` (one copy against one profile), `rank_copies` (the links of an offer, the best for the profile first) and `evaluate_saved_offer` (all its copies), `fit.py` says how well some places fit a profile (`fit_rank`) and orders the countries for it (`order_countries`), `filters.py` the filters, `location.py` the location rule, `location_phrases.py` the reading of the text, `duplicates.py` the finding and joining of duplicates, and `verdict.py` the codes and the result. |
| `domain/search/run.py`, `repeat.py`, `tally.py`, `country_order.py` | `SearchRun`, the progress of each source and whether the search is incomplete; what a new search asks of each source (`plan_sources`); the counters of one search, kept in memory while it runs; and the order in which the countries are asked. |
| `application/search/` | `start_search`, `run_search`, `save_found_offers`, `recheck_offers`, `load_search` and `load_last_search`. `search_content.py` has the shape they return. |
| `application/offers/offer_batch.py` | `OfferBatch`: the offers of one answer of a source, the entries skipped, the unknown places, whether offers were left unread, the countries done and the step that ends with it. |
| `application/ports.py` | All the ports. `OfferFetcher` is the one of a job source: `fetch` receives the job titles, the search areas and the finished steps, and yields batches. `SearchRunStore` saves searches and gives the wait each source asked for. `SearchRunner` runs one in the background: `launch_search` starts it (a test of the project rejects `.launch(` in the source) and `close` asks it to stop. `OfferStore.open_batch` gives an `OfferBatchWriter`, the reads and writes of a search in one transaction. |
| `infrastructure/database/connection.py` | Creates the SQLAlchemy engine and implements `DatabaseProbe`. |
| `infrastructure/database/base.py` | Base class of the tables, with predictable constraint names. |
| `infrastructure/database/transaction.py` | One transaction, with its failures translated to the error catalogue. |
| `infrastructure/database/resumes.py` | Table `resumes` and `PostgresResumeStore`, which implements `ResumeStore`. |
| `infrastructure/database/search_profiles.py` | Table `search_profiles` and `PostgresSearchProfileStore`, which implements `SearchProfileStore`. |
| `infrastructure/database/offers.py` | Tables `offers`, `offer_sources` and `evaluations`, and `PostgresOfferStore`, which implements `OfferStore`, with `PostgresOfferBatchWriter` for `open_batch`. `offer_sources` keeps the places, text and closing date of each link, all `NULL` while unknown. `offers.duplicate_key` is an index to find the saved copy of an offer. Its methods that add an offer or an evaluation are not in the port: only tests call them. |
| `infrastructure/sources/himalayas.py`, `jobicy.py` | `HimalayasFetcher` and `JobicyFetcher`, which implement `OfferFetcher`. Himalayas asks every term for one country before the next; it skips the finished steps and yields an empty batch when one ends, with the countries done. Jobicy has no steps. |
| `infrastructure/database/search_runs.py` | Table `search_runs` and `PostgresSearchRunStore`, which implements `SearchRunStore`. A unique partial index allows only one `running` row. The progress of each source, with its finished steps and times, is JSON in one column. |
| `infrastructure/search_thread.py` | `SearchThread`, which implements `SearchRunner` with one daemon thread. Closing waits for it at most 2 seconds. |
| `presentation/api/routes/searches.py`, `schemas/searches.py` | Start a search, read one and read the last one of a profile. |
| `presentation/api/routes/offers.py`, `schemas/offers.py` | List the offers of a profile, read one (with `profile_id`, as that profile sees it), mark one, and mark several with `POST /offers/mark`. |
| `infrastructure/sources/common.py` | What both sources share: the search terms, and batches with no offer or unknown place twice and no closed offer. |
| `infrastructure/sources/http.py` | `SourceClient`: requests one at a time, their pace and limits, the second try, the wait and the reading of `Retry-After`. |
| `infrastructure/sources/html_text.py` | Turns the HTML of a description into plain text. |
| `infrastructure/sources/places.py` | Turns place names into region and country codes, with the names of `domain/place_names.py`. |
| `infrastructure/sources/offer_fields.py` | Reads the fields of an offer and leaves out what cannot be kept. |
| `migrations/` | Alembic migrations. `env.py` runs them on the connection given from Python; only the `alembic` command reads `DATABASE_URL`, and without either it refuses ([who reaches the real database](COMMANDS.md#api-and-database-v2)). A test checks that they match the tables in the code. |

**Job sources.** `fetch` yields one batch per answer, so the caller can count offers while it runs and keeps them when it fails. `create_offer_fetchers` in `bootstrap.py` creates both, which sends no request; tests and the end-to-end API pass their own.

**A search.** `start_search` plans the sources (`plan_sources`, from the last search of the profile and the waits saved by any profile), saves the search and hands `run_search` to the runner. The thread first checks again the `new` offers of the profile, then reads the `pending` sources one after the other. Each answer is saved in one transaction (`save_found_offers`), and then the progress. A step of a source is recorded as finished only after its offers are saved, so a later search can go on after it. It checks between two requests whether it has to stop. It raises nothing: an unexpected error ends it as `failed`.

**A mark during a search.** The transaction of an answer locks each saved offer it reads, so a mark of the person waits for it. `save_joined` never writes the status, its date or the date the offer was added. The same transaction locks the profile against deletion, not against edits.

**Several offers at once.** The transaction of an answer, the recheck, a mark of several offers and any mark with a profile (`OfferStore.open_batch`) take the same advisory lock first (`pg_advisory_xact_lock`), so one waits for the other to end instead of waiting for each other's rows. The mark of one offer without a profile does not take it. Before deciding whether a new ad arrives dismissed, the transaction also locks the saved offers of that company.

**Ids of a CV.** The tailoring step picks sections, projects, roles and bullets by id, so an id always means the same item:

- The first save fixes the ids of the import. They are never calculated again from the position.
- An edited or moved item keeps its id. A new item is sent without one and gets a random one.
- An id that is repeated, or that the saved CV does not have, is rejected.

**Edits.** `revise` receives the whole CV and the version it started from. The `UPDATE` compares the version again, so of two edits at the same time only one is saved. A missing or unknown field is an error, because what is left out is deleted.

The `revise` of a search profile works the same way. The foreign key of the table checks that the CV of a profile exists.

**Deletion.** `delete` removes the whole CV or search profile for good. Like `revise`, it receives the version the person saw, and the `DELETE` compares it again, so an item edited at the same time stays. The same foreign key holds the rule that a CV used by a profile stays: Postgres refuses the delete and `PostgresResumeStore` raises `ResumeInUseError`, so a profile saved at the same moment is not left without its CV. Deleting a search profile also deletes its evaluations and searches, also a running one, and keeps the offers and their sources. The API answers 204, and CORS and the origin guard let the web app send `DELETE`.

### Adaptador de LinkedIn

`src/job_helper/infrastructure/linkedin/` implementa el puerto `JobSource` sobre el Chrome de la persona. Usa la API síncrona de Playwright, que solo entra por `session.py` y `source.py`.

| Fichero | Qué hace |
| --- | --- |
| `session.py` | Se conecta por CDP al Chrome que ya está abierto y abre una pestaña nueva; nunca lanza ni cierra un navegador. Si no puede, lanza `BrowserUnavailableError`. |
| `pacing.py` | `HumanPacer` escribe y espera con los tiempos de `Pacing` de `criteria.yaml`. |
| `urls.py` | Funciones puras sobre las URLs y el texto de búsqueda, y la detección del muro de login. |
| `selectors.py` | Los selectores y los scripts de JavaScript que leen tarjetas y detalle. Es el único fichero que los define. |
| `parsing.py` | Funciones puras que convierten esos datos en `JobPosting`; un campo obligatorio ausente es `PageStructureError`. |
| `risk.py` | `detect_risk` reconoce en la URL o el título de una página una señal de riesgo de LinkedIn. Es una función pura, sin Playwright. |
| `source.py` | `LinkedInJobSource` implementa `JobSource`: aplica los `Limits`, comprueba el riesgo y el login tras cada navegación y salta con un aviso las tarjetas rotas. |

`bootstrap.py` lee `CHROME_CDP_URL` del `.env` y conecta el adaptador.

### Grafo del día

`src/job_helper/infrastructure/daily_graph.py` construye un `StateGraph` de LangGraph con seis nodos en cadena: `search` (lanza cada búsqueda), `dedupe` (quita las ofertas con estado y las repetidas), `card_filter` (descarta con la tarjeta), `open_jobs` (abre cada candidata y descarta con la descripción), `score` (puntúa y busca ofertas parecidas) y `write` (arma el resultado y lo guarda). Las dependencias quedan en el cierre de cada nodo, y las reglas están en `application/` (`candidate_filters`, `offer_scoring`, `marked_similarity` y `daily_outcome`): el grafo solo las encadena. `run_daily_graph` envuelve la ejecución: registra cada una con `RunLog`, escribe el bloqueo con `RunBlock` si una señal de riesgo la detiene y relanza el error.

### Proveedores de modelos

- `model_provider.py` define el contrato `ModelProvider`: crear un chat con salida estructurada, comprobar el modelo (`check`), liberarlo (`release`) y clasificar un error de la llamada como `unavailable`, `invalid_response` o ninguno (`classify_error`). Su campo `data_recipient` dice a quién salen los datos, o `None` si el modelo es local.
- `provider_registry.py` tiene el registro `PROVIDERS` y `create_provider`, que elige según `MODEL_PROVIDER`; `ollama` (por defecto, si está vacía o ausente) o `claude`.
- `ollama_provider.py` implementa el contrato con `ChatOllama`. Sus funciones `check_ollama` y `release_ollama` hablan con la API de Ollama; `check_ollama` comprueba también los embeddings.
- `claude_provider.py` implementa el contrato con `ChatAnthropic`, contra la URL fija de la API. `check` consulta el modelo sin generar texto y su motivo nunca lleva la clave.
- `model_scorer.py` y `model_tailor.py` reúnen los prompts, los esquemas de respuesta y la validación, y traducen la clase del fallo a un error del catálogo de `shared/errors.py`. Un error sin clasificar se relanza.
- `bootstrap.py` crea el proveedor solo para comprobar el entorno, el día y `tailor`, y libera el modelo al terminar el día y `tailor`. `run_tailor` llama a `check` antes de generar, y los dos avisan si `data_recipient` no es `None`.

### Memoria semántica

`src/job_helper/infrastructure/semantic_memory.py` implementa el puerto `SemanticMemory` con `Mem0SemanticMemory`. `mem0` y `qdrant_client` solo entran por este módulo (contrato `forbidden`; ver «Verificación de fronteras»).

- El import y el cliente son perezosos: se crean en la primera llamada. Un fallo de import, de apertura o del almacén es `SemanticMemoryError` con la causa encadenada.
- Qdrant va en fichero (`data/mem0/qdrant`) y los embeddings son `nomic-embed-text` por Ollama. La memoria usa `OLLAMA_BASE_URL` y `OLLAMA_MODEL` sea cual sea el proveedor elegido. Mem0 no infiere nada: cada oferta se guarda tal cual (`infer=False`).
- Qdrant en fichero admite un solo proceso a la vez: un subcomando con el día en marcha falla con `SemanticMemoryError`.
- `close()` libera el cliente y es idempotente; la raíz de composición lo llama en su `finally`, así `data/mem0` queda libre al terminar.

## Módulos

- Cómo se reconoce un módulo: no hay; cada capa es una carpeta directa de `src/job_helper/` (ver la intro del mapa).
- API pública: cada fichero importa del submódulo de `application/` que necesita. El `__init__.py` de `application` no exporta nada.

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `notebooks/*.ipynb` | Presentación | Celdas delgadas, como define la fila de Presentación. |
| `src/job_helper/` | Paquete instalable con uv | Layout `src/` que exige `pyproject.toml`. |
| `src/job_helper/__main__.py` | Entrada de `python -m job_helper` | Delgado: llama a `cli.main` y sale con su código. |
| `[project.scripts]` en `pyproject.toml` | Script `job-helper` (`job_helper.cli:main`) | Lo instala `uv sync`; el nombre `main` lo imponen las dos entradas (R-EST-08). |

LangChain y LangGraph solo se importan desde infraestructura. Playwright, desde infraestructura y `bootstrap.py`. `langgraph.store.sqlite` solo entra por `infrastructure/offer_state_store.py`, y Mem0 y Qdrant por `infrastructure/semantic_memory.py`. Pydantic se importa en `shared/` y `domain/` (ver R-DOM-01) y en infraestructura para validar y traducir sus errores. `rich` solo se importa desde `cli.py`.

## Intensidad y organización

- Intensidad:
  - Variante completa: exclusiones y rúbrica son reglas de negocio y viven en `domain/`.
- Organización: solo por capa.
- Nombres de archivo: `snake_case.py`, según PEP 8.
- Unidades por archivo: un caso de uso por archivo.

## Estilo de los casos de uso

Funciones que reciben sus dependencias como parámetros. El estilo es único en todo el paquete (R-PAR-08).

## Vocabulario de operaciones

Verbos del negocio con los que se nombran casos de uso y métodos (R-EST-09). Sin nombres genéricos de CRUD ni verbos del protocolo cuando el negocio tiene un término propio. Un término nuevo se fija en el plan de la tarea (R-EST-10).

- Verbo de lectura: `load` (`load_criteria`, `load_profile`, `load_settings`, `load_text`); verbos de la oferta: `mark`, `reopen`, `list`, `parse`; verbos de la memoria: `add`, `similar`, `similar_to`, `set_state`, `remove`; verbo de adaptar los documentos: `tailor` (`tailor_documents`, `tailor_cv`, `tailor_letter`, `run_tailor`, `tailor_markdown`); verbo del borrado por antigüedad: `forget`. `delete` is another thing: the person removes one whole CV or search profile; `remove` stays for the memory.
- Verbs of the CV: `preview` (read a file without saving), `save` (a new one), `revise` (an edited one), `delete`, `list` and `load`.
- Verbs of the search profiles: `save`, `revise`, `delete`, `list` and `load`, as for the CV.
- Verbs of the saved offers (v2): `list`, `load` and `mark` (one or several).
- Copies and groups (v2): `rank` the copies of an offer and `group` the ads of one job.
- Job sources (v2): `fetch` reads offers from a source, and `title_matches` compares a title with the job titles.
- Rules of a search (v2): `evaluate` an offer against a profile, `check` one group of rules, and `join` the copies of an offer.
- Searches (v2): `plan` the sources, `start`, `run`, `load` and `interrupt` a search, and `recheck` the saved new offers.

## Errores de dominio

- Cómo se entregan (excepciones o valores de error): excepciones, la forma natural de Python.
- Dónde vive el catálogo: `src/job_helper/shared/errors.py`. La base es `JobHelperError`, con `details` (una lista de `ErrorDetail`: campo, mensaje y valor). Quien traduce un fallo externo encadena la causa con `raise ... from error`.

| Clase | `kind` | `code` | Quién lo lanza y qué pasa |
| --- | --- | --- | --- |
| `InvalidCriteriaError` | `VALIDATION` | `INVALID_CRITERIA` | `config_files` cuando `criteria.yaml` no es YAML válido o no cumple el esquema. Detiene el día. |
| `BrowserUnavailableError` | `UNAVAILABLE` | `BROWSER_UNAVAILABLE` | `linkedin/session.py` cuando no hay Chrome en la dirección CDP o no tiene contextos. Detiene el día. |
| `LoginRequiredError` | `UNAUTHENTICATED` | `LOGIN_REQUIRED` | `linkedin/source.py` cuando LinkedIn redirige al login y no hay señal de riesgo. Detiene el día sin bloquearlo: no escribe `data/run-block`. |
| `RunBlockedError` | `UNAVAILABLE` | `RUN_BLOCKED` | `linkedin/source.py` ante una señal de riesgo, y `run_daily` si `data/run-block` ya existe. Detiene el día; mientras el fichero exista, el día no se ejecuta. |
| `LimitReachedError` | `LIMIT` | `LIMIT_REACHED` | `linkedin/source.py` al alcanzar `limits.max_jobs_opened`. No detiene el día: `open_jobs` deja de abrir y sigue con lo abierto. |
| `ConfigNotFoundError` | `NOT_FOUND` | `CONFIG_NOT_FOUND` | `run_daily` si falta `config/criteria.yaml` o `config/profile.md`; `config_files` desde `run_tailor` si falta `config/master_cv.md`, `config/cv_template.tex` o `config/cover_letter_template.md` (con `--letter` o `--letter-only`). Detiene la ejecución. |
| `InvalidJobRefError` | `VALIDATION` | `INVALID_JOB_REF` | `presentation/job_ref.py` si la referencia no es un id ni una URL de oferta. El subcomando sale con 1 sin llamar a `bootstrap`. |
| `PageStructureError` | `UNEXPECTED` | `PAGE_STRUCTURE` | El adaptador de LinkedIn cuando a la página le falta lo esperado. Detiene el día solo en las paradas de [«Avisos y paradas»](USAGE.md#avisos-y-paradas); si no, es un aviso. |
| `ScorerUnavailableError` | `UNAVAILABLE` | `SCORER_UNAVAILABLE` | `ModelScorer` y `ModelTailor` cuando el proveedor clasifica el fallo de la llamada como `unavailable`, y `run_tailor` cuando `check` devuelve un motivo. Detiene el día o `tailor`. `check_environment` reutiliza su texto sin lanzarla. |
| `UnknownModelProviderError` | `VALIDATION` | `UNKNOWN_MODEL_PROVIDER` | `create_provider` cuando `MODEL_PROVIDER` no está en el registro. Detiene el día o `tailor` antes de abrir los almacenes. `check_environment` lo anota como problema. |
| `InvalidScoreError` | `UNEXPECTED` | `INVALID_SCORE` | `ModelScorer` cuando la respuesta no cumple el esquema o se sale de 0 a 10. No detiene el día: el grafo salta esa oferta. |
| `SemanticMemoryError` | `UNAVAILABLE` | `SEMANTIC_MEMORY_UNAVAILABLE` | `semantic_memory.py` cuando Mem0 o Qdrant fallan. No detiene el día: el grafo lo convierte en un aviso, `mark` y `reopen` lo devuelven en su resultado, `similar` y `tailor` lo muestran y salen con 1 y `forget` deja la memoria como almacén fallido. |
| `DataStoreError` | `UNAVAILABLE` | `DATA_STORE_UNAVAILABLE` | Los almacenes de `data/` cuando `forget_before` falla, y `tailored_files` cuando `write` o `forget_before` falla con `store="tailored"`. No detiene el día: `forget_old_data` lo captura por almacén; `tailor` sale con 1 sin dejar ficheros a medias. |
| `OfferTextNotFoundError` | `NOT_FOUND` | `OFFER_TEXT_NOT_FOUND` | `tailor_documents` cuando `load_text` da `None` o texto vacío; no se llama al modelo ni se escriben ficheros. El detalle `job_id` nombra la oferta. |
| `InvalidTailorResponseError` | `UNEXPECTED` | `INVALID_TAILOR_RESPONSE` | El caso de uso ante ids ajenos al maestro o marcadores sin rellenar, y `ModelTailor` ante una respuesta que no cumple el esquema. No se escribe ningún fichero; la causa va encadenada. |
| `DatabaseNotConfiguredError` | `VALIDATION` | `DATABASE_NOT_CONFIGURED` | `load_database_url` when `DATABASE_URL` is missing, and `create_database_engine` when it is not a Postgres address. The API does not start. |
| `DatabaseUnavailableError` | `UNAVAILABLE` | `DATABASE_UNAVAILABLE` | `PostgresProbe` and `transaction` when Postgres does not answer. The API answers 503. |
| `DatabaseRejectedDataError` | `UNEXPECTED` | `DATABASE_REJECTED_DATA` | `transaction` when a constraint stops a write that the code had accepted. It names the constraint, never the row. |
| `InvalidResumeFileError` | `VALIDATION` | `INVALID_RESUME_FILE` | `preview_resume_import` when the file is larger than 1 MB, is not UTF-8 text, repeats an id or has no content. |
| `InvalidResumeError` | `VALIDATION` | `INVALID_RESUME` | The rules of `domain/resumes/items.py`: empty texts, and repeated or unknown ids. Each detail names its place, such as `roles.0.bullets.1.id`. |
| `ResumeNotFoundError` | `NOT_FOUND` | `RESUME_NOT_FOUND` | `load_resume`, `revise_resume` and `delete_resume`. |
| `ResumeNameTakenError` | `CONFLICT` | `RESUME_NAME_TAKEN` | `PostgresResumeStore` when another CV has that name, whatever the capitals. |
| `ResumeChangedError` | `CONFLICT` | `RESUME_CHANGED` | `revise_resume` when the edit started from an old version, and `delete_resume` when the version is old. |
| `ResumeInUseError` | `CONFLICT` | `RESUME_IN_USE` | `PostgresResumeStore` when the foreign key of `search_profiles` refuses to delete a CV. With an old version, `RESUME_CHANGED` comes first. It carries no names. |
| `InvalidSearchProfileError` | `VALIDATION` | `INVALID_SEARCH_PROFILE` | The rules of `domain/profiles/rules.py`, and `PostgresSearchProfileStore` when the CV does not exist. Each detail names its field, never its value. |
| `SearchProfileNotFoundError` | `NOT_FOUND` | `SEARCH_PROFILE_NOT_FOUND` | `load_search_profile`, `revise_search_profile`, `delete_search_profile`, `list_profile_offers`, `load_offer` (with a profile), `start_search`, `load_last_search` and `PostgresSearchRunStore.add`. |
| `SearchProfileNameTakenError` | `CONFLICT` | `SEARCH_PROFILE_NAME_TAKEN` | `PostgresSearchProfileStore` when another profile has that name, whatever the capitals. |
| `SearchProfileChangedError` | `CONFLICT` | `SEARCH_PROFILE_CHANGED` | `revise_search_profile` when the edit started from an old version, and `delete_search_profile` when the version is old. |
| `OfferNotFoundError` | `NOT_FOUND` | `OFFER_NOT_FOUND` | `load_offer` and `mark_offer`. |
| `OfferSourceUnavailableError` | `UNAVAILABLE` | `OFFER_SOURCE_UNAVAILABLE` | The sources in `infrastructure/sources/`, with the reason `no_answer`, `rate_limited` or `bad_answer`. It stops that source only and names no search term, address or answer. `run_search` catches it and keeps the reason as a warning of the search, with the time the source asked to wait for, so the API does not answer it. |
| `SearchAlreadyRunningError` | `CONFLICT` | `SEARCH_ALREADY_RUNNING` | `SearchThread` while its thread is alive, and `PostgresSearchRunStore` when the database already has a `running` search. |
| `SearchTooSoonError` | `CONFLICT` | `SEARCH_TOO_SOON` | `domain/search/repeat.py`, when a new search would ask no source: each one was read less than an hour ago or asked to wait. The detail `available_at` has the first time in UTC at which one can be asked. |
| `SearchNotFoundError` | `NOT_FOUND` | `SEARCH_NOT_FOUND` | `load_search` and `load_last_search`. |

The API answers every error with `{"error": {"code", "message", "details"}}`, except an unknown host name, which gets a plain 400. The status comes from `kind`: `VALIDATION` is 422, `NOT_FOUND` is 404, `CONFLICT` is 409, `UNAVAILABLE` is 503 and the rest is 500. It adds codes that are not in the catalogue, because they belong to HTTP: `INVALID_REQUEST`, `ORIGIN_NOT_ALLOWED`, `INTERNAL_ERROR` and the standard names, such as `NOT_FOUND`. No response repeats the data that was sent. The web app can read every error answered to its own address, `INTERNAL_ERROR` included.

Qué hacer ante cada código está en [USAGE.md](USAGE.md#errores).

- `kind` además de VALIDATION y NOT_FOUND (usado por `ConfigNotFoundError` y `OfferTextNotFoundError`): `UNAVAILABLE`, `UNAUTHENTICATED`, `LIMIT`, `CONFLICT` y `UNEXPECTED`.
- Qué se hace fuera del dominio (protocolo, logs, trazabilidad): los notebooks y el comando `job-helper` muestran el código, el mensaje y los detalles con `error_markdown`, sin traza ni secretos ni datos de sesión. El comando sale después con 1; `mark`, `list`, `similar`, `forget` y `tailor` hacen lo mismo con sus errores.

Una sola forma en todo el paquete (R-ERR-05).

## Verificación de fronteras

- Tools: import-linter for the backend, with its contracts in `[tool.importlinter]` of `pyproject.toml`, and `dependency-cruiser` for the web app, with its rules in `frontend/.dependency-cruiser.cjs`.
- Comando: `make boundaries`

The rules of the web app are in [Imports](#imports). The contracts of the backend:

1. **Capas** (`layers`): `presentation | infrastructure` > `application` > `domain` > `shared`. Presentación e infraestructura son independientes entre sí.
2. **Librerías externas** (`forbidden`): `playwright`, `anthropic`, `langchain`, `langchain_anthropic`, `langchain_core`, `langchain_ollama`, `langgraph`, `mem0` y `qdrant_client` no se importan desde `domain`, `application`, `presentation` ni `shared`. `bootstrap.py` queda fuera de la prohibición.
3. **Presentación sin dominio** (`forbidden`): `presentation` no importa `job_helper.domain`; con `allow_indirect_imports = true`, puede usar `application`, que sí lo importa.
4. **Database** (`forbidden`): `sqlalchemy`, `alembic` and `psycopg` are imported only from `infrastructure`. The migrations are outside the package.
5. **API** (`forbidden`): `fastapi`, `fastapi_offline`, `starlette` and `uvicorn` are imported only from `presentation/api/`, `bootstrap.py` and `main.py`.

Los orígenes de los contratos 2 a 5 llevan comodín (`*.domain`, `*.presentation`...) porque import-linter falla si un origen literal no existe todavía.

**R-EST-06 (DEF)** `.github/workflows/ci.yml` ejecuta `uv run lint-imports`, con el resto de comandos de calidad, en cada push y cada pull request. Los contratos comprueban:

- R-GEN-04: las dependencias entre capas van solo hacia dentro.
- R-DOM-01: `domain` no importa las capas exteriores ni las librerías del contrato `forbidden`. Pydantic queda permitido (ver R-DOM-01 en «Excepciones y decisiones»).
- R-SHR-01: `shared` no importa ninguna otra capa del paquete.
- R-PRE-04: `presentation` no importa `infrastructure` (capas) ni `domain` (contrato 3).

R-EST-02 no aplica: sin módulos (ver R-EST-07 en «Excepciones y decisiones»). R-SHR-02 (shared sin negocio ni entrada/salida) se revisa a mano.

## Excepciones y decisiones

| Fecha | Regla | Decisión | Motivo |
| --- | --- | --- | --- |
| 2026-12-02 | R-EST-07 | Organización solo por capas, sin módulos ni carpeta `platform/`: `shared/`, `domain/`, `application/`, `infrastructure/`, `presentation/` y `bootstrap.py` dentro de `src/job_helper/`. El catálogo de errores vive en `shared/errors.py`. | Decisión de la persona responsable: un solo subdominio (la shortlist diaria) no justifica módulos, y el texto y los errores se comparten entre dominio e infraestructura. |
| 2026-12-02 | R-DOM-01 | `domain/` y `shared/` importan Pydantic para los modelos, la validación de los criterios y los detalles de error. | Decisión de la persona responsable. |
| 2026-12-01 | R-PAR-08 | Casos de uso como funciones. | Es lo más simple en Python para un proyecto de una persona. |
| 2026-12-03 | R-FLU-02 | `cli.py` y `__main__.py` viven fuera de las capas, junto a `bootstrap.py`. `cli.py` importa `bootstrap`, `presentation` y `shared.errors`, no `application`. | El comando compone la raíz de composición con la presentación, y `presentation/` no puede importar `bootstrap`, que importa infraestructura. |
| 2026-12-08 | R-SHR-02 | `shared/linkedin_urls.py` conoce el formato de la URL de una oferta de LinkedIn. | La usan `presentation` e `infrastructure`, que son capas hermanas y no se importan, y `application` no debe conocer LinkedIn. Solo es un formato de texto, sin estado ni entrada/salida. |
| 2026-12-02 | R-FLU-01, R-APL-05 | El caso de uso del día lo orquesta un grafo de LangGraph en `infrastructure/daily_graph.py`, no la capa de aplicación. Las reglas siguen en `application/` (`candidate_filters`, `offer_scoring`, `marked_similarity` y `daily_outcome`) y el grafo solo encadena los pasos y recibe sus dependencias por los puertos. | LangGraph no puede entrar en `application/` (contrato `forbidden` de import-linter). |
| 2026-12-09 | R-APL-02 | Los casos de uso no reciben un comando inmutable ni un objeto de entrada: reciben parámetros sueltos. Donde hay `*`, delante van las dependencias o el dato que se procesa y detrás el resto, que se pasa por nombre (por ejemplo, `mark_offer(store, memory, *, job_id, state, at)`). `list_offers`, `new_cards` y `similar_marked_offers` no lo usan. | Es lo más simple en Python para un proyecto de una persona, y el nombre en cada dato hace legible la llamada sin repetir el objeto. |
| 2026-12-09 | R-PAR-09 | Los casos de uso no siguen RORO: usan el estilo híbrido descrito en R-APL-02. | Igual que R-APL-02. |
| 2026-12-09 | R-EST-07 | `domain/documents/` es la única subcarpeta de `domain/` de la herramienta actual. | `documents` tenía cinco responsabilidades y 440 líneas; una carpeta evita cinco ficheros sueltos más en `domain/`. |
| 2026-12-09 | R-ERR-17 | No hay una fábrica única de errores: cada error es una clase de `shared/errors.py` con su `kind` y su `code`. | Con quince errores, una fábrica añade indirección sin ganancia de lectura. |
| 2026-12-09 | R-ERR-02 | Los `code` son identificadores como `INVALID_CRITERIA`, no `etiqueta.razón`. | Cada clase de error ya identifica su etiqueta; el código plano es estable y suficiente para un proyecto de una persona. |
| 2026-12-29 | R-EST-07 | The v2 code uses a folder per topic inside each layer (`domain/resumes/`, `application/resumes/`). | Decided in [ROADMAP.md](ROADMAP.md#backend-layers). |
| 2026-12-29 | R-APL-05 | Each call to a store is its own transaction, opened in infrastructure. A search is the exception: `recheck_offers` and `save_found_offers` open one with `OfferStore.open_batch`. | `start_search` and `run_search` write several times, and each of those writes stands on its own. The other use cases write once. `revise` compares the version inside that write, so reading before does not need the same transaction. |
| 2026-12-29 | R-ERR-03 | `DatabaseRejectedDataError` and `DatabaseNotConfiguredError` do not keep their cause. | Postgres writes the rejected row in its message, and an address can hold a password: the cause would take them to the log. |
| 2027-01-01 | R-ERR-03 | `OfferSourceUnavailableError` does not keep its cause. | The errors of `httpx` and of JSON hold the address, which has the search terms, or the answer. |
| 2027-01-01 | R-ERR-03 | An unexpected error in a search is logged by its type only, without its message, cause or trace. | The text of an error can repeat a title or a search term. |

## Frontend

The map of the web app. Paths in this section start at `frontend/`, and there is no `src/`. How it looks is in [DESIGN.md](DESIGN.md), and its code rules are in [STYLE.md](STYLE.md#typescript).

### Presentation only

The web app shows data and collects input. It has no business rules and no `domain/` or `infrastructure/` folders, and it reaches the backend only through the client generated from `backend/openapi.json`. The browser calls the API directly: the web app never forwards a request to it ([security.md](security.md), T-06).

The four layers of the backend do not apply here. The rules, the use cases and the data stores are all in the backend, so the same layers in the web app would be empty or would repeat those rules. All of the web app is the presentation of that system.

### Folders

| Path | Holds |
| --- | --- |
| `app/[locale]/` | The root layout and thin pages that only put sections together |
| `features/<name>/` | One feature, self-contained |
| `app/globals.css` | The colour, text size and radius variables of [DESIGN.md](DESIGN.md#colours), light and dark. Colours are written only here. A colour that differs is one `light-dark()` pair, and `data-theme` on `<html>` picks the side |
| `components/ui/` | The shared button, fields, dialog, folding part, file button, choice menu, lists, boxes of values, tickable choices, tabs, chips, list rows, notices, bar of actions and text link, most built on Base UI, and any component that shadcn/ui adds |
| `components/layout/` | The page frame, with its header and title, the main menu and the theme switch |
| `components/shared/` | App components used by two or more features: the parts the CV and profile forms share, such as the foldable parts, lists of items, text field, save bar, error notice, dialogs and loading states, the [check for changes](#saved-items-in-memory) and the notice with "Try again" |
| `hooks/`, `providers/` | Shared hooks, such as saving a form, reading a saved item, naming countries and languages (`use-names.ts`) and the one that [asks before leaving](#leaving-with-unsaved-changes), and providers |
| `lib/api/` | `generated/`, the client that `make client` writes and nobody edits by hand, and `client.ts`, which gives it the address of the API and a 10-second limit; and `errors.ts`, which tells what went wrong in a call |
| `lib/i18n/` | The translations setup, described in [ROADMAP.md](ROADMAP.md#web-app-translations) |
| `lib/theme.ts` | The theme choice: reads it, applies it and saves it, without React |
| `lib/` (other files) | Logic without React that features and components share: the [copy of a saved item](#saved-items-in-memory), reading a save error, the loading state of a request, handing a new item to its page, field ids, searching names, splitting typed values, the country codes (`countries.ts`) and class names |
| `locales/` | The visible texts |
| `tests/unit/`, `tests/e2e/` | Tests |

A feature has these folders. Create one only when it has something to hold.

| Folder | Holds |
| --- | --- |
| `sections/` | The large blocks that pages use |
| `components/` | The parts of those blocks; it may have subfolders |
| `hooks/` | The feature's hooks |
| `constants/` | The feature's constants |
| `types/` | The feature's own types (API types come from the [generated client](STYLE.md#typescript)) |
| `utils/` | The feature's helpers |

Each feature has one `index.ts` that lists only what pages need. There is no index per component folder. Inside a feature, import files directly, not through its own index.

| Where does it go? | Place |
| --- | --- |
| A form that only Profiles uses | `features/profiles/components/` |
| An app button used by two features | `components/shared/` |
| A component added by shadcn/ui | `components/ui/` |

### Imports

Imports go one way:

```text
app  ->  features  ->  components, hooks, providers, lib
```

- `app` may also import from anything to its right.
- `app` imports a feature only through its `index.ts`.
- Nothing imports backwards.
- A feature does not import another feature. Code that both need moves to `components/shared/`, `hooks/` or `lib/`.
- No import goes in a circle, points to a file that does not exist, or leaves `frontend/`.

`dependency-cruiser` checks these rules, also in CI. The command is in [Verificación de fronteras](#verificación-de-fronteras).

### State and forms

| What | Where it lives |
| --- | --- |
| Data from the server | TanStack Query, [in memory](#saved-items-in-memory) |
| Filters | The URL |
| Theme | `localStorage` of the browser, and `data-theme` on `<html>` for Light or Dark, through `lib/theme.ts`. It is not sent to the API |
| Global state | No global store until something needs it |
| Forms | React Hook Form. On "Save CV", Zod checks the shape and the names of the added contact details. On "Save profile", the browser checks, mostly with Zod, that the required fields are filled, the name has up to 100 characters, the oldest offer is a whole number of days from 1 to 36500, and no unknown name is left in a box with a fixed list. The backend has the final word |

The codes of countries are constants in `lib/countries.ts`, which Jobs and Profiles use, and those of languages, regions and workplaces are in `features/profiles/constants/codes.ts`. A test compares them with the backend's. The names of countries and languages come from `Intl.DisplayNames` in the language of the page. The server and the browser may know different names, so they are drawn only after the API answers, which happens in the browser.

The server does not know the theme choice. So `app/[locale]/layout.tsx` puts a small script of `lib/theme.ts` in the `<head>`, which sets `data-theme` before the first paint and before the code of the app runs. Without it, a page with a stored choice would first show the colours of the system.

### Saved items in memory

Every profile, CV and list that was read stays in the memory of the browser tab until the tab is closed or reloaded (`gcTime: Infinity` in `providers/query-provider.tsx`). None of it is written to the storage of the browser. There are two exceptions to keeping it: when the person leaves the page of an item that is gone, or that has only an error and no copy, that query is removed; and a deleted item is removed at once, as explained below. What a finished save or deletion sent and received is kept only while its page is open (`gcTime: 0` for mutations).

A list is drawn from its copy and asked for again. A saved item also follows these rules, in `lib/saved-item.ts` and `hooks/use-saved-item.ts`:

- **Version decides.** An answer with an older `version` than the copy never replaces it. After a save, the request still running is cancelled and the saved item becomes the copy, also if the person has left the page.
- **Each visit asks again.** The form is filled from the copy at once, and the API is asked behind it. Nothing else asks: not the focus of the window, nor the network coming back. An item that was just created, or that a tap asked for in the last 10 seconds, is not asked for twice.
- **A tap asks with the page.** A profile tab that is not the current one, a row of the CV list, and the move from `/profiles` to the first profile ask for the item at the same time as its page. With `Link`, this is `onNavigate`, which does not run for a click that opens another tab or for one that the leave guard cancelled.

What the answer does to a form that was filled from a copy (`hooks/use-save-form.ts`, which waits for a running save or load to end):

| Answer | Form without changes | Form with changes |
| --- | --- | --- |
| The same version | Nothing | Nothing |
| A later version | It is filled with it, and the focus stays on the same field or button | What was typed stays, with the notice that the item changed somewhere else |
| The item is gone | The page says that it does not exist | What was typed stays, with a notice. After "Discard changes", the page says that it does not exist |
| The check fails | The form stays, with a notice and "Try again" | The same |

When "Load the saved version" fails, only its own notice shows, not also the one of the check. What the person sees is in [DESIGN.md](DESIGN.md#checking-for-changes).

**Deleting** (`hooks/use-delete-saved.ts`). It runs to its end also if the person leaves the page:

- While it runs, nothing in the form of that item can be edited, saved, loaded or deleted again, also on a page of it opened again, and a check does nothing. Leaving asks nothing.
- When the API deletes it, or answers that it no longer exists, its copy is removed and its row is dropped from the list at once, and the list is asked for again. The tab records the key of the item, not its content, so it is never asked for again: a later visit says that it does not exist, and `/profiles` takes its first profile from the list without that row.
- After a success, the page moves to the list of CVs or to `/profiles`. A link of the web app, Back or Forward used while it ran wins over that move (`useLeftWhile`).
- After another refusal, the copy stays and the list is asked for again. For a CV in use, the web app first reads the list of profiles again, to name those that use it.
- A notice of a deletion is not replaced by what a check finds.

The name for the [message after deleting](DESIGN.md#deleting) is handed to the next page in memory only.

**Pages.** `experimental.staleTimes` in `next.config.ts` keeps a visited page in the browser for 30 days, for dynamic and static pages. Without it, Next.js asks the web server for a dynamic page on each visit, and the copy cannot be drawn at once. The flag is experimental in Next.js. It is safe here because the pages hold no data of the person: the browser reads that from the API.

### Jobs

`features/jobs/` is the [Jobs page](DESIGN.md#jobs). Which offers a country counts for, the order of places and links, whether an offer is closed and whether it can go back to New come from the API; `utils/` filters on those fields and puts them in words. Until the API answers, it also draws a mark over the list that was read: it takes an ad out of its group, makes a single remaining ad a plain row and corrects the counts.

- **The address is the state.** `/jobs?profile=&tab=&status=&country=&offer=` is read with `useSearchParams` (inside `Suspense`) and written with `history.pushState` or `replaceState`, so no change asks the web server for a page. A tab, and an offer on the phone, are pushed; filters, the profile and an offer on desktop replace. Tabs and rows are real links whose `onNavigate` cancels the navigation.
- **One list per profile** serves every tab and filter. It is drawn from its copy and asked again on each visit, on a change of tab or filter and on window focus. With a profile in the address, it and the list of profiles are asked at once.
- **The open offer** is asked only while it is on screen. What the row has is drawn at once, and the text when it arrives; the copy stays in memory and is asked again behind.
- **Marks** are one mutation, sent one after another (`scope`). While they run, they are drawn over the list that was read, without changing the copy in memory, so a failed one is simply no longer drawn. An answer is written into the copies, and the lists and offers are asked again. A change to New is drawn as New and corrected by the answer.
- **Font of the offer:** Source Serif 4 is declared in the root layout with `preload: false`, so its file is downloaded only when there is offer text to draw.

### Shared components

Buttons, fields and dialogs are drawn only in `components/ui/`. The rest of the web app places them and does not change their look. The rules are in [DESIGN.md](DESIGN.md#shared-components), and `tests/unit/design-system.test.ts` checks them with the tests.

### Leaving with unsaved changes

The App Router has no way to stop a navigation, so `hooks/use-leave-guard.ts` stops each way of leaving on its own:

| Way of leaving | What happens |
| --- | --- |
| A link of the web app | The click is cancelled and the web app's dialog opens. "Discard changes" clicks the same link again, so it does what it would have done |
| Back or forward | The dialog opens, using `window.navigation` |
| Reload, closing the tab, another site | The browser shows its own question (`beforeunload`) |

Limits: the browser lets a page stop back or forward only after the person has done something in it, so a second press without touching the page leaves without asking. A browser without `window.navigation` does not ask on back or forward.
