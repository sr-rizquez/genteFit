@echo off
REM Menu del intercambio GenteFit <-> Odoo (Windows)
cd /d "%~dp0"
..\.venv\Scripts\python.exe intercambio.py %*
