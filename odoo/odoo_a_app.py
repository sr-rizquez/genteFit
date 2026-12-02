"""Odoo -> app GenteFit.

Lee los contactos de Odoo (res.partner) que son clientes de GenteFit y genera un XML con
EXACTAMENTE el mismo formato que xml/entrada/clientes.xml. Así la app .NET lo importa con
su importador de siempre (opción 6 de GenteFit.Demo), que ya valida cada campo y descarta
los clientes con errores o con un DNI que ya existe.

Uso:
    python odoo_a_app.py                       # genera ../xml/entrada/clientes_odoo.xml
    python odoo_a_app.py ruta/de/salida.xml

Qué contactos se exportan: personas (no empresas), activas y con Referencia interna (ref),
porque la ref es el DNI. Los contactos sin ref se listan como avisos para completarlos en Odoo.

Mapeo de campos (Odoo -> app):
    ref    -> @dni
    name   -> apellidos y nombre ("Apellidos, Nombre"; si no hay coma, se parte por el primer espacio)
    email  -> email
    phone  -> telefono (si lo tiene)
"""
import os
import sys
import tempfile
import xml.etree.ElementTree as ET  # para ESCRIBIR XML basta la librería estándar
from datetime import datetime
from pathlib import Path

from conexion_odoo import conectar_o_salir

RAIZ_REPO = Path(__file__).resolve().parent.parent
FICHERO_POR_DEFECTO = RAIZ_REPO / "xml" / "entrada" / "clientes_odoo.xml"


def separar_nombre(nombre_odoo):
    """'Apellidos, Nombre' -> (nombre, apellidos, aviso). Si no hay coma, parte por el primer espacio."""
    if "," in nombre_odoo:
        apellidos, nombre = (p.strip() for p in nombre_odoo.split(",", 1))
        return nombre, apellidos, None
    partes = nombre_odoo.split(None, 1)
    if len(partes) == 1:
        return partes[0], "", "no tiene apellidos"
    return partes[0], partes[1], "sin coma: se ha supuesto que la primera palabra es el nombre"


def construir_xml(contactos):
    raiz = ET.Element("clientes", {
        "exportado": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "origen": "odoo",
    })
    avisos = []
    # Odoo no obliga a que la Referencia sea única: si dos contactos tienen el mismo DNI,
    # no se exporta ninguno de los dos y se avisa, porque la app no sabría cuál es el bueno.
    por_dni = {}
    for c in contactos:
        por_dni.setdefault(c["ref"].strip().upper(), []).append(c["name"])
    repetidos = {dni: nombres for dni, nombres in por_dni.items() if len(nombres) > 1}
    for dni, nombres in repetidos.items():
        avisos.append(f"DNI {dni} repetido en Odoo ({' / '.join(nombres)}): no se exporta. Corrígelo en Odoo.")

    for c in contactos:
        if c["ref"].strip().upper() in repetidos:
            continue
        nombre, apellidos, aviso = separar_nombre(c["name"])
        if aviso:
            avisos.append(f"{c['name']} ({c['ref']}): {aviso}")
        cli = ET.SubElement(raiz, "cliente", {"dni": c["ref"].strip().upper()})
        ET.SubElement(cli, "nombre").text = nombre
        ET.SubElement(cli, "apellidos").text = apellidos
        ET.SubElement(cli, "email").text = c["email"] or ""
        if c["phone"]:
            ET.SubElement(cli, "telefono").text = c["phone"]
    raiz.set("total", str(len(raiz)))
    ET.indent(raiz, space="  ")
    return ET.ElementTree(raiz), avisos


def guardar(arbol, ruta):
    """Escribe en un temporal y luego lo renombra: así nunca queda un XML a medias."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fd, temporal = tempfile.mkstemp(dir=ruta.parent, suffix=".tmp")
    os.close(fd)
    try:
        arbol.write(temporal, encoding="utf-8", xml_declaration=True)
        os.replace(temporal, ruta)
    except OSError as ex:
        Path(temporal).unlink(missing_ok=True)
        sys.exit(f"ERROR: no se puede escribir {ruta}: {ex}")


def traer_clientes(odoo, salida=FICHERO_POR_DEFECTO):
    """Genera el XML de clientes de Odoo para la app. Devuelve el número de clientes exportados."""
    # Personas (no empresas) que no son usuarios de Odoo (así quedan fuera el admin, OdooBot...)
    personas = [("is_company", "=", False), ("type", "=", "contact"), ("user_ids", "=", False)]
    contactos = odoo.ejecutar("res.partner", "search_read", personas + [("ref", "!=", False)],
                              fields=["name", "ref", "email", "phone"], order="name")
    # Sin DNI y con email: parecen clientes a medio dar de alta. (Los que no tienen email suelen ser
    # contactos internos de Odoo, como el "Simplified Invoice Partner" de la localización española.)
    sin_ref = odoo.ejecutar("res.partner", "search_read",
                            personas + [("ref", "=", False), ("email", "!=", False)], fields=["name"])

    arbol, avisos = construir_xml(contactos)
    guardar(arbol, salida)

    print(f"Exportados {len(arbol.getroot())} clientes a {salida}")
    for a in avisos:
        print(f"  Aviso. {a}")
    for p in sin_ref:
        print(f"  Sin exportar. {p['name']}: no tiene DNI en 'Referencia interna'.")
    print("Ahora impórtalo en la app: GenteFit.Demo, opción 6, fichero", salida.name)
    return len(arbol.getroot())


def main():
    salida = Path(sys.argv[1]) if len(sys.argv) > 1 else FICHERO_POR_DEFECTO
    traer_clientes(conectar_o_salir(), salida)


if __name__ == "__main__":
    main()
