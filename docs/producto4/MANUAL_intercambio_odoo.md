# GenteFit · Producto 4 · Intercambio de datos con Odoo

Manual de instalación y de uso del intercambio de datos entre la app GenteFit (.NET) y el ERP Odoo, en las dos direcciones, con ficheros XML y scripts en Python.

Qué se intercambia:

| Dato | App → Odoo | Odoo → App |
|---|---|---|
| Clientes | Contactos (`res.partner`) | Sí: clientes dados de alta en Odoo |
| Actividades | Productos de tipo servicio (`product.template`) | No: el catálogo se mantiene en la app |

## 1. Cómo funciona

```
 App GenteFit (.NET + SQL Server)                                     Odoo 18
 ┌────────────────────────────────┐  xml/salida/clientes_CLI-….xml    ┌───────────────┐  XML-RPC  ┌──────────────────┐
 │ Demo 5: Exportar clientes      │ ───────────────────────────────▶ │               │ ────────▶ │ Contactos        │
 │ Demo 8: Exportar actividades   │  xml/salida/actividades_ACT-….xml │ app_a_odoo.py │           │ Ventas/Productos │
 │   (ServicioIntercambio +       │ ───────────────────────────────▶ │               │           │                  │
 │    tabla lote_intercambio)     │                                   └───────────────┘           │                  │
 │ Demo 6: Importar clientes      │ ◀─────────────────────────────── ┌───────────────┐ ◀──────── │                  │
 │ Demo 9: Ver lotes              │  xml/entrada/clientes_odoo.xml    │ odoo_a_app.py │  XML-RPC  └──────────────────┘
 └────────────────────────────────┘                                   └───────────────┘
```

- **El XML es el contrato** entre los dos sistemas. La app no sabe nada de Odoo y Odoo no sabe nada de la app. Los scripts de Python hacen de traductores.
- **Cada exportación de la app es un lote.** `ServicioIntercambio` (capa de negocio) genera el fichero con un código único (`CLI-aaaammdd-hhmmss` o `ACT-…`) y guarda en la tabla `lote_intercambio` el tipo, las fechas, el fichero, el número de registros y el usuario que lo hizo. Si no se puede registrar el lote, se borra el fichero: nunca queda uno sin el otro.
- **El fichero de vuelta tiene el mismo formato que `xml/entrada/clientes.xml`**, así que la app lo importa con el importador que ya existía (opción 6), que valida cada campo y descarta los DNI que ya existen.
- Los scripts hablan con Odoo por **XML-RPC**, la API externa estándar de Odoo: `/xmlrpc/2/common` para autenticarse y `/xmlrpc/2/object` para llamar al ORM (`search`, `create`, `write`, `search_read`).

### Mapeo de campos

**Clientes ↔ `res.partner`**

| App (XML) | Odoo | Notas |
|---|---|---|
| `@dni` | `ref` (Referencia) | Clave del intercambio: identifica al cliente en los dos sistemas. |
| `apellidos` + `nombre` | `name` | Se guarda como **"Apellidos, Nombre"**. La coma permite separarlos a la vuelta sin ambigüedad (p. ej. "O'Connor Puig, María José"). |
| `email` | `email` | Obligatorio. |
| `telefono` | `phone` | Opcional. |
| `activo` | `active` | `false` archiva el contacto en Odoo. Los archivados no vuelven a la app. |

**Actividades → `product.template`**

| App (XML) | Odoo | Notas |
|---|---|---|
| `@codigo` (`GF-ACT-0001`…) | `default_code` (Referencia interna) | Clave del intercambio. Se calcula a partir del Id de la actividad. |
| `nombre` | `name` | |
| `tipo`, `intensidad`, `duracionMinutos`, `descripcion` | `description_sale` | Texto de venta del producto. |
| `activa` | `active` | |
| — | `type = service`, `sale_ok = true`, `purchase_ok = false` | Una clase dirigida es un servicio que se vende. |

El **precio** no se envía: la app no lo tiene, y así no se pisa el que se defina en Odoo (Producto 5).

## 2. Requisitos

- Docker Desktop (o Docker Engine con el plugin `compose`).
- Python 3.10 o superior.
- La app GenteFit con su base de datos. La Demo necesita que exista al menos un usuario administrador o encargado para firmar los lotes. Lo crea la web la primera vez que arranca (ver `README.md` de la raíz).

## 3. Instalación

### Instalación automática (recomendada)

Desde la carpeta `odoo/`, un solo paso hace todo lo de los apartados 3.1 a 3.5: levanta Postgres y Odoo, crea la base de datos `gentefit` en español con Contactos y Ventas, configura el administrador y la empresa, genera una clave API de un año, crea el entorno virtual de Python y guarda la configuración en `odoo/.env`.

```bash
cd odoo
./instalar.sh          # Windows: instalar.bat   (o: python3 instalar.py)
./intercambio.sh       # Windows: intercambio.bat → menú del intercambio
```

Se puede volver a ejecutar: si la base de datos ya existe no la toca y solo renueva la clave API. Los apartados siguientes explican la instalación manual, paso a paso, por si se quiere hacer a mano.

Pruebas unitarias (no necesitan Odoo): `cd odoo && ../.venv/bin/python -m unittest discover -s tests -v`

### 3.1 Levantar Odoo

```bash
cd odoo
docker compose config        # valida el YAML sin arrancar nada
docker compose up -d         # arranca Postgres y Odoo en segundo plano
docker compose logs -f odoo  # espera a "HTTP service (werkzeug) running", luego Ctrl+C
```

`docker-compose.yml` define dos servicios: `db` (Postgres 16) y `odoo` (Odoo 18). Odoo encuentra Postgres por el nombre del servicio (`HOST: db`) dentro de la red que crea Compose. Los volúmenes `db-data` y `odoo-data` conservan los datos entre reinicios. Las contraseñas `odoo/odoo` son **solo para desarrollo local**.

> En un Mac con chip Apple, si aparece `no matching manifest for linux/arm64`, añade `platform: linux/amd64` debajo de `image: odoo:18`.

### 3.2 Crear la base de datos

Abre http://localhost:8069. Como no hay ninguna base de datos, Odoo muestra el gestor de bases de datos:

![Formulario vacío](img/01_formulario_crear_bd_vacio.png)

Rellénalo así y pulsa **Create database**. Tarda uno o dos minutos.

- **Master Password:** la que propone Odoo (apúntala; se pide para copiar, borrar o restaurar bases de datos).
- **Database Name:** `gentefit`
- **Email:** `admin` (es el usuario para entrar) · **Password:** la que quieras.
- **Language:** Español · **Country:** España · **Demo Data:** sin marcar.

![Formulario relleno](img/02_formulario_crear_bd_relleno.png)

Cuando termina, aparece la pantalla de acceso. Entra con `admin` y tu contraseña.

![Pantalla de acceso](img/03_odoo_recien_creado.png)

### 3.3 Instalar Contactos y Ventas

En el menú **Aplicaciones**, activa **Contactos** (para los clientes) y **Ventas** (para los productos donde van las actividades).

![Buscar Contactos](img/04_apps_buscar_contactos.png)

### 3.4 Crear una clave API

Los scripts se identifican con una **clave API** y no con la contraseña: se puede revocar sin cambiar la contraseña, y sirve aunque el usuario tenga la verificación en dos pasos activada.

1. Avatar de arriba a la derecha → **Preferencias**.

   ![Menú de usuario](img/06a_menu_usuario.png)

2. Pestaña **Seguridad de la cuenta** → **Nueva clave de API**.

   ![Seguridad de la cuenta](img/06_seguridad_cuenta_claves_api.png)

3. Confirma tu contraseña.

   ![Confirmar contraseña](img/07_confirmar_contrasena.png)

4. Ponle un nombre claro (p. ej. `genteFit-intercambio`). **Ojo con la duración: por defecto es 1 día.** Elige una más larga mientras dure el proyecto, o tendrás que crear otra cada día.

   ![Nombre de la clave](img/08_nombre_clave_api.png)

5. Copia la clave. **Solo se muestra esta vez.**

   ![Clave generada](img/09_clave_api_generada.png)

   *(La clave de la captura es de un entorno de pruebas que ya no existe.)*

### 3.5 Preparar Python

Desde la raíz del repositorio:

```bash
python3 -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r odoo/requirements.txt   # defusedxml

cp odoo/variables.ejemplo odoo/.env    # y pon tu clave API en ODOO_KEY
set -a; source odoo/.env; set +a       # carga las variables en la terminal
```

`odoo/.env` y `.venv/` están en el `.gitignore`: **la clave nunca se sube a Git**.

## 4. Uso

### 4.1 Exportar desde la app

En `GenteFit.Demo` (`dotnet run --project src/GenteFit.Demo`):

- **5. Exportar clientes a XML**
- **8. Exportar actividades a XML**
- **9. Ver lotes de intercambio**

```
Lote CLI-20261202-185058: exportados 2 clientes a xml/salida/clientes_CLI-20261202-185058.xml
Lote ACT-20261202-185058: exportadas 6 actividades a xml/salida/actividades_ACT-20261202-185058.xml

Código               Tipo         Generado           Reg.  Usuario      Fichero
ACT-20261202-185058  ACTIVIDADES  02/12/2026 18:50     6  admin        xml/salida/actividades_ACT-20261202-185058.xml
CLI-20261202-185058  CLIENTES     02/12/2026 18:50     2  admin        xml/salida/clientes_CLI-20261202-185058.xml
```

Ejemplo de fichero de actividades:

```xml
<actividades lote="ACT-20261202-185058" exportado="2026-12-02T18:50:58" total="6">
  <actividad codigo="GF-ACT-0004">
    <nombre>Yoga</nombre>
    <tipo>YOGA</tipo>
    <intensidad>BAJA</intensidad>
    <duracionMinutos>60</duracionMinutos>
    <descripcion>Estiramientos y respiración para todos los niveles</descripcion>
    <activa>true</activa>
  </actividad>
  …
</actividades>
```

### 4.2 De la app a Odoo

```bash
cd odoo
python app_a_odoo.py                      # el último lote de clientes y el último de actividades
python app_a_odoo.py fichero1.xml [...]   # o los ficheros que le digas
```

```
Conectado a Odoo 18.0-20261124 · base de datos 'gentefit' · uid 2

== xml/salida/clientes_CLI-20261202-185058.xml
Leyendo 2 clientes del lote CLI-20261202-185058
Hecho: 2 creados, 0 actualizados, 0 descartados.

== xml/salida/actividades_ACT-20261202-185058.xml
Leyendo 6 actividades del lote ACT-20261202-185058
Hecho: 6 creados, 0 actualizados, 0 descartados.
```

El script mira la raíz de cada XML (`<clientes>` o `<actividades>`) para saber qué hacer con él. Si se vuelve a ejecutar con los mismos ficheros, **no duplica nada**: busca cada registro por su clave (DNI o código, también entre los archivados) y lo actualiza.

```
Hecho: 0 creados, 2 actualizados, 0 descartados.
Hecho: 0 creados, 6 actualizados, 0 descartados.
```

Resultado en Odoo:

![Contactos en Odoo](img/10_contactos_importados_desde_app.png)

![Actividades como productos](img/12_actividades_como_productos.png)

![Detalle de una actividad](img/13_actividad_yoga_en_odoo.png)

### 4.3 De Odoo a la app

Un cliente dado de alta en Odoo vuelve a la app si es una persona (no una empresa ni un usuario de Odoo), está activo y tiene el DNI en **Ventas y compras → Varios → Referencia**:

![Referencia con el DNI](img/11_contacto_creado_en_odoo_con_referencia.png)

```bash
cd odoo
python odoo_a_app.py        # genera xml/entrada/clientes_odoo.xml
```

```
Conectado a Odoo 18.0-20261124 · base de datos 'gentefit' · uid 2
Exportados 4 clientes a .../xml/entrada/clientes_odoo.xml
  Aviso. DNI 12345678Z repetido en Odoo (García López, Laura / Vidal Mas, Laia): no se exporta. Corrígelo en Odoo.
  Sin exportar. Pere Martí Roca: no tiene DNI en 'Referencia interna'.
Ahora impórtalo en la app: GenteFit.Demo, opción 6, fichero clientes_odoo.xml
```

Después, en `GenteFit.Demo` → **6. Importar clientes desde XML** → escribe `clientes_odoo.xml`. La app crea los clientes nuevos y descarta, indicando la línea, los que no pasan la validación o ya existen:

```
Importados 3 de 6 clientes desde clientes_odoo.xml.
  Descartado. Línea 9: ya existe un cliente con el DNI 87654321X.
  Descartado. Línea 15: ya existe un cliente con el DNI 12345678Z.
```

Si se importa otra vez el mismo fichero, no se duplica nada:

```
Importados 0 de 4 clientes desde clientes_odoo.xml.
  Descartado. Línea 3: ya existe un cliente con el DNI 11111111H.
  …
```

*(En la primera importación, el fichero todavía tenía dos contactos con el mismo DNI. Por eso se añadió el aviso de DNI repetido que se ve más arriba.)*

## 5. Errores controlados

| Situación | Qué pasa |
|---|---|
| Odoo apagado | `ERROR: No se puede conectar con Odoo en http://localhost:8069 ... ¿Está arrancado?` |
| Clave API mal o caducada | `ERROR: Usuario o clave API incorrectos` |
| Faltan variables de entorno | `ERROR: Faltan variables de entorno: ODOO_KEY` |
| No hay ficheros exportados | `ERROR: no hay ficheros en xml/salida. Exporta antes desde la app` |
| Falta la app de Odoo necesaria | `ERROR: Odoo no tiene el modelo product.template. Instala la app Ventas.` |
| El fichero no existe | `ERROR: no existe el fichero ...` |
| XML mal formado o con otra codificación | `ERROR: el XML está mal formado (...)`. No se importa nada de ese fichero. |
| XML con DTD o entidades externas (ataque XXE) | Se rechaza (`defusedxml`). Prueba: `odoo/pruebas/xxe.xml` |
| Raíz desconocida | `ERROR: la raíz es <x> y debería ser <clientes> o <actividades>` |
| Registro sin un campo obligatorio, o clave repetida en el fichero | Se descarta solo ese registro; los demás se procesan. |
| Odoo rechaza un registro | Se descarta solo ese registro, con el mensaje de Odoo. |
| Dos contactos de Odoo con el mismo DNI | No se exporta ninguno y se avisa (Odoo no obliga a que la Referencia sea única). |
| Contacto de Odoo con email pero sin DNI | No se exporta y se avisa para completarlo. |
| La app no puede escribir el fichero | `[X-04] No se puede escribir el fichero ...`. No se registra el lote. |
| No hay administrador ni encargado en la app | `[X-05] No hay ningún administrador ni encargado activo para registrar el lote ...` |

`app_a_odoo.py` termina con código 1 si ha habido errores o descartes y con 0 si todo ha ido bien, para poder usarlo en un script o en una tarea programada (`cron`).

## 6. Ficheros

| Fichero | Qué es |
|---|---|
| `src/GenteFit.Negocio/Servicios/ServicioIntercambio.cs` | Exporta clientes y actividades a XML y registra cada lote en `lote_intercambio` |
| `src/GenteFit.Demo/Program.cs` | Opciones 5 (clientes), 8 (actividades) y 9 (lotes) |
| `odoo/docker-compose.yml` | Odoo 18 + Postgres 16 para desarrollo |
| `odoo/conexion_odoo.py` | Conexión y autenticación XML-RPC, compartida por los dos scripts |
| `odoo/app_a_odoo.py` | App → Odoo (crea o actualiza contactos y productos) |
| `odoo/odoo_a_app.py` | Odoo → app (genera el XML para el importador C#) |
| `odoo/requirements.txt` | Dependencias de Python |
| `odoo/variables.ejemplo` | Plantilla de configuración (sin secretos) |
| `odoo/pruebas/` | XML de prueba: exportación de clientes, XXE y mal formado |

## 7. Pruebas realizadas

Hechas con Odoo 18 y SQL Server 2022 en Docker, la app compilada con .NET 10 y los datos de prueba de la web:

- Demo 5 y 8: genera los dos ficheros y registra 2 lotes (los muestra la opción 9).
- `app_a_odoo.py`: 2 clientes y 6 actividades creados; al repetir, 2 + 6 actualizados y ninguno duplicado.
- Ficheros con errores (cliente sin email, XXE, mal formado): se descarta lo que toca y se procesa el resto.
- `odoo_a_app.py` + Demo 6: los clientes nuevos de Odoo entran en la app; los que ya existían se descartan con su línea.
- DNI repetido en Odoo y contactos sin DNI: avisados y no exportados.

## 8. Limitaciones y mejoras

- Las **reservas** no se intercambian. Encajan con el Producto 5 (por ejemplo, como pedidos de venta de la actividad para el cliente).
- La exportación está en la Demo de consola. Al estar en `ServicioIntercambio`, se puede añadir a la web con un botón para el administrador sin tocar la lógica.
- Un contacto creado a mano en Odoo sin la coma ("Nombre Apellidos") se separa por el primer espacio, y el script avisa de ello.
- XML-RPC sigue funcionando en Odoo 18. Odoo ha anunciado una API JSON nueva para versiones futuras. El cambio estaría solo en `conexion_odoo.py`.
