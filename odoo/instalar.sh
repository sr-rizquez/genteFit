#!/usr/bin/env sh
# Instalador del intercambio GenteFit <-> Odoo (macOS / Linux). Hace lo mismo que: python3 instalar.py
cd "$(dirname "$0")" && exec python3 instalar.py "$@"
