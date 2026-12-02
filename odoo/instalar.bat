@echo off
REM Instalador del intercambio GenteFit <-> Odoo (Windows)
cd /d "%~dp0"
py -3 instalar.py %*
pause
