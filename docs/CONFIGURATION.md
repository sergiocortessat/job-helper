# Configuración

Referencia de los ficheros que la persona edita: `config/profile.md`, `config/criteria.yaml` y los tres que lee `tailor`. Las rutas y los comandos de este documento parten de `backend/`. La puesta en marcha está en el [README](../README.md) y el uso diario en [USAGE.md](USAGE.md).

## Perfil y criterios

```bash
mkdir -p config
cp templates/profile.example.md config/profile.md
cp templates/criteria.example.yaml config/criteria.yaml
```

Sustituye el contenido por tu perfil y tus criterios de búsqueda. `config/` y `data/` no van a git. Las plantillas describen a una persona ficticia, inventada como ejemplo: no son datos de nadie real.

Si `config/criteria.yaml` o `config/profile.md` no existen, el día falla con `CONFIG_NOT_FOUND` y el detalle nombra la ruta. Si `criteria.yaml` no es YAML válido o no cumple el esquema (por ejemplo, los pesos de `rubric.weights` no suman 100 o hay una clave desconocida), la carga falla con `INVALID_CRITERIA` y un error que nombra la ruta del fichero y, por cada fallo, el campo y el mensaje.

## CV maestro y plantillas de documentos

`job-helper tailor` (ver [USAGE.md](USAGE.md#adaptar-documentos-a-una-oferta)) adapta el CV y, si se pide, la carta a una oferta guardada, y para eso lee tres ficheros más de `config/`, que también describe la persona ficticia de las plantillas y tampoco van a git:

```bash
cp templates/master_cv.example.md config/master_cv.md
cp templates/cv_template.example.tex config/cv_template.tex
cp templates/cover_letter_template.example.md config/cover_letter_template.md
```

Si falta uno, `tailor` falla con `CONFIG_NOT_FOUND`.

`config/master_cv.md` es tu historial completo, del que el modelo elige lo que encaja con la oferta. Una cabecera con `# Nombre` y líneas `clave: valor` (`email`, `phone`, `linkedin`, `portfolio`, `github`, `location`); una sección `##` con «habilidad» o «skill» en el título cuyos `###` son grupos de habilidades; una con «proyectos» o «project» cuyos `###` son proyectos (la línea `*nota*` es su nota); y una con «experiencia» o «experience» cuyos `###` son puestos con el título `Puesto — Empresa` y los campos `period:`, `company:` y `location:`. Las líneas `- ` son viñetas. Una línea `<!-- id: nombre -->` antes de un elemento le da un id estable; sin ella, el id es posicional (`skill-2`, `project-1-b-3`) y cambia si reordenas el fichero.

`config/cv_template.tex` es la plantilla LaTeX del CV. Cada marcador va solo en su línea, justo debajo de su `\section*{...}`: una sección que queda vacía se omite con su título. El resto del fichero se conserva tal cual, y el nombre y el contacto se escriben a mano. El relleno emite un comando `\role{título}{periodo}{empresa}{lugar}` por puesto elegido: la plantilla tiene que definirlo en el preámbulo.

| Marcador | Qué recibe |
| --- | --- |
| `%%SUMMARY%%` | El resumen que escribe el modelo para la oferta. |
| `%%TECHNICAL_SKILLS%%` | Los grupos de habilidades elegidos, cada uno con su título en negrita. |
| `%%PROJECTS%%` | Los proyectos elegidos y sus viñetas. |
| `%%EXPERIENCE%%` | Los puestos elegidos y sus viñetas. |

`config/cover_letter_template.md` es la plantilla de la carta, solo con `--letter`. El resto de líneas se conserva tal cual.

| Marcador | Qué recibe |
| --- | --- |
| `%%FULL_NAME%%` | El nombre del maestro. |
| `%%CONTACT%%` | `email` y `phone` del maestro, separados por « · ». |
| `%%LINKS%%` | `linkedin`, `portfolio` y `github` del maestro, separados por « · ». |
| `%%LOCATION%%` | `location` del maestro. |
| `%%DATE%%` | El día de generación. |
| `%%COMPANY_NAME%%` | La empresa de la oferta. |
| `%%COMPANY_LOCATION%%` | Siempre vacío: el registro de la oferta no guarda ubicación de la empresa. |
| `%%JOB_TITLE%%` | El título de la oferta. |
| `%%OPENING%%`, `%%RELEVANCE%%`, `%%MOTIVATION%%` | Los tres párrafos del cuerpo, en ese orden, escritos por el modelo. |

## Exclusiones

`exclusions` lista los términos que descartan una oferta antes de puntuarla: empresas, palabras del título y de la descripción, tecnologías, seniority, sectores y tipos de contrato. Un término coincide por palabra completa, sin distinguir mayúsculas ni tildes: `PHP` descarta `Backend PHP Senior`, pero no `Experiencia con PHPUnit`.

Cada entrada es un término o una lista de sinónimos, por ejemplo `[prácticas, internship, intern]`. Basta con que coincida uno de ellos para descartar la oferta, y el descarte se anota con el primer término de la lista. Una lista vacía o un término vacío es un error de validación.

### Tamaño de la empresa

`exclusions.min_employees` (opcional) es un entero mayor o igual que 1: descarta la oferta cuyo rango de empleados tiene un máximo menor que ese mínimo. El rango sale del detalle de la oferta (`50-200`, `1,001-5,000`, un número suelto). Con `50`, un rango `11-50` no descarta y `2-10` sí. Un rango con `+` (`10,001+`), un rango que no se entiende y una oferta sin rango no descartan. La regla se aplica tras `sectors` y antes de `technologies`, y el descarte se anota con la regla `min_employees` y el rango. Un valor menor que 1, un decimal o un texto es un error de validación.

## Idiomas

`languages.accepted` lista los idiomas que aceptas, por su nombre en español o en inglés (`inglés` vale también por `english`). Una oferta que exige otro idioma, con una de estas marcas de requisito, se descarta: `imprescindible`, `obligatorio`, `nativo`, `fluido`, `fluent`, `required`, `must`, `C1`, `C2`, `professional`, `business`, `working proficiency`, `speaking`, `B1`, `B2`, `profesional` y `nivel alto`. Si solo lo valora como extra, con una de estas marcas, no se descarta: `valorable`, `se valorará`, `plus`, `deseable` y `nice to have`; el extra gana a cualquier marca de requisito. Los idiomas que admite la lista son los del vocabulario de `src/job_helper/domain/languages.py`.

## Búsquedas

### Modalidad

`searches[].workplace` lista las modalidades de cada búsqueda y acepta sinónimos en español y en inglés, sin distinguir mayúsculas ni tildes. Se guardan como uno de los tres valores canónicos, sin repetidos:

| Valor canónico | Sinónimos |
| --- | --- |
| `remote` | `remote`, `remoto`, `en remoto`, `teletrabajo` |
| `hybrid` | `hybrid`, `híbrido` |
| `on_site` | `on_site`, `on-site`, `on site`, `onsite`, `presencial` |

Un valor fuera de esta tabla es un error que nombra el valor y los valores aceptados. Una lista vacía (`workplace: []`) también es un error. La modalidad no descarta ofertas. En la caja de búsqueda de LinkedIn se escriben las palabras clave seguidas de las modalidades («Backend Python remote or hybrid»): LinkedIn las convierte en su filtro de modalidad.

### Ubicaciones

La sección `locations` agrupa los nombres de una misma ubicación. Cada grupo tiene `aliases` (lista de textos) y `geo_id`, un número o una lista de números: los `geoId` con los que LinkedIn filtra la ubicación. LinkedIn ignora la ubicación escrita como texto y solo filtra por `geoId`. Para encontrar el de una ubicación, búscala una vez en LinkedIn y copia el número de `geoId=` en la URL de los resultados. La plantilla trae European Union (`91000000`), Poland (`105072130`) y Spain (`105646813`).

La `location` de cada búsqueda tiene que ser, sin distinguir mayúsculas ni tildes, el nombre o un alias de un grupo. Una ubicación que no está en ningún grupo es un error de validación que la nombra. `geo_id` no puede ser una lista vacía, ni contener un número que no sea positivo; un texto vacío o en blanco en `aliases` es un error. Un mismo nombre o alias en dos grupos es un error. Las ubicaciones no descartan ofertas.

Cada par búsqueda × `geo_id` cuenta como una búsqueda contra `limits.max_searches`; los alias no suman. Una búsqueda cuyo grupo tiene `geo_id: [101282230, 103883259]` cuenta dos. Si el total pasa del límite, la carga falla con un error que dice cuántas búsquedas suman y cuál es el límite.

### Antigüedad

`posted_within_days` (global, opcional) limita la antigüedad de las ofertas de todas las búsquedas. Es un entero mayor o igual que 1 o `null`; sin la clave o con `null` no se filtra por fecha. Un valor menor que 1, un decimal, un texto o un booleano (`true`/`false`) es un error de validación. El adaptador lo añade a la URL recargada de resultados como `f_TPR=r<segundos>` (días por 86400; 7 días son `f_TPR=r604800`). La plantilla trae `7`.

## Puntuación

`rubric.weights` tiene cinco notas: `stack`, `seniority`, `workplace_location`, `salary` y `company_size`. La plantilla las pesa 40, 20, 20, 12 y 8, y tienen que sumar 100. `thresholds` fija a partir de qué nota entra una oferta en el top (`thresholds.min_score`).

Las claves `rubric.weights.company_trust` y `limits.max_company_pages` ya no existen: un `criteria.yaml` que las conserva falla con `INVALID_CRITERIA` y el detalle nombra la clave. Bórralas de tu fichero y ajusta los pesos para que sumen 100.

## Límites y ritmo

Las secciones `limits` y `pacing` gobiernan cuánto abre el adaptador de LinkedIn y a qué ritmo:

| Clave | Qué controla |
| --- | --- |
| `limits.max_searches` | Búsquedas resueltas (búsqueda × `geo_id`) que admite el fichero. |
| `limits.max_cards_per_search` | Tarjetas que se leen de cada búsqueda; el resto se ignora. |
| `limits.max_jobs_opened` | Ofertas que se abren en una ejecución. Al llegar al tope, el día deja de abrir y sigue con las ya abiertas. |
| `pacing.typing_ms_per_char` | Pausa aleatoria, en milisegundos, entre cada carácter escrito. |
| `pacing.between_actions_s` | Pausa aleatoria, en segundos, tras cada navegación y entre las acciones de la búsqueda. |
| `pacing.long_pause` | Pausa larga, de `seconds` segundos sorteados, cada `every_n_opens` ofertas abiertas. |

Mantén estos valores bajos: el proyecto automatiza LinkedIn a poco volumen y con ritmo humano a propósito (ver el aviso del [README](../README.md#5-chrome-and-the-linkedin-session)).
