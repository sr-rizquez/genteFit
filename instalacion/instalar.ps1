# Instalador de GenteFit para Windows (Producto 4)
# 1) Copia la web, pide la configuración, crea la base de datos y el administrador y deja accesos directos.
# 2) Si se quiere, instala a continuación Odoo y el intercambio (odoo/instalar.py de la carpeta Solucion).
# Basado en el instalador del Producto 3. La web instalada encuentra la carpeta del intercambio con
# las variables Intercambio__RaizProyecto e Intercambio__CarpetaSalida, que se guardan en su lanzador.
$ErrorActionPreference = "Stop"
$origen  = Join-Path $PSScriptRoot "GenteFit"
$destino = Join-Path $env:LOCALAPPDATA "GenteFit"
$puerto  = 5028

Write-Host ""
Write-Host "=== Instalación de GenteFit (Producto 4) ===" -ForegroundColor Cyan

# 1. Requisitos: runtime de ASP.NET Core 10 y la carpeta del intercambio (Solucion/odoo)
$runtimes = & dotnet --list-runtimes 2>$null
if (-not ($runtimes -match "Microsoft.AspNetCore.App 10\.")) {
    Write-Host "Falta el runtime de ASP.NET Core 10. Descárgalo de https://dotnet.microsoft.com/download/dotnet/10.0 y vuelve a ejecutar el instalador." -ForegroundColor Red
    exit 1
}
$padre = Split-Path $PSScriptRoot -Parent
$raiz = @((Join-Path $padre "Solucion"), $padre) |
    Where-Object { Test-Path (Join-Path $_ "odoo\puente_web.py") } | Select-Object -First 1
if (-not $raiz) {
    Write-Host "No se encuentra la carpeta Solucion (con odoo\puente_web.py) junto a la carpeta Instalacion." -ForegroundColor Red
    Write-Host "Descomprimid el ZIP entero y ejecutad el instalador desde su carpeta Instalacion." -ForegroundColor Red
    exit 1
}
$raiz = (Resolve-Path $raiz).Path
$salida = Join-Path $raiz "xml\salida"
New-Item -ItemType Directory -Force $salida | Out-Null
Write-Host "Carpeta del intercambio: $raiz"
Write-Host "  (no la mováis después de instalar: la web la usa para los lotes y la conexión con Odoo)"

# 2. Base de datos: LocalDB por defecto o una cadena propia
Write-Host ""
Write-Host "Base de datos. Pulsa Intro para usar SQL Server LocalDB (lo normal en Windows)"
$cadena = Read-Host "o escribe una cadena de conexión"
if ([string]::IsNullOrWhiteSpace($cadena)) {
    & sqllocaldb start MSSQLLocalDB 2>$null | Out-Null
    $cadena = "Server=(localdb)\MSSQLLocalDB;Database=GenteFitDB;Trusted_Connection=True;TrustServerCertificate=True;"
}

# 3. Contraseña del administrador (no se guarda en ningún archivo)
do {
    $seg = Read-Host "Contraseña para el usuario admin (8 caracteres o más)" -AsSecureString
    $clave = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($seg))
} while ($clave.Length -lt 8)

$demo = Read-Host "¿Cargar datos de demostración (clientes, horario y usuarios de prueba)? (s/N)"

# 4. Copia de archivos
Write-Host ""
Write-Host "Copiando la aplicación en $destino ..."
if (Test-Path $destino) { Remove-Item $destino -Recurse -Force }
Copy-Item $origen $destino -Recurse

# 5. Configuración del usuario de Windows (la conexión queda guardada para los siguientes arranques)
[Environment]::SetEnvironmentVariable("GENTEFIT_BD", $cadena, "User")
$entorno = if ($demo -match "^[sS]") { "Development" } else { "Production" }

$iniciar = @"
@echo off
title GenteFit
cd /d "%~dp0"
set ASPNETCORE_ENVIRONMENT=$entorno
set ASPNETCORE_URLS=http://localhost:$puerto
set Intercambio__RaizProyecto=$raiz
set Intercambio__CarpetaSalida=$salida
start "" http://localhost:$puerto
dotnet GenteFit.Web.dll
"@
Set-Content -Path (Join-Path $destino "Iniciar GenteFit.cmd") -Value $iniciar -Encoding OEM

# 6. Primer arranque: crea la base de datos, aplica migraciones y crea el administrador
Write-Host "Preparando la base de datos (primer arranque)..."
$env:GENTEFIT_BD = $cadena
$env:GENTEFIT_ADMIN_PASSWORD = $clave
$env:ASPNETCORE_ENVIRONMENT = $entorno
$env:ASPNETCORE_URLS = "http://localhost:$puerto"
$proceso = Start-Process dotnet -ArgumentList "GenteFit.Web.dll" -WorkingDirectory $destino -PassThru -WindowStyle Hidden
$listo = $false
for ($i = 0; $i -lt 60 -and -not $listo; $i++) {
    Start-Sleep -Seconds 2
    try { Invoke-WebRequest "http://localhost:$puerto/Cuenta/Login" -UseBasicParsing -TimeoutSec 3 | Out-Null; $listo = $true } catch {}
}
Stop-Process -Id $proceso.Id -Force -ErrorAction SilentlyContinue
Remove-Item Env:GENTEFIT_ADMIN_PASSWORD
$clave = $null

if (-not $listo) {
    Write-Host "La aplicación no ha respondido. Revisa que SQL Server esté en marcha y vuelve a ejecutar el instalador." -ForegroundColor Red
    Write-Host "Si Windows dice que una directiva de Control de aplicaciones bloqueó un archivo, mirad el manual de instalación (Control inteligente de aplicaciones)." -ForegroundColor Red
    exit 1
}

# 7. Accesos directos en el escritorio y en el menú Inicio
$shell = New-Object -ComObject WScript.Shell
foreach ($carpeta in @([Environment]::GetFolderPath("Desktop"), [Environment]::GetFolderPath("Programs"))) {
    $acceso = $shell.CreateShortcut((Join-Path $carpeta "GenteFit.lnk"))
    $acceso.TargetPath = Join-Path $destino "Iniciar GenteFit.cmd"
    $acceso.WorkingDirectory = $destino
    $acceso.Save()
}

Write-Host ""
Write-Host "GenteFit instalado correctamente." -ForegroundColor Green
Write-Host "Ábrelo con el acceso directo 'GenteFit' y entra con el usuario admin y la contraseña que has elegido."

# 8. Odoo y el intercambio, en el mismo proceso (opcional)
Write-Host ""
$odoo = Read-Host "¿Instalar ahora Odoo y el intercambio de datos? Hace falta Docker Desktop abierto y Python 3.10+ (S/n)"
if ($odoo -notmatch "^[nN]") {
    if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
        Write-Host "No se encuentra Python ('py'). Instaladlo desde python.org y ejecutad después $raiz\odoo\instalar.bat" -ForegroundColor Yellow
        exit 0
    }
    $ErrorActionPreference = "Continue"
    & py -3 (Join-Path $raiz "odoo\instalar.py")
    if ($LASTEXITCODE -ne 0) {
        Write-Host "La instalación de Odoo no ha terminado. Corregid lo que indique y ejecutad $raiz\odoo\instalar.bat" -ForegroundColor Yellow
    }
} else {
    Write-Host "Cuando queráis instalar Odoo: $raiz\odoo\instalar.bat"
}
