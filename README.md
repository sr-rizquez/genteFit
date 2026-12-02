# GenteFit — FP.452 Técnicas de persistencia de datos con .NET y apps ERP

Proyecto de la asignatura FP.452 (UOC). GenteFit es una cooperativa de centros deportivos que necesita informatizar la reserva de clases dirigidas. Hemos desarrollado una aplicación web de reservas con .NET 10, Entity Framework Core y SQL Server, que intercambia datos con el ERP **Odoo** mediante ficheros **XML** y scripts en **Python**.

## Integrantes

- Robert Jose Junior Rizquez Alicano
- Carlos Torras Consolación
- Argos Anton Panchón

## Estado por producto

| Producto | Qué es | Dónde está |
|---|---|---|
| P1 · Diseño | Pantallas, casos de uso y diagramas UML | Entrega del aula |
| P2 · Capa de datos | EF Core + SQL Server, repositorio, traducción de errores, intercambio XML y prototipos de ORM y XML | `src/GenteFit.Datos`, `src/GenteFit.Demo`, `prototipos/` · [detalle](docs/producto2/PERSISTENCIA_Y_XML.md) |
| P3 · Aplicación | Web MVC de reservas con acceso por roles | `src/GenteFit.Web`, `src/GenteFit.Negocio` |
| P4 · Intercambio con Odoo | Clientes y actividades app ↔ Odoo con XML y Python (XML-RPC) | `src/GenteFit.Negocio/Servicios/ServicioIntercambio.cs`, `odoo/` · [manual](docs/producto4/MANUAL_intercambio_odoo.md) |
| P5 · Funcionalidades del ERP | Configuración de Odoo para GenteFit | En curso |

## Arquitectura

```
                ┌──────────────────┐    ┌──────────────────┐
                │  GenteFit.Web    │    │  GenteFit.Demo   │   Presentación (MVC / consola)
                │  (MVC, roles)    │    │  (consola)       │
                └────────┬─────────┘    └────────┬─────────┘
                         └───────────┬───────────┘
                          ┌──────────▼──────────┐
                          │  GenteFit.Negocio   │   Servicios: reservas, clientes, actividades,
                          │                     │   usuarios, autenticación, intercambio
                          └──────────┬──────────┘
                          ┌──────────▼──────────┐
                          │  GenteFit.Datos     │   Entidades, EF Core, repositorio,
                          │                     │   migraciones, traducción de errores SQL
                          └──────────┬──────────┘
                                     ▼
                                SQL Server

   xml/salida  ──▶  odoo/app_a_odoo.py  ──XML-RPC──▶  Odoo 18 (Contactos, Ventas)
   xml/entrada ◀──  odoo/odoo_a_app.py  ◀──XML-RPC──
```

## Estructura del repositorio

```
genteFit/
  src/
    GenteFit.Datos/       Entidades, configuración Fluent API, errores, repositorio, DbContext y migraciones
    GenteFit.Negocio/     Servicios de negocio, incluido ServicioIntercambio (P4)
    GenteFit.Web/         Aplicación web MVC (P3)
    GenteFit.Demo/        Demo de consola: CRUD de clientes, XML, lotes y pruebas de errores
    GenteFit.Pruebas/     Pruebas unitarias (xUnit)
    GenteFit.PruebasOrm/  Comparativa de código con EF Core, Dapper, ADO.NET y NHibernate
  odoo/                   Docker de Odoo y scripts Python del intercambio (P4)
  prototipos/             Comparativas de ORM y de componentes XML (P2)
  xml/entrada/            Ficheros XML de prueba para importar
  docs/                   Instalación, script SQL y documentación de cada producto
```

## Puesta en marcha rápida

Hace falta el SDK de .NET 10 y un SQL Server. En macOS y Linux, SQL Server va en Docker; en Windows, sirve LocalDB. Los pasos completos para cada sistema están en **[docs/INSTALACION.md](docs/INSTALACION.md)**.

```bash
# 1. SQL Server en Docker (macOS/Linux)
docker run --platform linux/amd64 -e "ACCEPT_EULA=Y" -e "MSSQL_SA_PASSWORD=<contraseña>" \
  -p 1433:1433 --name gentefit-sql -d mcr.microsoft.com/mssql/server:2022-latest

# 2. Conexión y contraseña del administrador inicial (no hay ninguna contraseña en el código)
export GENTEFIT_BD="Server=localhost,1433;Database=GenteFitDB;User Id=sa;Password=<contraseña>;TrustServerCertificate=True;Connect Timeout=5"
export GENTEFIT_ADMIN_PASSWORD="<contraseña-de-8-o-más>"

# 3. Web (crea la base de datos, el usuario admin y, en Development, los datos de prueba)
dotnet run --project src/GenteFit.Web           # https://localhost:7094

# 4. Demo de consola
dotnet run --project src/GenteFit.Demo
```

## La aplicación web (P3)

Acceso con usuario y contraseña (cookie de sesión, HttpOnly y solo HTTPS). Cada rol ve su propio inicio y su menú:

| Rol | Qué puede hacer |
|---|---|
| Administrador | Todo, incluida la gestión de usuarios y el panel con estadísticas |
| Encargado | Actividades, monitores, salas y sesiones (horario) |
| Recepcionista | Clientes, sesiones y reservas en nombre de un cliente |
| Cliente | Ver las clases disponibles, reservar, cancelar y consultar sus reservas |

Reglas de negocio principales: aforo máximo de 16 por sesión con lista de espera, sin reservas duplicadas en la misma sesión y sin dos sesiones en la misma sala a la misma hora. Si SQL Server no responde, la web muestra un aviso (503) con un botón de Reintentar en lugar de una página de error.

Cuentas de prueba (solo en Development, con la contraseña de `GENTEFIT_ADMIN_PASSWORD`): `admin`, `encargado`, `recepcion` y `laura` (cliente).

## La demo de consola

```
CLIENTES                      INTERCAMBIO XML
  1. Alta de cliente            5. Exportar clientes a XML
  2. Baja de cliente            6. Importar clientes desde XML
  3. Consulta de clientes       8. Exportar actividades a XML
  4. Modificación de cliente    9. Ver lotes de intercambio
PRUEBAS
  7. Probar errores de la base de datos
```

Qué hace cada opción y qué resultado da cada fichero de prueba: [docs/producto2/PERSISTENCIA_Y_XML.md](docs/producto2/PERSISTENCIA_Y_XML.md).

## Intercambio con Odoo (P4)

```bash
cd odoo && docker compose up -d                 # Odoo 18 + Postgres 16 en http://localhost:8069
python3 -m venv ../.venv && source ../.venv/bin/activate && pip install -r requirements.txt
cp variables.ejemplo .env                       # URL, base de datos, usuario y clave API de Odoo
set -a; source .env; set +a

python app_a_odoo.py    # último lote de clientes y de actividades → contactos y productos de Odoo
python odoo_a_app.py    # contactos de Odoo → xml/entrada/clientes_odoo.xml (Demo, opción 6)
```

- Clientes ↔ `res.partner` (el DNI va en la Referencia) y actividades → productos de servicio (`product.template`).
- Cada exportación de la app queda registrada como lote en `lote_intercambio`.
- Las importaciones no duplican nada (upsert por clave), los XML se leen protegidos contra XXE y la clave de Odoo nunca se sube al repositorio.

Instalación con capturas, mapeo de campos, errores controlados y pruebas: **[docs/producto4/MANUAL_intercambio_odoo.md](docs/producto4/MANUAL_intercambio_odoo.md)**.

## Pruebas

```bash
dotnet test src/GenteFit.Pruebas
```

Además de las pruebas unitarias, la demo tiene una opción (7) que provoca a propósito los errores de la base de datos, y `xml/entrada/` y `odoo/pruebas/` contienen ficheros XML correctos, con errores, mal formados y con un intento de ataque XXE.

## Documentación

| Documento | Contenido |
|---|---|
| [docs/INSTALACION.md](docs/INSTALACION.md) | Instalación paso a paso en Windows, macOS y Linux, y solución de problemas |
| [docs/producto2/PERSISTENCIA_Y_XML.md](docs/producto2/PERSISTENCIA_Y_XML.md) | Capa de datos, decisiones de diseño, traducción de errores, migraciones, XML y prototipos |
| [docs/producto4/MANUAL_intercambio_odoo.md](docs/producto4/MANUAL_intercambio_odoo.md) | Manual de instalación y uso del intercambio con Odoo |
| `docs/GenteFitDB.sql` | Script SQL de la base de datos completa |
| `docs/seguimiento/` | Seguimiento de aportaciones e incidencias |

## Uso de inteligencia artificial

Hemos utilizado IA generativa como herramienta de apoyo en la revisión de código, la documentación y partes de la implementación. El detalle (herramienta, propósito, prompts y cómo se ha verificado) está en el registro de IA de cada producto en la entrega.
