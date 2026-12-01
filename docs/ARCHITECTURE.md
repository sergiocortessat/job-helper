# Mapa de capas

Estas rutas son la única referencia válida para ubicar archivos. La plantilla se adapta al proyecto, nunca al revés.

El proyecto es una herramienta local en Python 3.12 con layout `src/`. El paquete es `job_helper` y se organiza solo por capas, sin módulos. El notebook es la interfaz de uso; Playwright (por CDP contra el Chrome real), Ollama (vía LangChain y LangGraph), los ficheros de `config/` y `data/` son detalles de infraestructura.

```text
src/job_helper/
  domain/          lógica pura sin entrada/salida: models, exclusions, rubric
  application/     casos de uso y puertos (interfaces)
  infrastructure/  config_files, linkedin/, ollama_scorer, sqlite_store
  presentation/    helpers finos del notebook
  bootstrap.py     raíz de composición
notebooks/daily.ipynb
tests/
```

| Rol | Ruta o glob | Notas |
| --- | --- | --- |
| Presentación | `notebooks/`, `src/job_helper/presentation/` | Las celdas del notebook son delgadas: validan la forma, llaman a un caso de uso y muestran el resultado. `presentation/` guarda los helpers que usan esas celdas. |
| Aplicación | `src/job_helper/application/` | Casos de uso y puertos (navegador, LLM, almacén, reloj). |
| Dominio | `src/job_helper/domain/` | Modelos y reglas del negocio: `models`, `exclusions`, `rubric`. Sin entrada/salida. |
| Infraestructura | `src/job_helper/infrastructure/` | `config_files` (lectura de `config/`), `linkedin/` (Playwright por CDP), `ollama_scorer` (Ollama vía LangChain y LangGraph), `sqlite_store` (escritura en `data/`). |
| Shared | No hay | El proyecto no usa una capa shared. |
| Platform | No hay | La configuración del entorno (`.env`) la lee la infraestructura y la entrega la raíz de composición. |
| Raíz de composición | `src/job_helper/bootstrap.py` | Crea las dependencias concretas y las conecta. |
| Pruebas | `tests/` | Árbol paralelo al de `src/job_helper/`. |

Fuera de las capas: `scripts/` (arranque de Chrome), `templates/` (plantillas de configuración), `docker-compose.yml` (Ollama).

## Módulos

- Cómo se reconoce un módulo: el proyecto no tiene módulos. Cada capa es una carpeta directa de `src/job_helper/`.
- API pública: lo que exporta el `__init__.py` de `src/job_helper/application/`.

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `notebooks/*.ipynb` | Presentación | Celdas delgadas: sin reglas de negocio ni acceso directo a infraestructura. |
| `src/job_helper/` | Paquete instalable con uv | Layout `src/` que exige `pyproject.toml`. |

LangChain, LangGraph y Playwright solo se importan desde infraestructura.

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
- Dónde vive el catálogo: `src/job_helper/domain/errors.py`.
- `kind` además de VALIDATION, NOT_FOUND y CONFLICT: ninguno por ahora.
- Qué se hace fuera del dominio (protocolo, logs, trazabilidad): el notebook muestra el código y un mensaje legible; el detalle técnico va al registro, sin secretos ni datos de sesión.

Una sola forma en todo el paquete (R-ERR-05).

## Verificación de fronteras

- Herramienta: import-linter, como dependencia de desarrollo en `pyproject.toml`, con los contratos en la sección `[tool.importlinter]`.
- Comando: `uv run lint-imports`

Contratos:

1. **Capas** (`layers`): `presentation | infrastructure` > `application` > `domain`. Presentación e infraestructura son independientes entre sí. Las capas son opcionales mientras no existan.
2. **Librerías externas** (`forbidden`): `playwright`, `langchain`, `langchain_core`, `langchain_ollama` y `langgraph` no se importan desde `domain`, `application` ni `presentation`. Solo `infrastructure` las usa. `bootstrap.py` queda fuera de la prohibición. Los orígenes se escriben con comodín (`*.domain`, `*.application`, `*.presentation`) porque import-linter falla si un origen literal no existe todavía. Como `job_helper` es el único paquete raíz, cada comodín solo coincide con su capa: mientras la capa no existe el contrato pasa, y cuando exista se comprueba con sus submódulos.

**R-EST-06 (DEF)** `.github/workflows/ci.yml` ejecuta `uv run lint-imports`, con el resto de comandos de calidad, en cada push y cada pull request. Los dos contratos comprueban:

- R-GEN-04: las dependencias entre capas van solo hacia dentro.
- R-DOM-01: `domain` no importa las capas exteriores ni las librerías del contrato `forbidden`.
- R-PRE-04, solo en parte: `presentation` no importa `infrastructure`. El import de `domain` desde `presentation` se revisa a mano (ver R-PRE-04 en «Excepciones y decisiones»).

R-SHR-01 y R-EST-02 no aplican: el proyecto no tiene shared ni módulos (ver R-EST-07 en «Excepciones y decisiones»).

## Excepciones y decisiones

| Fecha | Regla | Decisión | Motivo |
| --- | --- | --- | --- |
| 2026-12-01 | R-EST-07 | Organización solo por capas, sin módulos ni carpetas `shared/` y `platform/`: `domain/`, `application/`, `infrastructure/`, `presentation/` y `bootstrap.py` dentro de `src/job_helper/`. | Decisión de la persona responsable: un solo subdominio (la shortlist diaria) no justifica módulos. |
| 2026-12-01 | R-PRE-04 | import-linter comprueba dos contratos. El de capas no impide que `presentation` importe `domain`; esa regla se revisa a mano. | Decisión de la persona responsable: dos contratos simples en lugar de seis. |
| 2026-12-01 | R-PAR-08 | Casos de uso como funciones. | Es lo más simple en Python para un proyecto de una persona. |
