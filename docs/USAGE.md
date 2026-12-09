# Uso

Cómo se lanza el día y qué hace cada comando, qué deja la ejecución en disco y qué hacer cuando algo falla. La puesta en marcha está en el [README](../README.md), la configuración en [CONFIGURATION.md](CONFIGURATION.md) y la lista corta de comandos en [COMMANDS.md](COMMANDS.md).

## Antes de lanzar el día

Tienen que estar listos:

- Ollama escuchando en `OLLAMA_BASE_URL`, con el modelo de `OLLAMA_MODEL` y `nomic-embed-text` descargados.
- `.env` creado, y `config/profile.md` y `config/criteria.yaml` copiados de `templates/`.
- El Chrome de `scripts/start-chrome.sh` abierto, con la sesión de LinkedIn iniciada a mano.

El día se lanza desde el notebook o desde la terminal. Los dos hacen la misma ejecución: el resultado, el histórico, los límites y los errores son los mismos.

## Desde el notebook

Abre Jupyter con las dependencias del proyecto. Hay dos formas, y las dos arrancan el mismo JupyterLab:

```bash
uv run jupyter lab
```

```bash
uv run jupyter lab notebooks/daily.ipynb
```

- `uv run jupyter lab` abre JupyterLab en el explorador de ficheros del proyecto; desde ahí abres `notebooks/daily.ipynb`.
- `uv run jupyter lab notebooks/daily.ipynb` abre directamente ese notebook.

En los dos casos, `uv run` usa el entorno del proyecto (`.venv`), así que el notebook importa `job_helper` sin instalar nada más. `jupyter lab` arranca un servidor local (normalmente en `http://localhost:8888`) y abre JupyterLab en el navegador. Abrirlo no ejecuta nada: el día se lanza al ejecutar las celdas. La terminal queda ocupada mientras JupyterLab está abierto; se cierra con `Ctrl+C` en esa terminal.

Ejecuta las tres celdas de código de `notebooks/daily.ipynb` en orden:

1. Busca la raíz del proyecto y comprueba el entorno: que existen `config/profile.md` y `config/criteria.yaml`, que los criterios son válidos y que Ollama responde y tiene los dos modelos (`OLLAMA_MODEL` y `nomic-embed-text`). Lista lo que falta o dice que todo está listo.
2. Ejecuta el día. Si la ejecución falla con un error del proyecto, muestra su código, el mensaje y los detalles.
3. Si la celda 2 produjo un resultado, muestra el top (columna «ID» con el `job_id`, columna «Puesto» con la posición y el título, empresa, total, las 5 notas, enlace y motivos), un resumen (ofertas abiertas, ya vistas, duplicadas, límites alcanzados, candidatas sin abrir por el límite y fallos de puntuación), la sección «Posición en LinkedIn» (solo si el top no está vacío), el bloque «Avisos» si lo hay y la tabla de descartes, con la fase, la regla y el término. Si la celda 2 falló, dice que no hay resultado.

### Notebooks de los subcomandos

Cada subcomando tiene su notebook en `notebooks/`. Se abren como el del día (`uv run jupyter lab notebooks/<nombre>.ipynb`) y hacen lo mismo que el comando: las salidas, los errores y los códigos del proyecto son los de su sección. Tienen cuatro celdas: una de título y tres de código, que se ejecutan en orden; la tabla de abajo indica en cuál se edita cada variable; si una celda falla con un error del proyecto, muestra su código, el mensaje y los detalles, sin traza.

| Notebook | Variables que se editan | Qué hace | Sección |
| --- | --- | --- | --- |
| `mark.ipynb` | `ref` y `action` (`applied`, `rejected` o `reopen`) | Marca la oferta o la reabre. Un valor de `action` fuera de esos tres muestra un aviso y no llama a nada. | [Marcar y listar ofertas](#marcar-y-listar-ofertas) |
| `list.ipynb` | `state` (vacío para todos los estados) | Lista las ofertas del histórico. | [Marcar y listar ofertas](#marcar-y-listar-ofertas) |
| `similar.ipynb` | `ref` y `limit` (10 por defecto) | Lista las ofertas de la memoria parecidas a una guardada. | [Ofertas parecidas](#ofertas-parecidas) |
| `forget.ipynb` | `confirmar` (`False` por defecto) | La segunda celda cuenta lo que borraría (dry-run); la tercera borra solo si `confirmar = True` y, si no, avisa de que no ha borrado nada. | [Olvidar datos viejos](#olvidar-datos-viejos) |
| `tailor.ipynb` | `ref`, `letter` y `force` | La primera celda lista las ofertas guardadas para ver el ID antes de rellenar `ref`; después adapta el CV y, con `letter = True`, la carta. Solo muestra las rutas de los ficheros. | [Adaptar documentos a una oferta](#adaptar-documentos-a-una-oferta) |

`ref` acepta el ID o la URL de LinkedIn de la oferta, como en el comando. `mark`, `similar`, `forget` y `tailor` usan la memoria semántica, que admite un solo proceso: no los lances a la vez que el día ni que otro comando.

## Desde la terminal

```bash
uv run job-helper
```

```bash
uv run python -m job_helper
```

Las dos formas ejecutan el mismo comando. Lánzalo desde la carpeta del proyecto o una de sus subcarpetas: busca la raíz hacia arriba, hasta el primer `pyproject.toml`.

El comando muestra, en este orden:

1. La comprobación del entorno, la misma que la celda 1 del notebook. Si encuentra problemas, los lista y termina sin lanzar el día: no se conecta a Chrome ni a LinkedIn.
2. Un aviso de que el día empieza y puede tardar varios minutos.
3. El top con su resumen, el bloque «Avisos» si lo hay y la tabla de descartes, como la celda 3. Si el día falla con un error del proyecto, muestra en su lugar el código, el mensaje y los detalles, sin traza.

En una terminal, cada bloque se muestra con formato (tablas, negritas y títulos) gracias a `rich`. Con `--plain`, o con la salida redirigida a un fichero o a una tubería, imprime el markdown tal cual, sin formato:

```bash
uv run job-helper --plain
uv run job-helper > ~/dia.md
```

La salida del comando va a la salida estándar; el uso ante un argumento desconocido, las trazas y los avisos de Python, como el de LangSmith cuando falta la clave, van a la salida de error. Frente al notebook, el comando no necesita JupyterLab, ejecuta todo de una vez y no lanza el día si la comprobación encuentra problemas. `uv run job-helper --help` muestra la ayuda.

| Código de salida | Cuándo |
| --- | --- |
| `0` | El día terminó, también con el top vacío. |
| `1` | La comprobación del entorno encontró problemas, o el día falló con un error del proyecto. Un fallo inesperado de Python también sale con `1`, con su traza. |
| `2` | Argumento desconocido. El comando muestra el uso y termina sin comprobar el entorno. Los subcomandos `mark`, `list`, `similar`, `forget` y `tailor` tienen sus propios casos (ver más abajo). |

## Marcar y listar ofertas

El histórico guarda el estado de cada oferta (ver «Histórico»). Dos subcomandos lo leen y lo cambian sin lanzar el día: no comprueban el entorno ni se conectan a Chrome ni a LinkedIn. `mark` usa Ollama solo para actualizar la memoria semántica. El id de cada oferta es la columna «ID» del top.

```bash
uv run job-helper mark applied 4012345678
uv run job-helper mark rejected https://www.linkedin.com/jobs/view/backend-python-4012345678/
uv run job-helper mark reopen 4012345678
uv run job-helper list
uv run job-helper list applied --plain
```

- `mark applied|rejected|reopen REF` marca la oferta como aplicada o rechazada, o la reabre, en el histórico y en la memoria semántica (ver «Memoria semántica»). `REF` es el id numérico o una URL de LinkedIn con `/jobs/view/<id>`, `/jobs/view/<slug>-<id>` o `currentJobId=<id>`. Marcar una oferta que no está en el histórico la crea con ese estado y la hora de la marca. `reopen` borra la oferta del histórico: si LinkedIn la vuelve a mostrar, se abre y se puntúa de nuevo. Con `reopen` de una oferta que no estaba, el comando lo dice y sale con `0`. Los avisos sobre la memoria no cambian el código de salida: si la oferta no estaba en la memoria (nunca se puntuó), `mark applied|rejected` lo dice y solo la marca en el histórico; si la memoria falla (Ollama parado, `data/mem0` bloqueado por otro proceso), `mark` y `reopen` dicen «Memoria no actualizada» y el histórico queda cambiado.
- `list [estado]` muestra una tabla con id, título, empresa, estado, nota o regla, fecha y URL, la más reciente primero. `estado` es `discarded`, `scored`, `applied`, `rejected` o `seen`; sin él, lista todas. La URL es la guardada o, si no la hay, `https://www.linkedin.com/jobs/view/<id>/`; sin título ni empresa guardados, esas columnas muestran «—». Sin ofertas, dice que no hay ninguna.
- `--plain` vale en el comando solo y en cada subcomando (`job-helper --plain list` y `job-helper list --plain`), e imprime el markdown tal cual, sin formato.

Códigos de salida de `mark` y `list`:

| Código | Cuándo |
| --- | --- |
| `0` | Hecho, también `reopen` de una oferta ausente y `list` sin ofertas. |
| `1` | `INVALID_JOB_REF`; el comando muestra el error con su código, el mensaje y los detalles. |
| `2` | Acción o estado fuera de la lista, o falta `REF`; `argparse` muestra el uso. |

## Ofertas parecidas

`similar REF` lista las ofertas de la memoria semántica más parecidas a una oferta guardada. No comprueba el entorno ni se conecta a Chrome ni a LinkedIn; solo necesita Ollama con `nomic-embed-text` para buscar en la memoria (ver «Memoria semántica»).

```bash
uv run job-helper similar 4012345678
uv run job-helper similar https://www.linkedin.com/jobs/view/backend-python-4012345678/ --limit 5 --plain
```

- `REF` es el id numérico o una URL de LinkedIn, igual que en `mark`. La búsqueda parte del texto guardado de la oferta y entra cualquier oferta de la memoria, sea cual sea su estado; no incluye la propia oferta.
- La tabla tiene las columnas `Parecido` (truncado a dos decimales y con coma decimal: 0,798 se muestra «0,79»), `ID`, `Título`, `Empresa`, `Estado` y `URL`, de mayor a menor parecido. Debajo, la línea «Umbral de «Parecida a»: 0,80 (esta búsqueda no lo aplica).» recuerda el umbral que usa el día.
- `--limit N` fija cuántas ofertas lista, de 1 a 50 (por defecto 10). `--plain` imprime el markdown tal cual.
- Si la oferta no está en la memoria, el comando dice «La oferta  no está en la memoria.»; si está sola, dice «No hay otras ofertas guardadas en la memoria parecidas a .».

| Código | Cuándo |
| --- | --- |
| `0` | Hecho, también con esos dos mensajes. |
| `1` | `INVALID_JOB_REF` o `SEMANTIC_MEMORY_UNAVAILABLE`; el comando muestra el error con su código, el mensaje y los detalles. |
| `2` | Falta `REF` o `--limit` no es un entero de 1 a 50; `argparse` muestra el uso. |

## Adaptar documentos a una oferta

`tailor REF [--letter] [--force] [--plain]` genera un CV adaptado a una oferta guardada y, con `--letter`, una carta de presentación. Es voluntario y manual: no forma parte del día, no comprueba el entorno, no se conecta a Chrome ni a LinkedIn y no toca el grafo del día. `REF` es el id numérico o una URL de LinkedIn, igual que en `mark`.

```bash
uv run job-helper tailor 4012345678
uv run job-helper tailor 4012345678 --letter --force --plain
```

- Escribe `data/tailored/AAAA-MM-DD-<id>-CV-<persona>-<empresa>.tex` y, con `--letter`, `data/tailored/AAAA-MM-DD-<id>-cover-letter-<persona>-<empresa>.md`. La persona sale del nombre del maestro y la empresa del registro de la oferta; ambas pasan a minúsculas sin tildes ni símbolos, y sin empresa queda `sin-empresa`. La fecha del nombre es el día de generación. Sin `--force` conserva los ficheros que ya existen y, si existen todos los pedidos, ni siquiera llama al modelo; con `--force` los reescribe. El comando termina al escribir los ficheros: la persona los revisa y edita ahí. `--plain` imprime el markdown sin formato.
- Hacen falta tres ficheros en `config/`, fuera de git y que el comando nunca modifica: `config/master_cv.md`, el CV maestro (cabecera con `clave: valor`, grupos de habilidades, proyectos y puestos; cada elemento recibe un id posicional como `project-1-b-2`, o el que le pongas con `<!-- id: nombre -->`); `config/cv_template.tex`, la plantilla TeX del CV; y `config/cover_letter_template.md`, la plantilla de la carta, solo con `--letter`. Si falta uno, el comando falla con `CONFIG_NOT_FOUND`.
- El texto de la oferta es el recorte ya guardado en la memoria semántica (título, empresa y los primeros 2000 caracteres de la descripción), leído por `job_id`. Si no hay texto guardado, falla con `OFFER_TEXT_NOT_FOUND`, sin llamar al modelo ni escribir ficheros. No calcula embeddings nuevos ni abre sesión de LinkedIn.
- El modelo de Ollama da texto libre e ids de elementos del maestro; el código comprueba que los ids existen, rellena las plantillas y arma los documentos. Una sección del CV sin contenido (por ejemplo, sin proyectos) se omite con su título, siempre que el `\section*{...}` esté justo encima de su marcador en `cv_template.tex`. Una respuesta que no cumple el esquema, un id ajeno al maestro o un marcador sin rellenar falla con `INVALID_TAILOR_RESPONSE` y no deja ficheros a medias.
- Durante la generación las trazas están apagadas (`LANGSMITH_TRACING=false`) y el resultado lo avisa: nada del CV maestro, de la carta ni de la oferta sale a LangSmith. Al terminar, la variable vuelve a su valor anterior, también si la generación falla. El día conserva su comportamiento de trazas.
- La salida lista los ficheros escritos o conservados, el día de generación y el aviso de trazas; nunca lleva contenido del maestro, de la oferta ni de los documentos.

| Código | Cuándo |
| --- | --- |
| `0` | Hecho, también si los ficheros ya existían y se conservaron. |
| `1` | Un error del proyecto (`INVALID_JOB_REF`, `OFFER_TEXT_NOT_FOUND`, `INVALID_TAILOR_RESPONSE`, `CONFIG_NOT_FOUND`, `SEMANTIC_MEMORY_UNAVAILABLE`, `SCORER_UNAVAILABLE` o `DATA_STORE_UNAVAILABLE`); el comando muestra el error con su código, el mensaje y los detalles. |
| `2` | Argumento desconocido o falta `REF`; `argparse` muestra el uso. |

## Olvidar datos viejos

`forget` borra de `data/` lo que tiene más de un año. Es manual: el día y su notebook no lo lanzan. `notebooks/forget.ipynb` lo ejecuta, y solo borra con `confirmar = True`. No comprueba el entorno ni se conecta a Chrome ni a LinkedIn; la parte de la memoria necesita Ollama con `nomic-embed-text` (ver «Memoria semántica»).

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

- `--dry-run` cuenta lo mismo que borraría sin borrar ni modificar nada. Lánzalo antes: el borrado no se deshace.
- La salida es una tabla con una fila por almacén y la fecha de corte. Lo que no tiene fecha legible se conserva y se cuenta aparte. Solo lleva recuentos y códigos, nunca títulos, empresas ni ids de oferta. `--plain` la imprime sin formato, como en los demás subcomandos.
- Un fallo en un almacén no impide los demás: el resultado lo nombra con su código y el comando sale con `1`. Si `data/offer-state.sqlite` no se puede abrir, sale con `1` sin procesar ningún almacén, igual que `list` y `mark`.
- La memoria lee como máximo 10.000 entradas porque Mem0 no pagina. Si tiene 10.000 o más, la memoria falla con `SEMANTIC_MEMORY_UNAVAILABLE` en vez de borrar a medias.
- No lo lances con el día en marcha ni a la vez que `mark` o `similar`: comparten `data/mem0` y `data/runs.jsonl`. Si `data/mem0` está en uso, o Ollama no responde, falla solo la memoria.

Qué cambia al borrar:

- Una oferta borrada del estado se trata como nueva: si LinkedIn la vuelve a mostrar pasado un año, el día la abre y la puntúa otra vez.
- Si borras las memorias de ofertas `applied` o `rejected`, esas ofertas dejan de dar la línea «Parecida a» en las ofertas nuevas, y `similar` ya no las encuentra.

| Código | Cuándo |
| --- | --- |
| `0` | Todos los almacenes terminaron, también con cero que borrar. |
| `1` | Algún almacén falló (`SEMANTIC_MEMORY_UNAVAILABLE` o `DATA_STORE_UNAVAILABLE`), o hay otro error del proyecto fuera de los almacenes. |
| `2` | Argumento desconocido; `argparse` muestra el uso. |

## Qué hace el día

El día lanza cada búsqueda de `criteria.yaml`, quita las ofertas ya vistas y las repetidas, descarta por las exclusiones, abre las que quedan, puntúa cada una con el modelo y ordena el top según `rubric.weights` y `thresholds`. Si el modelo no encuentra cifra de salario, esa nota queda fuera del total. Los pasos y las capas están en [ARCHITECTURE.md](ARCHITECTURE.md).

### Resultado

Cada ejecución añade una sección `## HH:MM` al fichero del día, `data/shortlists/AAAA-MM-DD.md`. Si hubo avisos, empieza con el bloque `### Avisos`. Sigue, por cada oferta del top, con el título, la empresa, el total, las 5 notas, los motivos y el enlace. Otra ejecución el mismo día añade su sección al final sin borrar las anteriores. Si el top queda vacío, la sección dice «Ninguna oferta nueva llegó al umbral de {min_score} puntos.», con el valor de `thresholds.min_score`.

El resumen del notebook y del comando añade las candidatas que quedaron sin abrir por `limits.max_jobs_opened` y, con el top no vacío, la sección «Posición en LinkedIn»: para cada oferta del top, su posición en la búsqueda donde salió primero.

### Marca «sin cita de la oferta»

El modelo justifica cada nota con una cita que copia de la oferta, y la herramienta comprueba que aparece literal en ella, sin distinguir mayúsculas ni espacios. Si no aparece, el motivo de esa nota sale con « (sin cita de la oferta)», en el fichero de la shortlist y en el notebook. La marca no cambia la nota ni el total: avisa de que el motivo no se apoya en el texto de la oferta y puede ser una suposición del modelo.

Qué hacer: abre la oferta en LinkedIn y comprueba tú esa parte antes de fiarte de la nota. Si la marca sale en muchas notas, el modelo sigue mal la instrucción de citar; revisa `OLLAMA_MODEL`. La nota de salario sin cifra en la oferta no se marca.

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

El día recuerda las ofertas que ya aplicaste o rechazaste y marca en «Motivos» las nuevas que se parecen a alguna con una línea «Parecida a: X (aplicada, 0,81)» o «(rechazada, 0,81)». Todo es local: Mem0 con Qdrant en fichero y los embeddings de `nomic-embed-text` en tu Ollama. Los datos van a `data/mem0`, fuera de git. Los detalles están en [ARCHITECTURE.md](ARCHITECTURE.md#memoria-semántica).

- Guarda cada oferta que el modelo puntúa, como `scored`. No guarda las descartadas ni las que fallan al puntuar.
- Al puntuar, busca antes de guardar entre las `applied` y `rejected`. Con similitud de 0,8 o más añade la línea «Parecida a», hasta 3 por oferta y la más parecida primero. El umbral de 0,8 sale de la calibración: con 0,7 todas las ofertas de la misma búsqueda de IA salían parecidas.
- `job-helper mark applied|rejected` cambia el estado de la oferta en la memoria, y `mark reopen` la borra. Así las aplicadas y rechazadas alimentan «Parecida a».
- Qdrant en fichero solo admite un proceso a la vez: con el día en marcha, `mark` avisa y no actualiza la memoria, y `similar` sale con `SEMANTIC_MEMORY_UNAVAILABLE` (código `1`). `forget` lo trata como un fallo de la memoria (ver «Olvidar datos viejos»).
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

## Bloqueo por señal de riesgo

Tras cada navegación, el adaptador mira la URL y el título de la pestaña. Con una señal de riesgo de LinkedIn (`checkpoint`, `captcha`, `security_verification`, `unusual_activity` o `restricted`) para en el acto, sin la pausa ni ninguna navegación más, y falla con `RUN_BLOCKED`. Si una página es a la vez de login y de riesgo, gana el riesgo.

El día escribe `data/run-block` (un JSON con `signal` y `date`) y, mientras ese fichero exista, el entorno falla: el notebook (celda 1) y `job-helper` lo listan como problema y no se conectan a Chrome ni a LinkedIn. La celda 2 del notebook también se niega a ejecutar el día: lanza `RUN_BLOCKED` con la señal guardada (`unknown` si el fichero es ilegible), sin tocar `data/runs.jsonl`. El mensaje distingue los dos casos: con un bloqueo nuevo dice que LinkedIn mostró una señal de riesgo y que el día se detuvo; con el día ya bloqueado dice que `data/run-block` ya existía por una señal anterior y que no se ejecuta nada.

Para volver a ejecutar, revisa LinkedIn a mano en el Chrome de `scripts/start-chrome.sh` y borra `data/run-block`. El fichero lo escribe solo una señal de riesgo: `LOGIN_REQUIRED` no lo escribe.

## Errores

| Código | Qué pasa | Qué hacer |
| --- | --- | --- |
| `CONFIG_NOT_FOUND` | Falta `config/criteria.yaml` o `config/profile.md`, o en `tailor` falta `config/master_cv.md`, `config/cv_template.tex` o `config/cover_letter_template.md` (con `--letter`). El detalle nombra la ruta. Detiene la ejecución. | Copia las plantillas de `templates/` (ver [CONFIGURATION.md](CONFIGURATION.md)); los tres ficheros de `tailor` los prepara la persona en `config/`. |
| `INVALID_CRITERIA` | `criteria.yaml` no es YAML válido o no cumple el esquema. El error nombra el fichero, el campo y el mensaje. | Corrige el campo que nombra. |
| `SCORER_UNAVAILABLE` | Ollama no responde o no tiene el modelo. Detiene la ejecución. | Levanta Ollama y descarga `OLLAMA_MODEL`. |
| `INVALID_SCORE` | La respuesta del modelo para una oferta no cumple el esquema o se sale de 0–10. Esa oferta queda en los fallos de puntuación y el día sigue con las demás. | Si pasa a menudo, revisa `OLLAMA_MODEL`. |
| `BROWSER_UNAVAILABLE` | No hay un Chrome escuchando en `CHROME_CDP_URL`, o no tiene ningún contexto abierto. Detiene la ejecución. | Lanza `scripts/start-chrome.sh`. |
| `LOGIN_REQUIRED` | LinkedIn redirige a login, registro o authwall sin señal de riesgo. Detiene la ejecución, pero no escribe `data/run-block`. | Inicia sesión a mano en el Chrome de `scripts/start-chrome.sh` y vuelve a lanzar el día. |
| `RUN_BLOCKED` | LinkedIn mostró una señal de riesgo (también la página `/checkpoint`). Detiene la ejecución y el entorno falla hasta que borres `data/run-block`. | Revisa LinkedIn a mano y borra `data/run-block` (ver «Bloqueo por señal de riesgo»). |
| `LIMIT_REACHED` | Se alcanzó `limits.max_jobs_opened`. El día deja de abrir ofertas y sigue con las abiertas. | Sube el límite si quieres abrir más, con cuidado. |
| `INVALID_JOB_REF` | La referencia de `mark`, `similar` o `tailor` no es un id numérico ni una URL de oferta de LinkedIn. El detalle `ref` la nombra. No cambia el histórico. | Copia el id de la columna «ID» del top o la URL de la oferta. |
| `SEMANTIC_MEMORY_UNAVAILABLE` | La memoria semántica no se abre o falla al leer o escribir (Ollama falla al calcular un embedding, `data/mem0` en uso por otro proceso o fichero de Qdrant dañado). En el día es un aviso, en `mark` y `reopen` un mensaje «Memoria no actualizada», en `similar` y `tailor` un error con código de salida `1` y en `forget` un almacén fallido con código de salida `1`; `forget` también lo da si la memoria tiene 10.000 entradas o más. | Comprueba que Ollama responde y que ningún otro proceso usa `data/mem0`. |
| `DATA_STORE_UNAVAILABLE` | `forget` no puede leer o borrar un almacén de `data/`, o `tailor` no puede escribir los documentos adaptados; el detalle `store` nombra el almacén y en `tailor` vale `tailored`. Sale con `1`. | Revisa los permisos y el espacio de `data/` y vuelve a lanzar el comando. |
| `PAGE_STRUCTURE` | La página no tiene la estructura esperada. Detiene la ejecución solo en las paradas de «Avisos y paradas»; el resto son avisos. | LinkedIn pudo cambiar la página; comprueba que su interfaz está en inglés (ver el [README](../README.md#5-chrome-y-sesión-de-linkedin)). |
| `OFFER_TEXT_NOT_FOUND` | `tailor` no encuentra texto guardado de la oferta en la memoria semántica. El detalle `job_id` la nombra; no se llama al modelo ni se escribe ningún fichero. | Comprueba que la oferta se puntuó y está en la memoria; `similar REF` la encuentra. |
| `INVALID_TAILOR_RESPONSE` | La respuesta del modelo o el relleno de la plantilla impiden armar los documentos: un id ajeno al maestro, un esquema que no cumple o un marcador o llave sin cerrar. No se escribe ningún fichero. | Revisa `config/master_cv.md` y las dos plantillas; si se repite, revisa `OLLAMA_MODEL`. |

Cuando la ejecución para, lo ya guardado en el histórico se conserva.
