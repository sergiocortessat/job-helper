<!-- setup-compliance sha256=230fc58540187e5e9518e6793eb74311e102938cb28f2f029e8efa94efb0430e -->
# Clasificación según el AI Act

Reglamento (UE) 2024/1689, CELEX 32024R1689. Fecha: 2026-12-10.

## Sistema evaluado

- **Descripción:** job-helper ordena y puntúa ofertas de LinkedIn según el perfil de la persona que lo usa, con un modelo de Ollama que corre en su máquina o, si la persona lo activa, con Claude, un modelo de Anthropic en la nube. Además genera textos adaptados (CV y carta, con `tailor`) que la persona revisa antes de enviarlos. No decide si la persona postula ni habla con reclutadores en su nombre.
- **Rol de la persona responsable:** responsable del despliegue, y también quien usa el sistema para su propia búsqueda de empleo. El modelo lo proporciona un tercero (Ollama o Anthropic); no hay entrenamiento propio.

Fuente: docs/CONSTITUTION.md («Goal» y «Scope»); pyproject.toml (dependencias `ollama` y `anthropic`); entrevista (2026-12-10).

> **Hueco:** si el proyecto llegara a ofrecerse a terceros, o a un empleador, el rol y la clasificación cambian y hay que volver a clasificar.

## Categoría propuesta

- **Categoría:** riesgo mínimo.
- **Motivo:** ningún paso de la guía encaja. No hay práctica prohibida, no es componente de seguridad de un producto del anexo I, y el uso no es ninguno de los casos de uso de empleo del anexo III: el sistema valora ofertas para la persona que lo usa, no selecciona candidatos para un empleador.
- **Artículos y anexos:** art. 5 (sin aplicación), art. 6.1 y anexo I (sin aplicación), art. 6.2 y anexo III, punto 4 (sin encaje, por la razón indicada), art. 50 (ver el hueco siguiente).

Fuente: entrevista (2026-12-10), con las respuestas recomendadas a las preguntas 1 a 5.

> **Hueco:** el art. 50.2 pide marcar el contenido sintético de texto generado. El texto de `tailor` es un borrador que la persona revisa y envía; si eso se considera asistencia para la edición estándar, no aplica. Decide la persona responsable y confirma la categoría.

## Recorrido de la clasificación

| Paso | Pregunta | Respuesta | Artículo |
| --- | --- | --- | --- |
| 1 | Prácticas prohibidas | No aplica. No hay puntuación ciudadana, perfilado para predecir delitos, ni reconocimiento de emociones o biométrico. | art. 5 |
| 2 | Producto del anexo I | No aplica. No es componente de seguridad de ningún producto. | art. 6.1, anexo I |
| 3 | Ámbito del anexo III | No aplica. Valora ofertas para la persona que usa el sistema; no selecciona personas para un empleador. | art. 6.2, anexo III, punto 4 |
| 4 | Excepciones | No aplica, porque el paso 3 no dio alto riesgo. | art. 6.3 y 6.4 |
| 5 | Transparencia | Se evalúa; ver el hueco de la categoría propuesta sobre el art. 50.2 para el texto de `tailor`. | art. 50 |

Fuente: entrevista (2026-12-10), respuestas 1 a 5; docs/CONSTITUTION.md, «Scope».

## Obligaciones asociadas

Con riesgo mínimo, el Reglamento no fija obligaciones específicas para este sistema, salvo la alfabetización en IA y los códigos de conducta voluntarios. El hueco sobre el art. 50.2 queda abierto hasta que la persona responsable lo resuelva.

Fuente: Reglamento (UE) 2024/1689, art. 4, art. 50 y anexo III.

## Siguiente revisión

Volver a clasificar si cambia alguno de estos puntos: el sistema empieza a seleccionar o evaluar candidatos para un empleador; se ofrece a terceros; se entrena o ajusta un modelo propio; o el sistema pasa a tomar decisiones sobre personas sin revisión humana.

Fuente: entrevista (2026-12-10).

## Review for v2

The proposed category does not change with this plan: v2 still scores offers for the person who uses it and does not evaluate candidates for an employer. Two points have to be checked again:

- **Delivery 3:** Claude becomes the default model, so the description of the system above has to be updated.
- **Delivery 8:** the app is hosted for the same single person. Offering it to anyone else changes the role and requires a new classification.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
