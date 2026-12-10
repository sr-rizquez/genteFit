# Genera el ZIP de código fuente de la entrega del Producto 4:
#   producto4(P59)_<Apellidos>_<Nombre>_CodigoFuente.zip
#     LEEME.txt
#     Instalacion/   web publicada (Release) + instaladores (Windows, macOS y Linux)
#     Solucion/      código del último commit, sin bin, obj, .venv, .env ni lotes generados
#
# Uso, desde la carpeta del repositorio y en la rama producto4:
#   powershell -ExecutionPolicy Bypass -File instalacion\generar_entrega.ps1
#   powershell -ExecutionPolicy Bypass -File instalacion\generar_entrega.ps1 -Nombre "RizquezAlicano_Robert"
# Todo sale del último commit (git archive), así que lo que no esté en un commit no entra.
param(
    [string]$Nombre = "TorrasConsolacion_Carlos",
    [string]$Destino = [Environment]::GetFolderPath("Desktop")
)
$ErrorActionPreference = "Stop"
$repo = Split-Path $PSScriptRoot -Parent
Set-Location $repo

function Paso($texto) { Write-Host ""; Write-Host "== $texto" -ForegroundColor Cyan }
function Comprobar($que) { if ($LASTEXITCODE -ne 0) { throw "$que ha fallado (código $LASTEXITCODE)." } }

Paso "Comprobaciones"
$rama = (git rev-parse --abbrev-ref HEAD).Trim(); Comprobar "git"
$commit = (git log -1 --format="%h %s").Trim()
Write-Host "Rama $rama · último commit: $commit"
if ($rama -ne "producto4") {
    $r = Read-Host "No estás en la rama producto4. ¿Seguir igualmente? (s/N)"
    if ($r -notmatch "^[sS]") { exit 1 }
}
$pendiente = git status --porcelain --untracked-files=no
if ($pendiente) {
    Write-Host "Hay cambios sin commit. NO entran en el ZIP (se usa el último commit):" -ForegroundColor Yellow
    $pendiente | ForEach-Object { Write-Host "  $_" -ForegroundColor Yellow }
}

$base = "producto4(P59)_${Nombre}_CodigoFuente"
$tmp = Join-Path $env:TEMP "gentefit_entrega_p4"
if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
$carpeta = Join-Path $tmp $base
$solucion = Join-Path $carpeta "Solucion"
$instalacion = Join-Path $carpeta "Instalacion"
New-Item -ItemType Directory -Force $solucion, $instalacion | Out-Null

Paso "Solucion: código del último commit"
$zipCodigo = Join-Path $tmp "codigo.zip"
git archive --format=zip -o $zipCodigo HEAD; Comprobar "git archive"
Expand-Archive $zipCodigo $solucion
Remove-Item $zipCodigo

Paso "Pruebas (.NET y Python simulado)"
dotnet test (Join-Path $solucion "src\GenteFit.Pruebas") --nologo -v q; Comprobar "dotnet test"
$py = Get-Command py -ErrorAction SilentlyContinue
if ($py) {
    Push-Location (Join-Path $solucion "odoo")
    & py -3 -m pip install --quiet --disable-pip-version-check --target (Join-Path $tmp "pylib") defusedxml
    $env:PYTHONPATH = Join-Path $tmp "pylib"
    & py -3 -m unittest discover -s tests; $resultado = $LASTEXITCODE
    Remove-Item Env:PYTHONPATH
    Get-ChildItem -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
    Pop-Location
    if ($resultado -ne 0) { throw "Las pruebas de Python han fallado." }
} else {
    Write-Host "Sin Python ('py'): se saltan las pruebas de Python." -ForegroundColor Yellow
}

Paso "Instalacion: web publicada (Release) e instaladores"
dotnet publish (Join-Path $solucion "src\GenteFit.Web") -c Release -o (Join-Path $instalacion "GenteFit") --nologo -v q
Comprobar "dotnet publish"
foreach ($f in @("Instalar GenteFit (Windows).cmd", "instalar.ps1", "instalar.sh")) {
    Copy-Item -LiteralPath (Join-Path $solucion "instalacion\$f") $instalacion
}
Copy-Item -LiteralPath (Join-Path $solucion "instalacion\LEEME.txt") $carpeta

Paso "Limpieza de la Solucion (bin, obj y restos de compilar)"
Get-ChildItem $solucion -Recurse -Directory -Include bin, obj, TestResults |
    Sort-Object { $_.FullName.Length } -Descending | Remove-Item -Recurse -Force

Paso "ZIP"
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = Join-Path $Destino "$base.zip"
if (Test-Path -LiteralPath $zip) { Remove-Item -LiteralPath $zip -Force }
[IO.Compression.ZipFile]::CreateFromDirectory($carpeta, $zip, [IO.Compression.CompressionLevel]::Optimal, $true)
Remove-Item $tmp -Recurse -Force

$mb = [math]::Round((Get-Item -LiteralPath $zip).Length / 1MB, 1)
Write-Host ""
Write-Host "Hecho: $zip ($mb MB)" -ForegroundColor Green
Write-Host "Probadlo antes de entregar: descomprimidlo en otra carpeta y ejecutad Instalacion\Instalar GenteFit (Windows).cmd"
