<!-- setup-compliance sha256=f573850ee5a942de075e5bba5ced51f10b8a8a319b500968870b38224fcbc097 -->
# System card

Fecha: 2026-12-10.

## Descripción del sistema

job-helper entrega cada día una shortlist de ofertas de LinkedIn, ordenada por encaje con el perfil de la persona y con motivos comprobables en el texto de la oferta. Componentes: lectura de ofertas desde un Chrome con depuración remota (sesión iniciada a mano); descarte por criterios de `criteria.yaml`; puntuación con un modelo de Ollama local o, si se activa, con Claude; histórico y memoria semántica en `data/`; y `tailor`, que adapta CV y carta a una oferta. Se ejecuta en la máquina de la persona, con Docker opcional para Ollama.

Fuente: docs/CONSTITUTION.md, «Goal» y «Scope»; docs/COMMANDS.md («Servicios locales»); pyproject.toml.

> **Hueco:** no está documentado el modelo concreto de Ollama por defecto, ni su versión. Hace falta leer `config/` o `criteria.yaml`.

## Uso previsto y fuera de uso

- **Uso previsto:** que la persona que lo ejecuta reciba cada día un top de ofertas y adapte su candidatura a las que elija.
- **Usuarios:** una persona, en su Mac. La sesión de LinkedIn la inicia ella a mano.
- **Fuera de uso:** postular en nombre de la persona; iniciar sesión en LinkedIn de forma automática; abrir páginas de empresa; servicio remoto o uso por varias personas; decisiones sobre terceros.

Fuente: docs/CONSTITUTION.md, «Scope» y «Principles».

> **Hueco:** no hay límite documentado de volumen de uso fuera de los de `criteria.yaml`.

## Modelos y datos

- **Modelo de IA:** de terceros, servido por Ollama en local (`127.0.0.1:11434`) o, si la persona lo activa, Claude en la API de Anthropic (`claude-haiku-5-5` por defecto). No hay entrenamiento ni ajuste propio, así que no hay model card ni data card.
- **Servicios externos:** la API de Claude y LangSmith, solo si la persona los activa.
- **Datos de entrada:** las ofertas de LinkedIn y el perfil y los criterios de la persona.

Fuente: pyproject.toml (dependencias `ollama` y `anthropic`); docs/COMMANDS.md («Servicios locales»); docs/CONSTITUTION.md, «Datos personales»; entrevista (2026-12-10).

> **Hueco:** no hay ficha del modelo concreto de Ollama. Hay que anotar su nombre y origen en `config/` o en el README.

## Evaluación

El proyecto prueba el código con tests que usan páginas y clientes falsos, sin navegador ni red, y pasa `ruff`, `pytest` y `lint-imports` en cada pull request. Las notas de la shortlist cuyo texto citado no aparece literal en la oferta se marcan y no se dan por buenas. No hay métricas de calidad de la puntuación.

Fuente: docs/CONSTITUTION.md, «Principles»; docs/COMMANDS.md («Calidad»).

> **Hueco:** no hay medida de la calidad de la puntuación del modelo, ni revisión humana sistemática de las notas.

El registro local de trazas no está declarado ni activo (`setup-compliance detect`, 2026-12-10). LangSmith, si se activa, es un servicio en la nube y se describe en `dpia.md`.

## Limitaciones y riesgos

- Automatizar LinkedIn puede ir contra sus condiciones de uso. La persona lo conoce y lo asume (docs/CONSTITUTION.md, «Principles»).
- Una señal de riesgo de LinkedIn para el día y no reintenta.
- Puntuación de un modelo (local o Claude): puede equivocarse en el encaje, y la persona decide.
- Con `claude`, los datos salen de la máquina (ver `dpia.md`).
- Riesgos de datos personales: ver `dpia.md`.
- Riesgos de seguridad e IA: ver `security.md`.
- Categoría AI Act propuesta: riesgo mínimo, con un hueco sobre el art. 50.2 (ver `ai-act.md`).

Fuente: docs/CONSTITUTION.md, «Principles»; entrevista (2026-12-10).

> **Hueco:** no hay lista de errores o sesgos conocidos del modelo.

## Review for v2

This card describes the current tool. It has to be rewritten in delivery 3, when v2 becomes the version for daily use, with:

- The new sources, the web app and the Postgres database.
- The model of each tier, for Claude and for Ollama.
- The first measure of score quality: the person's own judgement on 20 real offers, compared with the score.

LinkedIn, the CV generator and hosting are updated in deliveries 6, 5 and 8.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
