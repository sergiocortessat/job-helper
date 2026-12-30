# Historial de cambios

## Sin publicar

### Añadido

- Base of the v2 API: Postgres connection, Alembic migrations and FastAPI with a health route, only on `127.0.0.1`.
- CV in the v2 API: import preview from the `.md` format, save, read and edit, with ids that stay the same.
- The `/docs` page of the API loads its scripts from this machine.
- Flujo del día con shortlist y subcomandos `mark`, `list`, `similar` y `forget`.
- Subcomando `tailor` para adaptar el CV y la carta a una oferta guardada, con modo de solo carta (`--letter`).
- Plantillas de ejemplo para los documentos adaptados.
- Documentación de compliance en `docs/` y ficheros de contribución en raíz (`CONTRIBUTING.md`, `NOTICE`).

### Cambiado

- Todo lo de Python pasa a `backend/`: los comandos se lanzan desde ahí, y `config/`, `data/` y el `.env` de la aplicación se mueven a mano.
- La imagen de Ollama de `docker-compose.yml` se fija a `0.40.21`.
- El paquete APM `venturars/delivery-workflow` se actualiza a 4.5.0 y el CLI de APM a 0.41.0.
