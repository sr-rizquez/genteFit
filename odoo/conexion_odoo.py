"""Conexión con Odoo por XML-RPC, compartida por los dos scripts de intercambio.

Odoo publica dos servicios XML-RPC:
  - /xmlrpc/2/common  -> sin autenticar: version() y authenticate()
  - /xmlrpc/2/object  -> execute_kw(): llama a cualquier método del ORM de Odoo
                          (search, read, search_read, create, write...) sobre un modelo.

Los datos de conexión se leen de variables de entorno para no dejar credenciales en el código.
"""
import os
import socket
import sys
import xmlrpc.client


class ErrorOdoo(Exception):
    """Error de conexión o de configuración que impide trabajar con Odoo."""


class Odoo:
    def __init__(self):
        faltan = [v for v in ("ODOO_URL", "ODOO_DB", "ODOO_USER", "ODOO_KEY") if not os.environ.get(v)]
        if faltan:
            raise ErrorOdoo(f"Faltan variables de entorno: {', '.join(faltan)}. Mira odoo/variables.ejemplo.")

        self.url = os.environ["ODOO_URL"].rstrip("/")
        self.db = os.environ["ODOO_DB"]
        self.usuario = os.environ["ODOO_USER"]
        self.clave = os.environ["ODOO_KEY"]  # clave API (o contraseña, pero mejor la clave)

        common = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/common", allow_none=True)
        try:
            self.version = common.version()["server_version"]
            self.uid = common.authenticate(self.db, self.usuario, self.clave, {})
        except (ConnectionError, socket.error) as ex:
            raise ErrorOdoo(f"No se puede conectar con Odoo en {self.url}: {ex}. ¿Está arrancado? (docker compose up -d)")
        except xmlrpc.client.Fault as ex:
            # Por ejemplo, una base de datos que no existe
            raise ErrorOdoo(f"Odoo ha rechazado la conexión: {ex.faultString.strip().splitlines()[-1]}")
        if not self.uid:
            raise ErrorOdoo("Usuario o clave API incorrectos (authenticate ha devuelto False).")

        self._object = xmlrpc.client.ServerProxy(f"{self.url}/xmlrpc/2/object", allow_none=True)

    def ejecutar(self, modelo, metodo, *args, **kwargs):
        """Atajo de execute_kw: ejecutar('res.partner', 'search', [dominio], limit=1)."""
        return self._object.execute_kw(self.db, self.uid, self.clave, modelo, metodo, list(args), kwargs)


def conectar_o_salir():
    """Conecta y, si falla, muestra el motivo y termina con código 1 (útil en scripts y cron)."""
    try:
        odoo = Odoo()
    except ErrorOdoo as ex:
        print(f"ERROR: {ex}", file=sys.stderr)
        sys.exit(1)
    print(f"Conectado a Odoo {odoo.version} · base de datos '{odoo.db}' · uid {odoo.uid}")
    return odoo
