# Cómo contribuir

Gracias por querer aportar a job-helper. Este documento dice cómo proponer un cambio. El objetivo y el alcance del proyecto están en [docs/CONSTITUTION.md](docs/CONSTITUTION.md).

## Antes de empezar

- Lee [docs/CONSTITUTION.md](docs/CONSTITUTION.md) para saber qué entra y qué queda fuera. Un cambio que amplíe el alcance (varias personas, servicios remotos, postular en nombre de alguien) no se acepta sin antes discutirlo.
- Lee [docs/STYLE.md](docs/STYLE.md) para el idioma, el código y los tests.
- Prepare the environment as [docs/COMMANDS.md](docs/COMMANDS.md#entorno) says, with `make install` from the root.

## Ramas y pull requests

- La rama base de trabajo es `staging`. Una tarea cada vez.
- La pull request va de `staging` a `main`, sin draft, y la persona mantenedora la fusiona con un merge commit.
- Los commits van en inglés, con formato de conventional commits (`feat:`, `fix:`, `docs:`, `chore:`, `test:`, `refactor:`).

## Antes de entregar

The four quality commands have to pass. Run them from the root: each one checks the backend and the web app. Continuous integration runs the same checks on every pull request.

```bash
make lint
make format
make boundaries
make test
```

The details, and how to fix the format and the imports, are in [docs/COMMANDS.md](docs/COMMANDS.md#calidad).

## Qué esperamos en un cambio

- One test for each new rule, and for the error code it raises. The backend tests open no browser and use no network. The end-to-end tests of the web app open a browser that calls only this machine. Building the web app for them downloads its fonts.
- Las capas y sus fronteras de [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) se respetan; `make boundaries` lo comprueba.
- Documentación actualizada si el cambio mueve un comando, un contrato o un fichero que ya describe `docs/`.
- Ningún secreto, dato personal ni perfil real en el código, los tests, los ejemplos o los mensajes.

## Datos personales

Este proyecto trata datos personales de quien lo ejecuta. No añadas al repositorio perfiles, criterios, `data/`, `.env` ni capturas de ofertas reales. Lo que no debe ir a git figura en `.gitignore`.

## Reportar un problema

Describe qué hiciste, qué esperabas y qué pasó, con el comando y la salida de error. No pegues secretos ni datos personales en el reporte.

## Licencia

Al contribuir aceptas que tu aportación se publique bajo la licencia MIT de [LICENSE](LICENSE).
