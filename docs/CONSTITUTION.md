# Constitución

## Objetivo

job-helper entrega a una persona que busca empleo un top diario de ofertas de LinkedIn, ordenado por su encaje con el perfil y con motivos que se pueden comprobar en el texto de la oferta. Funciona en la máquina de esa persona y, por defecto, sin coste y sin enviar sus datos fuera. Es un éxito cuando el top ahorra la revisión manual de ofertas y la persona puede fiarse de cada nota.

## Alcance

Entra:

- Una persona, en su Mac.
- Ofertas de LinkedIn leídas desde su Chrome, con una sesión que ella inicia a mano.
- Descarte por criterios y puntuación según su perfil con un modelo de Ollama local o, si la persona lo activa en `.env`, con Claude, por su API de pago.
- Shortlist diaria en markdown, histórico del estado de cada oferta y memoria semántica de las ofertas aplicadas y rechazadas.
- Documentación y agentes del repositorio.

Queda fuera:

- Postular a ofertas en nombre de la persona.
- Iniciar sesión en LinkedIn de forma automática o lanzar un navegador propio.
- Abrir páginas de empresa.
- Servicio remoto, varias personas o decisiones sobre terceros.
- Cualquier servicio de IA en la nube salvo Claude y LangSmith, y solo si la persona los activa.

## Principios

- Local y sin coste por defecto; Claude es opcional, de pago, y se activa en `.env`.
- La sesión de LinkedIn la inicia la persona a mano; el proyecto nunca la inicia por ella.
- El volumen es bajo y el ritmo es humano, con los límites y pausas de `criteria.yaml`.
- Ante una señal de riesgo de LinkedIn el día para, queda bloqueado y no reintenta.
- El perfil, los criterios, `data/` y `.env` nunca van a git.
- Nada sale de la máquina salvo lo que la persona activa y el README avisa: las trazas de LangSmith y las llamadas a Claude.
- Una nota cuya cita no aparece literal en la oferta se marca y no se da por buena.
- Una incidencia no tira el día entero: se anota como aviso y el día sigue.
- Las capas y sus fronteras las comprueba `lint-imports` en cada pull request.
- Sin secretos en logs, errores ni mensajes.
- Honestidad: la documentación no afirma cumplimiento legal, declara sus huecos y no inventa datos.
- Riesgo aceptado: automatizar LinkedIn puede ir contra sus condiciones de uso. La persona que ejecuta el proyecto conoce ese riesgo y lo asume.
- La documentación y los comentarios del código no citan issues ni pull requests.

## Datos personales

- **Rol en el tratamiento:** responsable. La persona que configura y ejecuta el proyecto decide los fines y los medios.
- **Interesados:** la propia persona, cuyo perfil y criterios se tratan, y las personas de terceros cuyo nombre aparezca en el texto de las ofertas, como reclutadores o equipos de contratación. No se tratan datos de menores de 14 años.
- **Base jurídica:** interés legítimo (RGPD 6.1.f), la búsqueda de empleo de la persona.
- **Categorías especiales:** no.
- **Encargados:** ninguno por defecto. Anthropic, solo con `MODEL_PROVIDER=claude`: al puntuar recibe la oferta, los criterios y el perfil; con `tailor`, el recorte guardado de la oferta y el contenido del CV maestro, sin nombre ni cabecera de contacto. No usa esos datos para entrenar salvo feedback o autorización expresa. Sus garantías de transferencia no están verificadas. `tailor` apaga las trazas durante su ejecución, así que nada del CV maestro, la carta ni la oferta sale a LangSmith. Con LangSmith activo, LangSmith recibe el perfil, los criterios y el texto de las ofertas de cada ejecución, en su región EU; es un encargado y sus garantías de transferencia no están verificadas.
- **Conservación:** `data/` (histórico, memoria semántica, shortlists, registro de ejecuciones y documentos adaptados en `data/tailored/`) se conserva 1 año. El borrado pasado ese plazo es manual: lo hace `job-helper forget`, que la persona lanza; no hay borrado automático.
- **Retención en Anthropic:** la persona responsable acepta que la API de Claude conserve entradas y salidas hasta 30 días, con las excepciones de la política de Anthropic (hasta 2 años si un sistema automático las marca). La condición es que no haya entrenamiento; esta retención sustituye a la exigencia de no retención.
- **Uso personal:** la persona declara que el tratamiento es de uso personal (RGPD 2.2.c). Por eso `job-helper forget` borra directamente al vencer el año, sin bloqueo previo de los datos (LOPDGDD 32, que no se aplica aquí). Es una decisión de la persona responsable.
- **Estado de la DPIA:** pendiente.
