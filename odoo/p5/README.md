# Producto 5 · GenteFit en Odoo 18

Configuración del ERP para GenteFit: tablas y formularios propios, usuarios y roles, contactos, productos,
fiscalidad y tramitación de pedidos. Todo se carga con scripts, sobre el mismo Odoo del Producto 4.

> Hecho con ayuda de Claude (Anthropic) según el punto 3.7 de los acuerdos grupales. El equipo ha revisado
> el código y lo explica en el vídeo.

## Qué hay en esta carpeta

| Fichero | Para qué |
| --- | --- |
| `preparar_p5.py` | Descarga los módulos OCA, reconstruye la imagen de Odoo y lanza la carga |
| `carga_p5.py` | Carga por XML-RPC, por bloques. Se puede repetir sin que duplique nada |
| `datos_p5.py` | Datos de GenteFit, separados del código: personal, contactos, productos, horario... |
| `../addons/gentefit_erp/` | Módulo propio con las tablas, formularios, roles y tests de GenteFit |
| `../Dockerfile`, `../docker-compose.yml` | Imagen de Odoo con `unidecode` y la carpeta `addons` montada |

Módulos OCA que se descargan (rama 18.0, probados con estos commits):

| Repositorio | Módulos | Commit |
| --- | --- | --- |
| server-ux | `date_range` | 10cbc80 |
| account-financial-tools | `account_fiscal_year`, `account_fiscal_month`, `account_lock_date_update` | c43e680 |
| account-closing | `account_fiscal_year_closing` | 43a4e0b |
| account-financial-reporting | `account_financial_report`, `account_tax_balance` | b9e032f |
| reporting-engine | `report_xlsx` | 1c87441 |
| l10n-spain | `l10n_es_aeat`, `l10n_es_aeat_mod303`, `l10n_es_aeat_mod347`, `l10n_es_vat_book` | b11157d |

Son necesarios porque Odoo 18 Community no trae años fiscales, cierre del ejercicio, libro mayor ni
modelos de la AEAT: en Odoo esas funciones son de la edición Enterprise.

## Cómo ejecutarlo

Requisitos: el instalador del P4 ya ejecutado (`odoo/.env` existe), Docker Desktop abierto y git.

Hay que ejecutarlo **por bloques y haciendo las capturas entre uno y otro**: el pedido del bloque 3 gasta
las existencias de la kettlebell y los cierres finales bloquean 2025.

```
cd odoo
python p5/preparar_p5.py --sin-carga      # 1. módulos OCA + imagen nueva + reinicio
python p5/carga_p5.py modulos             # 2. instala apps y módulos (1-3 min)
python p5/carga_p5.py config              # 3. bloque 1  -> capturas del bloque 1
python p5/carga_p5.py pedido              # 4. bloque 3  -> capturas del bloque 3
python p5/carga_p5.py fiscal              # 5. bloque 2  -> capturas del bloque 2 (hasta la reapertura)
python p5/carga_p5.py cierres             # 6. cierres   -> últimas capturas
python p5/carga_p5.py resumen             # recuento para el informe
```

En Windows, usad el Python del entorno virtual del P4: `..\.venv\Scripts\python.exe` en lugar de `python`.
`config` pide una contraseña para los usuarios de ejemplo. Con ella podéis entrar como Ana (recepción) o
Sergio (monitor) y enseñar en el vídeo que cada rol ve menús distintos.

En el log de Odoo (`docker compose logs odoo`) salen trazas «cannot marshal None»: son botones que no
devuelven nada, el script ya las da por buenas.

Si algo falla, el script dice en qué paso. Se corrige y se vuelve a lanzar el mismo comando.

## Decisiones que conviene explicar en el informe

- **Plan contable.** La base de datos del P4 se creó antes de poner España como país, así que tenía el
  plan genérico en dólares. `config` lo cambia al PGC de pymes 2008 en euros. Odoo solo lo permite si
  no hay asientos contabilizados, y en el P4 no los había.
- **Años.** Hoy es diciembre de 2026, así que el «año anterior» que se cierra es **2025** y el nuevo es **2026**.
  Además se crea el 2027 con sus meses. Odoo no deja bloquear fechas futuras, por eso no se cierra 2026.
- **Periodos.** En Odoo, cerrar un periodo es fijar una fecha de bloqueo. `cierres` la avanza mes a mes
  (enero a noviembre de 2025), luego hace la regularización y el cierre de 2025 sin apertura, y bloquea a 31/12/2025.
- **Datos ficticios.** Los NIF son inventados, con dígito de control válido para que Odoo y la AEAT los acepten.
  Los correos usan el dominio reservado `.test`.

## Lista de capturas (en orden)

### Bloque 1 · después de `config`

1. **Aplicaciones** con GenteFit, Facturación, Ventas, Compra, Inventario y Empleados instaladas.
2. **Ajustes > Técnico > Modelos**, buscar `gentefit`: las 4 tablas nuevas (requiere el modo desarrollador).
   Abrir `gentefit.sesion` y capturar sus campos.
3. **GenteFit > Catálogo > Actividades** (kanban) y el formulario de una actividad.
4. **GenteFit > Catálogo > Salas** y **Monitores**.
5. **GenteFit > Centro > Horario**: ir a la semana siguiente (flecha →). Vista de calendario.
6. **GenteFit > Centro > Listas de espera** > *Zumba 19:00*: 16/16, María 1.ª y Sara 2.ª en espera.
7. Cancelar la reserva de un confirmado (botón ✕) y capturar que **María pasa a confirmada** y Sara queda la 1.ª.
   En el chatter de la reserva de Sara aparece el aviso de cambio de posición.
8. **Ajustes > Usuarios**: los 9 usuarios. Abrir uno de cada rol y capturar la pestaña de permisos
   (desplegable «GenteFit»: Monitor/a < Recepción < Encargado/a < Dirección).
9. **Empleados**: vista de organigrama (jerarquía Laura → Jordi → recepción, monitores y almacén).
10. **Contactos > Configuración > Etiquetas de contacto**: Clientes y Proveedores con sus subcategorías.
11. **Contactos**, agrupado por etiqueta.
12. **Inventario > Configuración > Categorías de productos**: GenteFit / Suplementación, Accesorios...
13. **Inventario > Productos > Productos**, vista de lista agrupada por categoría, con la columna «A mano».
    Se ven la **Kettlebell 12 kg y la Rueda abdominal a 0**.
14. **Facturación > Configuración > Contabilidad > Plan contable**: PGC pymes en euros.

### Bloque 3 · después de `pedido`

15. **Ventas > Pedidos**: S00001 a S00003.
16. Escenario A, **S00001**: pedido, albarán entregado (WH/OUT/00001), factura y pago.
17. Escenario B, **S00002**: entrega parcial (WH/OUT/00002) con el albarán pendiente (backorder) de las kettlebells.
18. **Inventario > Operaciones > Abastecimiento > Reposición**: la regla de la kettlebell y la compra P00001.
19. **Compra > P00001**: confirmado, recepción WH/IN/00001 y factura de FitEquip.
20. Albarán WH/OUT/00003 entregado y factura del resto del pedido.
21. Escenario C: devolución WH/IN/00002 del shaker y su **factura rectificativa**.
22. Escenario D: S00003, venta en el mostrador a María y cobro en efectivo.
23. **Inventario > Informes > Historial de movimientos** (repercusión logística de todo lo anterior).

### Bloque 2 · después de `fiscal`

24. **Facturación > Configuración > Contabilidad > Años fiscales**: 2025, 2026 y 2027.
25. **Ajustes > Técnico > Rangos de fechas**: los 36 periodos mensuales (tipo «Mes fiscal»).
26. **Plan contable**, buscar `572001` y `705001`: las cuentas nuevas. Diario «Banco cuotas».
27. **Facturación > Contabilidad > Asientos contables**: asientos de constitución, cobros, gastos,
    amortización y nómina de noviembre. Abrir la nómina para ver sus 5 apuntes.
28. **Facturación > Proveedores > Facturas**: las dos de NutriSport *Pagadas*; abrir el pago
    único del 30/11/2026 (991,32 €), que concilia las dos facturas.
29. **Facturación > Contabilidad > Cierres de ejercicio > Cierre del ejercicio 2025**: se puede repetir en
    pantalla (Recuperar → Calcular → Contabilizar) para enseñar los 3 asientos: regularización, cierre y
    apertura de 2026. Después, Cancelar para dejarlo reabierto.
30. **Facturación > Contabilidad > Fechas de bloqueo** sin fecha: 2025 reabierto.
31. Informes:
    - **Libro mayor**: Facturación > Informes > Informes de contabilidad OCA > Libro mayor (2026, ver).
    - **AEAT**: Facturación > Declaraciones > AEAT > Modelo 303 (4T 2026) y Modelo 347 (2026),
      y Libros del IVA y del IRPF.
    - **Análisis de las facturas de un cliente**: Facturación > Informes > Análisis de facturas,
      filtrar por *Tecnologías Diagonal S.L.*
    - **Listado de clientes y de proveedores**: Facturación > Clientes > Clientes y Proveedores > Proveedores
      (vista de lista). También sirve Partidas abiertas (OCA).
    - **Productos a reponer**: Inventario > Operaciones > Abastecimiento > Reposición (sale la proteína whey).

### Después de `cierres`

32. **Fechas de bloqueo** a 31/12/2025, y el chatter de la compañía con los cambios mes a mes.
33. **Cierre del ejercicio 2025** contabilizado con 2 asientos (regularización y cierre) y **sin asiento de apertura**.

## Reparto para el vídeo (explicar el código, no solo enseñar Odoo)

| Quién | Qué explica |
| --- | --- |
| Robert | La creación manual de tablas y formularios en Odoo (modelos, campos, vistas, acciones, menús y permisos), los roles (`gentefit_security.xml`, `implied_ids`, regla del monitor) y el bloque 3 (albaranes, backorder, reposición, devolución) |
| Carlos | El módulo `gentefit_erp` (lista de espera con `create` y `_reordenar_espera`, y los tests), `preparar_p5.py` y `carga_p5.py` (XML-RPC, `asegurar`, plan contable) y el bloque 2 (cierre con plantilla, bloqueos, AEAT) |

Cada uno se presenta al empezar su parte.
