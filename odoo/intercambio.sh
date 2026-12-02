#!/usr/bin/env sh
# Abre el menú del intercambio con el Python del entorno virtual que crea el instalador.
cd "$(dirname "$0")" && exec ../.venv/bin/python intercambio.py "$@"
