# job-helper

Guía para trabajar en este repositorio: documentos, comandos de verificación, flujo de trabajo e idioma.

Objetivo, alcance y principios: [docs/CONSTITUTION.md](docs/CONSTITUTION.md).

## Documentos

- [README.md](README.md): qué es, requisitos y uso local.
- [docs/CONSTITUTION.md](docs/CONSTITUTION.md): objetivo, alcance, principios y datos personales.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): capas, fronteras, errores y vocabulario de operaciones.
- [docs/COMMANDS.md](docs/COMMANDS.md): comandos de entorno, ejecución y calidad.
- [docs/STYLE.md](docs/STYLE.md): idioma, código, tests y documentación.

## Comandos

Los agentes ejecutan estos:

- `uv sync`
- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pytest`
- `uv run lint-imports`

El día (`uv run job-helper`), los notebooks, `scripts/start-chrome.sh`, `docker compose up -d` y los subcomandos `mark`, `list`, `similar`, `forget` y `tailor` los lanza la persona: usan su sesión de LinkedIn y sus datos de `data/`. Están en [docs/COMMANDS.md](docs/COMMANDS.md).

## Cómo se trabaja

Simple mode. Rama base `staging`. Una tarea cada vez en `staging`. La pull request va de `staging` a `main` sin draft y la persona la fusiona con merge commit. Antes de entregar pasan los cinco comandos de arriba.

## Idioma

Documentación y respuestas en español. Identificadores del código y commits en inglés. Prosa declarativa y concreta.

<!-- delivery-workflow:context7 -->
## Context7

Antes de escribir código o configuración con estas librerías, consulta su documentación actual con Context7 (use context7) y respeta la versión que usa el proyecto:

- httpx
- langchain-ollama
- langgraph
- langgraph-checkpoint-sqlite
- mem0ai
- ollama
- playwright
- pydantic
- python-dotenv
- pyyaml
- rich

Context7 envía el nombre de la librería y la pregunta a un servicio de terceros: no incluyas secretos, datos personales ni código privado en una consulta.
<!-- /delivery-workflow:context7 -->
