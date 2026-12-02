"""Instalador del intercambio de datos GenteFit <-> Odoo (Producto 4).

Deja todo listo en un solo paso, sin tocar Odoo a mano:
  1. Comprueba que están Docker y Python.
  2. Pide los parámetros (base de datos, usuario y contraseña del administrador de Odoo).
  3. Crea el entorno virtual de Python e instala las dependencias.
  4. Levanta PostgreSQL y Odoo 18 con Docker Compose.
  5. Crea la base de datos de Odoo en español, con las apps Contactos y Ventas.
  6. Configura el administrador y la empresa (GenteFit, España) y genera la clave API.
  7. Guarda la configuración en odoo/.env y prueba la conexión.

Uso:
    python3 instalar.py              (o ./instalar.sh en macOS/Linux, instalar.bat en Windows)
    python3 instalar.py --auto       sin preguntas: valores por defecto y la contraseña del
                                     administrador en la variable ODOO_ADMIN_PASSWORD

Se puede volver a ejecutar: si la base de datos ya existe, no se toca y solo se renueva la clave API.
"""
import getpass
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

CARPETA = Path(__file__).resolve().parent          # odoo/
RAIZ = CARPETA.parent                               # raíz del repositorio
VENV = RAIZ / ".venv"
PYTHON_VENV = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
AUTO = "--auto" in sys.argv


def paso(n, texto):
    print(f"\n[{n}/7] {texto}")


def fallo(texto):
    print(f"\nERROR: {texto}")
    print("La instalación no ha terminado. Corrige el problema y vuelve a ejecutar el instalador.")
    sys.exit(1)


def ejecutar(orden, entrada=None, mostrar=False):
    """Ejecuta una orden en la carpeta odoo/ y devuelve su salida. Si falla, para la instalación."""
    res = subprocess.run(orden, cwd=CARPETA, input=entrada, text=True,
                         stdout=None if mostrar else subprocess.PIPE, stderr=subprocess.STDOUT)
    if res.returncode != 0:
        fallo(f"ha fallado «{' '.join(orden)}»:\n{(res.stdout or '').strip()[-1500:]}")
    return res.stdout or ""


def preguntar(texto, defecto):
    if AUTO:
        return defecto
    valor = input(f"  {texto} [{defecto}]: ").strip()
    return valor or defecto


def pedir_contrasena():
    if AUTO:
        clave = os.environ.get("ODOO_ADMIN_PASSWORD", "")
        if len(clave) < 8:
            fallo("en modo --auto, pon una contraseña de 8 o más caracteres en ODOO_ADMIN_PASSWORD.")
        return clave
    while True:
        clave = getpass.getpass("  Contraseña del administrador de Odoo (8 o más caracteres): ")
        if len(clave) < 8:
            print("  Es demasiado corta.")
        elif clave != getpass.getpass("  Repítela: "):
            print("  No coinciden.")
        else:
            return clave


def esperar_url(url, segundos=180):
    limite = time.time() + segundos
    while time.time() < limite:
        try:
            with urllib.request.urlopen(url, timeout=5) as r:
                if r.status == 200:
                    return True
        except OSError:
            pass
        time.sleep(3)
    return False


def main():
    print("=== Instalador del intercambio GenteFit <-> Odoo ===")

    # 1. Requisitos
    paso(1, "Comprobando los requisitos")
    if sys.version_info < (3, 10):
        fallo(f"hace falta Python 3.10 o superior (tienes {sys.version.split()[0]}).")
    if not shutil.which("docker"):
        fallo("no se encuentra Docker. Instala Docker Desktop y ábrelo antes de seguir.")
    info = subprocess.run(["docker", "info"], capture_output=True, text=True)
    if info.returncode != 0:
        fallo("Docker está instalado pero no está arrancado. Abre Docker Desktop y espera a que esté listo.")
    if subprocess.run(["docker", "compose", "version"], capture_output=True).returncode != 0:
        fallo("falta el plugin «docker compose». Actualiza Docker Desktop.")
    print("  Python", sys.version.split()[0], "y Docker: correcto.")

    # 2. Parámetros
    paso(2, "Parámetros de la instalación (Intro = valor por defecto)")
    bd = preguntar("Nombre de la base de datos de Odoo", "gentefit")
    login = preguntar("Usuario administrador de Odoo", "admin")
    puerto = preguntar("Puerto de Odoo en este ordenador", "8069")
    if not puerto.isdigit():
        fallo("el puerto tiene que ser un número.")
    url = f"http://localhost:{puerto}"
    os.environ["ODOO_PORT"] = puerto

    # 3. Python
    paso(3, "Preparando Python (entorno virtual y dependencias)")
    if not PYTHON_VENV.exists():
        ejecutar([sys.executable, "-m", "venv", str(VENV)])
    ejecutar([str(PYTHON_VENV), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
              "-r", str(CARPETA / "requirements.txt")])
    (RAIZ / "xml" / "salida").mkdir(parents=True, exist_ok=True)
    (RAIZ / "xml" / "entrada").mkdir(parents=True, exist_ok=True)
    print(f"  Entorno virtual en {VENV}")

    # 4. Contenedores
    paso(4, "Levantando PostgreSQL (la primera vez descarga las imágenes y tarda unos minutos)")
    ejecutar(["docker", "compose", "up", "-d", "db"], mostrar=True)
    for _ in range(40):
        if subprocess.run(["docker", "compose", "exec", "-T", "db", "pg_isready", "-U", "odoo"],
                          cwd=CARPETA, capture_output=True).returncode == 0:
            break
        time.sleep(2)
    else:
        fallo("PostgreSQL no responde. Mira el log con: docker compose logs db")

    # 5. Base de datos de Odoo
    paso(5, f"Creando la base de datos «{bd}» con Contactos y Ventas")
    existentes = ejecutar(["docker", "compose", "exec", "-T", "db", "psql", "-U", "odoo", "-d", "postgres",
                           "-Atc", "SELECT datname FROM pg_database"]).split()
    nueva = bd not in existentes
    if nueva:
        clave_admin = pedir_contrasena()
        print("  Instalando Odoo en la base de datos (2-4 minutos)...")
        ejecutar(["docker", "compose", "run", "--rm", "-T", "odoo", "odoo", "-d", bd,
                  "-i", "contacts,sale_management", "--without-demo=all",
                  "--load-language=es_ES", "--stop-after-init"])
    else:
        print(f"  La base de datos «{bd}» ya existe: no se toca. Solo se genera una clave API nueva.")
        clave_admin = None

    # 6. Administrador, empresa y clave API (con el shell de Odoo, sin pasar por la web)
    paso(6, "Configurando el administrador y generando la clave API")
    codigo = f"""
from datetime import timedelta
from odoo import fields
u = env.ref('base.user_admin')
if {nueva!r}:
    u.write({{'login': {login!r}, 'password': {clave_admin!r}, 'lang': 'es_ES', 'tz': 'Europe/Madrid'}})
    env.company.write({{'name': 'GenteFit', 'country_id': env.ref('base.es').id}})
login = u.login
clave = env['res.users.apikeys'].with_user(u).sudo()._generate(None, 'Intercambio GenteFit', fields.Datetime.now() + timedelta(days=365))
env.cr.commit()
print('GENTEFIT_LOGIN=' + login)
print('GENTEFIT_CLAVE=' + clave)
"""
    salida = ejecutar(["docker", "compose", "run", "--rm", "-T", "odoo", "odoo", "shell", "-d", bd,
                       "--no-http", "--log-level=warn"], entrada=codigo)
    datos = dict(l.split("=", 1) for l in salida.splitlines() if l.startswith("GENTEFIT_"))
    if "GENTEFIT_CLAVE" not in datos:
        fallo(f"no se ha podido generar la clave API:\n{salida[-1500:]}")
    print(f"  Usuario {datos['GENTEFIT_LOGIN']} · clave API válida durante un año.")

    # 7. Configuración y prueba
    paso(7, "Arrancando Odoo y guardando la configuración")
    ejecutar(["docker", "compose", "up", "-d", "odoo"], mostrar=True)
    if not esperar_url(f"{url}/web/login"):
        fallo(f"Odoo no responde en {url}. Mira el log con: docker compose logs odoo")

    sys.path.insert(0, str(CARPETA))
    from conexion_odoo import ErrorOdoo, Odoo, guardar_env
    valores = {"ODOO_URL": url, "ODOO_DB": bd, "ODOO_USER": datos["GENTEFIT_LOGIN"],
               "ODOO_KEY": datos["GENTEFIT_CLAVE"]}
    guardar_env(valores)
    os.environ.update(valores)
    try:
        odoo = Odoo()
    except ErrorOdoo as ex:
        fallo(f"la configuración se ha guardado pero la conexión falla: {ex}")

    lanzador = "intercambio.bat" if os.name == "nt" else "./intercambio.sh"
    print(f"""
=== Instalación terminada ===
  Odoo {odoo.version}: {url}  (usuario {odoo.usuario}{'' if nueva else ', con su contraseña de siempre'})
  Base de datos: {bd} · apps Contactos y Ventas instaladas
  Configuración: odoo/.env (no se sube a Git)

  Para usar el intercambio, desde la carpeta odoo/:  {lanzador}
""")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nInstalación cancelada.")
        sys.exit(1)
