# job-helper

Guía para trabajar en este repositorio: documentos, comandos de verificación, flujo de trabajo e idioma.

Objetivo, alcance y principios: [docs/CONSTITUTION.md](docs/CONSTITUTION.md).

## Documentos

- [README.md](README.md): qué es, requisitos y uso local.
- [docs/CONSTITUTION.md](docs/CONSTITUTION.md): objetivo, alcance, principios y datos personales.
- [docs/CONFIGURATION.md](docs/CONFIGURATION.md): referencia de `criteria.yaml`.
- [docs/USAGE.md](docs/USAGE.md): notebooks, terminal, subcomandos, resultado y errores.
- [docs/COMMANDS.md](docs/COMMANDS.md): comandos de entorno, ejecución y calidad.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): capas, fronteras, errores y vocabulario de operaciones.
- [docs/STYLE.md](docs/STYLE.md): idioma, código, tests y documentación.

## Comandos

Quién lanza cada comando está en [docs/COMMANDS.md](docs/COMMANDS.md). Los agentes ejecutan solo los de [entorno](docs/COMMANDS.md#entorno) y [calidad](docs/COMMANDS.md#calidad); el día, los notebooks y los subcomandos los lanza la persona ([ejecutar](docs/COMMANDS.md#ejecutar)).

## Cómo se trabaja

Simple mode. Rama base `staging`. Una tarea cada vez en `staging`. La pull request va de `staging` a `main` sin draft y la persona la fusiona con merge commit. Antes de entregar pasan en verde los comandos que ejecutan los agentes (ver [Comandos](#comandos)).

## Datos que salen de la máquina

Con `MODEL_PROVIDER=claude`, la oferta, los criterios, el perfil y el contenido del CV maestro (sin nombre ni cabecera de contacto) se envían a Anthropic, que los conserva hasta 30 días (hasta 2 años si un sistema automático los marca). Detalle en [README.md](README.md#usar-claude-opcional).

## Idioma

Documentación y respuestas en español. Identificadores del código y commits en inglés. Prosa declarativa y concreta.

<!-- delivery-workflow:context7 -->
## Context7

Antes de escribir código o configuración con estas librerías, consulta su documentación actual con Context7 (use context7) y respeta la versión que usa el proyecto:

- anthropic
- httpx
- langchain-anthropic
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
