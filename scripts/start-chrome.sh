#!/usr/bin/env bash
# Abre el Google Chrome instalado del usuario con depuración remota (CDP)
# y un perfil dedicado, distinto del perfil por defecto de Chrome.
# Nunca usa el Chromium de Playwright ni inicia sesión de forma automática:
# el inicio de sesión en LinkedIn se hace a mano en la ventana que se abre.
#
# Variables de entorno:
#   CHROME_BIN          Ruta del ejecutable de Chrome.
#                       Por defecto: /Applications/Google Chrome.app/Contents/MacOS/Google Chrome
#   CHROME_PROFILE_DIR  Directorio del perfil dedicado.
#                       Por defecto: $HOME/.job-helper/chrome-profile (fuera del repositorio)
set -euo pipefail

readonly CDP_PORT=9222
readonly DEFAULT_CHROME_BIN="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

chrome_bin="${CHROME_BIN:-$DEFAULT_CHROME_BIN}"
profile_dir="${CHROME_PROFILE_DIR:-$HOME/.job-helper/chrome-profile}"

if [[ ! -f "$chrome_bin" || ! -x "$chrome_bin" ]]; then
  echo "error: no se encontró el ejecutable de Chrome en: $chrome_bin" >&2
  echo "Instala Google Chrome o indica su ruta con CHROME_BIN." >&2
  exit 1
fi

mkdir -p "$profile_dir"

exec "$chrome_bin" \
  --remote-debugging-port="$CDP_PORT" \
  --user-data-dir="$profile_dir"
