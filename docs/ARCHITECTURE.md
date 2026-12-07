# Mapa de capas

Estas rutas son la única referencia válida para ubicar archivos. La plantilla se adapta al proyecto, nunca al revés.

El proyecto es una herramienta local en Python 3.12 con layout `src/`. El paquete es `job_helper` y se organiza solo por capas, sin módulos. El notebook y el comando `job-helper` son las dos interfaces de uso; Playwright (por CDP contra el Chrome real), Ollama (vía LangChain), la orquestación del día con LangGraph y los ficheros de `config/` y `data/` son detalles de infraestructura.

```text
src/job_helper/
  shared/          piezas genéricas sin negocio: text, errors
  domain/          lógica pura sin entrada/salida: models, criteria, languages, workplace, exclusions, rubric
  application/     casos de uso y puertos (interfaces): ports, results, daily_steps, offer_state
  infrastructure/  config_files, daily_graph, linkedin/, ollama_scorer, run_files, shortlist_files, offer_state_store
  presentation/    helpers finos del notebook: shortlist_view
  bootstrap.py     raíz de composición
  cli.py           comando de terminal (fuera de las capas)
  __main__.py      entrada de `python -m job_helper`
notebooks/daily.ipynb
tests/
```

| Rol | Ruta o glob | Notas |
| --- | --- | --- |
| Presentación | `notebooks/`, `src/job_helper/presentation/` | `notebooks/daily.ipynb` tiene tres celdas de código delgadas: comprueba el entorno, ejecuta el día (si falla con un `JobHelperError`, muestra el error) y muestra el resultado solo si la celda anterior lo produjo, con las funciones de `bootstrap` y `presentation`. `presentation/shortlist_view` convierte en markdown los problemas de arranque, el top con su resumen (con la línea «Candidatas sin abrir por el límite» y, con el top no vacío, la sección «Posición en LinkedIn», una línea por oferta con su posición y su búsqueda), el bloque «Avisos» (solo si hay avisos, tras el resumen), los descartes y un `JobHelperError` (código, mensaje y detalles, sin traza). Con el almacén de estados, `shortlist_view` añade la columna `ID` (el `job_id`) al top y las vistas `offers_markdown` (tabla de `list` con id, título, empresa, estado, nota o regla, fecha y URL; la URL es la guardada o la construida con `offer_url`), `mark_markdown(record)` (resumen de `mark applied` y `mark rejected`) y `reopen_markdown(job_id, removed)` (resumen de `mark reopen`). Importa de `application` (incluidos `OfferRecord`, que `application` reexporta desde `domain`, y `offer_url`) y de `shared.errors`. |
| Aplicación | `src/job_helper/application/` | Casos de uso y puertos. `ports` define `SeenStore` (ofertas ya vistas: `is_seen` es `True` con cualquier estado; `record` recibe además `title`, `company` y `url` opcionales y deduce el estado: con `score`, `scored`; con `excluded_rule`, `discarded`), `OfferStateStore` (extiende `SeenStore` con `get`, `mark`, `reopen` y `list_offers`; ver `offer_state`), `JobSource` (fuente de ofertas: `search` devuelve un `SearchResult` con las tarjetas de una búsqueda resuelta y los avisos de las saltadas, `open_job` completa una oferta con su detalle, incluido el rango de empleados `employee_range`; cada método dice qué límite de `limits` cuenta; `visited_pages` da las URLs visitadas en orden, sin query ni fragmento), `Scorer` (`score` devuelve las 5 notas de una oferta a partir de la oferta, el perfil y los criterios), `ShortlistWriter` (`write` guarda el resultado del día), `RunLog` (`append` añade un `RunRecord` al registro de ejecuciones) y `RunBlock` (`block(signal, at)` marca el bloqueo del día). `results` define el resultado del día como dataclasses congeladas sin entidades de dominio: `DailyResult` (con `min_score`, el umbral de `thresholds.min_score` de la ejecución, `warnings`, los avisos de la ejecución, y `unopened_by_limit`, las candidatas que quedaron sin abrir por `limits.max_jobs_opened`), `ShortlistEntry` (con `position` y `search`, de dónde salió la oferta), `Discard`, `ScoreFailure`, `RunWarning` (aviso con `kind`, `subject` y `missing`; `kind` es `empty_search`, `skipped_card` o `skipped_job`), `SearchResult` (`cards`, `positions`, el orden desde 1 de cada tarjeta entre las que devolvió LinkedIn, en paralelo a `cards`, y `skipped`), `CardOrigin` (`position` y `search` de una tarjeta), `TopPosition` (`job_id`, `position` y `search` de una oferta del top), `RunRecord` (una ejecución tal como se registra: `started_at`, `finished_at`, `pages`, `limits`, `limits_reached`, `signal`, `outcome`, `error_code`, `unopened_by_limit` y `top`) y `warning_lines`, que da las líneas del bloque «Avisos» para la vista y el escritor. `daily_steps` reúne las reglas del día como funciones con sus dependencias por parámetro: `new_cards` (quita vistas y repetidas), `card_exclusion` y `full_exclusion` (descartes con la tarjeta y con la descripción), `to_ranked` (total ponderado; sin salario en la oferta, la nota de salario no cuenta), `finish` (ranking y `DailyResult`, con el `min_score` de los criterios, los `warnings` del grafo, los orígenes de las tarjetas y las candidatas sin abrir) y `build_run_record` (el `RunRecord` de la ejecución; sin resultado, en bloqueo o error, no lleva top ni candidatas medidas). Cada descarte o puntuación se registra en el `SeenStore` con la hora de la ejecución y el título, la empresa y la URL de la oferta. `offer_state` reúne los casos de uso sobre el estado de las ofertas, como funciones que reciben el `OfferStateStore`: `parse_job_ref` (id numérico tal cual; URL de LinkedIn con `/jobs/view/[slug-]<id>` o `currentJobId=<id>`; si no, `InvalidJobRefError`), `offer_url` (`https://www.linkedin.com/jobs/view/<id>/`), `mark_offer` (marca `applied` o `rejected`; crea la oferta si no estaba), `reopen_offer` (la borra; `False` si no estaba) y `list_offers` (filtro opcional por estado, la más reciente primero). |
| Dominio | `src/job_helper/domain/` | Modelos y reglas del negocio: `models` (oferta, notas, exclusión, oferta puntuada, `OfferState` —`seen`, `discarded`, `scored`, `applied` o `rejected`— y `OfferRecord`, el estado guardado de una oferta: `job_id`, `state`, `first_seen`, `marked_at`, `score`, `excluded_rule`, `title`, `company` y `url`), `criteria` (esquema y validación de `criteria.yaml`, con los grupos de sinónimos de las exclusiones, la resolución de cada `location` a los `geo_id` de su grupo de `locations` en `resolve_searches`, que rechaza ubicaciones sin grupo y el presupuesto de búsquedas resueltas frente a `limits.max_searches`; el campo global opcional `posted_within_days` es un entero estricto ≥ 1 o `None` y cada `ResolvedSearch` lo lleva en `posted_within_days`), `languages` (vocabulario de idiomas y marcas de requisito y de extra), `workplace` (vocabulario de modalidades de trabajo y su traducción al valor canónico), `exclusions` (reglas de descarte; un grupo descarta si coincide cualquiera de sus términos; `find_exclusion` aplica las reglas en este orden: empresa, título, contrato, seniority, sector, `min_employees`, tecnologías, palabras de la descripción e idioma; `min_employees` (`Exclusions.min_employees`, entero ≥ 1 opcional) descarta si el máximo del `employee_range` es menor que el mínimo, y no descarta sin rango, con `+` o si el rango no se entiende) y `rubric` (total ponderado y ranking sobre cinco notas: `stack`, `seniority`, `workplace_location`, `salary` y `company_size`, con los pesos 40/20/20/12/8 en la plantilla; las claves `rubric.weights.company_trust` y `limits.max_company_pages` ya no existen y dan `INVALID_CRITERIA`). Sin entrada/salida. |
| Infraestructura | `src/job_helper/infrastructure/` | `config_files` (lectura de `config/`), `linkedin/` (Playwright por CDP; ver «Adaptador de LinkedIn»), `ollama_scorer` (`OllamaScorer` implementa `Scorer` con `ChatOllama` de LangChain, sin LangGraph: razonamiento desactivado, temperatura 0 y salida estructurada Pydantic con las 5 notas y un motivo por nota; `check_ollama` consulta `/api/tags`), `daily_graph` (orquestación del día con LangGraph; ver «Grafo del día»), `run_files` (`FileRunBlock` implementa `RunBlock` y escribe `data/run-block`, un JSON con `signal` y `date`, y lo lee con `read`, que da `None` sin fichero y un `RunBlockInfo` con campos `None` si es ilegible o incompleto; `JsonlRunLog` implementa `RunLog` y añade una línea JSON por ejecución a `data/runs.jsonl`; los dos crean la carpeta), `shortlist_files` (`MarkdownShortlistWriter` implementa `ShortlistWriter` y añade una sección `## HH:MM` por ejecución a `data/shortlists/AAAA-MM-DD.md`, con un bloque `### Avisos` tras el encabezado si hay avisos; con el top vacío, haya o no candidatas, escribe que ninguna oferta nueva llegó al umbral de `min_score` puntos) y `offer_state_store` (`OfferStateStoreAdapter` implementa `OfferStateStore` y `SeenStore` sobre el `SqliteStore` de LangGraph en `data/offer-state.sqlite`, una oferta por clave `job_id` en el namespace `offer_state`; `list_offers` pagina la búsqueda hasta agotarla porque el límite por defecto de `SqliteStore.search` es 10). Sustituye al antiguo `sqlite_store`. |
| Shared | `src/job_helper/shared/` | `text` (normalización sin mayúsculas ni tildes, búsqueda por palabra completa y partición en frases) y `errors` (catálogo de errores). Sin negocio ni entrada/salida, y no importa nada de `job_helper`. |
| Platform | No hay | La raíz de composición lee la configuración del entorno (`.env`) con `load_settings` y la entrega a las piezas que la necesitan. |
| Raíz de composición | `src/job_helper/bootstrap.py` | Crea las dependencias concretas y las conecta. `load_settings` carga `.env` sin pisar el entorno del proceso. `configure_tracing` desactiva LangSmith si falta la clave o es el marcador. `check_environment` lista los problemas de arranque y empieza por `data/run-block`: si existe, añade un problema con la señal y la fecha leídas (o sin ellas si es ilegible) que pide revisar LinkedIn a mano y borrar el fichero. `open_offer_store(root)` abre `data/offer-state.sqlite`; `mark_offer(root, action, ref)` marca o reabre una oferta (devuelve el `OfferRecord`, o un `bool` con `reopen`), `list_offers(root, state)` las lista y `parse_job_ref(ref)` da el id de una referencia, para que `cli.py` no importe `application`; los tres abren el almacén y lo cierran al terminar. `run_daily` empieza por leer `data/run-block`: si existe, lanza `RunBlockedError` con la señal leída (`unknown` si es ilegible) antes de cargar la configuración, construir el navegador o la fuente, y sin escribir `data/runs.jsonl` ni modificar el bloqueo. Si no existe, carga criterios, perfil y el almacén de estados con `open_offer_store` (un fichero de `config/` ausente es `ConfigNotFoundError`), crea el scorer, el escritor, `JsonlRunLog` (`data/runs.jsonl`) y `FileRunBlock` (`data/run-block`), y ejecuta en un hilo aparte (`run_in_worker`, un `ThreadPoolExecutor` de un hilo) todo lo que usa Playwright: la conexión por CDP, `LinkedInJobSource` y el grafo, al que pasa el registro, el bloqueo y el reloj. Así la API síncrona de Playwright no choca con el bucle asyncio de Jupyter. Al terminar, con éxito o con error, cierra la pestaña que abrió y el almacén. |
| Comando de terminal | `src/job_helper/cli.py`, `src/job_helper/__main__.py` | Fuera de las capas, junto a la raíz de composición (ver R-FLU-02 en «Excepciones y decisiones»). `cli.main` lee `--plain` y los subcomandos `mark {applied,rejected,reopen} REF` y `list [estado]` con `argparse` (`--plain` vale también dentro de cada subcomando) y busca la raíz. **Subcomandos.** Con `mark` o `list` llama a `bootstrap.mark_offer` o `bootstrap.list_offers`, sin `check_environment` ni `run_daily`, y muestra el resultado con `mark_markdown`, `reopen_markdown` u `offers_markdown`; sale con 0 (también `reopen` de una oferta ausente), 1 si hay un `JobHelperError` (`INVALID_JOB_REF`; lo muestra `error_markdown`) y 2 si `argparse` rechaza la acción o el estado. **Día.** Sin subcomando llama a `check_environment` y, sin problemas, a `run_daily`, y muestra los bloques con las vistas de `presentation/shortlist_view`; un `JobHelperError` de `run_daily` se muestra con `error_markdown`. Devuelve 0 si el día termina, 1 si hay problemas de entorno o un `JobHelperError`, y `argparse` sale con 2 ante un argumento desconocido. **Salida.** En una terminal renderiza cada bloque con `rich`; con `--plain`, o si la salida no es una terminal, escribe el markdown tal cual. `rich` solo se importa desde `cli.py`. `__main__.py` solo llama a `main` y sale con su código. |
| Pruebas | `tests/` | Árbol paralelo al de `src/job_helper/`. |

Fuera de las capas: `scripts/` (arranque de Chrome), `templates/` (plantillas de configuración), `docker-compose.yml` (Ollama).

### Adaptador de LinkedIn

`src/job_helper/infrastructure/linkedin/` implementa el puerto `JobSource` sobre el Chrome de la persona. Usa la API síncrona de Playwright, que solo entra por `session.py` y `source.py`.

| Fichero | Qué hace |
| --- | --- |
| `session.py` | `connect` se conecta por CDP (por defecto `http://127.0.0.1:9222`) y abre una pestaña nueva en el primer contexto del navegador. Nunca lanza ni cierra un navegador ni un contexto. Un fallo de conexión, o un navegador sin contextos, es `BrowserUnavailableError`, con la causa encadenada. |
| `pacing.py` | `HumanPacer` escribe carácter a carácter y hace las pausas con los tiempos de `Pacing` de `criteria.yaml`. El azar y la espera entran por parámetro. |
| `urls.py` | Funciones puras sobre URLs y texto de búsqueda: el texto que se escribe en la caja (palabras clave y modalidades), la URL de resultados con el texto (`keywords`) y la ubicación (`geoId`), el patrón de la URL de resultados, la URL y el id de una oferta, la detección del muro de login y `strip_query` (esquema, host y ruta, sin query ni fragmento). `with_search_filters` añade, sustituye o quita `f_TPR` según `posted_within_days`: `r<días × 86400>`, o sin `f_TPR` con `None`. |
| `selectors.py` | Selector de la caja de búsqueda y scripts JavaScript que `page.evaluate` ejecuta para leer tarjetas y detalle. Es el único fichero que los define. LinkedIn genera nombres de clase aleatorios, así que los scripts usan atributos estables (`componentkey`, `data-testid`, `aria-label`, `href`), títulos visibles en inglés y el orden de los párrafos. |
| `parsing.py` | Funciones puras que convierten los dicts de esos scripts en `JobPosting`; `parse_detail` lee el rango de empleados (`employee_range`) de `company_facts`. Un campo obligatorio ausente es `PageStructureError`. |
| `risk.py` | `detect_risk(url, title)` es una función pura, sin Playwright: da la señal de riesgo de una página (`RiskSignal`: `checkpoint`, `captcha`, `security_verification`, `unusual_activity` o `restricted`) o `None`. Mira primero la ruta de la URL (`/checkpoint`) y después el título en minúsculas; la query no cuenta. El login y el authwall no son señales de riesgo: los detecta `urls.is_login_wall`. |
| `source.py` | `LinkedInJobSource` implementa `JobSource` con una pestaña ya conectada, un `HumanPacer` y los `Limits`. Cuenta las ofertas abiertas y comprueba el tope antes de navegar; no visita páginas de empresa. Tras cada navegación (y tras `wait_for_url`, también cuando falla) `_check_risk` anota la URL sin query en `visited_pages` y mira la página: con una señal de `detect_risk` lanza `RunBlockedError`, sin la pausa ni más navegación, y si no, con el muro de login lanza `LoginRequiredError`; el riesgo gana al login y a `PageStructureError`. `search` devuelve un `SearchResult`, con la `position` (desde 1, tras el tope de `limits.max_cards_per_search`) de cada tarjeta válida; las rotas ocupan posición: salta con un `RunWarning` (`skipped_card`) cada tarjeta que `parse_card` rechaza con `PageStructureError`, y si hubo tarjetas leídas y ninguna válida falla con `PageStructureError`. Con 0 tarjetas leídas devuelve un resultado vacío; el aviso lo crea el grafo. La URL de resultados que recarga lleva `keywords`, `geoId` y, si la búsqueda tiene `posted_within_days`, `f_TPR`; el flujo de acciones es el mismo con y sin filtro. |

`bootstrap.py` lee `CHROME_CDP_URL` del `.env` y conecta el adaptador.

### Grafo del día

`src/job_helper/infrastructure/daily_graph.py` construye un `StateGraph` de LangGraph con seis nodos en cadena: `search` → `dedupe` → `card_filter` → `open_jobs` → `score` → `write`. Las dependencias (`JobSource`, `SeenStore`, `Scorer`, `ShortlistWriter`, criterios, perfil y hora de la ejecución) quedan en el cierre de cada nodo. `run_daily_graph` envuelve la ejecución con `RunLog`, `RunBlock` y el reloj (ver más abajo). Las reglas están en `application/daily_steps.py`; cada nodo las llama y pasa el estado al siguiente.

| Nodo | Qué hace |
| --- | --- |
| `search` | Lanza cada búsqueda de `resolve_searches(criteria)` y junta las tarjetas y los avisos de tarjetas saltadas; guarda el origen (`CardOrigin`: posición y texto de la búsqueda) de cada tarjeta, y la primera aparición gana. Una búsqueda sin tarjetas añade un aviso `empty_search`. Si todas las búsquedas dan 0 tarjetas, lanza `PageStructureError`. |
| `dedupe` | `new_cards`: quita las ofertas con estado en el almacén (cualquiera de los cinco) y las repetidas en la ejecución. |
| `card_filter` | `card_exclusion`: descarta con los datos de la tarjeta, sin abrir la oferta. |
| `open_jobs` | Abre cada candidata y le aplica `full_exclusion`. Con `LimitReachedError`, deja de abrir, cuenta las candidatas que quedan sin abrir (la actual y las siguientes) y sigue con las abiertas. Con `PageStructureError` en una oferta, añade un aviso `skipped_job` y sigue: la oferta no se puntúa ni entra en el histórico. Si todos los intentos fallan, lanza `PageStructureError`; `LimitReachedError` no cuenta como intento. |
| `score` | Llama al `Scorer` (sin señales de empresa) y a `to_ranked`. Con `InvalidScoreError`, anota la oferta en `score_errors` y sigue. |
| `write` | `finish` construye el `DailyResult`, con los avisos acumulados, los orígenes y las candidatas sin abrir, y el `ShortlistWriter` lo guarda. |

`run_daily_graph` recibe además `run_log`, `run_block` y `clock`, y registra cada ejecución con `build_run_record` (`started_at` es la hora de la ejecución, `finished_at` sale de `clock`, `pages` de `source.visited_pages`): con éxito añade un registro `completed` con el resultado; con `RunBlockedError` escribe el bloqueo con `RunBlock.block(signal, clock())`, añade un registro `blocked` (`signal` y `error_code` `RUN_BLOCKED`) y relanza; con otro error añade un registro `error` (`error_code` es el `code` del `JobHelperError` o `UNEXPECTED`) y relanza. `LoginRequiredError` es un `JobHelperError`: queda como `error` con `LOGIN_REQUIRED`, sin señal y sin bloqueo. Un fallo al escribir los ficheros no oculta el error original: Python lo encadena. Cada límite alcanzado aparece una vez en `limits_reached`. `ScorerUnavailableError` y los errores de la fuente que no son `PageStructureError` salen del grafo sin capturar. Un `PageStructureError` solo sale en las tres paradas de `search`, del adaptador y de `open_jobs`, y cuando `wait_for_url` falla en `source.search` porque la búsqueda no llega a la página de resultados.

## Módulos

- Cómo se reconoce un módulo: el proyecto no tiene módulos. Cada capa es una carpeta directa de `src/job_helper/`.
- API pública: lo que exporta el `__init__.py` de `src/job_helper/application/`.

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `notebooks/*.ipynb` | Presentación | Celdas delgadas: sin reglas de negocio ni acceso directo a infraestructura. |
| `src/job_helper/` | Paquete instalable con uv | Layout `src/` que exige `pyproject.toml`. |
| `src/job_helper/__main__.py` | Entrada de `python -m job_helper` | Delgado: llama a `cli.main` y sale con su código. |
| `[project.scripts]` en `pyproject.toml` | Script `job-helper` (`job_helper.cli:main`) | Lo instala `uv sync` en `.venv/bin/`; el envoltorio sale con el entero que devuelve `main`. El nombre `main` lo imponen las dos entradas (R-EST-08). |

LangChain, LangGraph y Playwright solo se importan desde infraestructura y desde `bootstrap.py`; `langgraph.store.sqlite` (dependencia `langgraph-checkpoint-sqlite`) solo entra por `infrastructure/offer_state_store.py`. Pydantic se importa en `shared/` y `domain/` para los modelos y su validación, y en infraestructura para traducir sus errores (ver R-DOM-01 en «Excepciones y decisiones»). `rich` da formato a la salida del comando y solo se importa desde `cli.py`.

## Intensidad y organización

- Intensidad:
  - Variante completa: exclusiones y rúbrica son reglas de negocio y viven en `domain/`.
- Organización: solo por capa.
- Nombres de archivo: `snake_case.py`, según PEP 8.
- Unidades por archivo: un caso de uso por archivo.

## Estilo de los casos de uso

Funciones que reciben sus dependencias como parámetros. El estilo es único en todo el paquete (R-PAR-08).

## Vocabulario de operaciones

Verbos del negocio con los que se nombran casos de uso y métodos (R-EST-09, R-EST-10). Antes de nombrar una operación, busca aquí su término; si no está, añádelo. Sin nombres genéricos de CRUD ni verbos del protocolo cuando el negocio tiene un término propio.

- Verbo de lectura: `load`; verbo de la oferta: `mark`, `reopen`, `list`, `parse` (`load_criteria`, `load_profile`, `load_settings`).

| Módulo | Operación | Qué significa en el negocio | Caso de uso y ruta |
| --- | --- | --- | --- |
| — | comprobar el entorno | Listar lo que falta para lanzar el día: configuración, criterios válidos y Ollama con el modelo. | `check_environment` en `bootstrap.py` |
| — | ejecutar el día | Lanzar las búsquedas, filtrar, puntuar, ordenar y guardar la shortlist de una ejecución. | `run_daily` en `bootstrap.py`; `run_daily_graph` en `infrastructure/daily_graph.py` |
| — | buscar | Leer las tarjetas de una búsqueda resuelta. | `JobSource.search` |
| — | avisar | Anotar que se saltó o no se pudo leer una tarjeta, una oferta o una búsqueda sin tarjetas, y seguir el día. | `RunWarning` y `warning_lines` en `application/results.py`; nodos de `infrastructure/daily_graph.py` |
| — | abrir una oferta | Completar una oferta con su detalle. | `JobSource.open_job` |
| — | leer el rango de empleados | Leer el rango de empleados de la empresa en el detalle de la oferta. | `parse_detail` en `infrastructure/linkedin/parsing.py`, dentro de «abrir una oferta» |
| — | descartar | Apartar una oferta que coincide con una exclusión, con la tarjeta o con la descripción, o cuyo rango de empleados queda por debajo de `exclusions.min_employees`. | `find_exclusion` en `domain/exclusions.py`; `card_exclusion` y `full_exclusion` en `application/daily_steps.py` |
| — | detectar riesgo | Reconocer en la URL o el título de una página una señal de riesgo de LinkedIn. | `detect_risk` en `infrastructure/linkedin/risk.py`; `_check_risk` en `source.py` |
| — | bloquear el día | Parar la ejecución con una señal de riesgo y dejar el bloqueo hasta que la persona lo quite. | `RunBlock.block`; `FileRunBlock` en `infrastructure/run_files.py`; `RunBlockedError` |
| — | registrar la ejecución | Anotar una línea por ejecución (completada, bloqueada o con error) en `data/runs.jsonl`. | `RunLog.append`; `JsonlRunLog` en `infrastructure/run_files.py`; `build_run_record` en `application/daily_steps.py` |
| — | medir | Anotar la posición de LinkedIn de cada oferta del top y las candidatas sin abrir por el límite. | `CardOrigin`, `TopPosition` y `RunRecord` en `application/results.py`; `finish` en `application/daily_steps.py`; nodos `search` y `open_jobs` |
| — | puntuar | Dar las 5 notas de una oferta según el perfil y los criterios. | `Scorer.score` |
| — | ordenar | Calcular el total ponderado y quedarse con el top según `thresholds`. | `to_ranked` en `application/daily_steps.py`; `rank` en `domain/rubric.py` |
| — | registrar en el histórico | Guardar en el almacén de estados una oferta descartada o puntuada, con su título, empresa y URL, y consultar si ya tiene estado. | `SeenStore.record`, `SeenStore.is_seen`; `OfferStateStoreAdapter` en `infrastructure/offer_state_store.py` |
| — | marcar una oferta | Anotar que la persona aplicó a una oferta o la rechazó; si no estaba en el almacén, la crea. | `mark_offer` en `application/offer_state.py` y en `bootstrap.py`; `OfferStateStore.mark`; `mark_markdown` |
| — | reabrir una oferta | Borrar su estado para que se abra y puntúe de nuevo; no pasa nada si no estaba. | `reopen_offer` en `application/offer_state.py`; `OfferStateStore.reopen`; `reopen_markdown` |
| — | listar ofertas | Mostrar las ofertas del almacén, con filtro opcional por estado, la más reciente primero. | `list_offers` en `application/offer_state.py` y en `bootstrap.py`; `OfferStateStore.list_offers`; `offers_markdown` |
| — | leer una referencia de oferta | Sacar el id de una oferta de un id numérico o de una URL de LinkedIn. | `parse_job_ref` en `application/offer_state.py` y en `bootstrap.py` |
| — | escribir la shortlist | Añadir el resultado de la ejecución al fichero del día. | `ShortlistWriter.write` |
| — | mostrar | Convertir los problemas de arranque, el resultado o un error en markdown para el notebook y el comando. | `*_markdown` en `presentation/shortlist_view.py`; `main` en `cli.py` |

El proyecto no tiene módulos; la columna «Módulo» queda con «—».

## Errores de dominio

- Cómo se entregan (excepciones o valores de error): excepciones, la forma natural de Python.
- Dónde vive el catálogo: `src/job_helper/shared/errors.py`. La base es `JobHelperError`, con `details` (una lista de `ErrorDetail`: campo, mensaje y valor). Quien traduce un fallo externo encadena la causa con `raise ... from error`.

| Clase | `kind` | `code` | Cuándo |
| --- | --- | --- | --- |
| `InvalidCriteriaError` | `VALIDATION` | `INVALID_CRITERIA` | `infrastructure/config_files.py`: `criteria.yaml` no es YAML válido o no cumple el esquema de `domain/criteria.py`. |
| `BrowserUnavailableError` | `UNAVAILABLE` | `BROWSER_UNAVAILABLE` | `linkedin/session.py`: no hay Chrome en la dirección CDP o no tiene contextos. Detalle con `cdp_url`. |
| `LoginRequiredError` | `UNAUTHENTICATED` | `LOGIN_REQUIRED` | `linkedin/source.py`: LinkedIn redirige a inicio de sesión, registro o authwall (`is_login_wall`) y `detect_risk` no da señal; `/checkpoint` es una señal de riesgo y da `RunBlockedError`, no esta. El mensaje pide iniciar sesión a mano en el Chrome de `scripts/start-chrome.sh`. No bloquea: no escribe `data/run-block` y el registro lo guarda como `error`. |
| `RunBlockedError` | `UNAVAILABLE` | `RUN_BLOCKED` | `linkedin/source.py`: `detect_risk` da una señal de riesgo (`checkpoint`, `captcha`, `security_verification`, `unusual_activity` o `restricted`) en la URL o el título tras una navegación. Detalle con `signal`. `run_daily_graph` escribe `data/run-block` y el registro lo guarda como `blocked`; `check_environment` falla mientras el fichero exista. `run_daily` (raíz de composición) también lo lanza, con la señal leída del fichero (`unknown` si es ilegible), al negarse a ejecutar si existe `data/run-block`, con `already_blocked=True`. Tiene dos mensajes, ambos piden revisar LinkedIn a mano y borrar el fichero: bloqueo nuevo (LinkedIn mostró una señal de riesgo y el día se detuvo; se escribe `data/run-block`) y día ya bloqueado (`data/run-block` ya existía por una señal anterior y no se ejecuta nada). |
| `LimitReachedError` | `LIMIT` | `LIMIT_REACHED` | `linkedin/source.py`: se alcanzó `limits.max_jobs_opened`. Detalle con el nombre del límite y su valor. |
| `ConfigNotFoundError` | `NOT_FOUND` | `CONFIG_NOT_FOUND` | `bootstrap.py`: `run_daily` no encuentra `config/criteria.yaml` o `config/profile.md` (traduce el `FileNotFoundError` de `config_files.py`). Detalle con `path`. Detiene la ejecución del día. Un YAML no válido sigue siendo `INVALID_CRITERIA`. |
| `InvalidJobRefError` | `VALIDATION` | `INVALID_JOB_REF` | `application/offer_state.py`: `parse_job_ref` recibe algo que no es un id numérico ni una URL de oferta de LinkedIn. Detalle con `ref`. `job-helper mark` lo muestra y sale con 1. |
| `PageStructureError` | `UNEXPECTED` | `PAGE_STRUCTURE` | `linkedin/urls.py`, `parsing.py` y `source.py`: a la página o a la URL le falta lo que se esperaba. Un detalle por campo que falta. Una tarjeta o una oferta rotas son avisos; el día para solo si todas las búsquedas dan 0 tarjetas, todas las tarjetas de una búsqueda están rotas o todas las ofertas abiertas están rotas. También falla si la búsqueda no llega a la página de resultados (`wait_for_url` en `source.search`). |
| `ScorerUnavailableError` | `UNAVAILABLE` | `SCORER_UNAVAILABLE` | `ollama_scorer.py`: Ollama no responde o no tiene el modelo. Detalles con `base_url` y `model`. Detiene la ejecución del día. |
| `InvalidScoreError` | `UNEXPECTED` | `INVALID_SCORE` | `ollama_scorer.py`: la respuesta del modelo no cumple el esquema o se sale de 0–10. Un detalle con `job_id` y uno por campo que falla. El grafo lo anota en `score_errors` y sigue con la oferta siguiente. |

- `kind` además de VALIDATION, NOT_FOUND (usado por `ConfigNotFoundError`) y CONFLICT: `UNAVAILABLE`, `UNAUTHENTICATED`, `LIMIT` y `UNEXPECTED`.
- Qué se hace fuera del dominio (protocolo, logs, trazabilidad): el notebook y el comando `job-helper` muestran el código, el mensaje y los detalles con `error_markdown`, sin traza ni secretos ni datos de sesión. El comando sale después con 1; `mark` y `list` hacen lo mismo con sus errores.

Una sola forma en todo el paquete (R-ERR-05).

## Verificación de fronteras

- Herramienta: import-linter, como dependencia de desarrollo en `pyproject.toml`, con los contratos en la sección `[tool.importlinter]`.
- Comando: `uv run lint-imports`

Contratos:

1. **Capas** (`layers`): `presentation | infrastructure` > `application` > `domain` > `shared`. `shared` es la capa más baja. Presentación e infraestructura son independientes entre sí. Las capas son opcionales mientras no existan.
2. **Librerías externas** (`forbidden`): `playwright`, `langchain`, `langchain_core`, `langchain_ollama` y `langgraph` no se importan desde `domain`, `application`, `presentation` ni `shared`. Solo `infrastructure` las usa. `bootstrap.py` queda fuera de la prohibición. Los orígenes se escriben con comodín (`*.domain`, `*.application`, `*.presentation`, `*.shared`) porque import-linter falla si un origen literal no existe todavía. Como `job_helper` es el único paquete raíz, cada comodín solo coincide con su capa: mientras la capa no existe el contrato pasa, y cuando exista se comprueba con sus submódulos.

**R-EST-06 (DEF)** `.github/workflows/ci.yml` ejecuta `uv run lint-imports`, con el resto de comandos de calidad, en cada push y cada pull request. Los dos contratos comprueban:

- R-GEN-04: las dependencias entre capas van solo hacia dentro.
- R-DOM-01: `domain` no importa las capas exteriores ni las librerías del contrato `forbidden`. Pydantic queda permitido (ver R-DOM-01 en «Excepciones y decisiones»).
- R-SHR-01: `shared` no importa ninguna otra capa del paquete.
- R-PRE-04, solo en parte: `presentation` no importa `infrastructure`. El import de `domain` desde `presentation` se revisa a mano (ver R-PRE-04 en «Excepciones y decisiones»).

R-EST-02 no aplica: el proyecto no tiene módulos (ver R-EST-07 en «Excepciones y decisiones»). R-SHR-02 (shared sin negocio ni entrada/salida) se revisa a mano.

## Excepciones y decisiones

| Fecha | Regla | Decisión | Motivo |
| --- | --- | --- | --- |
| 2026-12-02 | R-EST-07 | Organización solo por capas, sin módulos ni carpeta `platform/`: `shared/`, `domain/`, `application/`, `infrastructure/`, `presentation/` y `bootstrap.py` dentro de `src/job_helper/`. El catálogo de errores vive en `shared/errors.py`. | Decisión de la persona responsable: un solo subdominio (la shortlist diaria) no justifica módulos, y el texto y los errores se comparten entre dominio e infraestructura. |
| 2026-12-01 | R-PRE-04 | import-linter comprueba dos contratos. El de capas no impide que `presentation` importe `domain`; esa regla se revisa a mano. | Decisión de la persona responsable: dos contratos simples en lugar de seis. |
| 2026-12-02 | R-DOM-01 | `domain/` y `shared/` importan Pydantic para los modelos, la validación de los criterios y los detalles de error. | Decisión de la persona responsable. |
| 2026-12-01 | R-PAR-08 | Casos de uso como funciones. | Es lo más simple en Python para un proyecto de una persona. |
| 2026-12-03 | R-FLU-02 | `cli.py` y `__main__.py` viven fuera de las capas, junto a `bootstrap.py`. `cli.py` importa `bootstrap` (incluidas `mark_offer`, `list_offers` y `parse_job_ref`), `presentation.shortlist_view`, `shared.errors` y `rich`; no importa `application`. Los contratos de import-linter no cambian: no listan `job_helper.cli` ni `job_helper.__main__`, igual que `bootstrap`. | El comando compone la raíz de composición con la presentación, y `presentation/` no puede importar `bootstrap`, que importa infraestructura. |
| 2026-12-02 | R-FLU-01, R-APL-05 | El caso de uso del día lo orquesta un grafo de LangGraph en `infrastructure/daily_graph.py`, no la capa de aplicación. Las reglas siguen en `application/daily_steps.py` y el grafo solo encadena los pasos y recibe sus dependencias por los puertos. | LangGraph no puede entrar en `application/` (contrato `forbidden` de import-linter). |
