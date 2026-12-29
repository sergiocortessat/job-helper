# Cómo contribuir

Gracias por querer aportar a job-helper. Este documento dice cómo proponer un cambio. El objetivo y el alcance del proyecto están en [docs/CONSTITUTION.md](docs/CONSTITUTION.md).

## Antes de empezar

- Lee [docs/CONSTITUTION.md](docs/CONSTITUTION.md) para saber qué entra y qué queda fuera. Un cambio que amplíe el alcance (varias personas, servicios remotos, postular en nombre de alguien) no se acepta sin antes discutirlo.
- Lee [docs/STYLE.md](docs/STYLE.md) para el idioma, el código y los tests.
- Prepara el entorno según [docs/COMMANDS.md](docs/COMMANDS.md#entorno): `uv sync`, desde `backend/`.

## Ramas y pull requests

- La rama base de trabajo es `staging`. Una tarea cada vez.
- La pull request va de `staging` a `main`, sin draft, y la persona mantenedora la fusiona con un merge commit.
- Los commits van en inglés, con formato de conventional commits (`feat:`, `fix:`, `docs:`, `chore:`, `test:`, `refactor:`).

## Antes de entregar

Los cuatro comandos de calidad, lanzados desde `backend/`, tienen que terminar en verde. La integración continua los vuelve a lanzar en cada pull request.

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest
uv run lint-imports
```

Detalles y la forma de corregir formato e imports están en [docs/COMMANDS.md](docs/COMMANDS.md#calidad).

## Qué esperamos en un cambio

- Un test por regla nueva, también para el código de error que lanza. Los tests no abren navegador ni red.
- Las capas y sus fronteras de [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) se respetan; `lint-imports` lo comprueba.
- Documentación actualizada si el cambio mueve un comando, un contrato o un fichero que ya describe `docs/`.
- Ningún secreto, dato personal ni perfil real en el código, los tests, los ejemplos o los mensajes.

## Datos personales

Este proyecto trata datos personales de quien lo ejecuta. No añadas al repositorio perfiles, criterios, `data/`, `.env` ni capturas de ofertas reales. Lo que no debe ir a git figura en `.gitignore`.

## Reportar un problema

Describe qué hiciste, qué esperabas y qué pasó, con el comando y la salida de error. No pegues secretos ni datos personales en el reporte.

## Licencia

Al contribuir aceptas que tu aportación se publique bajo la licencia MIT de [LICENSE](LICENSE).
