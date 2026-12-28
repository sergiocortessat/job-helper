# job-helper

Shortlist diaria de ofertas de LinkedIn, local y sin coste por defecto: lee las ofertas desde tu Google Chrome por CDP, descarta las que no cumplen tus criterios, puntúa el resto según tu perfil con un modelo de Ollama en tu máquina (o, si lo activas, con [Claude](#usar-claude-opcional)) y deja el top del día en un fichero markdown. Se lanza desde los notebooks de `notebooks/` o desde la terminal con el comando `job-helper`.

## Requisitos

- [uv](https://docs.astral.sh/uv/). El proyecto fija Python 3.12 en `.python-version`; si no lo tienes, uv lo descarga.
- Docker con Docker Compose, para Ollama. También vale Ollama instalado de forma nativa.
- Google Chrome instalado. El proyecto usa tu Chrome, no el Chromium de Playwright.
- Solo para usar Claude: una clave de la API de Claude, que es de pago por uso. Ollama sigue haciendo falta para la memoria semántica.

La aplicación no necesita Node.

## Arranque

### 1. Entorno de Python

```bash
uv sync
```

### 2. Ollama

```bash
docker compose up -d
```

Levanta `ollama/ollama:0.40.19`, publicado solo en `127.0.0.1:11434`. Los modelos se guardan en `~/.ollama`, que se monta en el contenedor.

Descarga el modelo `qwen3.5:9b`, el valor de `OLLAMA_MODEL` en `.env.example`, y `nomic-embed-text`, el modelo de embeddings de la memoria semántica. Sin `nomic-embed-text` el día no arranca. Con el contenedor:

```bash
docker compose exec ollama ollama pull qwen3.5:9b
docker compose exec ollama ollama pull nomic-embed-text
```

Con Ollama nativo, sin contenedor:

```bash
ollama pull qwen3.5:9b
ollama pull nomic-embed-text
```

En macOS, Docker no da acceso a la GPU y el modelo puede ir lento: usa Ollama nativo. Escucha en el mismo `http://127.0.0.1:11434`, así que `OLLAMA_BASE_URL` no cambia. El contenedor y Ollama nativo no pueden correr a la vez: para usar el nativo, no levantes el contenedor o páralo con `docker compose down`.

### 3. Variables de entorno

```bash
cp .env.example .env
```

| Variable | Valor de ejemplo | Para qué |
| --- | --- | --- |
| `MODEL_PROVIDER` | `ollama` | Proveedor del modelo que puntúa y adapta. `ollama` (por defecto, local) o `claude` (API de pago). |
| `CLAUDE_MODEL` | `claude-haiku-5-5` | Modelo de Claude; `claude-sonnet-5-6` sirve para comparar. Solo con `claude`. |
| `ANTHROPIC_API_KEY` | `<your-api-key>` | Clave de la API de Claude. Va solo en `.env`; el valor de ejemplo es un marcador. Solo con `claude`. |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Dirección de Ollama. |
| `OLLAMA_MODEL` | `qwen3.5:9b` | Modelo que puntúa las ofertas. |
| `CHROME_CDP_URL` | `http://127.0.0.1:9222` | Dirección de depuración remota de Chrome. |
| `LANGSMITH_TRACING` | `true` | Activa las trazas de LangSmith. Con `false` no se envía nada. |
| `LANGSMITH_ENDPOINT` | `https://eu.api.smith.langchain.com` | Dirección de LangSmith, en su región EU. |
| `LANGSMITH_API_KEY` | `<your-api-key>` | Clave de LangSmith. El valor de ejemplo es un marcador, no una clave. |
| `LANGSMITH_AGENT_ID` | `job-helper` | Agente de LangSmith al que van las trazas. Va junto con `LANGSMITH_AGENT_ENVIRONMENT`: si solo una está definida, el SDK avisa y no traza ([documentación](https://docs.langchain.com/langsmith/log-traces-to-agent)). |
| `LANGSMITH_AGENT_ENVIRONMENT` | `local` | Entorno de ese agente en LangSmith. |

Si `MODEL_PROVIDER` o una variable de Ollama o de Chrome falta en `.env`, se usa el valor de ejemplo. Una variable ya definida en el entorno del proceso manda sobre la de `.env`. `.env` no va a git.

#### Usar Claude (opcional)

Pon en `.env` `MODEL_PROVIDER=claude` y tu clave en `ANTHROPIC_API_KEY`. El mismo proveedor sirve para el día y para `tailor`. Antes de empezar, los dos comprueban que la clave está, que el modelo existe y que la API responde. Si Claude falla (clave, saldo, límite de gasto o de peticiones), sale un error y no se pasa a Ollama.

> **Aviso sobre los datos.** Con `claude`, tus datos salen de la máquina hacia Anthropic, y el día y `tailor` lo avisan.
>
> - **Qué sale:** al puntuar, la oferta, tus criterios y tu perfil; con `tailor`, el recorte guardado de la oferta y el contenido del CV maestro, sin el nombre ni la cabecera de contacto. El texto de las ofertas puede incluir nombres de terceros, como reclutadores, que también salen.
> - **Borrado:** job-helper no tiene forma de pedir a Anthropic que borre lo enviado.
> - **Cuánto se conserva:** hasta 30 días, y hasta 2 años si un sistema automático marca el contenido, con las excepciones de la política de Anthropic.
> - **Entrenamiento:** no se usan para entrenar salvo que envíes feedback o lo autorices expresamente.
> - **Transferencia:** las garantías de Anthropic no están verificadas.

> **Aviso sobre las trazas.** Con `LANGSMITH_TRACING=true` y una clave real en `LANGSMITH_API_KEY`, LangChain y LangGraph envían a la nube EU de LangSmith cada ejecución, y con ella tu perfil, tus criterios y el texto de las ofertas. Si la clave falta, está vacía o es el marcador `<your-api-key>`, la ejecución desactiva las trazas y muestra un aviso que nombra la variable, sin su valor. Para no enviar nada aunque tengas clave, pon `LANGSMITH_TRACING=false` en `.env`. `job-helper tailor` apaga las trazas durante su ejecución y lo avisa: nada del CV maestro, la carta ni la oferta sale a LangSmith, y al terminar la variable vuelve a su valor anterior.

### 4. Perfil, criterios y documentos

```bash
mkdir -p config
cp templates/profile.example.md config/profile.md
cp templates/criteria.example.yaml config/criteria.yaml
cp templates/master_cv.example.md config/master_cv.md
cp templates/cv_template.example.tex config/cv_template.tex
cp templates/cover_letter_template.example.md config/cover_letter_template.md
```

Sustituye el contenido por tu perfil y tus criterios de búsqueda. Los tres últimos ficheros solo los usa `job-helper tailor` para adaptar el CV y la carta a una oferta (ver [`docs/USAGE.md`](docs/USAGE.md#adaptar-documentos-a-una-oferta)): si no vas a usarlo, puedes saltártelos. `config/` y `data/` no van a git. Qué significa cada fichero está en [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md).

### 5. Chrome y sesión de LinkedIn

```bash
scripts/start-chrome.sh
```

Abre tu Google Chrome con depuración remota en el puerto 9222 y un perfil dedicado, distinto de tu perfil habitual. Variables opcionales:

| Variable | Por defecto | Para qué |
| --- | --- | --- |
| `CHROME_BIN` | `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome` | Ruta del ejecutable de Chrome. Tiene que apuntar al binario, no a la carpeta `.app`. |
| `CHROME_PROFILE_DIR` | `$HOME/.job-helper/chrome-profile` | Directorio del perfil dedicado. Se crea si no existe. |

En la ventana que se abre, inicia sesión en LinkedIn a mano. El proyecto nunca inicia sesión por ti ni lanza el Chromium de Playwright: se conecta a este Chrome por CDP. La sesión queda guardada en el perfil dedicado.

Pon la interfaz de LinkedIn en inglés. El adaptador localiza la caja de búsqueda y lee las etiquetas de las tarjetas y del detalle por su texto en inglés. Con otro idioma, la búsqueda no encuentra su caja, y la modalidad, la seniority, el tipo de contrato y el rango de empleados quedan sin leer.

> **Aviso.** Automatizar LinkedIn va contra sus condiciones de uso y puede acabar en restricciones de la cuenta. El proyecto lo hace a bajo volumen, con los límites y el ritmo de `criteria.yaml` y la sesión iniciada a mano, y su uso es responsabilidad de la persona que lo ejecuta.

## Lanzar el día

Con la puesta en marcha hecha, el día y los subcomandos se lanzan desde la terminal o desde los notebooks de `notebooks/`. Cómo se lanza cada tarea, qué celdas y variables edita cada notebook, los códigos de salida y qué deja cada ejecución están en [`docs/USAGE.md`](docs/USAGE.md); la lista de comandos, en [`docs/COMMANDS.md`](docs/COMMANDS.md#ejecutar).

## Cuando algo falla

| Código | Qué hacer |
| --- | --- |
| `CONFIG_NOT_FOUND`, `INVALID_CRITERIA` | Copia las plantillas del paso 4 o corrige el campo que nombra el error. |
| `UNKNOWN_MODEL_PROVIDER` | Corrige `MODEL_PROVIDER` en `.env`. |
| `SCORER_UNAVAILABLE` | Con `ollama`, levanta Ollama y descarga `OLLAMA_MODEL`. Con `claude`, revisa lo que dice el error: clave, modelo, conexión, saldo o límites. |
| `BROWSER_UNAVAILABLE` | Lanza `scripts/start-chrome.sh`. |
| `LOGIN_REQUIRED` | Inicia sesión en LinkedIn a mano en ese Chrome y vuelve a lanzar el día. |
| `RUN_BLOCKED` | LinkedIn mostró una señal de riesgo y el día queda bloqueado. Revisa LinkedIn a mano y borra `data/run-block`. |
| `PAGE_STRUCTURE` | LinkedIn pudo cambiar la página. Comprueba que su interfaz está en inglés. |

Todos los códigos, con su causa, están en [`docs/USAGE.md`](docs/USAGE.md#errores).

## Documentación

- [`docs/CONSTITUTION.md`](docs/CONSTITUTION.md): objetivo, alcance, principios y datos personales.
- [`docs/CONFIGURATION.md`](docs/CONFIGURATION.md): referencia de `criteria.yaml`.
- [`docs/USAGE.md`](docs/USAGE.md): notebooks, terminal, subcomandos, resultado y errores.
- [`docs/COMMANDS.md`](docs/COMMANDS.md): comandos de entorno, ejecución y calidad.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): capas, fronteras, errores y vocabulario de operaciones.
- [`docs/STYLE.md`](docs/STYLE.md): idioma, código, tests y documentación.

## Desarrollo con agentes

Los agentes de IA trabajan con las reglas de [`AGENTS.md`](AGENTS.md). El flujo de entrega viene de un paquete de APM (`venturars/delivery-workflow`, declarado en `apm.yml`): `apm install` deja sus skills y agentes en el repositorio, y `/delivery-workflow` lleva una tarea desde la issue hasta la pull request. El flujo de trabajo, simple mode, lo fija [AGENTS.md](AGENTS.md#cómo-se-trabaja): una tarea cada vez en `staging`. Los comandos de calidad están en [`docs/COMMANDS.md`](docs/COMMANDS.md#calidad).
