<!-- setup-compliance sha256=8525b4b2f160ea42d62d9fb9dfc4a5217dda53e8b95f96139a16806db9c337d1 -->
# Threat model

Fecha: 2026-12-10.

## Activos

| Activo | Dónde está | Por qué importa |
| --- | --- | --- |
| Perfil, criterios y CV maestro | `data/` y el perfil de `criteria.yaml` (fuera de git) | Datos personales de la persona |
| Histórico, memoria semántica y shortlists | `data/` | Datos personales y del historial de búsqueda |
| Documentos adaptados | `data/tailored/` | CV y cartas con datos personales |
| CV and search profiles in the database (v2) | Postgres on the local machine, database `job_helper` | Personal data |
| Offers in the database (v2): the offers, what the person decided about them and the names of third parties in their text | Postgres on the local machine, database `job_helper` | Personal data |
| Job titles, synonyms and places of a search (v2) | Sent to Himalayas and Jobicy when the person starts a search from the API | They tell what the person is looking for |
| Secretos (claves de Anthropic, LangSmith y otros servicios) | `.env` (fuera de git) | Acceso a servicios de terceros |
| Sesión de LinkedIn | Perfil dedicado de Chrome (depuración remota, puerto 9222) | Acceso a la cuenta de la persona |

Fuente: docs/CONSTITUTION.md, «Principles» y «Datos personales»; docs/COMMANDS.md («Servicios locales»).

> **Hueco:** no está documentado dónde guarda Chrome la sesión de LinkedIn ni si esa carpeta se cifra.

## Actores

| Actor | Acceso | Motivación |
| --- | --- | --- |
| La propia persona | Total, en su equipo | Usa el sistema como debe |
| Quien publica una oferta | Solo el texto que llega al modelo | Manipular la puntuación o intentar que el modelo siga instrucciones ajenas |
| Otro usuario o proceso del equipo | Acceso local a los puertos 11434 y 9222, y a `data/` si el equipo se comparte | Leer datos personales o controlar el navegador con la sesión de LinkedIn |
| Dependencias de terceros (PyPI, npm, paquetes APM) | Código que se ejecuta en el proyecto | Código malicioso en una actualización |
| Job sources (Himalayas and Jobicy) | The answers to the app's requests, with text, HTML and links | Hostile or broken content would reach the app, the database and, later, the person's browser or a model |

Fuente: docs/CONSTITUTION.md, «Scope»; pyproject.toml; apm.yml; entrevista (2026-12-10).

> **Hueco:** no se ha verificado que el puerto 9222 de Chrome escuche solo en `127.0.0.1`.

## Amenazas y mitigaciones

| Id | Amenaza | Activo | Mitigación |
| --- | --- | --- | --- |
| T-01 | Inyección de instrucciones: el texto de una oferta intenta cambiar la puntuación o el comportamiento del modelo | Shortlist y `criteria.yaml` | Una nota cuya cita no aparece literal en la oferta se marca y no se da por buena (docs/CONSTITUTION.md, «Principles»). Mitigación parcial: no hay verificación de que el modelo ignore instrucciones dentro de la oferta. |
| T-02 | Fuga de datos por las respuestas o los registros: el modelo o un log expone el perfil o un secreto | `data/`, `.env` | Sin secretos en logs, errores ni mensajes (docs/CONSTITUTION.md, «Principles»). Las trazas de LangSmith están apagadas por defecto y `tailor` las apaga. Con `claude` (apagado por defecto), los datos salen hacia Anthropic, que los conserva hasta 30 días (hasta 2 años si los marca); el día y `tailor` lo avisan, los errores no llevan la clave y el destino de la API es fijo. |
| T-03 | Envenenamiento de datos: una oferta o un documento manipulado llega a la memoria semántica y sesga las siguientes puntuaciones | `data/` (memoria semántica) | La memoria guarda solo ofertas aplicadas o rechazadas por la persona. No hay validación automática del contenido. |
| T-04 | Control del navegador por otro proceso a través del puerto 9222, con la sesión de LinkedIn | Sesión de LinkedIn | Perfil dedicado de Chrome, abierto por la persona (docs/COMMANDS.md, «Servicios locales»). Falta confirmar que el puerto solo escucha en localhost. |
| T-05 | A compromised dependency arrives in an update | The whole project | `uv.lock` and `frontend/pnpm-lock.yaml` pin the versions (docs/COMMANDS.md, «Entorno»), and CI installs exactly those. pnpm runs no install script of a dependency unless `frontend/pnpm-workspace.yaml` allows it, and none is allowed. |
| T-06 | Another website calls the local API from the person's browser | CV, profiles and offers in the database | The API listens only on `127.0.0.1`. It rejects any unknown host name, and any request whose `Origin` is not its own address or the web app's, `http://localhost:3100`. Only the web app's address may read the answers (CORS), without a wildcard and without credentials. The browser calls the API directly. The web app does not forward requests, because that would skip the host name check, and a website that points its own domain at this machine could read the CV. The same checks cover starting a search, which sends data to the job sources. Partial mitigation: there is no login, so another program on the same machine can still call it, and start a search. |
| T-07 | Someone reads the CV, the search profiles or the offers in the database, a log or a backup | CV, profiles and offers in the database | Postgres listens only on the local machine, and its address stays in `backend/.env`. API errors and logs name the rule that failed, never the values. There are no automatic backups. Partial mitigation: see the gap about the password. Postgres can write a rejected row in its own log. |
| T-08 | A script loaded by the API's `/docs` page reads the CV, the search profiles or the offers | CV, profiles and offers in the database | The page loads every script from the local machine, from the `fastapi-offline` package that `uv.lock` pins. A test checks that it has no outside address. |
| T-09 | A script, a font or a usage report of the web app connects to another host | CV, profiles and offers shown in the web app | The three fonts are downloaded when the web app is built, and the web app serves them itself. The browser calls only the web app and the API on this machine, and an end-to-end test checks it; another site is contacted only when the person follows a link of an offer (T-10). The project turns off the telemetry of Next.js. |
| T-10 | A link of an offer, which comes from outside, runs code or opens a local file when followed | Offers in the database | The database accepts the page and application links of an offer only if they start with `http://` or `https://`. The web app makes a link only of such an address and opens it in a new tab with `noopener noreferrer`, so the site gets no referrer and no handle on the app. Partial mitigation: the app does not check where the address leads. |
| T-11 | The HTML of an offer description carries scripts or styles | Offers | The description becomes plain text, and the contents of scripts and styles are dropped. A tag written as entities stays as text, so the text has to be shown as text, never as HTML. The web app draws it as text, and an end-to-end test checks it with text that looks like HTML. |
| T-12 | A job source sends a huge, slow or redirected answer, or keeps failing | The running app | Each answer is limited to 5 MB, each step of a request to 20 seconds, and no redirect is followed. A request without an answer is tried only once more. A limit of requests is waited for once, up to 60 seconds. If the source then says when to come back, it is not asked before that time, at most 24 hours ahead. Pages per query are capped. Only one search runs at a time, and the database enforces it. It can stop between two requests, and closing the API waits for it at most 2 seconds. Partial mitigation: there is no limit for the whole search yet, and no way to stop it by hand other than stopping the API. |
| T-13 | Search terms leak, to the job sources or through errors and logs | Job titles, synonyms and places | Only titles, synonyms and places are sent, over HTTPS, to Himalayas and Jobicy. Errors and logs repeat no term or address, the saved searches hold no text of the profile, and cookies are not sent back. A source read to its end is not asked again for an hour with the same version of a profile. A source that did not end is asked at once for what is missing, and an edited profile skips the hour. A wait asked by a source holds for every profile until it passes. Deleting the profile whose search saved it drops it only if no search of another profile has copied it. Both services still learn what is searched and the address of the machine. |
| T-14 | A test, or other code run by an agent, changes or empties the database with the real data | CV, profiles, offers and searches in the database | Only the API and the `alembic` command use `DATABASE_URL`. Migrations run from Python need an open connection, and refuse before reading `.env` or connecting. The tests give their own connection, fail if they try to read the address of the real `backend/.env`, and refuse any database but their own. Agents run neither the API nor `alembic` on it ([COMMANDS.md](COMMANDS.md#api-and-database-v2)). Partial mitigation: a process of the same user can still connect to Postgres by itself; see the gap about the password. |

Fuente: docs/CONSTITUTION.md, «Principles» y «Datos personales»; docs/COMMANDS.md («Entorno», «Servicios locales», «Integración continua»); entrevista (2026-12-10).

> **Hueco:** T-01 y T-03 solo tienen mitigación parcial: no hay pruebas de resistencia a instrucciones dentro de las ofertas ni validación de la memoria. Falta confirmar la mitigación de T-04.

> **Gap:** Postgres installed with Homebrew accepts any local program without a password (`trust`, checked on 2026-12-29). A password would protect the CV, the search profiles and the offers from other users of the machine, not from programs of the same user, which can read `backend/.env`. Before hosting, the database needs its own user and password.

## Riesgo residual

- Con `claude`, los datos enviados quedan fuera del control de la persona durante la retención. Las garantías de transferencia y el contrato de encargado de Anthropic no están verificados.

- Automatizar LinkedIn puede ir contra sus condiciones de uso. La persona lo acepta (docs/CONSTITUTION.md, «Principles»).
- T-01 y T-03: riesgo residual de que una oferta manipulada sesgue el top. La persona lo acepta al revisar cada nota.

Fuente: docs/CONSTITUTION.md, «Principles»; entrevista (2026-12-10).

> **Hueco:** falta quién revisa este modelo de amenazas y cada cuánto.

## Review for v2

This threat model describes the current tool. Each row has to be added to the tables above with its mitigation when its delivery is built ([ROADMAP.md](ROADMAP.md)).

| Delivery | New asset or threat | Planned mitigation |
| --- | --- | --- |
| 3 | An offer contains instructions for the model (T-01) | Offer text is passed as data, quotes are checked, and the person reviews the result |
| 3 and 4 | A key for Claude or a job source leaks | Keys stay in `backend/.env` and are never returned by the API or written in logs |
| 3 | A pasted link or text is malicious | Only text is accepted at first; reading links needs its own review |
| 5 | LaTeX runs with text written by a model | Text is escaped and Tectonic runs without shell access |
| 7 | T-03 (poisoned semantic memory) | It disappears with the semantic memory |
| 8 | The app is reachable from the internet | Login, HTTPS, request limits and a review before publishing |

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
