"""App GenteFit -> Odoo.

Lee los XML que exporta la app .NET (GenteFit.Demo, opciones 5 y 8) y los pasa a Odoo:
  - <clientes>     -> contactos (res.partner), app Contactos
  - <actividades>  -> productos de tipo servicio (product.template), app Ventas

Uso:
    python app_a_odoo.py                      # el último clientes_*.xml y el último actividades_*.xml de xml/salida
    python app_a_odoo.py fichero.xml [...]     # uno o varios ficheros concretos
    python app_a_odoo.py --lote CLI-20261202-185058   # el fichero de un lote concreto
    python intercambio.py                      # lo mismo, desde un menú

Mapeo de clientes (app -> res.partner):
    @dni                -> ref    (Referencia; es la clave para saber si ya existe)
    apellidos + nombre  -> name   ("Apellidos, Nombre", para poder separarlos a la vuelta)
    email / telefono    -> email / phone
    activo              -> active (false = contacto archivado)

Mapeo de actividades (app -> product.template):
    @codigo             -> default_code (Referencia interna; clave del intercambio)
    nombre              -> name
    tipo, intensidad, duracionMinutos, descripcion -> description_sale (texto de venta)
    activa              -> active
    (siempre type=service, se puede vender y no se compra)
    (precio 0: las clases entran en la cuota del socio; sin él, Odoo pone 1,00 por defecto)
"""
import sys
import xmlrpc.client
from pathlib import Path

from defusedxml import ElementTree  # como ElementTree, pero bloquea XXE y "billion laughs"
from defusedxml.common import DefusedXmlException

from conexion_odoo import conectar_o_salir

RAIZ_REPO = Path(__file__).resolve().parent.parent
CARPETA_SALIDA = RAIZ_REPO / "xml" / "salida"


def texto(elemento, etiqueta):
    """Texto de un hijo, sin espacios sobrantes, o None si no está o está vacío."""
    hijo = elemento.find(etiqueta)
    if hijo is None or hijo.text is None or not hijo.text.strip():
        return None
    return hijo.text.strip()


def es_verdadero(valor, por_defecto=True):
    return por_defecto if valor is None else valor.lower() != "false"


def ultimo(patron):
    """El fichero más reciente de xml/salida que cumple el patrón (los nombres llevan fecha y hora)."""
    ficheros = sorted(CARPETA_SALIDA.glob(patron))
    return ficheros[-1] if ficheros else None


def listar_lotes(carpeta=CARPETA_SALIDA):
    """Ficheros exportados por la app, del más reciente al más antiguo, con los datos de su raíz.

    Devuelve dicts con: ruta, tipo (clientes/actividades), lote, exportado, total y error
    (None si el fichero se puede leer).
    """
    lotes = []
    for ruta in sorted(carpeta.glob("*.xml"), reverse=True):
        dato = {"ruta": ruta, "tipo": "?", "lote": "-", "exportado": "-", "total": "-", "error": None}
        try:
            raiz = leer_xml(ruta)
            dato.update(tipo=raiz.tag, lote=raiz.get("lote", "-"),
                        exportado=raiz.get("exportado", "-").replace("T", " "),
                        total=raiz.get("total", str(len(raiz))))
        except ValueError as ex:
            dato["error"] = str(ex)
        lotes.append(dato)
    return lotes


def fichero_de_lote(codigo, carpeta=CARPETA_SALIDA):
    """Ruta del fichero de un lote (por su código, p. ej. CLI-20261202-185058) o None."""
    codigo = codigo.strip().upper()
    for dato in listar_lotes(carpeta):
        if dato["lote"].upper() == codigo:
            return dato["ruta"]
    return None


def leer_xml(ruta):
    """Devuelve la raíz del XML. Si el fichero no se puede usar, lanza ValueError con el motivo."""
    try:
        return ElementTree.parse(ruta).getroot()
    except FileNotFoundError:
        raise ValueError(f"no existe el fichero {ruta}")
    except ElementTree.ParseError as ex:
        raise ValueError(f"el XML está mal formado ({ex}); no se importa nada")
    except DefusedXmlException as ex:
        raise ValueError(f"el XML contiene construcciones peligrosas (DTD/entidades) y se rechaza: {ex}")


# ---------- Conversión de cada registro a los valores de Odoo ----------

def cliente_a_partner(cli):
    dni = (cli.get("dni") or "").strip().upper()
    nombre, apellidos, email = texto(cli, "nombre"), texto(cli, "apellidos"), texto(cli, "email")
    faltan = [c for c, v in (("dni", dni), ("nombre", nombre), ("apellidos", apellidos), ("email", email)) if not v]
    if faltan:
        raise ValueError(f"faltan campos obligatorios: {', '.join(faltan)}")
    return dni, {
        "ref": dni,
        "name": f"{apellidos}, {nombre}",
        "email": email,
        "phone": texto(cli, "telefono") or False,  # False borra el teléfono en Odoo si ya no lo tiene
        "is_company": False,
        "active": es_verdadero(texto(cli, "activo")),
    }


def actividad_a_producto(act):
    codigo = (act.get("codigo") or "").strip().upper()
    nombre = texto(act, "nombre")
    faltan = [c for c, v in (("codigo", codigo), ("nombre", nombre)) if not v]
    if faltan:
        raise ValueError(f"faltan campos obligatorios: {', '.join(faltan)}")
    detalles = [f"{e}: {texto(act, e)}" for e in ("tipo", "intensidad", "duracionMinutos") if texto(act, e)]
    descripcion = " · ".join(detalles)
    if texto(act, "descripcion"):
        descripcion += f"\n{texto(act, 'descripcion')}"
    return codigo, {
        "default_code": codigo,
        "name": nombre,
        "type": "service",
        "sale_ok": True,
        "purchase_ok": False,
        "list_price": 0.0,
        "description_sale": descripcion or False,
        "active": es_verdadero(texto(act, "activa")),
    }


# Para cada raíz de XML: (etiqueta de registro, modelo de Odoo, campo clave, conversor, nombre en plural)
TIPOS = {
    "clientes": ("cliente", "res.partner", "ref", cliente_a_partner, "clientes"),
    "actividades": ("actividad", "product.template", "default_code", actividad_a_producto, "actividades"),
}


def importar(odoo, ruta):
    """Importa un fichero. Devuelve el número de registros descartados (o 1 si no se pudo leer)."""
    print(f"\n== {ruta}")
    try:
        raiz = leer_xml(ruta)
    except ValueError as ex:
        print(f"ERROR: {ex}")
        return 1
    if raiz.tag not in TIPOS:
        print(f"ERROR: la raíz es <{raiz.tag}> y debería ser <clientes> o <actividades>.")
        return 1

    etiqueta, modelo, campo_clave, convertir, plural = TIPOS[raiz.tag]
    if not odoo.ejecutar("ir.model", "search_count", [("model", "=", modelo)]):
        print(f"ERROR: Odoo no tiene el modelo {modelo}. Instala la app "
              f"{'Contactos' if modelo == 'res.partner' else 'Ventas'}.")
        return 1

    registros = raiz.findall(etiqueta)
    lote = raiz.get("lote")
    print(f"Leyendo {len(registros)} {plural}" + (f" del lote {lote}" if lote else ""))

    creados = actualizados = 0
    descartados, vistos = [], set()
    for posicion, registro in enumerate(registros, start=1):
        try:
            clave, valores = convertir(registro)
            if clave in vistos:
                raise ValueError(f"{campo_clave} {clave} está repetido en el fichero")
            vistos.add(clave)

            # Upsert: si ya existe (aunque esté archivado, por eso active_test=False) se actualiza; si no, se crea.
            ids = odoo.ejecutar(modelo, "search", [(campo_clave, "=", clave)],
                                limit=1, context={"active_test": False})
            if ids:
                odoo.ejecutar(modelo, "write", ids, valores)
                actualizados += 1
            else:
                odoo.ejecutar(modelo, "create", valores)
                creados += 1
        except ValueError as ex:
            descartados.append(f"{etiqueta.capitalize()} {posicion}: {ex}")
        except xmlrpc.client.Fault as ex:
            # Error de Odoo con este registro (validación, permisos...): se descarta solo este
            descartados.append(f"{etiqueta.capitalize()} {posicion}: Odoo lo ha rechazado: "
                               f"{ex.faultString.strip().splitlines()[-1]}")

    print(f"Hecho: {creados} creados, {actualizados} actualizados, {len(descartados)} descartados.")
    for d in descartados:
        print(f"  Descartado. {d}")
    return len(descartados)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--lote":
        ruta = fichero_de_lote(sys.argv[2])
        if not ruta:
            sys.exit(f"ERROR: no hay ningún fichero del lote {sys.argv[2]} en {CARPETA_SALIDA}.")
        ficheros = [ruta]
    elif len(sys.argv) > 1:
        ficheros = [Path(a) for a in sys.argv[1:]]
    else:
        ficheros = [f for f in (ultimo("clientes_*.xml") or ultimo("clientes.xml"),
                                ultimo("actividades_*.xml")) if f]
        if not ficheros:
            sys.exit(f"ERROR: no hay ficheros en {CARPETA_SALIDA}. Exporta antes desde la app "
                     "(GenteFit.Demo, opciones 5 y 8).")

    odoo = conectar_o_salir()
    errores = sum(importar(odoo, f) for f in ficheros)
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
