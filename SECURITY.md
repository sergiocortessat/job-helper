# Seguridad

## Reportar una vulnerabilidad

Escribe a sergiocortessat@gmail.com con la versión (commit de la que partes) y los pasos para reproducir el problema. No abras una issue pública que exponga detalles de la vulnerabilidad. Plazo orientativo de respuesta: una semana.

## Alcance

Este documento cubre el código de la rama por defecto (`main`) y las dependencias fijadas en `backend/uv.lock`. job-helper es una herramienta local: corre en la máquina de la persona con sus datos (sesión de LinkedIn en Chrome, `data/` y `config/`), sin despliegue ni servicio expuesto. Las vulnerabilidades que expongan esos datos locales también entran en el alcance.
