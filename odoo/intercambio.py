"""Menú del intercambio de datos entre GenteFit y Odoo (Producto 4).

Es la interfaz para el usuario: permite ver los lotes que ha exportado la app, elegir cuál se
carga en Odoo, traer los clientes de Odoo a la app y consultar o cambiar los parámetros de
conexión (URL, base de datos, usuario y clave API), que se guardan en odoo/.env.

Uso:
    python intercambio.py
"""
import getpass
import os
import sys
import xmlrpc.client

from app_a_odoo import CARPETA_SALIDA, importar, listar_lotes
from conexion_odoo import VARIABLES, ErrorOdoo, Odoo, cargar_configuracion, guardar_env, leer_env
from odoo_a_app import FICHERO_POR_DEFECTO, traer_clientes

ETIQUETAS = {
    "ODOO_URL": "URL de Odoo",
    "ODOO_DB": "Base de datos",
    "ODOO_USER": "Usuario",
    "ODOO_KEY": "Clave API",
}


def conectar():
    """Conecta con Odoo o explica por qué no se puede. Devuelve None si falla."""
    try:
        odoo = Odoo()
    except ErrorOdoo as ex:
        print(f"\n  No se puede conectar: {ex}")
        return None
    print(f"\n  Conectado a Odoo {odoo.version} · base de datos '{odoo.db}' · usuario {odoo.usuario}")
    return odoo


def mostrar_lotes():
    lotes = listar_lotes()
    if not lotes:
        print(f"\n  No hay ficheros en {CARPETA_SALIDA}. Genera antes un lote en la web: "
              "Intercambio Odoo › Generar lote.")
        return []
    print(f"\n  {'Nº':>3}  {'Lote':<20} {'Tipo':<12} {'Exportado':<20} {'Reg.':>4}  Fichero")
    for n, l in enumerate(lotes, start=1):
        if l["error"]:
            print(f"  {n:>3}  {'-':<20} {'ERROR':<12} {'':<20} {'':>4}  {l['ruta'].name}: {l['error']}")
        else:
            print(f"  {n:>3}  {l['lote']:<20} {l['tipo']:<12} {l['exportado']:<20} {l['total']:>4}  {l['ruta'].name}")
    return lotes


def enviar_lote():
    lotes = mostrar_lotes()
    if not lotes:
        return
    eleccion = input("\n  Número del lote que quieres cargar en Odoo (Intro = cancelar): ").strip()
    if not eleccion:
        return
    if not eleccion.isdigit() or not 1 <= int(eleccion) <= len(lotes):
        print("  Ese número no está en la lista.")
        return
    lote = lotes[int(eleccion) - 1]
    if lote["error"]:
        print(f"  Ese fichero no se puede cargar: {lote['error']}")
        return
    print(f"  Vas a cargar {lote['total']} {lote['tipo']} del lote {lote['lote']} en Odoo.")
    if input("  ¿Continuar? (s/n): ").strip().lower() != "s":
        return
    odoo = conectar()
    if odoo:
        importar(odoo, lote["ruta"])


def traer():
    odoo = conectar()
    if odoo:
        traer_clientes(odoo, FICHERO_POR_DEFECTO)


def parametros():
    actuales = leer_env()
    print("\n  Parámetros de conexión (Intro = dejar el valor actual):")
    nuevos = {}
    for clave in VARIABLES:
        valor = actuales.get(clave, "")
        if clave == "ODOO_KEY":
            visible = (valor[:4] + "…") if valor else "(sin clave)"
            nuevo = getpass.getpass(f"  {ETIQUETAS[clave]} [{visible}]: ").strip()
        else:
            nuevo = input(f"  {ETIQUETAS[clave]} [{valor}]: ").strip()
        nuevos[clave] = nuevo or valor
    guardar_env(nuevos)
    # Los nuevos valores sustituyen a los de la sesión
    for clave, valor in nuevos.items():
        os.environ[clave] = valor
    print("  Guardado en odoo/.env. Probando la conexión...")
    conectar()


OPCIONES = {
    "1": ("Ver los lotes exportados por la app", mostrar_lotes),
    "2": ("Cargar un lote en Odoo", enviar_lote),
    "3": ("Traer los clientes de Odoo a la app", traer),
    "4": ("Ver o cambiar los parámetros de conexión", parametros),
    "5": ("Probar la conexión con Odoo", conectar),
}


def main():
    cargar_configuracion()
    while True:
        print("\n  ==== GenteFit · Intercambio con Odoo ====")
        for clave, (texto, _) in OPCIONES.items():
            print(f"  {clave}. {texto}")
        print("  0. Salir")
        opcion = input("  Elige una opción: ").strip()
        if opcion == "0":
            return 0
        if opcion not in OPCIONES:
            print("  Opción no válida.")
            continue
        try:
            OPCIONES[opcion][1]()
        except xmlrpc.client.Fault as ex:
            print(f"  Odoo ha devuelto un error: {ex.faultString.strip().splitlines()[-1]}")
        except (ConnectionError, OSError) as ex:
            print(f"  Se ha perdido la conexión con Odoo: {ex}")
        except SystemExit as ex:  # p. ej. no se puede escribir el fichero de vuelta
            print(f"  {ex}")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        print()
        sys.exit(0)
