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
| `2` | Argumento desconocido. El comando muestra el uso y termina sin comprobar el entorno. Los subcomandos `mark`, `list` y `similar` tienen sus propios casos (ver más abajo). |

## Marcar y listar ofertas

El histórico guarda el estado de cada oferta (ver «Histórico»). Dos subcomandos lo leen y lo cambian sin lanzar el día: no comprueban el entorno ni se conectan a Chrome, a LinkedIn ni a Ollama. El id de cada oferta es la columna «ID» del top.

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
- Si la oferta no está en la memoria, el comando dice «La oferta <id> no está en la memoria.»; si está sola, dice «No hay otras ofertas guardadas en la memoria parecidas a <id>.».

| Código | Cuándo |
| --- | --- |
| `0` | Hecho, también con esos dos mensajes. |
| `1` | `INVALID_JOB_REF` o `SEMANTIC_MEMORY_UNAVAILABLE`; el comando muestra el error con su código, el mensaje y los detalles. |
| `2` | Falta `REF` o `--limit` no es un entero de 1 a 50; `argparse` muestra el uso. |

## Qué hace el día

El día lanza cada búsqueda de `criteria.yaml`, quita las ofertas ya vistas y las repetidas, descarta por las exclusiones con los datos de la tarjeta, abre las que quedan y vuelve a aplicar las exclusiones con la descripción, puntúa cada oferta con el modelo y ordena el top según `rubric.weights` y `thresholds` de `criteria.yaml`. Si el modelo devuelve `salary` null porque no encuentra cifra ni rango en `salary_text` ni en la descripción, la nota de salario queda fuera del total. Los pasos y las capas están en [ARCHITECTURE.md](ARCHITECTURE.md).

### Resultado

Cada ejecución añade una sección `## HH:MM` al fichero del día, `data/shortlists/AAAA-MM-DD.md`. Si hubo avisos, la sección empieza con el bloque `### Avisos` (ver «Avisos y paradas»). Sigue, por cada oferta del top, con el título y la empresa, el total, las 5 notas, los motivos (con la marca « (sin cita de la oferta)» en las notas sin cita y una línea «Parecida a: <título> (aplicada, 0,81)» o «(rechazada, 0,81)», con el parecido truncado a dos decimales por oferta parecida) y el enlace. Otra ejecución el mismo día añade su sección al final sin borrar las anteriores. Si el top queda vacío, porque ninguna oferta llegó a `thresholds.min_score` o porque no quedó ninguna candidata, la sección dice «Ninguna oferta nueva llegó al umbral de {min_score} puntos.», con el valor de `thresholds.min_score`.

El resumen del notebook y del comando incluye la línea «Candidatas sin abrir por el límite»: las candidatas que quedaron sin abrir al llegar a `limits.max_jobs_opened`. Con el top no vacío añade la sección «Posición en LinkedIn», con una línea por oferta del top: su posición entre las tarjetas de la búsqueda de LinkedIn y el texto de la búsqueda. Si la oferta salió en varias búsquedas, cuenta la primera aparición. Las tarjetas rotas ocupan posición.

### Marca «sin cita de la oferta»

El modelo justifica cada nota con una cita que copia de la oferta. La herramienta comprueba que esa cita aparece literal en los campos de la oferta con valor (título, empresa, descripción y demás), sea la línea `nombre: valor`, el valor solo o un trozo de la descripción, sin distinguir mayúsculas ni espacios. Si falta o no aparece, el motivo de esa nota sale con « (sin cita de la oferta)», en el fichero de la shortlist y en el notebook. La marca no cambia la nota ni el total: avisa de que el motivo no se apoya en el texto de la oferta y puede ser una suposición del modelo.

Qué hacer: abre la oferta en LinkedIn y comprueba tú esa parte antes de fiarte de la nota. Si la marca sale en muchas notas, el modelo sigue mal la instrucción de citar; revisa `OLLAMA_MODEL`. La nota de salario sin cita porque la oferta no trae cifra no se marca.

El modelo puntúa con un tope de 1500 tokens de respuesta: si lo supera, esa oferta cuenta como fallo de puntuación (`INVALID_SCORE`) y el día sigue con las demás. Al terminar el día, con éxito o con error, la herramienta pide a Ollama que saque el modelo de memoria (`keep_alive: 0`), así la RAM queda libre al momento y no a los 5 minutos.

### Registro de ejecuciones

`data/runs.jsonl` guarda una línea JSON por ejecución, también las bloqueadas y las fallidas, con las claves `started_at`, `finished_at`, `pages` (URLs visitadas en orden, sin query ni fragmento), `limits` (los tres topes de `limits`), `limits_reached`, `signal` (la señal de riesgo, o `null`), `outcome`, `error_code` (el código del error, o `null`), `unopened_by_limit` (`null` si la ejecución no llegó a medirlas) y `top` (una entrada por oferta con `job_id`, `position` y `search`). `outcome` es `completed` (el día terminó), `blocked` (una señal de riesgo lo paró y `error_code` es `RUN_BLOCKED`) o `error` (otro error del proyecto, con su código, o `UNEXPECTED` si no lo era; `LOGIN_REQUIRED` queda aquí). `data/` no va a git.

### Histórico

`data/offer-state.sqlite` guarda el estado de cada oferta, una por `job_id`. Los estados son `seen` (vista, sin puntuación ni regla: ningún flujo del día la escribe, pero es un estado válido), `discarded` (descartada por una regla), `scored` (puntuada), `applied` y `rejected` (marcadas por la persona con `job-helper mark`). Cada oferta guarda su estado, `first_seen`, `marked_at` (solo si la marcó la persona), la nota total o la regla de descarte, y el título, la empresa y la URL cuando se conocen. El día salta, antes de abrirla, cualquier oferta con estado, sea cual sea. Las ofertas que no se llegaron a abrir por un límite, las saltadas por oferta rota y las que el modelo no pudo puntuar no se guardan y pueden salir otro día.

### Memoria semántica

El día recuerda las ofertas que ya aplicaste o rechazaste y marca en «Motivos» las nuevas que se parecen a alguna. Usa Mem0 con Qdrant en fichero y los embeddings de `nomic-embed-text` en tu Ollama, todo local; la telemetría de Mem0 está apagada y no se llama a ningún LLM. Los datos van a `data/mem0` (fuera de git). Los detalles de la implementación están en [ARCHITECTURE.md](ARCHITECTURE.md#memoria-semántica).

- Guarda cada oferta que el modelo puntúa, como `scored`: título, empresa y la descripción recortada a 2.000 caracteres, con `job_id`, estado y fecha. No guarda las descartadas ni las que fallan al puntuar.
- Al puntuar, busca antes de guardar entre las ofertas `applied` y `rejected`. Con similitud de 0,8 o más, añade a «Motivos» de esa oferta del top una línea «Parecida a: X (aplicada, 0,81)» o «(rechazada, 0,81)», con el parecido truncado a dos decimales (no redondeado: 0,798 se muestra «0,79», para que no parezca superar el umbral de 0,8) y coma decimal, hasta 3 por oferta, la más parecida primero. Solo se muestran en el top; una oferta no es parecida a sí misma. El umbral de 0,8 sale de la calibración: con 0,7 todas las ofertas de la misma búsqueda de IA salían parecidas.
- `job-helper mark applied|rejected` cambia el estado de la oferta en la memoria, y `mark reopen` la borra. Así las aplicadas y rechazadas son las que alimentan «Parecida a».
- Qdrant en fichero solo admite un proceso a la vez. La memoria se cierra al terminar el día, `mark` y `similar`, así que `data/mem0` queda libre para otro proceso. Con el día en marcha, `mark` avisa y no actualiza la memoria, y `similar` sale con el error `SEMANTIC_MEMORY_UNAVAILABLE` (código `1`). `mark` crea la memoria sin abrirla hasta que la usa, `similar` la abre para buscar y la cierra al terminar, y `list` no la toca.
- Si la memoria falla durante el día, el día sigue: el resultado lleva un aviso «Memoria semántica no disponible» en el bloque «Avisos», una sola vez, y el resto de la ejecución no la usa.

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
| `CONFIG_NOT_FOUND` | Falta `config/criteria.yaml` o `config/profile.md`. El detalle nombra la ruta. Detiene la ejecución. | Copia las plantillas de `templates/` (ver [CONFIGURATION.md](CONFIGURATION.md)). |
| `INVALID_CRITERIA` | `criteria.yaml` no es YAML válido o no cumple el esquema. El error nombra el fichero, el campo y el mensaje. | Corrige el campo que nombra. |
| `SCORER_UNAVAILABLE` | Ollama no responde o no tiene el modelo. Detiene la ejecución. | Levanta Ollama y descarga `OLLAMA_MODEL`. |
| `INVALID_SCORE` | La respuesta del modelo para una oferta no cumple el esquema o se sale de 0–10. Esa oferta queda en los fallos de puntuación y el día sigue con las demás. | Si pasa a menudo, revisa `OLLAMA_MODEL`. |
| `BROWSER_UNAVAILABLE` | No hay un Chrome escuchando en `CHROME_CDP_URL`, o no tiene ningún contexto abierto. Detiene la ejecución. | Lanza `scripts/start-chrome.sh`. |
| `LOGIN_REQUIRED` | LinkedIn redirige a login, registro o authwall sin señal de riesgo. Detiene la ejecución, pero no escribe `data/run-block`. | Inicia sesión a mano en el Chrome de `scripts/start-chrome.sh` y vuelve a lanzar el día. |
| `RUN_BLOCKED` | LinkedIn mostró una señal de riesgo (también la página `/checkpoint`). Detiene la ejecución y el entorno falla hasta que borres `data/run-block`. | Revisa LinkedIn a mano y borra `data/run-block` (ver «Bloqueo por señal de riesgo»). |
| `LIMIT_REACHED` | Se alcanzó `limits.max_jobs_opened`. El día deja de abrir ofertas y sigue con las abiertas. | Sube el límite si quieres abrir más, con cuidado. |
| `INVALID_JOB_REF` | La referencia de `mark` o de `similar` no es un id numérico ni una URL de oferta de LinkedIn. El detalle `ref` la nombra. No cambia el histórico. | Copia el id de la columna «ID» del top o la URL de la oferta. |
| `SEMANTIC_MEMORY_UNAVAILABLE` | La memoria semántica no se abre o falla al leer o escribir (Ollama falla al calcular un embedding, `data/mem0` en uso por otro proceso o fichero de Qdrant dañado). En el día es un aviso, en `mark` y `reopen` un mensaje «Memoria no actualizada» y en `similar` un error con código de salida `1`. | Comprueba que Ollama responde y que ningún otro proceso usa `data/mem0`. |
| `PAGE_STRUCTURE` | La página no tiene la estructura esperada. Detiene la ejecución solo en las paradas de «Avisos y paradas»; el resto son avisos. | LinkedIn pudo cambiar la página; comprueba que su interfaz está en inglés (ver el [README](../README.md#5-chrome-y-sesión-de-linkedin)). |

Cuando la ejecución para, lo ya guardado en el histórico se conserva.
