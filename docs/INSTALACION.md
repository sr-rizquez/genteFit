# GenteFit · Instalación paso a paso

Guía completa para Windows, macOS y Linux. El resumen está en el [README](../README.md).

Hacen falta tres cosas: el SDK de .NET 10, un SQL Server y la base de datos creada con la migración. Los pasos cambian según el sistema operativo; sigue solo el apartado del tuyo.

La cadena de conexión no está en el código. El programa lee la variable de entorno `GENTEFIT_BD` y, si no existe, usa SQL Server LocalDB (solo en Windows). Por eso en el repositorio no hay ninguna contraseña.

### Windows

**1. Instalar el SDK de .NET 10**

Descárgalo de https://dotnet.microsoft.com/download/dotnet/10.0 (apartado SDK, instalador x64) y ejecútalo. Para comprobarlo, abre PowerShell y escribe:

```powershell
dotnet --version
```

Tiene que salir un número que empiece por `10.`.

**2. Instalar SQL Server Express LocalDB**

Si tienes Visual Studio 2026, abre el Visual Studio Installer, pulsa «Modificar», ve a «Componentes individuales», marca «SQL Server Express LocalDB» y pulsa «Modificar».

Sin Visual Studio, descarga SQL Server Express desde https://www.microsoft.com/sql-server/sql-server-downloads, ejecútalo, elige «Descargar medios», marca «LocalDB» e instala el fichero `SqlLocalDB.msi` que se descarga.

Para comprobarlo:

```powershell
sqllocaldb info
```

Tiene que salir `MSSQLLocalDB`. Con LocalDB no hay que configurar la variable `GENTEFIT_BD`.

**3. Descargar el proyecto**

```powershell
git clone https://github.com/sr-rizquez/genteFit.git
cd genteFit
```

También se puede descomprimir el ZIP de la entrega y abrir PowerShell dentro de la carpeta `genteFit`.

**4. Instalar la herramienta de migraciones y crear la base de datos**

```powershell
dotnet tool install --global dotnet-ef
dotnet ef database update --project src\GenteFit.Datos
```

Si `dotnet ef` no se reconoce, cierra PowerShell y ábrelo otra vez. Al final tiene que salir `Applying migration '20261024173844_ModeloInicial'` y `Done.`

**5. Ejecutar la web o la demo**

```powershell
$env:GENTEFIT_ADMIN_PASSWORD = "<contraseña-de-8-o-más>"
dotnet run --project src\GenteFit.Web      # web: https://localhost:7094
dotnet run --project src\GenteFit.Demo     # demo de consola
```

Con Visual Studio 2026: abre `src\GenteFit.Demo\GenteFit.Demo.slnx`, haz clic derecho en GenteFit.Demo, «Establecer como proyecto de inicio», y pulsa Ctrl+F5.

### macOS

SQL Server no se instala en macOS, así que se ejecuta en Docker.

**1. Instalar el SDK de .NET 10**

Descarga el instalador para macOS (Arm64 en Mac con Apple Silicon, x64 en Mac con Intel) desde https://dotnet.microsoft.com/download/dotnet/10.0 y ejecútalo. Comprueba en la Terminal:

```bash
dotnet --version
```

**2. Instalar Docker Desktop**

Descárgalo de https://www.docker.com/products/docker-desktop/ y ábrelo. En Mac con Apple Silicon, entra en Settings → General y marca «Use Rosetta for x86_64/amd64 emulation on Apple Silicon». Pulsa «Apply & restart».

**3. Arrancar SQL Server**

Elige una contraseña para el usuario `sa`. Tiene que tener al menos 8 caracteres con mayúsculas, minúsculas y números, y sin `!`, `$` ni `;`. Sustituye `<contraseña>` por ella:

```bash
docker run --platform linux/amd64 -e "ACCEPT_EULA=Y" -e "MSSQL_SA_PASSWORD=<contraseña>" -p 1433:1433 --name gentefit-sql -d mcr.microsoft.com/mssql/server:2022-latest
```

La primera vez tarda unos minutos en descargar la imagen. Comprueba que está en marcha con `docker ps`: tiene que aparecer `gentefit-sql`. Si después reinicias el Mac, vuelve a arrancarlo con `docker start gentefit-sql`.

**4. Guardar la cadena de conexión**

Con la misma contraseña:

```bash
echo 'export GENTEFIT_BD="Server=localhost,1433;Database=GenteFitDB;User Id=sa;Password=<contraseña>;TrustServerCertificate=True;Connect Timeout=5"' >> ~/.zshrc
source ~/.zshrc
```

**5. Descargar el proyecto**

```bash
git clone https://github.com/sr-rizquez/genteFit.git
cd genteFit
```

O descomprime el ZIP de la entrega y entra en la carpeta `genteFit`.

**6. Instalar la herramienta de migraciones y crear la base de datos**

```bash
dotnet tool install --global dotnet-ef
export PATH="$PATH:$HOME/.dotnet/tools"
dotnet ef database update --project src/GenteFit.Datos
```

Al final tiene que salir `Applying migration '20261024173844_ModeloInicial'` y `Done.`

**7. Ejecutar la web o la demo**

```bash
export GENTEFIT_ADMIN_PASSWORD="<contraseña-de-8-o-más>"
dotnet run --project src/GenteFit.Web       # web: https://localhost:7094
dotnet run --project src/GenteFit.Demo      # demo de consola
```

También se puede abrir con Visual Studio Code (extensión C# Dev Kit) o con Rider.

### Linux

Los pasos son los mismos que en macOS, con SQL Server en Docker. Están probados para Ubuntu y Debian.

**1. Instalar el SDK de .NET 10**

En Ubuntu 24.04 o posterior:

```bash
sudo apt-get update
sudo apt-get install -y dotnet-sdk-10.0
```

Si tu distribución no lo tiene en sus repositorios, sigue https://learn.microsoft.com/dotnet/core/install/linux. Comprueba con `dotnet --version`.

**2. Instalar Docker**

```bash
sudo apt-get install -y docker.io
sudo systemctl enable --now docker
sudo usermod -aG docker $USER
```

Cierra la sesión y vuelve a entrar para poder usar `docker` sin `sudo`.

**3. Arrancar SQL Server**

Con la contraseña que elijas (las mismas reglas que en macOS):

```bash
docker run -e "ACCEPT_EULA=Y" -e "MSSQL_SA_PASSWORD=<contraseña>" -p 1433:1433 --name gentefit-sql -d mcr.microsoft.com/mssql/server:2022-latest
```

**4. Guardar la cadena de conexión**

```bash
echo 'export GENTEFIT_BD="Server=localhost,1433;Database=GenteFitDB;User Id=sa;Password=<contraseña>;TrustServerCertificate=True;Connect Timeout=5"' >> ~/.bashrc
source ~/.bashrc
```

**5 a 7. Descargar el proyecto, crear la base de datos y ejecutar la web o la demo**

Igual que en macOS, pasos 5, 6 y 7.

### La web la primera vez

Al arrancar, la web aplica las migraciones pendientes y, si no hay ningún usuario, crea el administrador `admin`. Su contraseña es la de `GENTEFIT_ADMIN_PASSWORD` o, si no está definida, una generada al azar que se muestra en la consola. En modo Development también crea los datos de prueba: las cuentas `encargado`, `recepcion` y `laura` (cliente), con la misma contraseña, además de clientes, monitores y el horario de las próximas dos semanas.

## Si algo falla

| Qué pasa | Qué hacer |
|---|---|
| `dotnet` no se reconoce | Cierra y vuelve a abrir la terminal después de instalar el SDK |
| `dotnet ef` no se reconoce | En macOS y Linux, `export PATH="$PATH:$HOME/.dotnet/tools"`. En Windows, cierra y vuelve a abrir PowerShell |
| Sale `[BD-01]` al arrancar o al consultar | SQL Server no está en marcha. Windows: `sqllocaldb start MSSQLLocalDB`. macOS o Linux: `docker start gentefit-sql` |
| `Login failed for user 'sa'` | La contraseña de `GENTEFIT_BD` no coincide con la del contenedor. Revisa `~/.zshrc` o `~/.bashrc` y abre una terminal nueva |
| El contenedor se para solo nada más arrancar | La contraseña no cumple los requisitos. Bórralo con `docker rm gentefit-sql` y repite el `docker run` con otra |
| En Mac, el contenedor no arranca | Activa Rosetta en Docker Desktop (paso 2 de macOS) |
| `Invalid object name 'cliente'` | Falta crear la base de datos: repite `dotnet ef database update --project src/GenteFit.Datos` |
| Avisos de vulnerabilidades de paquetes NuGet al compilar | Son advertencias, no errores. No impiden ejecutar el programa |

Para dejar la base de datos como recién creada:

```bash
dotnet ef database drop --project src/GenteFit.Datos --force
dotnet ef database update --project src/GenteFit.Datos
```

Si no se puede usar `dotnet ef`, el script `docs/GenteFitDB.sql` crea la misma base de datos desde cualquier cliente de SQL Server (por ejemplo, SQL Server Management Studio o la extensión SQL Server de Visual Studio Code).
