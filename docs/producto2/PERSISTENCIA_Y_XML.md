# GenteFit · Producto 2 · Persistencia de datos y XML

Detalle técnico de la capa de acceso a datos (GenteFit.Datos), la demo de consola y el intercambio XML. El resumen del proyecto está en el [README](../../README.md) y la instalación en [docs/INSTALACION.md](../INSTALACION.md).

## La demo de consola

Al ejecutar la demo aparece este menú:

```
GENTEFIT · Gestión de clientes

CLIENTES
  1. Alta de cliente
  2. Baja de cliente
  3. Consulta de clientes
  4. Modificación de cliente

INTERCAMBIO XML
  5. Exportar clientes a XML
  6. Importar clientes desde XML

  8. Exportar actividades a XML
  9. Ver lotes de intercambio

PRUEBAS
  7. Probar errores de la base de datos

  0. Salir

Elige una opción:
```

Los errores salen en rojo y los mensajes correctos en verde. Ningún error cierra el programa.

- **1:** alta de cliente. Los campos con * son obligatorios y cada uno se valida al escribirlo: DNI con la letra correcta, nombre y apellidos solo con letras, email con @ y teléfono solo con números. Escribe 0 para cancelar. DNI válidos para probar: 12345678Z, 11111111H, 22222222J.
- **2:** baja lógica. El cliente no se borra: se le pone la fecha de baja y queda inactivo.
- **3:** lista los clientes con su estado y cuántos están activos.
- **4:** modifica un cliente. Dejar un campo vacío lo conserva.
- **5:** exporta todos los clientes a `xml/salida/clientes_<lote>.xml` y registra el lote (Producto 4).
- **6:** importa un fichero de `xml/entrada/`. Prueba `clientes.xml` (correcto, con acentos y apóstrofes), `clientes_datos_erroneos.xml`, `clientes_mal_formado.xml`, `clientes_codificacion.xml`, `clientes_estructura_cambiada.xml` y un nombre que no exista, por ejemplo `no_existe`.
- **8:** exporta las actividades a `xml/salida/actividades_<lote>.xml` (Producto 4).
- **9:** lista los últimos lotes de intercambio (Producto 4).
- **7:** intenta guardar datos incorrectos sin validarlos, para ver cómo responde la base de datos. No se guarda nada.

Para probar la base de datos no disponible, en macOS o Linux para SQL Server con `docker stop gentefit-sql` y usa la opción 3: sale `[BD-01]` y el programa sigue funcionando. Después, `docker start gentefit-sql`.

## Prototipos

Son los programas con los que comparamos los componentes. Cada uno guarda sus resultados en un `resultados.md` dentro de su carpeta.

Los prototipos XML ejecutan los cinco componentes con los mismos ficheros. No necesitan base de datos:

```bash
dotnet run --project prototipos/xml
```

Los prototipos ORM insertan, leen y buscan clientes con Entity Framework Core, Dapper, LINQ to DB y RepoDB. Usan la misma conexión que la demo, pero crean y borran su propia base de datos (`GenteFitPrototipoOrm`), así que no tocan `GenteFitDB`:

```bash
dotnet run --project prototipos/orm
```

GenteFit.PruebasOrm compara cuánto código pide dar de alta un cliente con Entity Framework Core, Dapper, ADO.NET y NHibernate. Trabaja sobre `GenteFitDB` (hay que haberla creado antes con la migración): cada prueba inserta un cliente llamado PruebaOrm y, al final, los borra todos. Pulsa Intro para cerrarlo:

```bash
dotnet run --project src/GenteFit.PruebasOrm
```


## Capa de persistencia (GenteFit.Datos)

### Qué hemos implementado

Hemos convertido en código el diagrama de clases y el modelo entidad-relación del Producto 1:

- Las 8 entidades del dominio (Usuario, Cliente, Actividad, Monitor, Sala, Sesion, Reserva y LoteIntercambio) y sus 6 enumeraciones (Rol, TipoActividad, NivelIntensidad, EstadoSesion, EstadoReserva y TipoLote).
- Una clase de configuración con Fluent API por cada entidad, que traslada a la base de datos los detalles del modelo entidad-relación: nombres de tabla, longitudes, índices únicos, claves foráneas, la tabla intermedia `monitor_actividad`, restricciones CHECK y datos iniciales.
- El contexto `GenteFitContext` completo, con los 8 `DbSet`.
- Las excepciones de negocio E-01 a E-06 y un traductor que convierte los errores de SQL Server en esas excepciones.
- La interfaz `IRepositorio<T>` y su implementación genérica `RepositorioEF<T>`.
- La migración `ModeloInicial`, que crea la base de datos completa, y el script SQL equivalente en `docs/GenteFitDB.sql`.

### Cómo hemos organizado el proyecto

```
src/GenteFit.Datos/
  Entidades/        Las 8 clases del dominio y los enums (Enums.cs)
  Configuracion/    Una clase IEntityTypeConfiguration por entidad (ClienteConfig, SesionConfig...)
  Errores/          Excepciones.cs y TraductorErroresSql.cs
  Repositorios/     IRepositorio.cs y RepositorioEF.cs
  Migrations/       La migración ModeloInicial (la genera Entity Framework)
  GenteFitContext.cs
docs/
  GenteFitDB.sql    Script SQL de la base de datos completa
```

Todas las clases están en el namespace `GenteFit.Datos`, el mismo que ya usaban la demo y la web, para no tener que cambiar nada en esos proyectos. Las carpetas solo sirven para ordenar.

### Decisiones que hemos tomado

- **Fluent API en lugar de anotaciones de datos.** Así las entidades quedan limpias, solo con los datos del diagrama de clases, y se pueden configurar cosas que las anotaciones no permiten, como el índice filtrado de reservas, el comportamiento al borrar o la tabla `monitor_actividad`.
- **Nombres en snake_case, como en el modelo ER.** Hemos usado el paquete `EFCore.NamingConventions`, que convierte automáticamente columnas, claves e índices (`FechaHoraInicio` pasa a `fecha_hora_inicio`). Los nombres de las tablas se fijan con `ToTable()` para que estén en singular, como en el ER (`cliente`, `lote_intercambio`). Descartamos poner cada nombre a mano con `HasColumnName` porque eran unas 60 líneas más y fáciles de equivocar.
- **NVARCHAR en lugar de VARCHAR.** El ER indica `VARCHAR`, pero mantenemos `NVARCHAR` (Unicode) para que se guarden bien acentos, «ñ», «ç» y apóstrofes, que es lo que pide la rúbrica. Los datos iniciales ya los incluyen a propósito: «Sala Montjuïc», «Sala d'Spinning», «Núñez O'Connor».
- **Enums guardados como texto.** En la base de datos se ve `CONFIRMADA` en lugar de `0`, y reordenar un enum no estropea los datos guardados.
- **Identificadores.** Cada tabla tiene un `id` numérico como clave primaria, y las claves naturales (DNI y email del cliente, email del monitor, nombre de sala, código de lote) son índices únicos.
- **Hemos sustituido la migración `InitialCreate` por `ModeloInicial`.** La anterior solo creaba una tabla `Clientes` con otras columnas, y como aún no había datos reales era más limpio empezar con una única migración que refleje el modelo del P1.
- **Hemos añadido la excepción de E-06** (`ActividadConSesionesException`), que estaba en la tabla de errores del P1 pero no en el diagrama de excepciones, y una `BaseDatosException` para los errores técnicos (BD-01 a BD-04).

### Qué garantiza la base de datos

| Regla | Cómo se garantiza | Error |
|---|---|---|
| DNI y email del cliente no se repiten | Índices únicos en `dni` y `email` | E-04 |
| No hay dos sesiones en la misma sala a la misma hora | Índice único `(id_sala, fecha_hora_inicio)` | E-05 |
| Un cliente no tiene dos reservas vivas en la misma sesión | Índice único filtrado `(id_sesion, id_cliente) WHERE estado <> 'CANCELADA'` | E-01 |
| No se borra una actividad, sala o monitor con sesiones | `OnDelete(DeleteBehavior.Restrict)` en las claves foráneas de `sesion` | E-06 |
| La duración y el aforo son mayores que 0 | Restricciones CHECK `ck_actividad_duracion` y `ck_sala_aforo` | BD-03 |

### Cómo se traducen los errores

Si SQL Server rechaza una operación, lanza una `SqlException` con un mensaje técnico en inglés. `GenteFitContext` sobrescribe `SaveChanges` para capturarla y `TraductorErroresSql` la convierte en una excepción de GenteFit con su código y un mensaje en español, según el número de error y el nombre del índice o la restricción:

| Error de SQL Server | Excepción | Código |
|---|---|---|
| 2601 / 2627 en el índice de sesión | `SolapamientoSesionException` | E-05 |
| 2601 / 2627 en el índice de reserva | `ReservaDuplicadaException` | E-01 |
| 2601 / 2627 en cualquier otro índice único | `DatosDuplicadosException` | E-04 |
| 515: falta un dato obligatorio (columna `NOT NULL`) | `BaseDatosException` | E-04 |
| 2628 / 8152: el valor es más largo de lo que admite la columna (por ejemplo, un DNI de más de 9 caracteres) | `BaseDatosException` | BD-05 |
| 547 al borrar una actividad con sesiones | `ActividadConSesionesException` | E-06 |
| 547 al borrar otro registro con dependencias | `BaseDatosException` | BD-02 |
| 547 por una restricción CHECK | `BaseDatosException` | BD-03 |
| 547 por una clave foránea inexistente | `BaseDatosException` | BD-04 |
| Errores de conexión (servidor apagado o inaccesible, tiempo agotado, login incorrecto) | `BaseDatosException` | BD-01 |
| Cualquier otro (el mensaje incluye el texto original de SQL Server) | `BaseDatosException` | BD-99 |

Todas heredan de `GenteFitException`, que tiene la propiedad `Codigo`, así que basta con un `catch (GenteFitException ex)` para atraparlas. El error original queda guardado en `InnerException`. `RepositorioEF<T>` también traduce los errores que saltan al consultar, por ejemplo si la base de datos no está disponible.

### Cómo se usa el repositorio

```csharp
using var contexto = new GenteFitContext();
var clientes = new RepositorioEF<Cliente>(contexto);

var cliente = clientes.ObtenerPorId(1);          // obtener
var activos = clientes.Listar(c => c.Activo);    // consultar con filtro
clientes.Anyadir(new Cliente { Dni = "12345678Z", Nombre = "Ana", Apellidos = "García", Email = "ana@correo.com" });
contexto.SaveChanges();                          // grabar
```

`Anyadir`, `Actualizar` y `Eliminar` solo apuntan el cambio; se guarda todo junto, en una transacción, al llamar a `SaveChanges()`.

### Conexión a la base de datos

`GenteFitContext` lee la cadena de conexión de la variable de entorno `GENTEFIT_BD`. Si no existe, usa LocalDB. Así el mismo código funciona en todos los equipos y no hay ninguna contraseña en el repositorio. Los pasos para cada sistema están en «Cómo ejecutar el programa».

### Migraciones

Las migraciones las crea una sola persona del grupo, para que no se dupliquen ni entren en conflicto; los cambios de modelo se piden en el grupo. El resto solo las aplica con `dotnet ef database update`. Cada migración nueva va acompañada del script SQL regenerado:

```bash
dotnet ef migrations script --project GenteFit.Datos -o ../docs/GenteFitDB.sql
```

La base de datos no se sube al repositorio. Lo que se comparte es el código y las migraciones, y cada uno crea su propia base de datos con ellas.

### Cómo se adaptó la demo

- Cada opción del menú está dentro de un `try` / `catch (GenteFitException)` que muestra el código y el mensaje en rojo y vacía el `ChangeTracker`, para que un guardado fallido no afecte a la siguiente operación.
- Todas las opciones usan `RepositorioEF<Cliente>` en lugar de acceder directamente al contexto, así los errores de conexión también salen traducidos.
- El alta y la modificación validan cada campo antes de guardarlo. El DNI o el email repetidos no se pueden comprobar al escribir, así que los rechaza la base de datos (E-04): el programa valida el formato y la base de datos garantiza que no se repitan.
- La opción 7 guarda a propósito datos sin validar para enseñar la reacción de la base de datos: dato obligatorio vacío (E-04), valor demasiado largo (BD-05), DNI repetido (E-04), clave foránea inexistente (BD-04), restricción CHECK (BD-03) y borrar una actividad con sesiones (E-06).

## Intercambio XML

Hemos usado LINQ to XML (`XDocument`), que viene incluido en .NET. Los ficheros están en la carpeta `xml` del repositorio, que el programa busca subiendo desde su carpeta de ejecución, así que funciona igual con `dotnet run` y con Visual Studio:

```
xml/
  entrada/                       Ficheros de prueba para importar (se suben al repositorio)
    clientes.xml                   3 clientes correctos, con acentos, ñ, ç y apóstrofes
    clientes_datos_erroneos.xml    8 clientes: 1 correcto y 7 con un error distinto cada uno
    clientes_mal_formado.xml       Un & sin escapar y una etiqueta sin cerrar
    clientes_codificacion.xml      Guardado en ISO-8859-1 pero declara UTF-8
    clientes_estructura_cambiada.xml  Elementos en otro orden y datos que GenteFit no conoce
  salida/                        Lo que genera la exportación (excluido en .gitignore)
    clientes_CLI-….xml  actividades_ACT-….xml
```

### Exportación

Escribe todos los clientes en `xml/salida/clientes_<lote>.xml` (desde el Producto 4 lo hace `ServicioIntercambio`, que además registra el lote), en UTF-8, con el DNI como atributo y el resto de datos como elementos. Los campos vacíos (teléfono, fecha de baja) no se escriben. `XDocument` escapa automáticamente los caracteres especiales de XML (`&`, `<`, `>`), y los acentos y apóstrofes se guardan tal cual.

### Importación

Distingue dos niveles de error:

- **Errores que impiden leer el fichero:** no se importa nada y se muestra el error.
- **Errores en un cliente concreto:** se descarta ese cliente, indicando su línea en el fichero y el motivo, y se importan los demás. Cada cliente se guarda por separado, así que uno incorrecto no impide guardar el resto.

Cada cliente se valida con las mismas reglas que el alta. La importación solo añade clientes nuevos: si un DNI ya existe en la base de datos o está repetido en el fichero, el cliente se descarta y los datos que ya había no se modifican. Por eso importar el mismo fichero dos veces no duplica nada.

El fichero se abre con `DtdProcessing.Prohibit` para evitar ataques XXE, y con `LoadOptions.SetLineInfo` para poder indicar la línea de cada error.

| Error | Código |
|---|---|
| El fichero no existe, no hay permiso para leerlo o no se puede abrir | X-01 |
| El XML está mal formado o tiene una codificación incorrecta (indica línea y posición) | X-02 |
| La raíz del fichero no es `<clientes>` | X-03 |
| No se puede escribir el fichero exportado | X-04 |

Resultado de los ficheros de prueba:

| Fichero | Resultado |
|---|---|
| `clientes.xml` | Importados 3 de 3 |
| `clientes_datos_erroneos.xml` | Importado 1 de 8; se descartan la letra del DNI incorrecta, el nombre con números, el email que falta, el email sin @, el teléfono con letras, el DNI que falta y el DNI repetido |
| `clientes_mal_formado.xml` | X-02 en la línea 5 |
| `clientes_codificacion.xml` | X-02: carácter no válido en la codificación |
| `clientes_estructura_cambiada.xml` | Importados 2 de 2: se ignoran los elementos y atributos desconocidos y el orden no importa |
| `no_existe.xml` | X-01 |
| `clientes.xml` por segunda vez | Importados 0 de 3: ya existen |

## Documentación adicional

- Comparativa de ORM y componentes XML y justificación: PDF `producto2Justificacion(P59)` de la entrega.
- Resultados de los prototipos: `prototipos/orm/resultados.md` y `prototipos/xml/resultados.md`.
- Vídeo demostrativo: enlace en el documento `producto2VideoDemo(P59)` de la entrega.
