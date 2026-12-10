#!/usr/bin/env bash
# Instalador de GenteFit para macOS y Linux (SQL Server en Docker) · Producto 4
# Copia la aplicación, arranca SQL Server si hace falta, crea la base de datos y el administrador.
set -e
ORIGEN="$(cd "$(dirname "$0")" && pwd)/GenteFit"
DESTINO="$HOME/GenteFit"
PUERTO=5028

echo ""
echo "=== Instalación de GenteFit ==="

# 1. Requisitos: runtime de ASP.NET Core 10 y la carpeta del intercambio (Solucion/odoo)
if ! dotnet --list-runtimes 2>/dev/null | grep -q "Microsoft.AspNetCore.App 10\."; then
  echo "Falta el runtime de ASP.NET Core 10: https://dotnet.microsoft.com/download/dotnet/10.0"; exit 1
fi
PADRE="$(cd "$(dirname "$0")/.." && pwd)"
RAIZ=""
for c in "$PADRE/Solucion" "$PADRE"; do
  [ -f "$c/odoo/puente_web.py" ] && { RAIZ="$c"; break; }
done
[ -n "$RAIZ" ] || { echo "No se encuentra la carpeta Solucion (con odoo/puente_web.py) junto a Instalacion."; exit 1; }
SALIDA="$RAIZ/xml/salida"; mkdir -p "$SALIDA"
echo "Carpeta del intercambio: $RAIZ (no la mováis después de instalar)"

# 2. Base de datos
echo ""
read -r -p "Cadena de conexión (Intro para crear SQL Server en Docker): " CADENA
if [ -z "$CADENA" ]; then
  command -v docker >/dev/null || { echo "Instala Docker Desktop y vuelve a ejecutar el instalador."; exit 1; }
  read -r -s -p "Contraseña para el usuario sa de SQL Server (mín. 8, con mayúsculas, números y símbolos): " SA; echo
  if docker ps -a --format '{{.Names}}' | grep -qx gentefit-sql; then
    docker start gentefit-sql >/dev/null
  else
    docker run --platform linux/amd64 -e "ACCEPT_EULA=Y" -e "MSSQL_SA_PASSWORD=$SA" -p 1433:1433 \
      --name gentefit-sql -d mcr.microsoft.com/mssql/server:2022-latest >/dev/null
    echo "Esperando a que SQL Server arranque..."; sleep 25
  fi
  CADENA="Server=localhost,1433;Database=GenteFitDB;User Id=sa;Password=$SA;TrustServerCertificate=True;Connect Timeout=5"
fi

# 3. Administrador
while true; do
  read -r -s -p "Contraseña para el usuario admin (8 caracteres o más): " CLAVE; echo
  [ ${#CLAVE} -ge 8 ] && break
done
read -r -p "¿Cargar datos de demostración? (s/N): " DEMO
ENTORNO=Production; [[ "$DEMO" =~ ^[sS] ]] && ENTORNO=Development

# 4. Copia y lanzador (la conexión se guarda solo en la carpeta del usuario, con permisos 600)
rm -rf "$DESTINO"; cp -R "$ORIGEN" "$DESTINO"
umask 077
printf 'export GENTEFIT_BD=%q\n' "$CADENA" > "$DESTINO/.conexion"
cat > "$DESTINO/iniciar.sh" <<EOF
#!/usr/bin/env bash
cd "\$(dirname "\$0")"
source ./.conexion
export ASPNETCORE_ENVIRONMENT=$ENTORNO ASPNETCORE_URLS=http://localhost:$PUERTO
export Intercambio__RaizProyecto="$RAIZ" Intercambio__CarpetaSalida="$SALIDA"
(sleep 4; (open http://localhost:$PUERTO || xdg-open http://localhost:$PUERTO) >/dev/null 2>&1) &
exec dotnet GenteFit.Web.dll
EOF
chmod 700 "$DESTINO/iniciar.sh"

# 5. Primer arranque: base de datos, migraciones y administrador
echo "Preparando la base de datos (primer arranque)..."
cd "$DESTINO"
GENTEFIT_BD="$CADENA" GENTEFIT_ADMIN_PASSWORD="$CLAVE" ASPNETCORE_ENVIRONMENT=$ENTORNO ASPNETCORE_URLS=http://localhost:$PUERTO \
  dotnet GenteFit.Web.dll > "$DESTINO/instalacion.log" 2>&1 &
PID=$!
LISTO=0
for i in $(seq 1 60); do
  sleep 2
  curl -s -o /dev/null http://localhost:$PUERTO/Cuenta/Login && { LISTO=1; break; }
done
kill $PID 2>/dev/null || true; wait $PID 2>/dev/null || true
unset CLAVE

if [ $LISTO = 1 ] && ! grep -q "BD-01" "$DESTINO/instalacion.log"; then
  echo ""
  echo "GenteFit instalado en $DESTINO."
  echo "Para abrirlo: $DESTINO/iniciar.sh  (usuario admin y la contraseña que has elegido)"
  echo ""
  read -r -p "¿Instalar ahora Odoo y el intercambio? Hace falta Docker y Python 3.10+ (S/n): " ODOO
  if [[ ! "$ODOO" =~ ^[nN] ]]; then
    python3 "$RAIZ/odoo/instalar.py" || echo "Odoo no ha terminado de instalarse: ejecutad después $RAIZ/odoo/instalar.sh"
  else
    echo "Cuando queráis instalar Odoo: $RAIZ/odoo/instalar.sh"
  fi
else
  echo "No se ha podido preparar la base de datos. Revisa $DESTINO/instalacion.log"; exit 1
fi
