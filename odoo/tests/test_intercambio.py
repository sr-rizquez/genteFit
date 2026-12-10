"""Pruebas unitarias del intercambio (no necesitan Odoo arrancado).

Ejecutar desde la carpeta odoo/:
    ../.venv/bin/python -m unittest discover -s tests -v        (Windows: ..\\.venv\\Scripts\\python.exe ...)
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from xml.etree import ElementTree as ET

CARPETA = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CARPETA))

import app_a_odoo as a2o            # noqa: E402
import conexion_odoo as conexion    # noqa: E402
import odoo_a_app as o2a            # noqa: E402

PRUEBAS = CARPETA / "pruebas"


def xml(texto):
    return ET.fromstring(texto)


class ClienteAPartner(unittest.TestCase):
    def test_mapeo_completo(self):
        dni, v = a2o.cliente_a_partner(xml(
            '<cliente dni="12345678z"><nombre>Laura</nombre><apellidos>García López</apellidos>'
            '<email>laura@x.com</email><telefono>600</telefono><activo>true</activo></cliente>'))
        self.assertEqual(dni, "12345678Z")                    # el DNI se normaliza a mayúsculas
        self.assertEqual(v["name"], "García López, Laura")    # "Apellidos, Nombre"
        self.assertEqual(v["phone"], "600")
        self.assertTrue(v["active"])

    def test_sin_telefono_y_dado_de_baja(self):
        _, v = a2o.cliente_a_partner(xml(
            '<cliente dni="1H"><nombre>A</nombre><apellidos>B</apellidos><email>a@b.c</email>'
            '<activo>false</activo></cliente>'))
        self.assertIs(v["phone"], False)   # False borra el teléfono en Odoo
        self.assertFalse(v["active"])       # baja = contacto archivado

    def test_faltan_campos_obligatorios(self):
        with self.assertRaisesRegex(ValueError, "email"):
            a2o.cliente_a_partner(xml('<cliente dni="1H"><nombre>A</nombre><apellidos>B</apellidos></cliente>'))


class ActividadAProducto(unittest.TestCase):
    def test_servicio_con_descripcion(self):
        codigo, v = a2o.actividad_a_producto(xml(
            '<actividad codigo="gf-act-0004"><nombre>Yoga</nombre><tipo>YOGA</tipo>'
            '<duracionMinutos>60</duracionMinutos><descripcion>Estiramientos</descripcion></actividad>'))
        self.assertEqual(codigo, "GF-ACT-0004")
        self.assertEqual(v["type"], "service")
        self.assertTrue(v["sale_ok"])
        self.assertFalse(v["purchase_ok"])
        self.assertEqual(v["list_price"], 0.0)  # las clases van incluidas en la cuota
        self.assertIn("duracionMinutos: 60", v["description_sale"])
        self.assertIn("Estiramientos", v["description_sale"])

    def test_sin_codigo(self):
        with self.assertRaises(ValueError):
            a2o.actividad_a_producto(xml("<actividad><nombre>Yoga</nombre></actividad>"))


class LecturaSegura(unittest.TestCase):
    def test_xxe_rechazado(self):
        with self.assertRaisesRegex(ValueError, "peligrosas"):
            a2o.leer_xml(PRUEBAS / "xxe.xml")

    def test_mal_formado(self):
        with self.assertRaisesRegex(ValueError, "mal formado"):
            a2o.leer_xml(PRUEBAS / "mal_formado.xml")

    def test_no_existe(self):
        with self.assertRaisesRegex(ValueError, "no existe"):
            a2o.leer_xml(PRUEBAS / "no_existe.xml")


class Lotes(unittest.TestCase):
    def test_listar_y_buscar_por_codigo(self):
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            (carpeta / "clientes_CLI-20261201-100000.xml").write_text(
                '<clientes lote="CLI-20261201-100000" exportado="2026-12-01T10:00:00" total="0"/>', encoding="utf-8")
            (carpeta / "roto.xml").write_text("<clientes>", encoding="utf-8")
            lotes = a2o.listar_lotes(carpeta)
            self.assertEqual(len(lotes), 2)
            self.assertIsNotNone(next(l for l in lotes if l["ruta"].name == "roto.xml")["error"])
            self.assertEqual(a2o.fichero_de_lote("cli-20261201-100000", carpeta).name,
                             "clientes_CLI-20261201-100000.xml")
            self.assertIsNone(a2o.fichero_de_lote("CLI-NOEXISTE", carpeta))


class Importacion(unittest.TestCase):
    """importar() con un Odoo simulado: upsert, duplicados en el fichero y registros erróneos."""

    def odoo_falso(self, existentes):
        odoo = mock.Mock()

        def ejecutar(modelo, metodo, *args, **kwargs):
            if metodo == "search_count":
                return 1
            if metodo == "search":
                return [7] if args[0][0][2] in existentes else []
            return True
        odoo.ejecutar.side_effect = ejecutar
        return odoo

    def test_crea_actualiza_y_descarta(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "c.xml"
            ruta.write_text(
                '<clientes lote="CLI-1">'
                '<cliente dni="1H"><nombre>A</nombre><apellidos>B</apellidos><email>a@b.c</email></cliente>'
                '<cliente dni="2J"><nombre>C</nombre><apellidos>D</apellidos><email>c@d.e</email></cliente>'
                '<cliente dni="2J"><nombre>C</nombre><apellidos>D</apellidos><email>c@d.e</email></cliente>'
                '<cliente dni="3K"><nombre>E</nombre><apellidos>F</apellidos></cliente>'
                '</clientes>', encoding="utf-8")
            odoo = self.odoo_falso(existentes={"1H"})
            with mock.patch("builtins.print"):
                descartados = a2o.importar(odoo, ruta)
            self.assertEqual(descartados, 2)   # 2J repetido y 3K sin email
            metodos = [c.args[1] for c in odoo.ejecutar.call_args_list]
            self.assertEqual(metodos.count("write"), 1)    # 1H ya existía
            self.assertEqual(metodos.count("create"), 1)   # 2J nuevo


class OdooAApp(unittest.TestCase):
    def test_separar_nombre(self):
        self.assertEqual(o2a.separar_nombre("O'Connor Puig, María José")[:2], ("María José", "O'Connor Puig"))
        self.assertEqual(o2a.separar_nombre("Pere Martí Roca")[:2], ("Pere", "Martí Roca"))

    def test_dni_repetido_no_se_exporta(self):
        arbol, avisos = o2a.construir_xml([
            {"name": "García, Laura", "ref": "1h", "email": "l@x.com", "phone": False},
            {"name": "Vidal, Laia", "ref": "1H", "email": "v@x.com", "phone": False},
            {"name": "Roca, Pere", "ref": "2J", "email": "p@x.com", "phone": "600"},
        ])
        raiz = arbol.getroot()
        self.assertEqual([c.get("dni") for c in raiz], ["2J"])
        self.assertEqual(raiz.get("total"), "1")
        self.assertTrue(any("repetido" in a for a in avisos))


class Configuracion(unittest.TestCase):
    def test_guardar_y_leer_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / ".env"
            datos = {"ODOO_URL": "http://localhost:8069", "ODOO_DB": "gentefit",
                     "ODOO_USER": "admin", "ODOO_KEY": "abc"}
            conexion.guardar_env(datos, ruta)
            self.assertEqual(conexion.leer_env(ruta), datos)

    def test_sin_configuracion_da_error_claro(self):
        with mock.patch.dict(os.environ, {}, clear=True), \
             mock.patch.object(conexion, "leer_env", return_value={}):
            with self.assertRaisesRegex(conexion.ErrorOdoo, "Faltan"):
                conexion.Odoo()

    def test_odoo_apagado_da_error_claro(self):
        env = {"ODOO_URL": "http://127.0.0.1:9", "ODOO_DB": "x", "ODOO_USER": "x", "ODOO_KEY": "x"}
        with mock.patch.dict(os.environ, env, clear=True):
            with self.assertRaisesRegex(conexion.ErrorOdoo, "No se puede conectar"):
                conexion.Odoo()


class PuenteWeb(unittest.TestCase):
    """Lo que usa la pantalla «Parámetros de conexión» de la web (odoo/puente_web.py)."""

    def setUp(self):
        import puente_web
        self.puente = puente_web
        self.tmp = tempfile.TemporaryDirectory()
        self.env = Path(self.tmp.name) / ".env"
        conexion.guardar_env({"ODOO_URL": "http://localhost:8069", "ODOO_DB": "gentefit",
                              "ODOO_USER": "admin", "ODOO_KEY": "clave-secreta"}, self.env)
        parches = [mock.patch.object(conexion, "FICHERO_ENV", self.env),
                   mock.patch.dict(os.environ, {}, clear=True)]
        for p in parches:
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)

    def test_parametros_no_devuelve_la_clave(self):
        r = self.puente.ejecutar("parametros")
        self.assertTrue(r["ok"])
        self.assertEqual(r["ODOO_DB"], "gentefit")
        self.assertTrue(r["clave_configurada"])
        self.assertNotIn("clave-secreta", json.dumps(r))

    def test_guardar_sin_clave_mantiene_la_anterior(self):
        datos = json.dumps({"ODOO_URL": "http://otro:8069", "ODOO_DB": "pruebas",
                            "ODOO_USER": "admin", "ODOO_KEY": ""})
        with mock.patch.object(self.puente, "_conectar", return_value={"version": "18.0"}):
            r = self.puente.ejecutar("guardar-parametros", datos)
        self.assertTrue(r["ok"])
        guardado = conexion.leer_env(self.env)
        self.assertEqual(guardado["ODOO_DB"], "pruebas")
        self.assertEqual(guardado["ODOO_KEY"], "clave-secreta")

    def test_guardar_con_odoo_apagado_guarda_y_avisa(self):
        datos = json.dumps({"ODOO_URL": "http://127.0.0.1:9", "ODOO_DB": "x", "ODOO_USER": "x"})
        r = self.puente.ejecutar("guardar-parametros", datos)
        self.assertTrue(r["ok"])
        self.assertIsNone(r["conexion"])
        self.assertIn("No se puede conectar", r["aviso"])
        self.assertEqual(conexion.leer_env(self.env)["ODOO_URL"], "http://127.0.0.1:9")

    def test_salto_de_linea_rechazado(self):
        r = self.puente.ejecutar("guardar-parametros", json.dumps({"ODOO_DB": "x\nODOO_KEY=otra"}))
        self.assertFalse(r["ok"])
        self.assertEqual(conexion.leer_env(self.env)["ODOO_KEY"], "clave-secreta")

    def test_orden_desconocida(self):
        self.assertFalse(self.puente.ejecutar("borrar-todo")["ok"])


if __name__ == "__main__":
    unittest.main()
