"""Puente entre la web de GenteFit y la configuración del intercambio con Odoo.

La pantalla «Parámetros de conexión» de la web no habla con Odoo por su cuenta: lanza este
script con una orden y lee lo que devuelve, una sola línea JSON. Así la conexión, el fichero
odoo/.env y los errores siguen en un único sitio (conexion_odoo.py), el mismo que usan el
menú de consola (intercambio.py) y los scripts app_a_odoo.py y odoo_a_app.py.

Órdenes:
    python puente_web.py probar               # prueba la conexión con Odoo
    python puente_web.py parametros           # configuración actual (sin la clave API)
    python puente_web.py guardar-parametros   # lee un JSON por la entrada estándar y lo guarda en .env

Respuesta: {"ok": true, ...datos...} o {"ok": false, "error": "motivo en lenguaje claro"}.

Idea y estructura adaptadas del puente que Argos hizo para su versión de la web.
"""
import json
import os
import sys
import xmlrpc.client

import conexion_odoo
from conexion_odoo import VARIABLES, ErrorOdoo, Odoo, guardar_env, leer_env


def _fichero():
    # Se lee en cada llamada (y no al importar) para que las pruebas puedan usar un .env temporal
    return conexion_odoo.FICHERO_ENV


def _conectar():
    odoo = Odoo()
    return {"version": odoo.version, "db": odoo.db, "usuario": odoo.usuario, "url": odoo.url}


def probar(_entrada):
    return {"conexion": _conectar()}


def parametros(_entrada):
    """Lo que hay configurado: variables de entorno primero y, si no, odoo/.env (igual que conexion_odoo).
    La clave API no sale nunca de aquí: solo se dice si hay una guardada."""
    fichero = leer_env(_fichero())
    valores = {k: os.environ.get(k) or fichero.get(k, "") for k in VARIABLES}
    clave = valores.pop("ODOO_KEY")
    valores["clave_configurada"] = bool(clave)
    return valores


def guardar_parametros(entrada):
    """Guarda URL, base de datos, usuario y clave en odoo/.env y prueba la conexión con los valores nuevos.
    Un campo vacío mantiene el valor que había (así no hace falta volver a escribir la clave)."""
    nuevos = json.loads(entrada or "{}")
    if not isinstance(nuevos, dict):
        raise ValueError("Los parámetros tienen que llegar como un objeto JSON.")
    actuales = leer_env(_fichero())
    valores = {}
    for clave in VARIABLES:
        valor = str(nuevos.get(clave) or "").strip()
        if "\n" in valor or "\r" in valor:
            raise ValueError("Los parámetros no pueden tener saltos de línea.")
        valores[clave] = valor or actuales.get(clave, "")
    guardar_env(valores, _fichero())
    os.environ.update(valores)  # para que la prueba de conexión use ya los valores nuevos
    try:
        return {"guardado": True, "conexion": _conectar()}
    except ErrorOdoo as ex:
        # Se ha guardado igualmente: el error es de conexión, no de los datos
        return {"guardado": True, "conexion": None, "aviso": str(ex)}


ORDENES = {"probar": probar, "parametros": parametros, "guardar-parametros": guardar_parametros}


def ejecutar(orden, entrada=""):
    if orden not in ORDENES:
        return {"ok": False, "error": f"Orden no válida. Usa una de: {', '.join(ORDENES)}."}
    try:
        return {"ok": True, **ORDENES[orden](entrada)}
    except (ErrorOdoo, ValueError) as ex:
        return {"ok": False, "error": str(ex)}
    except xmlrpc.client.Fault as ex:
        return {"ok": False, "error": f"Odoo ha devuelto un error: {ex.faultString.strip().splitlines()[-1]}"}
    except OSError as ex:
        return {"ok": False, "error": f"No se ha podido completar la operación: {ex}"}


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # acentos bien también en Windows
    orden = sys.argv[1] if len(sys.argv) > 1 else ""
    # La clave llega por la entrada estándar, nunca como argumento (se vería en la lista de procesos)
    entrada = sys.stdin.read() if orden == "guardar-parametros" else ""
    print(json.dumps(ejecutar(orden, entrada), ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
