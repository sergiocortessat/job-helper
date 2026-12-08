# Estilo

Las reglas de estilo del código y de la documentación. Dónde va cada archivo y cómo se llaman las operaciones del negocio lo fija [ARCHITECTURE.md](ARCHITECTURE.md).

## Idioma

- Los identificadores del código van en inglés: funciones, clases, variables, claves y nombres de archivo (`run_daily`, `SemanticMemory`, `job_id`, `daily_steps.py`).
- El texto que lee una persona va en español: documentación, mensajes del programa y mensajes de error.
- Los mensajes de commit van en inglés, con el formato de conventional commits.

## Código

- Python 3.12.
- Líneas de hasta 100 caracteres. `uv run ruff format .` da el formato.
- Ruff comprueba las reglas `E`, `F`, `I`, `UP` y `B`; la configuración está en `pyproject.toml`.
- Archivos en `snake_case`, según PEP 8.
- Un caso de uso por archivo. Los casos de uso son funciones que reciben sus dependencias por parámetro.
- Una sola forma de entregar los fallos: excepciones del catálogo de `shared/errors.py`. Quien traduce un fallo externo encadena la causa con `raise ... from error`.
- Ningún secreto en logs, errores ni mensajes.

## Tests

- Los tests de `tests/` siguen el árbol de `src/job_helper/`.
- No abren navegador ni red: usan páginas y clientes falsos.
- Cada regla nueva lleva su test, también del código de error que lanza.

## Documentación

- Prosa directa: empieza por lo que el texto afirma y evita las muletillas.
- Un hecho, un documento: lo demás enlaza.
- `README.md`, `docs/` y `AGENTS.md` no citan issues ni pull requests.
