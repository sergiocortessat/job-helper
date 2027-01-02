# Uso

Cómo se lanza el día y qué hace cada comando, qué deja la ejecución en disco y qué hacer cuando algo falla. La puesta en marcha está en el [README](../README.md), la configuración en [CONFIGURATION.md](CONFIGURATION.md) y la lista corta de comandos en [COMMANDS.md](COMMANDS.md). Los comandos se lanzan desde `backend/`, y las rutas de este documento parten de esa carpeta.

## Dos interfaces

El día y cada subcomando se lanzan desde el notebook o desde la terminal. Los dos hacen la misma ejecución: el resultado, el histórico, los límites y los errores son los mismos. Ante un error del proyecto, las dos interfaces muestran su código, su mensaje y sus detalles, sin traza.

| Diferencia | Terminal | Notebook |
| --- | --- | --- |
| Ejecución | Todo de una vez. | Celda a celda: muestra cada paso antes de continuar. |
| Entrada | Argumentos y opciones del comando. | Variables editadas en celdas, en los subcomandos. |
| Salida | Renderiza el markdown con `rich` (tablas, negritas y títulos); con `--plain`, o con la salida redirigida a un fichero o a una tubería, imprime el markdown tal cual, sin formato. | Renderiza el markdown en cada celda. |
| Entorno con problemas | El comando termina sin lanzar el día ni conectarse a Chrome ni a LinkedIn. | La celda de comprobación solo lista los problemas; ejecutar queda en tu mano. |
| Código de salida | `0`, `1` o `2`. | No hay. |

La salida del comando va a la salida estándar; el uso ante un argumento desconocido, las trazas y los avisos de Python, como el de LangSmith cuando falta la clave, van a la salida de error. `uv run job-helper --help` muestra la ayuda. Terminal y notebooks buscan la raíz del proyecto hacia arriba, hasta el primer `pyproject.toml`: lánzalos desde `backend/` o una de sus subcarpetas.

Los notebooks de subcomando se abren como el del día (`uv run jupyter lab notebooks/<nombre>.ipynb`) y tienen una celda de título y tres de código, que se ejecutan en orden; qué variables tienen y en qué celda se editan lo dice la sección de cada tarea.

El comando de terminal devuelve siempre uno de estos códigos; cada tarea declara en su sección solo sus excepciones:

| Código | Cuándo |
| --- | --- |
| `0` | Hecho. |
| `1` | Un error del proyecto. |
| `2` | `argparse` muestra el uso: falta un argumento, o un argumento u opción no encaja; el comando termina ahí. |

## Lanzar el día

Tienen que estar listos:

- El modelo del proveedor de `MODEL_PROVIDER` disponible. Con `ollama`, el de `OLLAMA_MODEL` descargado; con `claude`, `ANTHROPIC_API_KEY` en `.env`, con saldo, y el modelo de `CLAUDE_MODEL` (ver [README](../README.md#use-claude-optional)).
- Ollama escuchando en `OLLAMA_BASE_URL`, con `nomic-embed-text` descargado para la memoria semántica.
- `.env` creado, y `config/profile.md` y `config/criteria.yaml` copiados de `templates/`.
- El Chrome de `scripts/start-chrome.sh` abierto, con la sesión de LinkedIn iniciada a mano.

La puesta en marcha, paso a paso, está en el [README](../README.md).

El día lanza cada búsqueda de `criteria.yaml`, quita las ofertas ya vistas y las repetidas, descarta por las exclusiones, abre las que quedan, puntúa cada una con el modelo y ordena el top según `rubric.weights` y `thresholds`. Si el modelo no encuentra cifra de salario, esa nota queda fuera del total. Los pasos y las capas están en [ARCHITECTURE.md](ARCHITECTURE.md).

Desde el notebook, abre JupyterLab con las dependencias del proyecto; hay dos formas, y las dos arrancan el mismo JupyterLab:

```bash
uv run jupyter lab
uv run jupyter lab notebooks/daily.ipynb
```

`uv run jupyter lab` abre JupyterLab en el explorador de ficheros del proyecto, desde donde abres `notebooks/daily.ipynb`; `uv run jupyter lab notebooks/daily.ipynb` abre directamente ese notebook. `uv run` usa el entorno del proyecto (`.venv`), así que el notebook importa `job_helper` sin instalar nada más. `jupyter lab` arranca un servidor local (normalmente en `http://localhost:8888`) y abre JupyterLab en el navegador. Abrirlo no ejecuta nada: el día se lanza al ejecutar las celdas. La terminal queda ocupada mientras JupyterLab está abierto; se cierra con `Ctrl+C` en esa terminal.

Ejecuta las tres celdas de código de `notebooks/daily.ipynb` en orden:

1. Busca la raíz del proyecto y comprueba el entorno: que existen `config/profile.md` y `config/criteria.yaml`, que los criterios son válidos, que `MODEL_PROVIDER` es un valor admitido, que el modelo de ese proveedor está disponible y que Ollama responde y tiene el modelo de embeddings `nomic-embed-text`. Lista lo que falta o dice que todo está listo.
2. Ejecuta el día. Con `claude`, avisa de que los datos salen de la máquina hacia Anthropic; un fallo de clave, saldo, límite de gasto o de peticiones lo detiene con `SCORER_UNAVAILABLE`, sin pasar a Ollama.
3. Si la celda 2 produjo un resultado, muestra el top (columna «ID» con el `job_id`, columna «Puesto» con la posición y el título, empresa, total, las 5 notas, enlace y motivos), un resumen (ofertas abiertas, ya vistas, duplicadas, límites alcanzados, candidatas sin abrir por el límite y fallos de puntuación), la sección «Posición en LinkedIn» (solo si el top no está vacío), el bloque «Avisos» si lo hay y la tabla de descartes, con la fase, la regla y el término. Si la celda 2 falló, dice que no hay resultado.

Desde la terminal:

```bash
uv run job-helper
```

`uv run python -m job_helper` ejecuta el mismo comando. El día muestra, en este orden:

1. La comprobación del entorno, la misma que la celda 1 del notebook. Si encuentra problemas, los lista y termina sin lanzar el día.
2. Un aviso de que el día empieza y puede tardar varios minutos.
3. El top con su resumen, el bloque «Avisos» si lo hay y la tabla de descartes, como la celda 3.

Excepciones de salida frente a la tabla general: la comprobación del entorno con problemas sale con `1`; el `0` vale también con el top vacío. Un fallo inesperado de Python, ajeno al catálogo, también sale con `1`, con su traza.

### Resultado

Cada ejecución añade una sección `## HH:MM` al fichero del día, `data/shortlists/AAAA-MM-DD.md`. Si hubo avisos, empieza con el bloque `### Avisos`. Sigue, por cada oferta del top, con el título, la empresa, el total, las 5 notas, los motivos y el enlace. Otra ejecución el mismo día añade su sección al final sin borrar las anteriores. Si el top queda vacío, la sección dice «Ninguna oferta nueva llegó al umbral de {min_score} puntos.», con el valor de `thresholds.min_score`.

El resumen del notebook y del comando añade las candidatas que quedaron sin abrir por `limits.max_jobs_opened` y, con el top no vacío, la sección «Posición en LinkedIn»: para cada oferta del top, su posición en la búsqueda donde salió primero.

### Marca «sin cita de la oferta»

El modelo justifica cada nota con una cita que copia de la oferta, y la herramienta comprueba que aparece literal en ella, sin distinguir mayúsculas ni espacios. Si no aparece, el motivo de esa nota sale con « (sin cita de la oferta)», en el fichero de la shortlist y en el notebook. La marca no cambia la nota ni el total: avisa de que el motivo no se apoya en el texto de la oferta y puede ser una suposición del modelo.

Qué hacer: abre la oferta en LinkedIn y comprueba tú esa parte antes de fiarte de la nota. Si la marca sale en muchas notas, el modelo sigue mal la instrucción de citar; revisa el modelo (con `ollama`, `OLLAMA_MODEL`). La nota de salario sin cifra en la oferta no se marca.

### Registro de ejecuciones

`data/runs.jsonl` guarda una línea JSON por ejecución, también las bloqueadas y las fallidas. Su campo `outcome` es `completed` (el día terminó), `blocked` (una señal de riesgo lo paró) o `error` (otro error, con su código en `error_code`; `LOGIN_REQUIRED` queda aquí). Cada línea lleva estos campos:

| Campo | Qué guarda |
| --- | --- |
| `started_at`, `finished_at` | Inicio y fin de la ejecución, en ISO 8601. |
| `pages` | Las URLs que visitó el adaptador, en orden y sin query ni fragmento. |
| `limits` | Los límites de `criteria.yaml` con los que se ejecutó, con su valor. |
| `limits_reached` | Los límites que alcanzó; vacío si la ejecución no llegó a dar resultado. |
| `signal` | La señal de riesgo que la paró, si la hubo. |
| `outcome`, `error_code` | El desenlace y, si hubo error, su código. |
| `unopened_by_limit` | Las candidatas que quedaron sin abrir por el límite; `null` si no hubo resultado. |
| `top` | Por cada oferta del top: `job_id`, `position` y `search`; vacío sin resultado. |

`data/` no va a git.

### Histórico

`data/offer-state.sqlite` guarda el estado de cada oferta: `discarded` (descartada por una regla), `scored` (puntuada), `applied` y `rejected` (marcadas por ti con `job-helper mark`) y `seen`, un estado válido que ningún flujo del día escribe. El día salta, antes de abrirla, cualquier oferta con estado. Las ofertas que no se llegaron a abrir por un límite, las saltadas por oferta rota y las que el modelo no pudo puntuar no se guardan y pueden salir otro día.

### Memoria semántica

El día recuerda las ofertas que ya aplicaste o rechazaste y marca en «Motivos» las nuevas que se parecen a alguna con una línea «Parecida a: X (aplicada, 0,81)» o «(rechazada, 0,81)». Los datos van a `data/mem0`, fuera de git; cómo funciona por dentro está en [ARCHITECTURE.md](ARCHITECTURE.md#memoria-semántica).

- Guarda cada oferta que el modelo puntúa, como `scored`. No guarda las descartadas ni las que fallan al puntuar.
- Al puntuar, busca antes de guardar entre las `applied` y `rejected`. Con similitud de 0,8 o más añade la línea «Parecida a», hasta 3 por oferta y la más parecida primero. El umbral de 0,8 sale de la calibración: con 0,7 todas las ofertas de la misma búsqueda de IA salían parecidas.
- `job-helper mark applied|rejected` cambia el estado de la oferta en la memoria, y `mark reopen` la borra. Así las aplicadas y rechazadas alimentan «Parecida a».
- La memoria admite un solo proceso a la vez: no lances `mark`, `similar`, `forget` ni `tailor` a la vez que el día ni que otro comando. Con el día en marcha, `mark` avisa («Memoria no actualizada»), `similar` y `tailor` salen con `SEMANTIC_MEMORY_UNAVAILABLE` (código `1`) y `forget` deja la memoria como almacén fallido (ver «Olvidar datos viejos»).
- Si la memoria falla durante el día, el día sigue: el resultado lleva un aviso «Memoria semántica no disponible» en «Avisos», una sola vez, y el resto de la ejecución no la usa.

### Límites

Al llegar a `limits.max_jobs_opened`, el día deja de abrir ofertas y sigue con las ya abiertas. El resumen nombra cada límite alcanzado. Los límites y el ritmo se configuran en [CONFIGURATION.md](CONFIGURATION.md#límites-y-ritmo).

### Avisos y paradas

Una incidencia no tira el día entero: se anota como aviso y el día sigue. Hay cuatro avisos:

- Una búsqueda sin tarjetas.
- Una tarjeta sin campo obligatorio, que se salta.
- Una oferta abierta sin descripción, que se salta: no se puntúa ni entra en el histórico, así que puede salir otro día.
- La memoria semántica no disponible («Memoria semántica no disponible»): el día sigue sin «Parecida a» y sin guardar más ofertas en la memoria.

Si hay avisos, el resumen del notebook y del comando, y la sección del día en `data/shortlists/AAAA-MM-DD.md`, incluyen un bloque «Avisos» con el recuento de tarjetas y ofertas saltadas y una línea por aviso, con el texto de la búsqueda o el título y el id de la oferta y los campos que faltaban. Sin avisos, el bloque no aparece.

El día para con `PAGE_STRUCTURE` en tres casos, porque lo más probable es que LinkedIn haya cambiado la página:

- Todas las búsquedas devuelven 0 tarjetas.
- Todas las tarjetas leídas de una búsqueda están rotas.
- Todas las ofertas que se intentó abrir están rotas.

También para con `PAGE_STRUCTURE` si la búsqueda no llega a la página de resultados.

## Marcar y listar ofertas

El histórico guarda el estado de cada oferta (ver «Histórico»). Dos subcomandos lo leen y lo cambian sin lanzar el día: como todos los subcomandos, no comprueban el entorno ni se conectan a Chrome ni a LinkedIn. `mark` usa Ollama solo para actualizar la memoria semántica. El id de cada oferta es la columna «ID» del top.

```bash
uv run job-helper mark applied 4012345678
uv run job-helper mark rejected https://www.linkedin.com/jobs/view/backend-python-4012345678/
uv run job-helper mark reopen 4012345678
uv run job-helper list
uv run job-helper list applied --plain
```

- `mark applied|rejected|reopen REF` marca la oferta como aplicada o rechazada, o la reabre, en el histórico y en la memoria semántica (ver [Memoria semántica](#memoria-semántica)). `REF` es el id numérico o una URL de LinkedIn con `/jobs/view/<id>`, `/jobs/view/<slug>-<id>` o `currentJobId=<id>`; el mismo formato vale en `similar` y `tailor`. Marcar una oferta que no está en el histórico la crea con ese estado y la hora de la marca. `reopen` borra la oferta del histórico: si LinkedIn la vuelve a mostrar, se abre y se puntúa de nuevo. Con `reopen` de una oferta que no estaba, el comando lo dice. Los avisos sobre la memoria no cambian el código de salida: si la oferta no estaba en la memoria (nunca se puntuó), `mark applied|rejected` lo dice y solo la marca en el histórico; si la memoria falla (Ollama parado, `data/mem0` bloqueado por otro proceso), `mark` y `reopen` dicen «Memoria no actualizada» y el histórico queda cambiado.
- `list [estado]` muestra una tabla con id, título, empresa, estado, nota o regla, fecha y URL, la más reciente primero. `estado` es `discarded`, `scored`, `applied`, `rejected` o `seen`; sin él, lista todas. La URL es la guardada o, si no la hay, `https://www.linkedin.com/jobs/view/<id>/`; sin título ni empresa guardados, esas columnas muestran «—». Sin ofertas, dice que no hay ninguna.
- `--plain` vale antes del subcomando o después: `job-helper --plain list` y `job-helper list --plain`.

En el notebook, `notebooks/mark.ipynb` (editas `ref` y `action`, con `applied`, `rejected` o `reopen`; un valor fuera de esos tres muestra un aviso y no llama a nada) y `notebooks/list.ipynb` (editas `state`, vacía para todos los estados).

Excepciones de salida: `reopen` de una oferta ausente y `list` sin ofertas también salen con `0`; `INVALID_JOB_REF` sale con `1` y no cambia el histórico; una acción o un estado fuera de la lista sale con `2`.

## Ofertas parecidas

`similar REF` lista las ofertas de la memoria semántica más parecidas a una oferta guardada. No comprueba el entorno ni se conecta a Chrome ni a LinkedIn; solo necesita Ollama con `nomic-embed-text` para buscar en la memoria (ver [Memoria semántica](#memoria-semántica)).

```bash
uv run job-helper similar 4012345678
uv run job-helper similar https://www.linkedin.com/jobs/view/backend-python-4012345678/ --limit 5 --plain
```

- `REF` es el id o la URL de la oferta, como en `mark`. La búsqueda parte del texto guardado de la oferta y entra cualquier oferta de la memoria, sea cual sea su estado; no incluye la propia oferta.
- La tabla tiene las columnas `Parecido` (truncado a dos decimales y con coma decimal: 0,798 se muestra «0,79»), `ID`, `Título`, `Empresa`, `Estado` y `URL`, de mayor a menor parecido. Debajo, la línea «Umbral de «Parecida a»: 0,80 (esta búsqueda no lo aplica).» recuerda el umbral que usa el día.
- `--limit N` fija cuántas ofertas lista, de 1 a 50 (por defecto 10).
- Si la oferta no está en la memoria, el comando dice «La oferta <id> no está en la memoria.»; si está sola, dice «No hay otras ofertas guardadas en la memoria parecidas a <id>.».

En el notebook, `notebooks/similar.ipynb`, con `ref` y `limit` (10 por defecto).

Excepciones de salida: los dos mensajes de arriba también salen con `0`; `INVALID_JOB_REF` o `SEMANTIC_MEMORY_UNAVAILABLE` salen con `1`; un `--limit` que no es un entero de 1 a 50 sale con `2`.

## Olvidar datos viejos

`forget` borra de `data/` lo que tiene más de un año. Es manual: el día y su notebook no lo lanzan. No comprueba el entorno ni se conecta a Chrome ni a LinkedIn; la parte de la memoria necesita Ollama con `nomic-embed-text` (ver [Memoria semántica](#memoria-semántica)).

```bash
uv run job-helper forget --dry-run
uv run job-helper forget
uv run job-helper forget --plain
```

El corte es hoy menos 365 días y no se puede cambiar con ninguna opción. Es viejo lo estrictamente anterior al corte: lo que coincide con él se conserva. Cada almacén mira una fecha distinta:

| Almacén | Qué borra |
| --- | --- |
| Estado de ofertas (`data/offer-state.sqlite`) | Las ofertas cuya fecha de marca (`marked_at`) o, si no la tienen, de primera vez vista (`first_seen`) es anterior al corte. Una oferta que marcaste hace poco se conserva aunque la vieras hace más de un año. |
| Memoria semántica (`data/mem0`) | Las memorias cuya fecha de guardado (`saved_at`) es anterior al corte, y sus filas del historial de Mem0 (`data/mem0/history.db`), que guarda el texto de la oferta. |
| Shortlists (`data/shortlists/`) | Los ficheros `AAAA-MM-DD.md` con fecha anterior a la del corte. Los ficheros y carpetas con otro nombre no se tocan ni se cuentan. |
| Registro de ejecuciones (`data/runs.jsonl`) | Las líneas con `started_at` anterior al corte. El fichero se reescribe de forma atómica; si no hay nada que borrar, no se toca. |
| Documentos adaptados (`data/tailored/`) | Los ficheros `.tex` y `.md` cuya fecha del nombre (`AAAA-MM-DD-…`) es anterior a la del corte. Los ficheros con nombre sin fecha legible se conservan y se cuentan aparte en `unreadable`, en la columna «Conservados sin fecha legible» de la salida. |

- `forget` solo borra lo local: lo enviado a Anthropic con `claude` sigue su plazo de retención, y job-helper no tiene forma de pedir su borrado.
- `--dry-run` cuenta lo mismo que borraría sin borrar ni modificar nada. Lánzalo antes: el borrado no se deshace.
- La salida es una tabla con una fila por almacén y la fecha de corte. Lo que no tiene fecha legible se conserva y se cuenta aparte. Solo lleva recuentos y códigos, nunca títulos, empresas ni ids de oferta.
- Un fallo en un almacén no impide los demás: el resultado lo nombra con su código y el comando sale con `1`. Si `data/offer-state.sqlite` no se puede abrir, sale con `1` sin procesar ningún almacén, igual que `list` y `mark`.
- La memoria lee como máximo 10.000 entradas porque Mem0 no pagina. Si tiene 10.000 o más, la memoria falla con `SEMANTIC_MEMORY_UNAVAILABLE` en vez de borrar a medias.
- No lo lances con el día en marcha ni a la vez que otro subcomando: comparten `data/mem0` y `data/runs.jsonl` (ver [Memoria semántica](#memoria-semántica)). Si `data/mem0` está en uso, o Ollama no responde, falla solo la memoria.

Qué cambia al borrar:

- Una oferta borrada del estado se trata como nueva: si LinkedIn la vuelve a mostrar pasado un año, el día la abre y la puntúa otra vez.
- Si borras las memorias de ofertas `applied` o `rejected`, esas ofertas dejan de dar la línea «Parecida a» en las ofertas nuevas, y `similar` ya no las encuentra.

En el notebook, `notebooks/forget.ipynb`, con `confirmar` (`False` por defecto): la segunda celda de código cuenta lo que borraría (dry-run) y la tercera borra solo si `confirmar = True`; si no, avisa de que no ha borrado nada.

Excepciones de salida: el `0` vale también con cero que borrar; un almacén fallido (`SEMANTIC_MEMORY_UNAVAILABLE` o `DATA_STORE_UNAVAILABLE`), o un error del proyecto fuera de los almacenes, sale con `1`.

## Adaptar documentos a una oferta

`tailor REF [--letter] [--letter-only] [--force]` genera un CV adaptado a una oferta guardada y, con `--letter`, una carta de presentación; con `--letter-only`, escribe solo la carta. Es voluntario y manual: no forma parte del día, no se conecta a Chrome ni a LinkedIn y no toca el grafo del día. Antes de generar comprueba el proveedor del modelo y, con `claude`, avisa de que los datos salen de la máquina: envía el recorte guardado de la oferta y el contenido del CV maestro, sin nombre ni cabecera de contacto. `REF` es el id o la URL de la oferta, como en `mark`.

```bash
uv run job-helper tailor 4012345678
uv run job-helper tailor 4012345678 --letter --force --plain
```

- Escribe `data/tailored/AAAA-MM-DD-<id>-CV-<persona>-<empresa>.tex` y, con `--letter`, `data/tailored/AAAA-MM-DD-<id>-cover-letter-<persona>-<empresa>.md`. La persona sale del nombre del maestro y la empresa del registro de la oferta; ambas pasan a minúsculas sin tildes ni símbolos, y sin empresa queda `sin-empresa`. La fecha del nombre es el día de generación. Sin `--force` conserva los ficheros que ya existen y, si existen todos los pedidos, ni siquiera llama al modelo; con `--force` los reescribe. El comando termina al escribir los ficheros: la persona los revisa y edita ahí.
- Con `--letter-only` escribe solo la carta del día, `data/tailored/AAAA-MM-DD-<id>-cover-letter-<persona>-<empresa>.md`: el modelo calcula el borrador del CV igual, pero el comando no renderiza ni escribe ningún `.tex`, y no exige un CV previo de la oferta. Sin `--force` conserva la carta que ya exista con ese nombre y, si existe, ni llama al modelo; con `--force` la reescribe. `--letter` junto a `--letter-only` es un error de uso.
- Hacen falta tres ficheros en `config/`, fuera de git y que el comando nunca modifica: `config/master_cv.md`, el CV maestro (cabecera con `clave: valor`, grupos de habilidades, proyectos y puestos; cada elemento recibe un id posicional como `project-1-b-2`, o el que le pongas con `<!-- id: nombre -->`); `config/cv_template.tex`, la plantilla TeX del CV; y `config/cover_letter_template.md`, la plantilla de la carta, solo con `--letter` o `--letter-only`. Si falta uno, el comando falla con `CONFIG_NOT_FOUND`. En `templates/` hay un ejemplo de los tres (ver [CONFIGURATION.md](CONFIGURATION.md#cv-maestro-y-plantillas-de-documentos)).
- El texto de la oferta es el recorte ya guardado en la memoria semántica (título, empresa y los primeros 2000 caracteres de la descripción), leído por `job_id`. Si no hay texto guardado, falla con `OFFER_TEXT_NOT_FOUND`, sin llamar al modelo ni escribir ficheros. No calcula embeddings nuevos ni abre sesión de LinkedIn.
- El modelo del proveedor elegido da texto libre e ids de elementos del maestro; el código comprueba que los ids existen, rellena las plantillas y arma los documentos. Una sección del CV sin contenido (por ejemplo, sin proyectos) se omite con su título, siempre que el `\section*{...}` esté justo encima de su marcador en `cv_template.tex`. Una respuesta que no cumple el esquema, un id ajeno al maestro o un marcador sin rellenar falla con `INVALID_TAILOR_RESPONSE` y no deja ficheros a medias.
- Durante la generación las trazas están apagadas (`LANGSMITH_TRACING=false`) y el resultado lo avisa: nada del CV maestro, de la carta ni de la oferta sale a LangSmith. Al terminar, la variable vuelve a su valor anterior, también si la generación falla. El día conserva su comportamiento de trazas.
- La salida lista los ficheros escritos o conservados, el día de generación y el aviso de trazas; nunca lleva contenido del maestro, de la oferta ni de los documentos.

En el notebook, `notebooks/tailor.ipynb`, con `ref`, `letter`, `letter_only` y `force`: la primera celda de código lista las ofertas guardadas para ver el ID antes de rellenar `ref`; después adapta el CV y, con `letter = True`, la carta; con `letter_only = True`, escribe solo la carta, como `--letter-only`. Solo muestra las rutas de los ficheros.

Excepciones de salida: el `0` vale también si los ficheros ya existían y se conservaron. Sale con `1` ante `INVALID_JOB_REF`, `UNKNOWN_MODEL_PROVIDER`, `OFFER_TEXT_NOT_FOUND`, `INVALID_TAILOR_RESPONSE`, `CONFIG_NOT_FOUND`, `SEMANTIC_MEMORY_UNAVAILABLE`, `SCORER_UNAVAILABLE` o `DATA_STORE_UNAVAILABLE`; con `--letter --letter-only` en la misma llamada, sale con `2`.

## Bloqueo por señal de riesgo

Tras cada navegación, el adaptador mira la URL y el título de la pestaña. Con una señal de riesgo de LinkedIn (`checkpoint`, `captcha`, `security_verification`, `unusual_activity` o `restricted`) para en el acto, sin la pausa ni ninguna navegación más, y falla con `RUN_BLOCKED`. Si una página es a la vez de login y de riesgo, gana el riesgo.

El día escribe `data/run-block` (un JSON con `signal` y `date`) y, mientras ese fichero exista, el entorno falla: el notebook (celda 1) y `job-helper` lo listan como problema y no se conectan a Chrome ni a LinkedIn. La celda 2 del notebook también se niega a ejecutar el día: lanza `RUN_BLOCKED` con la señal guardada (`unknown` si el fichero es ilegible), sin tocar `data/runs.jsonl`. El mensaje distingue los dos casos: con un bloqueo nuevo dice que LinkedIn mostró una señal de riesgo y que el día se detuvo; con el día ya bloqueado dice que `data/run-block` ya existía por una señal anterior y que no se ejecuta nada.

Para volver a ejecutar, revisa LinkedIn a mano en el Chrome de `scripts/start-chrome.sh` y borra `data/run-block`. El fichero lo escribe solo una señal de riesgo: `LOGIN_REQUIRED` no lo escribe.

## Jobs page (v2)

The web app opens on Jobs, at `http://localhost:3100` (`make dev`, [COMMANDS.md](COMMANDS.md#api-and-database-v2)). It shows the offers that [searches](#searches-in-the-api-v2) saved for a search profile, and marks them. A search is still started from the API.

Choose the profile, then a tab: New, Saved, Applied, Interview or All. Open a row to read the offer and follow its links to the source. Filter by country, and in All also by status. The address keeps what is on screen, so it can be reloaded. The buttons, messages and states are in [DESIGN.md](DESIGN.md#jobs).

| Status (API code) | Meaning |
| --- | --- |
| New (`new`) | The profile lists it and you have not decided |
| Saved (`saved`) | You keep it for later |
| Applied (`applied`) | You applied |
| Interview (`interview`) | You have an interview |
| I got an offer (`offer`) | The company offered you the job |
| They said no (`rejected`) | The company said no |
| Not for me (`dismissed`) | You do not want it. It stays only in All, and "Undo" or "Move back to New" brings it back |

**New or Saved.** An offer sent back to New, with "Undo", "Move back to New" or the "Status" list, is New only if the chosen profile would list it as new: it passed that profile's rules in its last evaluation and is not closed. If not, for example because the profile that found it was deleted, it goes to Saved and the page says so, so it does not disappear.

**Counts.** A [group](#groups-in-the-list) counts as one in New. Once dismissed, each of its ads counts in All on its own.

## Searches in the API (v2)

A search reads Jobicy and then Himalayas with one saved search profile, and saves the offers as they are found. The web app cannot start one yet: use the `/docs` page of the API, `http://127.0.0.1:8000/docs`, after [setting up the database](COMMANDS.md#api-and-database-v2) and starting the API. It calls the real job sources. What they receive is in the [constitution](CONSTITUTION.md#datos-personales), under "Recipients".

| Route | What it does |
| --- | --- |
| `POST /search-profiles/{id}/searches` | Starts a search and answers at once (202). Take the profile id from `GET /search-profiles`. |
| `GET /searches/{id}` | Reads the search, with the `id` of that answer. Call it again to follow it. |
| `GET /search-profiles/{id}/searches/last` | Reads the last search of a profile. |
| `GET /search-profiles/{id}/offers` | Lists the offers, also while the search runs. |
| `GET /offers/{id}?profile_id=<id>` | Reads one offer as that profile sees it. Without `profile_id`, as it is saved. |
| `POST /offers/{id}/mark` | Sets the status of one offer. |
| `POST /offers/mark` | Dismisses several offers, or undoes it. |

- Only one search runs at a time. It uses the profile as it was saved at the start.
- `status` is `running`, `completed`, `interrupted` or `failed`. Each source has a `state` (`pending`, `running`, `done` or `failed`) and, for Himalayas, the countries done out of the total. With the whole world chosen there are no countries. In an `interrupted` or `failed` search, the source that was being read stays as `running`: the status of the search is the one that counts.
- An offer found again is not repeated: it gains the new link or updates the one it has, keeps its status and is checked again. So the numbers can change until the end.
- An offer left out by its title is not saved. One left out by another rule is saved, and a later change of the profile can bring it in.
- At its start, a search checks the saved `new` offers of the profile again with the current profile. Marked offers stay listed.
- The list leaves out a `new` offer whose closing date is before today (UTC), also without a new search. Marked offers stay, and an offer without a closing date never closes.

The counters count each offer once. "Listed" means that the offer list of the profile shows it.

| Counter | Offers it counts |
| --- | --- |
| `new` | Listed now, and not listed before the search found them |
| `already_listed` | Listed now, and listed before too |
| `excluded_by_title` | Not listed because of their title, saved or not |
| `excluded_by_rules` | Saved and found, but not listed because of another rule or because they are closed, and new ads saved as dismissed ([groups](#groups-in-the-list)) |
| `read` | The sum of the other four |

These counters count offers, one by one. The counts of the offer list count a [group](#groups-in-the-list) once.

Each warning names its source:

| Warning | Meaning |
| --- | --- |
| `no_answer`, `rate_limited`, `bad_answer` | The source failed: it did not answer, it limited the requests, or its answer could not be read. What it gave is kept and the search goes on with the other. |
| `offers_left_unread` | The source had more offers than the pages the app reads. |
| `unknown_places` | `count` place names matched no country or region, or were countries the source does not know. |
| `entries_skipped` | `count` entries had no title, id or page link. |

### Fields of offers and marks

| Where | Field or parameter |
| --- | --- |
| Every offer | `closed`: its closing date is before today (UTC). |
| Rows of the list and ads of a group | `open_countries`: the named countries and those of the named regions, sorted. `countries` comes in the order of the profile: work country, chosen countries as saved, then the rest by code. |
| Ads of a group | `links`: `source` and `page_url` of each link, the best for the profile first. |
| Group | `place_has_city`: `place` has more than the country. |
| List | `work_country`: the country the profile works from, or `null`. |
| Both mark routes | Optional `profile_id`. With it, `new` becomes `saved` when that profile would not list the offer as new ([New or Saved](#jobs-page-v2)); read `status`, or `saved_ids`. An unknown profile gives 404 `SEARCH_PROFILE_NOT_FOUND`. Without it, the status is the one asked. |
| Answer of `POST /offers/mark` | `saved_ids`: the ids of `changed_ids` that went to `saved`. |

### Searching the same profile again

A search keeps what each source finished: for Himalayas, the worldwide query, each country and, searching the whole world, the query without place. A step is finished when each of its terms was read to its last page, to a page with no matching title or to the app's limit of 10 pages, and saved. Jobicy has no steps, so one that did not end is asked again from the start. A new search looks at the last search of the profile, source by source:

| Source in the last search | A new search |
| --- | --- |
| No search, or another version of the profile | Asks it from the start |
| `done` less than an hour ago | Does not ask it; it stays `done` with its countries |
| `done` an hour ago or more | Asks it from the start |
| Not done (failed, or cut by an interrupted or failed search), its reading started less than 24 hours ago | Asks only the missing steps, at once |
| Not done, its reading started 24 hours ago or more | Asks it from the start |
| Its wait has not passed, whatever the profile or the version | Does not ask it |

If no source would be asked, the search is refused with `SEARCH_TOO_SOON`. The hour counts for one profile and version; the wait a source asked for holds for every profile.

- **Wait:** the app waits once, up to 60 seconds, when a source limits the requests. If it then stops and the source said when to come back (`Retry-After`), that time is saved, at most 24 hours ahead. Without a time the app can use, nothing is saved: `retry_at` is `null` and the next search may ask at once. A source kept out by its wait shows as `failed` with `rate_limited`, its `retry_at` and the countries it had. Deleting a profile deletes its searches. A wait saved by them goes too, unless a search of another profile already copied it: a wait holds for every profile.
- **Incomplete:** `incomplete` is `true` when a search ended without completing, or some source is not `done`. Each source says `complete`, `countries_missing` and `retry_at`. A running search has `incomplete: false`.
- **What adds up:** countries add up over the searches (19 done, then 20, up to 52). The counters and warnings count only what this search read. A source that reached the limit of pages ends as `done`, with the warning `offers_left_unread`.

Chosen countries are asked first, then the large markets, then the rest ([order](ROADMAP.md#himalayas-and-jobicy-checked-on-2027-01-01)).

### Links of an offer

An offer can have several links: one per source, country or city. Each link keeps the places, text and closing date its source gave, and takes what the source gives when it is found again.

- The places of the offer are those of all its links (worldwide wins). It closes only if every link has a closing date, then at the latest one.
- The rules of a profile read each link with its own places and text. Only open links count, or all of them if all are closed. The offer passes if one passes, with the notices of the first one that does.
- With `profile_id`, the links come in this order: open before closed, passing before not, best [fit](#fit-of-a-place) first, known before unknown, then source and id. `description` is the text of the first one. Without `profile_id`, it is the text first saved, and the links come by source and id.
- Every link has `worldwide`, `regions`, `countries` and `closes_on`. A link is *unknown* when these were never kept (an offer saved before with several links): `worldwide` is `null`, and it is read with the places, text and closing date of the offer until a search finds it again. In the order above, its fit is that of "the rest".

#### Fit of a place

With "You work from": first the places that include that country, then worldwide, then the rest. Without it: the countries chosen by hand, in their saved order, then any chosen region, then worldwide, then the rest.

### Groups in the list

Some companies publish one ad for each city. In the list, `new` offers of the same company whose titles are equal without the place, and whose texts are practically the same, are one row. Nothing is joined or saved differently.

- **Place in a title:** `Country` or `City, Country` (up to three comma parts) after the last ` - `, ` – ` or ` | ` or inside final brackets; without those, only a country after the last comma. Country names are in English or Spanish. Parts that say how the job is done and not where (remote, hybrid, on-site, hourly, full-time, part-time, contract, freelance, permanent and temporary) are left out of the place shown, so "(Remote, Hourly, Ireland)" reads "Ireland". The title without the place, and so the groups, do not change.
- **Same text:** the words the two texts share, counting repeats and ignoring order, capitals and accents, give a similarity of 0.95 or more. An ad without company, place or text is never grouped, and in doubt ads stay apart.
- **The row:** it is at the position of its newest ad and is counted once. It has the fields of its best ad by [fit](#fit-of-a-place) and a `group` with the title without the place, that `place`, `ad_count`, `more_ads`, notices and every ad with its `place`. An offer on its own has `group: null`. If no ad fits, the group has the notice `location_check_hiring`.
- **Marking:** saving or applying marks one ad. `POST /offers/mark` takes `offer_ids` (1 to 500) and `status` `dismissed` or `new`, changes in one step only the `new` offers (to dismiss) or the `dismissed` ones (to undo), and answers `changed_ids`.
- **New ads of a dismissed group:** a new ad is saved as `dismissed` when the similar ads already saved for that job are two or more and all `dismissed`. Only ads you marked, or that the list shows, count. It is counted in `excluded_by_rules`, never in `new`. With another text, without text, or after one of them is saved or applied, it arrives `new`.

Known limits:

- A title with something else after the place, such as "(m/f/d)", or with only a city, is not grouped.
- There is no list of cities, so "Payments, Poland" reads as a place. Such ads are grouped only if their texts reach 0.95.
- A link that closes between two searches can leave its offer listed until the next search checks it again.
- Offers saved before with several links keep them unknown until a search finds them again.

There is no way yet to stop a search by hand, other than stopping the API, which marks it `interrupted` (at once or at the next start). What was saved stays. An unexpected error ends the search as `failed`, and the log of the API names only the type of the error. Deleting a profile deletes its searches, also a running one; the offers stay.

## Errores

La clase, el `kind` y quién lanza cada error están en [ARCHITECTURE.md](ARCHITECTURE.md#errores-de-dominio).

| Código | Qué hacer |
| --- | --- |
| `CONFIG_NOT_FOUND` | Copia las plantillas de `templates/` en `config/` (ver [CONFIGURATION.md](CONFIGURATION.md)). |
| `INVALID_CRITERIA` | Corrige el campo que nombra. |
| `UNKNOWN_MODEL_PROVIDER` | Pon en `MODEL_PROVIDER` uno de los valores que nombra el error, o quita la variable para usar `ollama`. |
| `SCORER_UNAVAILABLE` | Con `ollama`, levanta Ollama y descarga `OLLAMA_MODEL`. Con `claude`, revisa la clave, `CLAUDE_MODEL`, la conexión, el saldo y los límites de la cuenta. |
| `INVALID_SCORE` | Si pasa a menudo, revisa el modelo (con `ollama`, `OLLAMA_MODEL`). |
| `BROWSER_UNAVAILABLE` | Lanza `scripts/start-chrome.sh`. |
| `LOGIN_REQUIRED` | Inicia sesión a mano en el Chrome de `scripts/start-chrome.sh` y vuelve a lanzar el día. |
| `RUN_BLOCKED` | Revisa LinkedIn a mano y borra `data/run-block` (ver «Bloqueo por señal de riesgo»). |
| `LIMIT_REACHED` | Sube el límite si quieres abrir más, con cuidado. |
| `INVALID_JOB_REF` | Copia el id de la columna «ID» del top o la URL de la oferta. |
| `SEMANTIC_MEMORY_UNAVAILABLE` | Comprueba que Ollama responde y que ningún otro proceso usa `data/mem0`. |
| `DATA_STORE_UNAVAILABLE` | Revisa los permisos y el espacio de `data/` y vuelve a lanzar el comando. |
| `PAGE_STRUCTURE` | LinkedIn pudo cambiar la página; comprueba que su interfaz está en inglés (ver el [README](../README.md#5-chrome-and-the-linkedin-session)). |
| `OFFER_TEXT_NOT_FOUND` | Comprueba que la oferta se puntuó y está en la memoria; `similar REF` la encuentra. |
| `INVALID_TAILOR_RESPONSE` | Revisa `config/master_cv.md` y las dos plantillas; si se repite, revisa el modelo (con `ollama`, `OLLAMA_MODEL`). |
| `OFFER_NOT_FOUND` | The API has no saved offer with that id. List the offers of a profile again (`GET /search-profiles/{id}/offers`) and use an id from that list. |
| `OFFER_SOURCE_UNAVAILABLE` | A job source could not be read. A search shows it as a [warning](#searches-in-the-api-v2), not as an error. Search again, after its `retry_at` if it has one: Himalayas [goes on where it stopped](#searching-the-same-profile-again) and Jobicy is asked again. With `bad_answer`, the source may have changed its format. |
| `SEARCH_ALREADY_RUNNING` | Wait until the running search ends. Right after deleting the profile it was searching, this lasts until its current request ends. |
| `SEARCH_TOO_SOON` | Wait until the time in the detail `available_at` (UTC). Editing the profile skips the hour, not a wait that a source asked for. |
| `SEARCH_NOT_FOUND` | There is no search with that id, or the profile was never searched. Start one. |

Cuando la ejecución para, lo ya guardado en el histórico se conserva.
