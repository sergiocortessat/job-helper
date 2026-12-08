# job-helper

Shortlist diaria de ofertas de LinkedIn, local y con coste cero: lee las ofertas desde tu Google Chrome por CDP, descarta las que no cumplen tus criterios, puntúa el resto con un modelo de Ollama en tu máquina según tu perfil y deja el top del día en un fichero markdown. Se lanza desde el notebook `notebooks/daily.ipynb` o desde la terminal con el comando `job-helper`.

La arquitectura y las rutas de cada capa están en [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Requisitos

- [uv](https://docs.astral.sh/uv/). El proyecto fija Python 3.12 en `.python-version`; si no lo tienes, uv lo descarga.
- Docker con Docker Compose, para Ollama. También vale Ollama instalado de forma nativa (ver más abajo).
- Google Chrome instalado. El proyecto usa tu Chrome, no el Chromium de Playwright.

La aplicación no necesita Node.

## Arranque

### 1. Entorno de Python

```bash
uv sync
```

Crea `.venv` con las dependencias del proyecto y las de desarrollo, e instala el paquete `job_helper`. `uv.lock` fija las versiones.

### 2. Ollama

```bash
docker compose up -d
```

Levanta `ollama/ollama:0.40.19`, publicado solo en `127.0.0.1:11434`. Los modelos se guardan en `~/.ollama`, que se monta en el contenedor; si el directorio no existe, Docker lo crea y Ollama empieza sin modelos.

Descarga el modelo `qwen3.5:9b`, el valor de `OLLAMA_MODEL` en `.env.example`. Si `~/.ollama` ya lo tiene, salta este paso. Con el contenedor:

```bash
docker compose exec ollama ollama pull qwen3.5:9b
```

Con Ollama nativo:

```bash
ollama pull qwen3.5:9b
```

Descarga también `nomic-embed-text`, el modelo de embeddings de la memoria semántica (ver «Memoria semántica»). Con el contenedor:

```bash
docker compose exec ollama ollama pull nomic-embed-text
```

Con Ollama nativo:

```bash
ollama pull nomic-embed-text
```

La comprobación del entorno exige los dos modelos: sin `nomic-embed-text` el día no arranca. Su nombre es fijo y no depende de `.env`.

En macOS, Docker no da acceso a la GPU y el modelo puede ir lento. En ese caso, usa Ollama nativo en lugar del contenedor: escucha con su puerto por defecto en `http://127.0.0.1:11434`, así que `OLLAMA_BASE_URL` no cambia. El contenedor y Ollama nativo usan los dos `127.0.0.1:11434` y no pueden correr a la vez: para usar el nativo, no levantes el contenedor o páralo con `docker compose down`.

### 3. Variables de entorno

```bash
cp .env.example .env
```

| Variable | Valor de ejemplo | Para qué |
| --- | --- | --- |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Dirección de Ollama. |
| `OLLAMA_MODEL` | `qwen3.5:9b` | Modelo que puntúa las ofertas. |
| `CHROME_CDP_URL` | `http://127.0.0.1:9222` | Dirección de depuración remota de Chrome. |
| `LANGSMITH_TRACING` | `true` | Activa las trazas de LangSmith. Con `false` no se envía nada. |
| `LANGSMITH_ENDPOINT` | `https://eu.api.smith.langchain.com` | Dirección de LangSmith, en su región EU. |
| `LANGSMITH_API_KEY` | `<your-api-key>` | Clave de LangSmith. El valor de ejemplo es un marcador, no una clave. |
| `LANGSMITH_AGENT_ID` | `job-helper` | Agente de LangSmith al que van las trazas. Se define junto con `LANGSMITH_AGENT_ENVIRONMENT`: si solo una de las dos está definida, el SDK de LangSmith avisa y no traza ([documentación de LangSmith](https://docs.langchain.com/langsmith/log-traces-to-agent)). |
| `LANGSMITH_AGENT_ENVIRONMENT` | `local` | Entorno de ese agente en LangSmith. |

Si una variable de Ollama o de Chrome falta en `.env`, se usa el valor de ejemplo. Una variable ya definida en el entorno del proceso manda sobre la de `.env`. `.env` no va a git.

> **Aviso sobre las trazas.** Con `LANGSMITH_TRACING=true` y una clave real en `LANGSMITH_API_KEY`, LangChain y LangGraph envían a la nube EU de LangSmith cada ejecución, y con ella tu perfil, tus criterios y el texto de las ofertas. Si la clave falta, está vacía o es el marcador `<your-api-key>`, la ejecución desactiva las trazas y muestra un aviso que nombra la variable, sin su valor. Para no enviar nada aunque tengas clave, pon `LANGSMITH_TRACING=false` en `.env`.

### 4. Perfil y criterios

```bash
mkdir -p config
cp templates/profile.example.md config/profile.md
cp templates/criteria.example.yaml config/criteria.yaml
```

Sustituye el contenido por tu perfil y tus criterios de búsqueda. `config/profile.md`, `config/criteria.yaml` y `data/` no van a git.

En `criteria.yaml`, `exclusions` lista los términos que descartan una oferta antes de puntuarla: empresas, palabras del título y de la descripción, tecnologías, seniority, sectores y tipos de contrato. Un término coincide por palabra completa, sin distinguir mayúsculas ni tildes: `PHP` descarta `Backend PHP Senior`, pero no `Experiencia con PHPUnit`.

`exclusions.min_employees` (opcional) es un entero mayor o igual que 1: descarta la oferta cuyo rango de empleados tiene un máximo menor que ese mínimo. El rango sale del detalle de la oferta (`50-200`, `1,001-5,000`, un número suelto). Con `50`, un rango `11-50` no descarta y `2-10` sí. Un rango con `+` (`10,001+`), un rango que no se entiende y una oferta sin rango no descartan. La regla se aplica tras `sectors` y antes de `technologies`, y el descarte se anota con la regla `min_employees` y el rango. Un valor menor que 1, un decimal o un texto es un error de validación.

Cada entrada de `exclusions` es un término o una lista de sinónimos, por ejemplo `[prácticas, internship, intern]`. Basta con que coincida uno de ellos para descartar la oferta, y el descarte se anota con el primer término de la lista. Una lista vacía o un término vacío es un error de validación.

`searches[].workplace` lista las modalidades de cada búsqueda y acepta sinónimos en español y en inglés, sin distinguir mayúsculas ni tildes. Se guardan como uno de los tres valores canónicos, sin repetidos:

| Valor canónico | Sinónimos |
| --- | --- |
| `remote` | `remote`, `remoto`, `en remoto`, `teletrabajo` |
| `hybrid` | `hybrid`, `híbrido` |
| `on_site` | `on_site`, `on-site`, `on site`, `onsite`, `presencial` |

Un valor fuera de esta tabla es un error que nombra el valor y los valores aceptados. Una lista vacía (`workplace: []`) también es un error. La modalidad no descarta ofertas.

La sección `locations` agrupa los nombres de una misma ubicación. Cada grupo tiene `aliases` (lista de textos) y `geo_id`, un número o una lista de números: los `geoId` con los que LinkedIn filtra la ubicación. LinkedIn ignora la ubicación escrita como texto y solo filtra por `geoId`. Para encontrar el de una ubicación, búscala una vez en LinkedIn y copia el número de `geoId=` en la URL de los resultados. La plantilla trae European Union (`91000000`), Poland (`105072130`) y Spain (`105646813`).

`posted_within_days` (global, opcional) limita la antigüedad de las ofertas de todas las búsquedas. Es un entero mayor o igual que 1 o `null`; sin la clave o con `null` no se filtra por fecha. Un valor menor que 1, un decimal, un texto o un booleano (`true`/`false`) es un error de validación. El adaptador lo añade a la URL recargada de resultados como `f_TPR=r<segundos>` (días por 86400; 7 días son `f_TPR=r604800`). La plantilla trae `7`.

La `location` de cada búsqueda tiene que ser, sin distinguir mayúsculas ni tildes, el nombre o un alias de un grupo. Una ubicación que no está en ningún grupo es un error de validación que la nombra. `geo_id` no puede ser una lista vacía, ni contener un número que no sea positivo; un texto vacío o en blanco en `aliases` es un error. Un mismo nombre o alias en dos grupos es un error. Las ubicaciones no descartan ofertas.

Cada par búsqueda × `geo_id` cuenta como una búsqueda contra `limits.max_searches`; los alias no suman. Una búsqueda cuyo grupo tiene `geo_id: [101282230, 103883259]` cuenta dos. Si el total pasa del límite, la carga falla con un error que dice cuántas búsquedas suman y cuál es el límite.

`languages.accepted` lista los idiomas que aceptas, por su nombre en español o en inglés (`inglés` vale también por `english`). Una oferta que exige otro idioma, con una de estas marcas de requisito, se descarta: `imprescindible`, `obligatorio`, `nativo`, `fluido`, `fluent`, `required`, `must`, `C1`, `C2`, `professional`, `business`, `working proficiency`, `speaking`, `B1`, `B2`, `profesional` y `nivel alto`. Si solo lo valora como extra, con una de estas marcas, no se descarta: `valorable`, `se valorará`, `plus`, `deseable` y `nice to have`; el extra gana a cualquier marca de requisito. Los idiomas que admite la lista son los del vocabulario de `src/job_helper/domain/languages.py`.

Si `criteria.yaml` no es YAML válido o no cumple el esquema (por ejemplo, los pesos de `rubric.weights` no suman 100 o hay una clave desconocida), la carga falla con `INVALID_CRITERIA` y un error que nombra la ruta del fichero y, por cada fallo, el campo y el mensaje.

`rubric.weights` tiene cinco notas: `stack`, `seniority`, `workplace_location`, `salary` y `company_size`. La plantilla las pesa 40, 20, 20, 12 y 8. Las claves `rubric.weights.company_trust` y `limits.max_company_pages` ya no existen: un `criteria.yaml` que las conserva falla con `INVALID_CRITERIA` y el detalle nombra la clave. Bórralas de tu fichero y ajusta los pesos para que sumen 100.

Las plantillas describen a una persona ficticia, inventada como ejemplo: no son datos de nadie real.

### 5. Chrome y sesión de LinkedIn

```bash
scripts/start-chrome.sh
```

Abre tu Google Chrome con depuración remota en el puerto 9222 y un perfil dedicado, distinto de tu perfil habitual. Variables opcionales:

| Variable | Por defecto | Para qué |
| --- | --- | --- |
| `CHROME_BIN` | `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome` | Ruta del ejecutable de Chrome. |
| `CHROME_PROFILE_DIR` | `$HOME/.job-helper/chrome-profile` | Directorio del perfil dedicado. Se crea si no existe. |

`CHROME_BIN` tiene que apuntar al binario, no a la carpeta `Google Chrome.app`. Si en la ruta no hay un fichero ejecutable, el script termina con error y dice qué ruta buscó.

En la ventana que se abre, inicia sesión en LinkedIn a mano. El proyecto nunca inicia sesión por ti ni lanza el Chromium de Playwright: se conecta a este Chrome por CDP. La sesión queda guardada en el perfil dedicado.

Pon la interfaz de LinkedIn en inglés. El adaptador localiza la caja de búsqueda por su texto de ayuda en inglés («Describe the job you want») y lee las etiquetas en inglés de las tarjetas y del detalle de la oferta («About the job», «Full-time», «Mid-Senior level», «Reposted», «employees»). Con otro idioma, la búsqueda no encuentra su caja, y la modalidad, la seniority, el tipo de contrato y el rango de empleados quedan sin leer.

En la caja se escriben las palabras clave seguidas de las modalidades de la búsqueda («Backend Python remote or hybrid»): la búsqueda de LinkedIn las convierte en su filtro de modalidad. Después, el adaptador recarga los resultados con ese texto y el `geoId` de la ubicación en la URL (y `f_TPR` si hay `posted_within_days`), porque tras Enter LinkedIn no siempre deja el texto en la URL.

#### Cómo usa el adaptador esta sesión

El adaptador de LinkedIn (`src/job_helper/infrastructure/linkedin/`) solo se conecta por CDP, en la dirección de `CHROME_CDP_URL` (por defecto `http://127.0.0.1:9222`). Abre una pestaña nueva en el contexto de la sesión ya iniciada y nunca cierra el navegador ni el contexto. Si no hay un Chrome escuchando en esa dirección, o el Chrome no tiene ningún contexto abierto, falla con `BROWSER_UNAVAILABLE`. Si LinkedIn redirige a una página de inicio de sesión, registro o authwall (`/login`, `/uas/login`, `/signup`, `/authwall`) sin señal de riesgo, falla con `LOGIN_REQUIRED`: inicia sesión a mano en el Chrome de `scripts/start-chrome.sh` y vuelve a intentarlo. `LOGIN_REQUIRED` no bloquea el día siguiente: no escribe `data/run-block`. La página de verificación (`/checkpoint`) no es un login: es una señal de riesgo y falla con `RUN_BLOCKED` (ver «Detección de riesgo»).

**Detección de riesgo.** Tras cada navegación, el adaptador mira la URL y el título de la pestaña en busca de cinco señales de riesgo de LinkedIn: `checkpoint` (la ruta de la URL lleva `/checkpoint`), `captcha`, `security_verification` (título con «security verification»), `unusual_activity` (título con «unusual activity») y `restricted` (título con «restricted»). Con una señal para en el acto, sin la pausa ni ninguna navegación más, y falla con `RUN_BLOCKED`. Si una página es a la vez de login y de riesgo, gana el riesgo. El día escribe `data/run-block` y, mientras ese fichero exista, el entorno falla: el notebook (celda 1) y `job-helper` lo listan como problema y no se conectan a Chrome ni a LinkedIn. La celda 2 del notebook también se niega a ejecutar el día: `run_daily` comprueba `data/run-block` antes de conectarse y lanza `RUN_BLOCKED` con la señal guardada (`unknown` si el fichero es ilegible), sin tocar `data/runs.jsonl`. El mensaje distingue los dos casos: con un bloqueo nuevo dice que LinkedIn mostró una señal de riesgo y que el día se detuvo; con el día ya bloqueado dice que `data/run-block` ya existía por una señal anterior y que no se ejecuta nada. Revisa LinkedIn a mano y borra `data/run-block` para volver a ejecutar.

En cada búsqueda escribe las palabras clave y la ubicación en las cajas de búsqueda de LinkedIn, letra a letra, y después añade a la URL de resultados el filtro de modalidad de `searches[].workplace`. Lee las tarjetas de resultados. Aparte, abre una oferta para leer su detalle, incluido el rango de empleados de la empresa (`employee_range`); no abre páginas de empresa.

Las secciones `limits` y `pacing` de `criteria.yaml` gobiernan cuánto abre y a qué ritmo:

| Clave | Qué controla |
| --- | --- |
| `limits.max_cards_per_search` | Tarjetas que se leen de cada búsqueda; el resto se ignora. |
| `limits.max_jobs_opened` | Ofertas que se abren en una ejecución. Al llegar al tope, abrir otra falla con `LIMIT_REACHED`. |
| `pacing.typing_ms_per_char` | Pausa aleatoria, en milisegundos, entre cada carácter escrito. |
| `pacing.between_actions_s` | Pausa aleatoria, en segundos, tras cada navegación y entre las acciones de la búsqueda. |
| `pacing.long_pause` | Pausa larga, de `seconds` segundos sorteados, cada `every_n_opens` ofertas abiertas. |

Si la página no tiene la estructura esperada, el adaptador falla con `PAGE_STRUCTURE` y nombra lo que falta. Una tarjeta sin campo obligatorio se salta con un aviso. Una oferta sin descripción se salta igual. El día solo para con `PAGE_STRUCTURE` cuando falla todo lo que intentó (ver «Avisos y paradas» en el paso 6). Si la búsqueda no llega a la página de resultados, falla con `PAGE_STRUCTURE`.

La ejecución del día (ver «6. Ejecutar el día») conecta el adaptador con la dirección de `CHROME_CDP_URL` y cierra al terminar la pestaña que abrió. Los tests usan páginas falsas y no abren navegador ni red.

> **Aviso.** Automatizar LinkedIn va contra sus condiciones de uso y puede acabar en restricciones de la cuenta. El proyecto lo hace a bajo volumen, con los límites y el ritmo de `criteria.yaml` y la sesión iniciada a mano, y su uso es responsabilidad de la persona que lo ejecuta.

### 6. Ejecutar el día

Antes de lanzar el día tienen que estar listos:

- Ollama escuchando en `OLLAMA_BASE_URL`, con el modelo de `OLLAMA_MODEL` y `nomic-embed-text` descargados (paso 2).
- `.env` creado (paso 3) y `config/profile.md` y `config/criteria.yaml` copiados de `templates/` (paso 4).
- El Chrome de `scripts/start-chrome.sh` abierto, con la sesión de LinkedIn iniciada a mano (paso 5).

El día se lanza desde el notebook o desde la terminal. Los dos hacen la misma ejecución: el resultado, el histórico, los límites y los errores que se describen al final de este paso son los mismos.

#### Desde el notebook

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

#### Desde la terminal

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

La salida del comando va a la salida estándar; el uso ante un argumento desconocido, las trazas y los avisos de Python, como el de LangSmith cuando falta la clave, van a la salida de error.

| Código de salida | Cuándo |
| --- | --- |
| `0` | El día terminó, también con el top vacío. |
| `1` | La comprobación del entorno encontró problemas, o el día falló con un error del proyecto. Un fallo inesperado de Python también sale con `1`, con su traza. |
| `2` | Argumento desconocido. El comando muestra el uso y termina sin comprobar el entorno. Los subcomandos `mark`, `list` y `similar` tienen sus propios casos (ver «Marcar y listar ofertas» y «Ofertas parecidas»). |

#### Marcar y listar ofertas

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

Los códigos de salida de `mark` y `list` son `0` (hecho, también `reopen` de una oferta ausente y `list` sin ofertas), `1` (`INVALID_JOB_REF`; el comando muestra el error con su código, el mensaje y los detalles) y `2` (acción o estado fuera de la lista, o falta `REF`; `argparse` muestra el uso).

`mark` crea la memoria sin abrirla hasta que la usa, `similar` la abre para buscar y la cierra al terminar, y `list` no la toca. Frente al notebook, el comando no necesita JupyterLab, ejecuta todo de una vez y no lanza el día si la comprobación encuentra problemas. `uv run job-helper --help` muestra la ayuda.

#### Ofertas parecidas

`similar REF` lista las ofertas de la memoria semántica más parecidas a una oferta guardada. No comprueba el entorno ni se conecta a Chrome ni a LinkedIn; solo necesita Ollama con `nomic-embed-text` para buscar en la memoria (ver «Memoria semántica»).

```bash
uv run job-helper similar 4012345678
uv run job-helper similar https://www.linkedin.com/jobs/view/backend-python-4012345678/ --limit 5 --plain
```

- `REF` es el id numérico o una URL de LinkedIn, igual que en `mark`. La búsqueda parte del texto guardado de la oferta y entra cualquier oferta de la memoria, sea cual sea su estado; no incluye la propia oferta.
- La tabla tiene las columnas `Parecido` (truncado a dos decimales y con coma decimal: 0,798 se muestra «0,79»), `ID`, `Título`, `Empresa`, `Estado` y `URL`, de mayor a menor parecido. Debajo, la línea «Umbral de «Parecida a»: 0,80 (esta búsqueda no lo aplica).» recuerda el umbral que usa el día.
- `--limit N` fija cuántas ofertas lista, de 1 a 50 (por defecto 10). `--plain` imprime el markdown tal cual.
- Si la oferta no está en la memoria, el comando dice «La oferta <id> no está en la memoria.»; si está sola, dice «No hay otras ofertas guardadas en la memoria parecidas a <id>.».

Códigos de salida: `0` (hecho, también con esos dos mensajes), `1` (`INVALID_JOB_REF` o `SEMANTIC_MEMORY_UNAVAILABLE`; el comando muestra el error con su código, el mensaje y los detalles) y `2` (falta `REF` o `--limit` no es un entero de 1 a 50; `argparse` muestra el uso).

#### Qué hace el día

El día sigue estos pasos: lanza cada búsqueda de `criteria.yaml`, quita las ofertas ya vistas y las repetidas, descarta por las exclusiones con los datos de la tarjeta, abre las que quedan y vuelve a aplicar las exclusiones con la descripción, puntúa cada oferta con el modelo y ordena el top según `rubric.weights` y `thresholds` de `criteria.yaml`. Si el modelo devuelve `salary` null porque no encuentra cifra ni rango en `salary_text` ni en la descripción, la nota de salario queda fuera del total.

**Resultado.** Cada ejecución añade una sección `## HH:MM` al fichero del día, `data/shortlists/AAAA-MM-DD.md`. Si hubo avisos, la sección empieza con el bloque `### Avisos` (ver «Avisos y paradas»). Sigue, por cada oferta del top, con el título y la empresa, el total, las 5 notas, los motivos (con la marca « (sin cita de la oferta)» en las notas sin cita y una línea «Parecida a: <título> (aplicada, 0,81)» o «(rechazada, 0,81)», con el parecido truncado a dos decimales por oferta parecida; ver «Memoria semántica») y el enlace. Otra ejecución el mismo día añade su sección al final sin borrar las anteriores. Si el top queda vacío, porque ninguna oferta llegó a `thresholds.min_score` o porque no quedó ninguna candidata, la sección dice «Ninguna oferta nueva llegó al umbral de {min_score} puntos.», con el valor de `thresholds.min_score`.

**Marca «sin cita de la oferta».** El modelo justifica cada nota con una cita que copia de la oferta. La herramienta comprueba que esa cita aparece literal en los campos de la oferta con valor (título, empresa, descripción y demás), sea la línea `nombre: valor`, el valor solo o un trozo de la descripción, sin distinguir mayúsculas ni espacios. Si falta o no aparece, el motivo de esa nota sale con « (sin cita de la oferta)», en el fichero de la shortlist y en el notebook. La marca no cambia la nota ni el total: avisa de que el motivo no se apoya en el texto de la oferta y puede ser una suposición del modelo. Qué hacer: abre la oferta en LinkedIn y comprueba tú esa parte antes de fiarte de la nota. Si la marca sale en muchas notas, el modelo sigue mal la instrucción de citar; revisa `OLLAMA_MODEL`. La nota de salario sin cifra en la oferta no se marca. El modelo puntúa con un tope de 1500 tokens de respuesta: si lo supera, esa oferta cuenta como fallo de puntuación (`INVALID_SCORE`) y el día sigue con las demás. Al terminar el día, con éxito o con error, la herramienta pide a Ollama que saque el modelo de memoria (`keep_alive: 0`), así la RAM queda libre al momento y no a los 5 minutos.

**Resumen medido.** El resumen del notebook y del comando incluye la línea «Candidatas sin abrir por el límite»: las candidatas que quedaron sin abrir al llegar a `limits.max_jobs_opened`. Con el top no vacío añade la sección «Posición en LinkedIn», con una línea por oferta del top: su posición entre las tarjetas de la búsqueda de LinkedIn y el texto de la búsqueda. Si la oferta salió en varias búsquedas, cuenta la primera aparición. Las tarjetas rotas ocupan posición.

**Registro de ejecuciones.** `data/runs.jsonl` guarda una línea JSON por ejecución, también las bloqueadas y las fallidas, con las claves `started_at`, `finished_at`, `pages` (URLs visitadas en orden, sin query ni fragmento), `limits` (los tres topes de `limits`), `limits_reached`, `signal` (la señal de riesgo, o `null`), `outcome`, `error_code` (el código del error, o `null`), `unopened_by_limit` (`null` si la ejecución no llegó a medirlas) y `top` (una entrada por oferta con `job_id`, `position` y `search`). `outcome` es `completed` (el día terminó), `blocked` (una señal de riesgo lo paró y `error_code` es `RUN_BLOCKED`) o `error` (otro error del proyecto, con su código, o `UNEXPECTED` si no lo era; `LOGIN_REQUIRED` queda aquí). `data/run-block` es un JSON con `signal` y `date`; el fichero lo escribe solo una señal de riesgo. `data/` no va a git.

**Histórico.** `data/offer-state.sqlite` guarda el estado de cada oferta, una por `job_id`. Los estados son `seen` (vista, sin puntuación ni regla: ningún flujo del día la escribe, pero es un estado válido), `discarded` (descartada por una regla), `scored` (puntuada), `applied` y `rejected` (marcadas por la persona con `job-helper mark`). Cada oferta guarda su estado, `first_seen`, `marked_at` (solo si la marcó la persona), la nota total o la regla de descarte, y el título, la empresa y la URL cuando se conocen. El paso `dedupe` salta, antes de abrirla, cualquier oferta con estado, sea cual sea. Las ofertas que no se llegaron a abrir por un límite, las saltadas por oferta rota y las que el modelo no pudo puntuar no se guardan y pueden salir otro día.

**Memoria semántica.** El día recuerda las ofertas que ya aplicaste o rechazaste y marca en «Motivos» las nuevas que se parecen a alguna. Usa Mem0 con Qdrant en fichero y los embeddings de `nomic-embed-text` en tu Ollama, todo local; la telemetría de Mem0 está apagada y no se llama a ningún LLM (`infer=False`). Los datos van a `data/mem0` (fuera de git). La memoria se cierra al terminar `run_daily`, `mark` y `similar`, así que `data/mem0` queda libre para otro proceso (Qdrant en fichero solo admite uno a la vez); con el día en marcha, `mark` avisa y no actualiza la memoria, y `similar` sale con el error `SEMANTIC_MEMORY_UNAVAILABLE` (código `1`).

- Guarda cada oferta que el modelo puntúa, como `scored`: título, empresa y la descripción recortada a 2.000 caracteres, con `job_id`, estado y fecha. No guarda las descartadas ni las que fallan al puntuar.
- Al puntuar, busca antes de guardar entre las ofertas `applied` y `rejected`. Con similitud de 0,8 o más, añade a «Motivos» de esa oferta del top una línea «Parecida a: X (aplicada, 0,81)» o «(rechazada, 0,81)», con el parecido truncado a dos decimales (no redondeado: 0,798 se muestra «0,79», para que no parezca superar el umbral de 0,8) y coma decimal, hasta 3 por oferta, la más parecida primero. Solo se muestran en el top; una oferta no es parecida a sí misma. El umbral de 0,8 sale de la calibración: con 0,7 todas las ofertas de la misma búsqueda de IA salían parecidas. El umbral (`SIMILARITY_THRESHOLD`) y el máximo (`MAX_SIMILAR`) son constantes de `application/daily_steps.py`.
- `job-helper mark applied|rejected` cambia el estado de la oferta en la memoria, y `mark reopen` la borra. Así las aplicadas y rechazadas son las que alimentan «Parecida a».
- Si la memoria falla durante el día, el día sigue: el resultado lleva un aviso «Memoria semántica no disponible» en el bloque «Avisos», una sola vez, y el resto de la ejecución no la usa. El error es `SEMANTIC_MEMORY_UNAVAILABLE`.

**Límites.** Al llegar a `limits.max_jobs_opened`, el día deja de abrir ofertas y sigue con las ya abiertas. El resumen nombra cada límite alcanzado.

**Avisos y paradas.** Una incidencia no tira el día entero: se anota como aviso y el día sigue. Hay cuatro avisos:

- Una búsqueda sin tarjetas.
- Una tarjeta sin campo obligatorio, que se salta.
- Una oferta abierta sin descripción, que se salta: no se puntúa ni entra en el histórico, así que puede salir otro día.
- La memoria semántica no disponible («Memoria semántica no disponible»): el día sigue sin «Parecida a» y sin guardar más ofertas en la memoria.

Si hay avisos, el resumen del notebook y del comando, y la sección del día en `data/shortlists/AAAA-MM-DD.md`, incluyen un bloque «Avisos» con el recuento de tarjetas y ofertas saltadas y una línea por aviso, con el texto de la búsqueda o el título y el id de la oferta y los campos que faltaban. Sin avisos, el bloque no aparece.

El día para con `PAGE_STRUCTURE` en tres casos, porque lo más probable es que LinkedIn haya cambiado la página:

- Todas las búsquedas devuelven 0 tarjetas.
- Todas las tarjetas leídas de una búsqueda están rotas.
- Todas las ofertas que se intentó abrir están rotas.

**Errores.**

| Código | Qué pasa |
| --- | --- |
| `CONFIG_NOT_FOUND` | Falta `config/criteria.yaml` o `config/profile.md`. El detalle nombra la ruta. Detiene la ejecución. Un `criteria.yaml` que existe pero no es YAML válido o no cumple el esquema falla con `INVALID_CRITERIA` (ver paso 4). |
| `SCORER_UNAVAILABLE` | Ollama no responde o no tiene el modelo. Detiene la ejecución. |
| `INVALID_SCORE` | La respuesta del modelo para una oferta no cumple el esquema o se sale de 0–10. Esa oferta queda en los fallos de puntuación y el día sigue con las demás. |
| `BROWSER_UNAVAILABLE`, `LOGIN_REQUIRED` | Fallos del adaptador de LinkedIn (ver «Cómo usa el adaptador esta sesión»). Detienen la ejecución. `LOGIN_REQUIRED` solo sale por login, registro o authwall sin señal de riesgo y no escribe `data/run-block`: inicia sesión a mano y vuelve a lanzar el día. La verificación (`/checkpoint`) da `RUN_BLOCKED`. |
| `RUN_BLOCKED` | LinkedIn mostró una señal de riesgo (ver «Detección de riesgo»). Detiene la ejecución y el entorno falla hasta que borres `data/run-block`. Tiene dos mensajes: bloqueo nuevo (la señal acaba de aparecer, el día se detuvo y se escribe `data/run-block`) y día ya bloqueado (`data/run-block` ya existía por una señal anterior, no se escribe de nuevo y no se ejecuta nada). Qué hacer: revisa LinkedIn a mano en el Chrome de `scripts/start-chrome.sh` y borra `data/run-block`. |
| `INVALID_JOB_REF` | La referencia de `mark` o de `similar` no es un id numérico ni una URL de oferta de LinkedIn. El detalle `ref` la nombra. No cambia el histórico. Qué hacer: copia el id de la columna «ID» del top o la URL de la oferta. |
| `SEMANTIC_MEMORY_UNAVAILABLE` | La memoria semántica no se abre o falla al leer o escribir (Ollama falla al calcular un embedding, `data/mem0` en uso por otro proceso o fichero de Qdrant dañado; la falta de `nomic-embed-text` la frena antes `check_environment`). No detiene nada: en el día es un aviso y en `mark` y `reopen` un mensaje «Memoria no actualizada»; en `similar` es un error y el comando sale con código `1`. |
| `PAGE_STRUCTURE` | La página no tiene la estructura esperada. Detiene la ejecución solo en las tres paradas de «Avisos y paradas» y si la búsqueda no llega a la página de resultados; el resto son avisos. |

Cuando la ejecución para, lo ya guardado en el histórico se conserva. `INVALID_JOB_REF` también sale de `job-helper mark` y de `job-helper similar`. `SEMANTIC_MEMORY_UNAVAILABLE` sale de `job-helper similar` como error, con código de salida `1`; en el día es un aviso y en `mark` y `reopen` un mensaje.

## Calidad

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest
uv run lint-imports
```

Los cuatro tienen que terminar en verde. `lint-imports` comprueba las fronteras entre capas descritas en [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md#verificación-de-fronteras).

La CI de GitHub Actions ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) ejecuta los mismos comandos en cada push y cada pull request, en un entorno limpio instalado desde `uv.lock` con `uv sync --locked`.
