# Mapa de capas

Estas rutas son la única referencia válida para ubicar archivos. La plantilla se adapta al proyecto, nunca al revés.

El proyecto es una herramienta local en Python 3.12 con layout `src/`. El paquete es `job_helper` y se organiza solo por capas, sin módulos. El notebook es la interfaz de uso; Playwright (por CDP contra el Chrome real), Ollama (vía LangChain), la orquestación del día con LangGraph y los ficheros de `config/` y `data/` son detalles de infraestructura.

```text
src/job_helper/
  shared/          piezas genéricas sin negocio: text, errors
  domain/          lógica pura sin entrada/salida: models, criteria, languages, workplace, exclusions, rubric
  application/     casos de uso y puertos (interfaces): ports, results, daily_steps
  infrastructure/  config_files, daily_graph, linkedin/, ollama_scorer, shortlist_files, sqlite_store
  presentation/    helpers finos del notebook: shortlist_view
  bootstrap.py     raíz de composición
notebooks/daily.ipynb
tests/
```

| Rol | Ruta o glob | Notas |
| --- | --- | --- |
| Presentación | `notebooks/`, `src/job_helper/presentation/` | `notebooks/daily.ipynb` tiene tres celdas de código delgadas: comprueba el entorno, ejecuta el día (si falla con un `JobHelperError`, muestra el error) y muestra el resultado solo si la celda anterior lo produjo, con las funciones de `bootstrap` y `presentation`. `presentation/shortlist_view` convierte en markdown los problemas de arranque, el top con su resumen, los descartes y un `JobHelperError` (código, mensaje y detalles, sin traza). Importa solo de `application` y `shared.errors`. |
| Aplicación | `src/job_helper/application/` | Casos de uso y puertos. `ports` define `SeenStore` (ofertas ya vistas), `JobSource` (fuente de ofertas: `search` devuelve las tarjetas de una búsqueda resuelta, `open_job` completa una oferta con su detalle y `company_signals` lee las señales de su empresa; cada método dice qué límite de `limits` cuenta), `Scorer` (`score` devuelve las 6 notas de una oferta a partir de la oferta, las señales de su empresa, el perfil y los criterios) y `ShortlistWriter` (`write` guarda el resultado del día). `results` define el resultado del día como dataclasses congeladas sin entidades de dominio: `DailyResult` (con `min_score`, el umbral de `thresholds.min_score` de la ejecución), `ShortlistEntry`, `Discard` y `ScoreFailure`. `daily_steps` reúne las reglas del día como funciones con sus dependencias por parámetro: `new_cards` (quita vistas y repetidas), `card_exclusion` y `full_exclusion` (descartes con la tarjeta y con la descripción), `to_ranked` (total ponderado; sin salario en la oferta, la nota de salario no cuenta) y `finish` (ranking y `DailyResult`, con el `min_score` de los criterios). Cada descarte o puntuación se registra en el `SeenStore` con la hora de la ejecución. |
| Dominio | `src/job_helper/domain/` | Modelos y reglas del negocio: `models` (oferta, notas, exclusión y oferta puntuada), `criteria` (esquema y validación de `criteria.yaml`, con los grupos de sinónimos de las exclusiones, la resolución de cada `location` a los `geo_id` de su grupo de `locations` en `resolve_searches`, que rechaza ubicaciones sin grupo y el presupuesto de búsquedas resueltas frente a `limits.max_searches`), `languages` (vocabulario de idiomas y marcas de requisito y de extra), `workplace` (vocabulario de modalidades de trabajo y su traducción al valor canónico), `exclusions` (reglas de descarte; un grupo descarta si coincide cualquiera de sus términos) y `rubric` (total ponderado y ranking). Sin entrada/salida. |
| Infraestructura | `src/job_helper/infrastructure/` | `config_files` (lectura de `config/`), `linkedin/` (Playwright por CDP; ver «Adaptador de LinkedIn»), `ollama_scorer` (`OllamaScorer` implementa `Scorer` con `ChatOllama` de LangChain, sin LangGraph: razonamiento desactivado, temperatura 0 y salida estructurada Pydantic con las 6 notas y un motivo por nota; `check_ollama` consulta `/api/tags`), `daily_graph` (orquestación del día con LangGraph; ver «Grafo del día»), `shortlist_files` (`MarkdownShortlistWriter` implementa `ShortlistWriter` y añade una sección `## HH:MM` por ejecución a `data/shortlists/AAAA-MM-DD.md`; con el top vacío, haya o no candidatas, escribe que ninguna oferta nueva llegó al umbral de `min_score` puntos) y `sqlite_store` (histórico en `data/seen.sqlite3`). |
| Shared | `src/job_helper/shared/` | `text` (normalización sin mayúsculas ni tildes, búsqueda por palabra completa y partición en frases) y `errors` (catálogo de errores). Sin negocio ni entrada/salida, y no importa nada de `job_helper`. |
| Platform | No hay | La raíz de composición lee la configuración del entorno (`.env`) con `load_settings` y la entrega a las piezas que la necesitan. |
| Raíz de composición | `src/job_helper/bootstrap.py` | Crea las dependencias concretas y las conecta. `load_settings` carga `.env` sin pisar el entorno del proceso. `configure_tracing` desactiva LangSmith si falta la clave o es el marcador. `check_environment` lista los problemas de arranque. `run_daily` carga criterios, perfil e histórico (un fichero de `config/` ausente es `ConfigNotFoundError`), crea el scorer y el escritor, y ejecuta en un hilo aparte (`run_in_worker`, un `ThreadPoolExecutor` de un hilo) todo lo que usa Playwright: la conexión por CDP, `LinkedInJobSource` y el grafo. Así la API síncrona de Playwright no choca con el bucle asyncio de Jupyter. Al terminar, con éxito o con error, cierra la pestaña que abrió. |
| Pruebas | `tests/` | Árbol paralelo al de `src/job_helper/`. |

Fuera de las capas: `scripts/` (arranque de Chrome), `templates/` (plantillas de configuración), `docker-compose.yml` (Ollama).

### Adaptador de LinkedIn

`src/job_helper/infrastructure/linkedin/` implementa el puerto `JobSource` sobre el Chrome de la persona. Usa la API síncrona de Playwright, que solo entra por `session.py` y `source.py`.

| Fichero | Qué hace |
| --- | --- |
| `session.py` | `connect` se conecta por CDP (por defecto `http://127.0.0.1:9222`) y abre una pestaña nueva en el primer contexto del navegador. Nunca lanza ni cierra un navegador ni un contexto. Un fallo de conexión, o un navegador sin contextos, es `BrowserUnavailableError`, con la causa encadenada. |
| `pacing.py` | `HumanPacer` escribe carácter a carácter y hace las pausas con los tiempos de `Pacing` de `criteria.yaml`. El azar y la espera entran por parámetro. |
| `urls.py` | Funciones puras sobre URLs y texto de búsqueda: el texto que se escribe en la caja (palabras clave y modalidades), la URL de resultados con el texto (`keywords`) y la ubicación (`geoId`), el patrón de la URL de resultados, la URL y el id de una oferta, la URL «About» de una empresa y la detección del muro de login. |
| `selectors.py` | Selector de la caja de búsqueda y scripts JavaScript que `page.evaluate` ejecuta para leer tarjetas, detalle y empresa. Es el único fichero que los define. LinkedIn genera nombres de clase aleatorios, así que los scripts usan atributos estables (`componentkey`, `data-testid`, `aria-label`, `href`), títulos visibles en inglés y el orden de los párrafos. |
| `parsing.py` | Funciones puras que convierten los dicts de esos scripts en `JobPosting` y `CompanySignals`. Un campo obligatorio ausente es `PageStructureError`. |
| `source.py` | `LinkedInJobSource` implementa `JobSource` con una pestaña ya conectada, un `HumanPacer` y los `Limits`. Cuenta las ofertas y las páginas de empresa abiertas y comprueba los topes antes de navegar. Tras cada navegación detecta el muro de login. |

`bootstrap.py` lee `CHROME_CDP_URL` del `.env` y conecta el adaptador.

### Grafo del día

`src/job_helper/infrastructure/daily_graph.py` construye un `StateGraph` de LangGraph con siete nodos en cadena: `search` → `dedupe` → `card_filter` → `open_jobs` → `company` → `score` → `write`. Las dependencias (`JobSource`, `SeenStore`, `Scorer`, `ShortlistWriter`, criterios, perfil y hora de la ejecución) quedan en el cierre de cada nodo. Las reglas están en `application/daily_steps.py`; cada nodo las llama y pasa el estado al siguiente.

| Nodo | Qué hace |
| --- | --- |
| `search` | Lanza cada búsqueda de `resolve_searches(criteria)` y junta las tarjetas. |
| `dedupe` | `new_cards`: quita las ofertas del histórico y las repetidas en la ejecución. |
| `card_filter` | `card_exclusion`: descarta con los datos de la tarjeta, sin abrir la oferta. |
| `open_jobs` | Abre cada candidata y le aplica `full_exclusion`. Con `LimitReachedError`, deja de abrir y sigue con las abiertas. |
| `company` | Lee las señales de empresa de cada oferta abierta. Con `LimitReachedError`, la oferta y las siguientes siguen con `CompanySignals()` vacío. |
| `score` | Llama al `Scorer` y a `to_ranked`. Con `InvalidScoreError`, anota la oferta en `score_errors` y sigue. |
| `write` | `finish` construye el `DailyResult` y el `ShortlistWriter` lo guarda. |

Cada límite alcanzado aparece una vez en `limits_reached`. `ScorerUnavailableError` y los errores de la fuente salen del grafo sin capturar.

## Módulos

- Cómo se reconoce un módulo: el proyecto no tiene módulos. Cada capa es una carpeta directa de `src/job_helper/`.
- API pública: lo que exporta el `__init__.py` de `src/job_helper/application/`.

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `notebooks/*.ipynb` | Presentación | Celdas delgadas: sin reglas de negocio ni acceso directo a infraestructura. |
| `src/job_helper/` | Paquete instalable con uv | Layout `src/` que exige `pyproject.toml`. |

LangChain, LangGraph y Playwright solo se importan desde infraestructura y desde `bootstrap.py`. Pydantic se importa en `shared/` y `domain/` para los modelos y su validación, y en infraestructura para traducir sus errores (ver R-DOM-01 en «Excepciones y decisiones»).

## Intensidad y organización

- Intensidad:
  - Variante completa: exclusiones y rúbrica son reglas de negocio y viven en `domain/`.
- Organización: solo por capa.
- Nombres de archivo: `snake_case.py`, según PEP 8.
- Unidades por archivo: un caso de uso por archivo.

## Estilo de los casos de uso

Funciones que reciben sus dependencias como parámetros. El estilo es único en todo el paquete (R-PAR-08).

## Errores de dominio

- Cómo se entregan (excepciones o valores de error): excepciones, la forma natural de Python.
- Dónde vive el catálogo: `src/job_helper/shared/errors.py`. La base es `JobHelperError`, con `details` (una lista de `ErrorDetail`: campo, mensaje y valor). Quien traduce un fallo externo encadena la causa con `raise ... from error`.

| Clase | `kind` | `code` | Cuándo |
| --- | --- | --- | --- |
| `InvalidCriteriaError` | `VALIDATION` | `INVALID_CRITERIA` | `infrastructure/config_files.py`: `criteria.yaml` no es YAML válido o no cumple el esquema de `domain/criteria.py`. |
| `BrowserUnavailableError` | `UNAVAILABLE` | `BROWSER_UNAVAILABLE` | `linkedin/session.py`: no hay Chrome en la dirección CDP o no tiene contextos. Detalle con `cdp_url`. |
| `LoginRequiredError` | `UNAUTHENTICATED` | `LOGIN_REQUIRED` | `linkedin/source.py`: LinkedIn redirige a inicio de sesión, registro o verificación. El mensaje pide iniciar sesión a mano en el Chrome de `scripts/start-chrome.sh`. |
| `LimitReachedError` | `LIMIT` | `LIMIT_REACHED` | `linkedin/source.py`: se alcanzó `limits.max_jobs_opened` o `limits.max_company_pages`. Detalle con el nombre del límite y su valor. |
| `ConfigNotFoundError` | `NOT_FOUND` | `CONFIG_NOT_FOUND` | `bootstrap.py`: `run_daily` no encuentra `config/criteria.yaml` o `config/profile.md` (traduce el `FileNotFoundError` de `config_files.py`). Detalle con `path`. Detiene la ejecución del día. Un YAML no válido sigue siendo `INVALID_CRITERIA`. |
| `PageStructureError` | `UNEXPECTED` | `PAGE_STRUCTURE` | `linkedin/urls.py`, `parsing.py` y `source.py`: a la página o a la URL le falta lo que se esperaba. Un detalle por campo que falta. |
| `ScorerUnavailableError` | `UNAVAILABLE` | `SCORER_UNAVAILABLE` | `ollama_scorer.py`: Ollama no responde o no tiene el modelo. Detalles con `base_url` y `model`. Detiene la ejecución del día. |
| `InvalidScoreError` | `UNEXPECTED` | `INVALID_SCORE` | `ollama_scorer.py`: la respuesta del modelo no cumple el esquema o se sale de 0–10. Un detalle con `job_id` y uno por campo que falla. El grafo lo anota en `score_errors` y sigue con la oferta siguiente. |

- `kind` además de VALIDATION, NOT_FOUND (usado por `ConfigNotFoundError`) y CONFLICT: `UNAVAILABLE`, `UNAUTHENTICATED`, `LIMIT` y `UNEXPECTED`.
- Qué se hace fuera del dominio (protocolo, logs, trazabilidad): el notebook muestra el código, el mensaje y los detalles con `error_markdown`, sin traza ni secretos ni datos de sesión.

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
| 2026-12-02 | R-FLU-01, R-APL-05 | El caso de uso del día lo orquesta un grafo de LangGraph en `infrastructure/daily_graph.py`, no la capa de aplicación. Las reglas siguen en `application/daily_steps.py` y el grafo solo encadena los pasos y recibe sus dependencias por los puertos. | LangGraph no puede entrar en `application/` (contrato `forbidden` de import-linter). |
