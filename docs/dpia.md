<!-- setup-compliance sha256=e394239d3f20f30117d2def85750f043823d1ee84bf09ec46e2b8b50a08b4761 -->
# Evaluación de impacto en la protección de datos (DPIA)

Reglamento (UE) 2016/679, art. 35. Fecha: 2026-12-10.

## Datos del proyecto

- **Rol en el tratamiento:** responsable. La persona que configura y ejecuta el proyecto decide los fines y los medios.
- **Interesados:** la propia persona, cuyo perfil y criterios se tratan, y las personas de terceros cuyo nombre aparezca en el texto de las ofertas, como reclutadores o equipos de contratación. No se tratan datos de menores de 14 años.
- **Categorías especiales:** no.
- **Estado de la DPIA:** pendiente (este documento es la base para completarla; no la sustituye).

Fuente: docs/CONSTITUTION.md, sección «Datos personales».

> **Hueco:** la revisión jurídica de la DPIA no está hecha. La guía data-protection-guideline marca su checklist como «Revisión jurídica: pendiente».

## 1. Descripción del tratamiento y sus fines

El tratamiento lee ofertas de LinkedIn desde el Chrome de la persona, descarta según criterios, puntúa según su perfil con un modelo de Ollama local (o con Claude, en la API de Anthropic, si la persona lo activa) y guarda el histórico, una memoria semántica de ofertas aplicadas y rechazadas, las shortlists y los documentos adaptados en `data/` (incluido `data/tailored/`). La finalidad es ayudar a la persona a elegir ofertas en su búsqueda de empleo.

Fuente: docs/CONSTITUTION.md, «Goal», «Scope» y «Datos personales»; docs/USAGE.md y docs/COMMANDS.md.

> **Hueco:** no hay inventario de los campos personales concretos que guarda el histórico. Hace falta revisar `src/` para listarlos.

## 2. Necesidad y proporcionalidad

- **Base jurídica:** interés legítimo (RGPD 6.1.f), la búsqueda de empleo de la persona. El uso se declara personal (RGPD 2.2.c).
- **Minimización y finalidad:** los datos se usan solo para puntuar y ordenar ofertas. Sin inventario de campos, la minimización no está verificada.
- **Conservación:** `data/` se conserva un año. El borrado pasado ese plazo es manual, con `job-helper forget`; no hay borrado automático.
- **Destinatarios:** ninguno por defecto. Con `MODEL_PROVIDER=claude`, Anthropic recibe la oferta, los criterios y el perfil al puntuar y, con `tailor`, el recorte de la oferta y el contenido del CV maestro sin nombre ni cabecera de contacto. Conserva entradas y salidas hasta 30 días (hasta 2 años si un sistema automático las marca, con las excepciones de su política), sin entrenar con ellas salvo feedback o autorización expresa. La persona responsable acepta esa retención. El texto de las ofertas puede incluir datos de terceros (reclutadores o equipos de contratación), que también salen. El proyecto no tiene vía para pedir a Anthropic el borrado. Con LangSmith activo, LangSmith recibe el perfil, los criterios y el texto de las ofertas de cada ejecución, en su región EU. Es un encargado y sus garantías de transferencia no están verificadas. `tailor` apaga las trazas durante su ejecución.

Fuente: docs/CONSTITUTION.md, «Datos personales» y «Principles».

> **Hueco:** las garantías de transferencia de LangSmith no están verificadas. Hay que comprobarlas antes de activarlo.

> **Hueco:** las garantías de transferencia de Anthropic y su contrato de encargado (RGPD 28) no están verificados. Hay que comprobarlos antes de usar `claude`.

## 3. Riesgos para los derechos de los interesados

| Riesgo | Probabilidad | Gravedad | Ítem y artículo |
| --- | --- | --- | --- |
| Datos de terceros (reclutadores) en el texto de las ofertas, guardados sin finalidad escrita | Media | Baja | DP-01, RGPD 5 |
| Datos del perfil enviados a un encargado (LangSmith) si se activa sin revisar | Baja | Media | DP-10, RGPD 28 |
| Datos del perfil y del CV enviados a Anthropic y conservados fuera de la máquina | Media | Media | DP-10, RGPD 28 |
| Conservación de histórico y documentos adaptados más de lo necesario | Media | Media | DP-01, RGPD 5 |
| Acceso no autorizado a `data/` en el equipo de la persona | Baja | Alta | DP-11, RGPD 32 |
| Ranking de ofertas según el perfil que la persona no puede impugnar ni comprender | Baja | Baja | DP-08, RGPD 22 |
| Sin registro de accesos o incidentes sobre `data/` | Media | Media | DP-12, RGPD 33 |

Fuente: docs/CONSTITUTION.md, «Datos personales» y «Principles»; data-protection-guideline (checklist v0.1.0).

> **Hueco:** la probabilidad y la gravedad son estimaciones de la entrevista (2026-12-10), no un análisis cuantificado. La revisión jurídica está pendiente.

## 4. Medidas previstas

| Riesgo | Medida | Estado |
| --- | --- | --- |
| Datos de terceros | Solo se guarda lo necesario para puntuar; la nota cita el texto literal de la oferta | Declarada en docs/CONSTITUTION.md; no verificada en código |
| Encargado LangSmith | Apagado por defecto; `tailor` apaga las trazas | Declarada en docs/CONSTITUTION.md |
| Encargado Anthropic | Apagado por defecto; aviso antes de enviar; `tailor` no envía nombre ni cabecera de contacto | Implementada; garantías de transferencia sin verificar |
| Conservación | Plazo de un año con `job-helper forget` | Declarada; el borrado depende de la persona |
| Acceso a `data/` | `data/` y `.env` fuera de git | Declarada en docs/CONSTITUTION.md |
| Decisiones sobre la búsqueda | La decisión de postular la toma la persona | Declarada en docs/CONSTITUTION.md |
| Incidentes | Sin registro de accesos | Sin medida |

Fuente: docs/CONSTITUTION.md, «Principles» y «Datos personales»; entrevista (2026-12-10).

> **Hueco:** faltan medidas para registrar accesos o incidentes sobre `data/` (DP-12), y para cifrar `data/` en reposo.

## Registro local de trazas

- **Monitoreo local de trazas:** no declarado ni activo. `setup-compliance detect` no encuentra Langfuse ni otro registro local.
- **Dónde se guardan:** no aplica.
- **Retención documentada:** 30 días, valor por defecto de la skill, sin uso.
- **Ámbito y acceso:** no aplica.

Fuente: salida de `setup-compliance detect` (`traceMonitoring`, 2026-12-10).

> **Hueco:** no hay registro local de trazas. LangSmith (en la nube) figura en la sección 2, no en esta.

## Revisión

Revisar esta evaluación si cambia el tratamiento: si se activa LangSmith o Claude, si cambia la política de retención de Anthropic, si se añade un campo personal nuevo, si se comparte el proyecto con otras personas o si cambia el plazo de conservación. La revisión la hace la persona responsable.

Fuente: entrevista (2026-12-10).

## CV in the database (v2)

The API saves the CV in the table `resumes` of a local Postgres database. It is sent to nobody. The command-line tool still reads the CV from its file.

| Data | Fields | Why it is needed |
| --- | --- | --- |
| Identity and contact | Full name, and the contact fields the person writes: title, email, phone, location and links | The header of the CV and the cover letter |
| Career | Sections and skills, projects, and jobs with period, company, place and bullets | Scoring offers and preparing the tailored CV |
| Record | Name of the CV, version, and creation and edit dates | Telling CVs apart and not losing an edit |

- **Imported file:** it is read in memory or in a temporary file that is deleted at the end of the request. Only the fields the person reviews are saved.
- **Access:** any program of the local machine, because there is no login and Postgres does not ask for a password ([security.md](security.md)). The disk of the development machine is encrypted with FileVault (checked on 2026-12-29).
- **Backups:** none is automatic. The person can make one by hand ([COMMANDS.md](COMMANDS.md#api-and-database-v2)); it holds the whole CV, the search profiles and the offers, and has to be deleted by hand.
- **Edits:** the previous version of the CV is not kept.

- **Deletion:** the person deletes a whole CV from the web app or with `DELETE /resumes/{id}`, and the row is removed for good (DP-07; GDPR 17). A CV that a search profile uses is refused, so those profiles are changed or deleted first. Backups are not touched.
- **Restriction and objection:** there is no function for either; the person who runs the application can end the storage by deleting the CV (DP-07; GDPR 18 and 21).

> **Gap:** the one-year limit does not cover the database until delivery 7. Until then, the person deletes an old CV by hand.

## Search profiles in the database (v2)

The API saves search profiles in the table `search_profiles` of the same local database. A profile is sent to nobody. The legal basis is the one in section 2: legitimate interest, the person's job search (DP-02; GDPR 6). The command-line tool does not use these profiles.

| Field | Content | Why it is needed |
| --- | --- | --- |
| `name` | Name of the profile | Telling profiles apart |
| `resume_id` | The saved CV of the profile | Offers will be compared with it |
| `work_country` | Country the person works from. Optional | Saying which remote offers to drop: those that clearly say they do not hire there. With no country, `search_areas` alone decides. It never affects hybrid or on-site offers |
| `job_titles` | Job titles and their synonyms | Saying what to search |
| `filters` | Excluded title words, description words, technologies, seniority, companies, sectors and contract types; accepted languages; workplace; maximum age of an offer | Saying what to drop. The sector is not checked yet |
| `search_areas` | Worldwide, or regions and countries | Saying where to search |
| `looking_for` | Free text: what the person is looking for. It holds whatever the person writes | Saying what to search and what to drop |
| `id`, `version`, `created_at`, `updated_at` | Identifier, version, and creation and edit dates | Telling profiles apart and not losing an edit |

No other personal field is stored (DP-01; GDPR 5).

- **Defaults:** `work_country`, the filters and `looking_for` start empty, and `search_areas` starts as Europe (DP-09; GDPR 25).
- **Access:** the same as for the CV.
- **Logs and errors:** error messages, error details and the logs of the code carry no profile data. Postgres can write a rejected row in its own log ([security.md](security.md)). Tests and examples use fictional data (DP-11; GDPR 32, LOPDGDD 5).
- **Rights:** the person reads and exports a profile with `GET /search-profiles/{id}`, which returns it as JSON, and corrects it with `POST /search-profiles/{id}/revise` (DP-07; GDPR 15, 16 and 20).
- **Restriction and objection:** there is no function for either; today the application only stores and returns profiles, and the person who runs it can end that by deleting them from the web app or the API (DP-07; GDPR 18 and 21).
- **Deletion:** the person deletes a whole profile from the web app or with `DELETE /search-profiles/{id}`, and the row is removed for good (DP-07; GDPR 17). Backups are not touched.
- **Retention:** the one-year limit does not cover the database until delivery 7 (DP-01; GDPR 5).
- **Edits:** the previous version is not kept. Data is not blocked before deletion, because the use is personal (DP-13; LOPDGDD 32).
- **Accesses and incidents:** there is no record of either (DP-12; GDPR 33).

> **Gap:** `looking_for` is free text, so it can hold sensitive data if the person writes it, and the API gives no warning (DP-05; GDPR 9). Do not write health data or similar data there.

## Offers in the database (v2)

The same local database has the tables `offers`, `offer_sources` and `evaluations`. Offers are kept only to show them and to follow what the person decided about them. A search that the person starts from the API saves them, and records itself in the table `search_runs`. An offer left out by a rule is saved with that rule; a new one left out by its title is only counted. The legal basis is the one in section 2: legitimate interest, the person's job search (DP-02; GDPR 6).

| Table and fields | Content | Why it is needed |
| --- | --- | --- |
| `offers`: `title`, `company`, `description` | Title, company and full text of the offer | Showing what the offer is |
| `offers`: `duplicate_key` | Title and company in the form used to compare them | Finding the same offer again |
| `offers`: `worldwide`, `regions`, `countries`, `workplace` | Where the job can be done, and how | Showing and filtering by place |
| `offers`: `salary_min`, `salary_max`, `salary_currency`, `salary_period`, `seniority`, `contract_type` | Conditions of the job | Showing what is offered |
| `offers`: `posted_on`, `closes_on`, `added_at` | Publication, closing and saved dates | Knowing how old an offer is, and ordering the list |
| `offers`: `status`, `status_changed_at` | What the person decided or what happened, and when | Following each application |
| `offer_sources` | Source name, id there, link to the page, application link and, per link, places, text and closing date | Going back to the offer, not saving it twice, and choosing and judging the copy for each profile |
| `evaluations` | For one profile: whether the offer passed its filters, the rule that left it out and the notices | Listing the offers of each profile |
| `search_runs` | Profile and its version, status, start and end times, counters and, per source, its state, failure reason, numbers of countries, codes of the finished countries and steps, times (start of the reading, end and wait), numbers of unknown places and skipped entries, and whether offers were left unread | Showing progress and result, going on with a search, and not asking the sources again too soon |

Contact details are not stored as fields of their own (DP-01; GDPR 5). `search_runs` holds no title, search term, company or other text of an offer or profile (DP-01, DP-09; GDPR 5, 25).

- **Web app:** the Jobs page shows the offers, with the names in their text, and what the person decided, and marks them. It stores nothing new: copies stay in the memory of the browser tab, the address holds only ids and codes, and the title of the browser tab is fixed (DP-01, DP-09, DP-11; GDPR 5, 25, 32). The text is shown as text. A link to a source opens in a new tab without a referrer, and that site then sees the visit of this machine, as in any web request.
- **Grouping:** the saved texts of offers of one company are compared in memory to show them as one row, and to save a new ad as `dismissed` when the person had dismissed the others. The comparison stores and sends nothing new.
- **Links:** the API returns the text of one link only (the first for the profile asked for, or the one first saved). The details of a link are deleted with its offer.

- **Third parties:** the text of an offer can name people such as recruiters. The application gives them no notice; the person responsible declared the use personal (DP-06; GDPR 14).
- **Defaults:** a new offer starts as `new`, or as `dismissed` if it is another ad of a job the person had dismissed, and a detail the source did not give starts empty (DP-09; GDPR 25).
- **Access:** the same as for the CV.
- **Recipients:** offers are stored only in the local database and are sent to nobody.
- **Logs and errors:** error messages, error details and the logs of the code repeat no value of an offer. Postgres can write a rejected row in its own log ([security.md](security.md)). Tests use fictional offers (DP-11; GDPR 32, LOPDGDD 5).
- **Rights:** the person reads and exports an offer with `GET /offers/{id}`, which returns it as JSON (GDPR 15 and 20), changes its status with `POST /offers/{id}/mark`, reads a search with `GET /searches/{id}`, and deletes a search profile and with it its evaluations and searches. There is no function to delete or correct one offer, or to restrict or object (DP-07; GDPR 16, 17, 18 and 21). No route returns the text of every link of an offer.
- **Blocking:** the evaluations of a deleted profile are not blocked first, because the use is personal (DP-13; LOPDGDD 32).
- **Retention:** one year, as for all data; see the gap below (DP-01; GDPR 5).
- **Accesses:** they are not recorded (DP-12; GDPR 33).

> **Gap:** the one-year limit does not cover these tables until delivery 7, and no function deletes a saved offer. A search is deleted only with its profile.

## Job sources (v2)

A search that the person starts from the API reads offers from Himalayas and Jobicy and [saves them](#offers-in-the-database-v2). No search runs on a schedule, and the web app cannot start one yet. The legal basis is the one in section 2: legitimate interest, the person's job search (DP-02; GDPR 6).

| Recipient | What it receives | Why |
| --- | --- | --- |
| Himalayas | Job titles and synonyms, country codes, and page numbers | Finding offers |
| Jobicy | Job titles and synonyms, country and region names, page size and its own page cursor | Finding offers |

- **Not sent:** the CV, names, the profile name, the work country and "what I am looking for" (DP-01, DP-10; GDPR 5, 28). Each service also sees the address of the machine, as in any web request. Requests use HTTPS.
- **Kept from an answer:** title, company, places, plain text, salary, level, contract, posting and closing dates, source, id there, page link and application link. Places, text and closing date are also kept for each link. No contact detail is taken out of the text as separate data (DP-09; GDPR 25). The text can name third parties, as in [Offers in the database](#offers-in-the-database-v2).
- **Logs and errors:** they repeat no title, search term or offer (DP-11; GDPR 32, LOPDGDD 5).
- **Combining sources:** a search puts together and saves offers from two sources, so this has to be weighed when the assessment is decided (DP-14; GDPR 35). The DPIA is still pending.

> **Gap:** where the two services process the requests, how long they keep them and their transfer safeguards are not verified.

> **Gap:** job titles and synonyms are free text and are sent as written (only Jobicy's commas and quotes are removed, and very long terms cut). Do not write personal data in them.

## Review for v2

This assessment describes the current tool. The changes below come with v2 ([ROADMAP.md](ROADMAP.md)), and each one has to be assessed here **before** its delivery is used with real data.

| Delivery | What changes | What to assess |
| --- | --- | --- |
| 1a | Search profiles move to a local Postgres database | Assessed: see [Search profiles in the database](#search-profiles-in-the-database-v2) |
| 2 | Offers are saved in the local database, and job sources are searched | See [Offers in the database](#offers-in-the-database-v2) and [Job sources](#job-sources-v2). A search runs from the API and saves its results; the combination of sources is still to be weighed. The web app shows and marks the offers, and cannot start a search yet |
| 3 | Claude becomes the default, and scoring sends the CV without name or contact details | Whether each field sent is needed, Anthropic's processor contract and transfer safeguards |
| 4 | JSearch and Adzuna receive job titles and countries | That no personal data is included, and their terms |
| 7 | Semantic memory is removed; deletion after a year moves to Settings | That deletion covers every table and generated document |
| 8 | The app and the database are hosted (Neon, Render and Vercel) | Processors, region of the data, login, encryption and incident records |

> **Gap:** the local trace check above is out of date. On 2026-12-29 the development machine has a local Phoenix store (`.phoenix/data`) for the coding agents' sessions. Its content and retention have not been reviewed.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
