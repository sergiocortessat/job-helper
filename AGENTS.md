# job-helper

Guide for working in this repository: documents, commands, workflow and language.

Goal, scope and principles: [docs/CONSTITUTION.md](docs/CONSTITUTION.md). The next version and its current state: [docs/ROADMAP.md](docs/ROADMAP.md). Read the roadmap before any v2 task and update its status at the end.

## Documentos

- [README.md](README.md): what it is, requirements and local use.
- [docs/ROADMAP.md](docs/ROADMAP.md): v2 decisions, architecture, deliveries and status.
- [docs/CONSTITUTION.md](docs/CONSTITUTION.md): goal, scope, principles and personal data.
- [docs/CONFIGURATION.md](docs/CONFIGURATION.md): reference for `criteria.yaml`.
- [docs/USAGE.md](docs/USAGE.md): notebooks, terminal, subcommands, results and errors.
- [docs/COMMANDS.md](docs/COMMANDS.md): environment, run and quality commands.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): layers, boundaries, errors and operation names.
- [docs/STYLE.md](docs/STYLE.md): language, code, tests and documents.
- [docs/DESIGN.md](docs/DESIGN.md): how the web app looks and behaves. Read it before changing anything visible.

## Comandos

- Instalar: `make install`
- Lint: `make lint`
- Formato: `make format`
- Tests: `make test`

These lines run from the repository root. All the Python code is in `backend/`, and the web app is in `frontend/`. The boundaries command is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#verificación-de-fronteras). [docs/COMMANDS.md](docs/COMMANDS.md) says who runs each command. Agents run only the [environment](docs/COMMANDS.md#entorno) and [quality](docs/COMMANDS.md#calidad) ones; the person runs the daily search, the notebooks and the subcommands ([run](docs/COMMANDS.md#ejecutar)), and `make dev`, because it uses their database.

## How we work

Simple mode. Base branch `staging`. One task at a time in `staging`. The pull request goes from `staging` to `main`, not as a draft, and the person merges it with a merge commit. Before handing over, every command that agents run must pass (see [Comandos](#comandos)).

Every task goes through `/delivery-workflow` with its cycle, not only through the skills that create the issue, the commit and the pull request:

- **Full cycle:** the issue gets its spec, plan and tasks, and the workflow's agents write, test and check the change in rounds.
- **Short cycle (`Ciclo lite`):** only for the small changes that the workflow itself allows.
- **Review first:** the cycle stops before every commit, push or pull request until the person has reviewed the result and says yes.
- **No cycle:** only when the person asks for it in that task.

## Data that leaves the machine

With `MODEL_PROVIDER=claude`, the offer, the criteria, the profile and the content of the master CV (without the name or contact header) are sent to Anthropic, which keeps them for up to 30 days (up to 2 years if an automatic system flags them). Details in [README.md](README.md#use-claude-optional).

## Language

English is the language of the project. These rules override what the installed skills say about writing in Spanish.

- **English:** new code, comments, docstrings, tests, prompts, messages, documents, commits, and the title and content of issues, specs and pull requests.
- **Keep in Spanish, exactly as they are:** the headings and markers of the workflow templates, such as `## Qué hay que hacer`, `## Cómo probarlo`, `### Ronda N`, `> Estado:`, `**Agente:**` and `Depende de:`; the headings `## Documentos` and `## Comandos` of this file, and the labels `Instalar`, `Lint`, `Formato` and `Tests`; and in the constitution, the heading `## Datos personales` and the labels `Rol en el tratamiento`, `Interesados`, `Categorías especiales` and `Estado de la DPIA`. The workflow's scripts and agents look for those exact words.
- **Existing Spanish text** is translated when a task rewrites it. There is no mass translation.
- **Vocabulary for understanding offers** stays in every language it covers (`languages.py`, `workplace.py`).
- **Replies to the person:** the language they write in.

Write plain, concrete sentences.

<!-- delivery-workflow:context7 -->
## Context7

Antes de escribir código o configuración con estas librerías, consulta su documentación actual con Context7 (use context7) y respeta la versión que usa el proyecto:

- @axe-core/playwright
- @base-ui/react
- @biomejs/biome
- @hey-api/openapi-ts
- @playwright/test
- @tailwindcss/turbopack
- @tanstack/react-query
- @testing-library/dom
- @testing-library/jest-dom
- @testing-library/react
- @testing-library/user-event
- alembic
- anthropic
- class-variance-authority
- cn
- dependency-cruiser
- fastapi
- fastapi-offline
- httpx
- jsdom
- langchain-anthropic
- langchain-ollama
- langgraph
- langgraph-checkpoint-sqlite
- lucide-react
- mem0ai
- next
- next-intl
- ollama
- playwright
- psycopg
- pydantic
- python-dotenv
- python-multipart
- pyyaml
- react
- react-dom
- react-hook-form
- rich
- shadcn
- sqlalchemy
- tailwindcss
- tw-animate-css
- typescript
- uvicorn
- vitest
- zod

Context7 envía el nombre de la librería y la pregunta a un servicio de terceros: no incluyas secretos, datos personales ni código privado en una consulta.
<!-- /delivery-workflow:context7 -->
