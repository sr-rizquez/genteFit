"""Prepara el Odoo del Producto 4 para el Producto 5 (un solo paso, sin tocar Odoo a mano).

1. Descarga de GitHub (OCA, rama 18.0) solo los módulos que hacen falta y los copia en odoo/addons,
   junto al módulo propio gentefit_erp:
     - server-ux/date_range                         periodos (rangos de fechas)
     - account-financial-tools/account_fiscal_year  años fiscales
     - account-financial-tools/account_fiscal_month periodos mensuales
     - account-financial-tools/account_lock_date_update  cierre manual de periodos (fechas de bloqueo)
     - account-closing/account_fiscal_year_closing  regularización, cierre y apertura del ejercicio
     - account-financial-reporting/account_financial_report + account_tax_balance  libro mayor y otros
     - reporting-engine/report_xlsx                 exportar informes a Excel
     - l10n-spain/l10n_es_aeat, _mod303, _mod347, l10n_es_vat_book   informes para la AEAT
2. Reconstruye la imagen de Odoo (Dockerfile: añade unidecode) y reinicia el contenedor.
3. Ejecuta la carga de datos del P5 (p5/carga_p5.py todo), salvo con --sin-carga.

Uso, desde la carpeta odoo/ (con Docker Desktop abierto y el instalador del P4 ya ejecutado):
    python p5/preparar_p5.py               preparar y cargar todo
    python p5/preparar_p5.py --sin-carga   solo descargar módulos y reiniciar Odoo
"""
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

CARPETA_ODOO = Path(__file__).resolve().parent.parent      # odoo/
ADDONS = CARPETA_ODOO / "addons"
RAMA = "18.0"
REPOS = {
    "server-ux": ["date_range"],
    "account-financial-tools": ["account_fiscal_year", "account_fiscal_month", "account_lock_date_update"],
    "account-closing": ["account_fiscal_year_closing"],
    "account-financial-reporting": ["account_financial_report", "account_tax_balance"],
    "reporting-engine": ["report_xlsx"],
    "l10n-spain": ["l10n_es_aeat", "l10n_es_aeat_mod303", "l10n_es_aeat_mod347", "l10n_es_vat_book"],
}


def fallo(texto):
    print(f"\nERROR: {texto}")
    sys.exit(1)


def ejecutar(orden, cwd=None, mostrar=False):
    res = subprocess.run(orden, cwd=cwd, text=True, stdout=None if mostrar else subprocess.PIPE,
                         stderr=subprocess.STDOUT)
    if res.returncode != 0:
        fallo(f"ha fallado «{' '.join(orden)}»:\n{(res.stdout or '').strip()[-1500:]}")
    return res.stdout or ""


def borrar(ruta):
    """rmtree que también borra los ficheros de solo lectura de .git en Windows."""
    def quitar_solo_lectura(func, path, _):
        os.chmod(path, stat.S_IWRITE)
        func(path)
    if ruta.exists():
        shutil.rmtree(ruta, onerror=quitar_solo_lectura)


def descargar_modulos():
    print("[1/3] Descargando los módulos OCA para Odoo 18")
    if not shutil.which("git"):
        fallo("no se encuentra git. Instaladlo desde git-scm.com y volved a ejecutar.")
    ADDONS.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for repo, modulos in REPOS.items():
            destino = Path(tmp) / repo
            url = f"https://github.com/OCA/{repo}.git"
            # clon parcial: solo las carpetas de los módulos que usamos
            ejecutar(["git", "clone", "--quiet", "--depth", "1", "--branch", RAMA, "--filter=blob:none",
                      "--sparse", url, str(destino)])
            ejecutar(["git", "sparse-checkout", "set", *modulos], cwd=destino)
            commit = ejecutar(["git", "rev-parse", "--short", "HEAD"], cwd=destino).strip()
            for m in modulos:
                if not (destino / m / "__manifest__.py").exists():
                    fallo(f"el módulo {m} no está en OCA/{repo} rama {RAMA}.")
                borrar(ADDONS / m)
                shutil.copytree(destino / m, ADDONS / m)
            print(f"  OCA/{repo}@{commit}: {', '.join(modulos)}")
            borrar(destino)


def reiniciar_odoo():
    print("[2/3] Reconstruyendo la imagen de Odoo y reiniciando (la primera vez tarda unos minutos)")
    if subprocess.run(["docker", "info"], capture_output=True).returncode != 0:
        fallo("Docker no está arrancado. Abrid Docker Desktop y esperad a que esté listo.")
    ejecutar(["docker", "compose", "up", "-d", "--build"], cwd=CARPETA_ODOO, mostrar=True)
    puerto = os.environ.get("ODOO_PORT", "8069")
    limite = time.time() + 180
    while time.time() < limite:
        try:
            with urllib.request.urlopen(f"http://localhost:{puerto}/web/login", timeout=5) as r:
                if r.status == 200:
                    print(f"  Odoo responde en http://localhost:{puerto}")
                    return
        except OSError:
            pass
        time.sleep(3)
    fallo("Odoo no responde. Mirad el log con: docker compose logs odoo")


def cargar():
    print("[3/3] Cargando la configuración del Producto 5 (python p5/carga_p5.py todo)")
    python = CARPETA_ODOO.parent / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    python = str(python) if python.exists() else sys.executable
    res = subprocess.run([python, str(CARPETA_ODOO / "p5" / "carga_p5.py"), "todo"], cwd=CARPETA_ODOO)
    if res.returncode != 0:
        fallo("la carga no ha terminado. Leed el mensaje de arriba, corregid y volved a ejecutar "
              "python p5/carga_p5.py todo (no duplica nada).")


def main():
    print("=== Preparación del Producto 5 (GenteFit en Odoo 18) ===")
    if not (CARPETA_ODOO / ".env").exists():
        fallo("no existe odoo/.env. Ejecutad antes el instalador del Producto 4 (instalar.bat o ./instalar.sh).")
    descargar_modulos()
    reiniciar_odoo()
    if "--sin-carga" not in sys.argv:
        cargar()
    print("\n=== Listo. Entrad en Odoo y seguid la guía de capturas (odoo/p5/README.md). ===")
    print("Al final, después de las capturas: python p5/carga_p5.py cierres")


if __name__ == "__main__":
    main()
