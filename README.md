# job-helper

Shortlist diaria de ofertas de LinkedIn, local y con coste cero: leerá las ofertas desde tu Google Chrome por CDP y las puntuará con un modelo de Ollama en tu máquina, según tu perfil y tus criterios. El repositorio trae el entorno de arranque: proyecto de Python, Ollama, plantillas de configuración y el script que abre Chrome.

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

`.env` no va a git.

### 4. Perfil y criterios

```bash
mkdir -p config
cp templates/profile.example.md config/profile.md
cp templates/criteria.example.yaml config/criteria.yaml
```

Sustituye el contenido por tu perfil y tus criterios de búsqueda. `config/profile.md`, `config/criteria.yaml` y `data/` no van a git.

En `criteria.yaml`, `exclusions` lista los términos que descartan una oferta antes de puntuarla: empresas, palabras del título y de la descripción, tecnologías, seniority, sectores y tipos de contrato. Un término coincide por palabra completa, sin distinguir mayúsculas ni tildes: `PHP` descarta `Backend PHP Senior`, pero no `Experiencia con PHPUnit`.

Cada entrada de `exclusions` es un término o una lista de sinónimos, por ejemplo `[prácticas, internship, intern]`. Basta con que coincida uno de ellos para descartar la oferta, y el descarte se anota con el primer término de la lista. Una lista vacía o un término vacío es un error de validación.

`searches[].workplace` lista las modalidades de cada búsqueda y acepta sinónimos en español y en inglés, sin distinguir mayúsculas ni tildes. Se guardan como uno de los tres valores canónicos, sin repetidos:

| Valor canónico | Sinónimos |
| --- | --- |
| `remote` | `remote`, `remoto`, `en remoto`, `teletrabajo` |
| `hybrid` | `hybrid`, `híbrido` |
| `on_site` | `on_site`, `on-site`, `on site`, `onsite`, `presencial` |

Un valor fuera de esta tabla es un error que nombra el valor y los valores aceptados. Una lista vacía (`workplace: []`) también es un error. La modalidad no descarta ofertas.

La sección opcional `locations` agrupa los nombres de una misma ubicación. Cada grupo tiene `aliases` (lista de textos) y `linkedin`, un texto o una lista de textos con las ubicaciones que se buscan en LinkedIn. La `location` de cada búsqueda se compara, sin distinguir mayúsculas ni tildes, con el nombre de cada grupo y sus alias: si casa, la búsqueda se hace en las ubicaciones de `linkedin` del grupo; si no casa con ninguno, el texto va tal cual a LinkedIn. `linkedin` no puede ser una lista vacía, y un texto vacío o en blanco en `aliases` o en `linkedin` es un error de validación. Un mismo nombre o alias en dos grupos es un error. Las ubicaciones no descartan ofertas.

Cada par búsqueda × ubicación de LinkedIn cuenta como una búsqueda contra `limits.max_searches`; los alias no suman. Una búsqueda cuyo grupo tiene `linkedin: [Germany, Austria]` cuenta dos. Si el total pasa del límite, la carga falla con un error que dice cuántas búsquedas suman y cuál es el límite.

`languages.accepted` lista los idiomas que aceptas, por su nombre en español o en inglés (`inglés` vale también por `english`). Una oferta que exige otro idioma, con marcas como `imprescindible`, `fluent` o `C1`, se descarta. Si solo lo valora como extra (`valorable`, `se valorará`, `plus`), no. Los idiomas que admite la lista son los del vocabulario de `src/job_helper/domain/languages.py`.

Si `criteria.yaml` no es YAML válido o no cumple el esquema (por ejemplo, los pesos de `rubric.weights` no suman 100 o hay una clave desconocida), la carga falla con un error que nombra la ruta del fichero y, por cada fallo, el campo y el mensaje.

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

## Calidad

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest
uv run lint-imports
```

Los cuatro tienen que terminar en verde. `lint-imports` comprueba las fronteras entre capas descritas en [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md#verificación-de-fronteras).

La CI de GitHub Actions ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) ejecuta los mismos comandos en cada push y cada pull request, en un entorno limpio instalado desde `uv.lock` con `uv sync --locked`.
