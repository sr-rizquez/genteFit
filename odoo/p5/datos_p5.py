"""Datos de GenteFit que el Producto 5 lleva a Odoo (todos ficticios).

Separados del código para que el informe pueda citarlos tal cual (propuesta de elementos de la BD)
y para poder cambiarlos sin tocar la lógica de carga.
Los NIF/CIF son inventados, con dígito de control válido para que Odoo y los modelos AEAT los acepten.
"""

EMPRESA = {
    "name": "GenteFit",
    "street": "Carrer de la Marina, 120",
    "zip": "08013",
    "city": "Barcelona",
    "vat": "ESB65318420",
    "email": "administracion@gentefit.test",
    "phone": "+34 931 000 100",
    "website": "https://gentefit.test",
    "company_registry": "Registro Mercantil de Barcelona, tomo 0000, hoja B-000000",
}

# ---------------------------------------------------------------- personal y roles
# rol -> grupos de Odoo (xmlid). Los cuatro de GenteFit son jerárquicos (cada uno incluye al anterior).
ROLES = {
    "direccion": ["gentefit_erp.group_direccion"],
    "encargado": ["gentefit_erp.group_encargado"],
    "recepcion": ["gentefit_erp.group_recepcion"],
    "monitor": ["gentefit_erp.group_monitor"],
    # roles transversales, con permisos de las apps estándar
    "administracion": ["gentefit_erp.group_recepcion", "account.group_account_manager",
                       "account.group_account_user", "purchase.group_purchase_user"],
    "almacen": ["gentefit_erp.group_monitor", "stock.group_stock_manager", "purchase.group_purchase_user"],
}

DEPARTAMENTOS = ["Dirección", "Recepción", "Actividades dirigidas", "Administración", "Almacén"]

# login, nombre, rol, puesto, departamento, responsable (login), actividades que imparte (códigos)
PERSONAL = [
    ("laura.martin", "Laura Martín Vidal", "direccion", "Directora del centro", "Dirección", None, []),
    ("jordi.puig", "Jordi Puig Serra", "encargado", "Encargado del centro", "Dirección", "laura.martin", []),
    ("elena.ruiz", "Elena Ruiz Navarro", "administracion", "Responsable de administración", "Administración", "laura.martin", []),
    ("ana.lopez", "Ana López Martí", "recepcion", "Recepcionista (mañanas)", "Recepción", "jordi.puig", []),
    ("marc.soler", "Marc Soler Font", "recepcion", "Recepcionista (tardes)", "Recepción", "jordi.puig", []),
    ("pau.ferrer", "Pau Ferrer Roca", "almacen", "Responsable de tienda y almacén", "Almacén", "jordi.puig", []),
    ("sergio.gomez", "Sergio Gómez Ibáñez", "monitor", "Monitor de sala", "Actividades dirigidas", "jordi.puig", ["BPUMP", "BCOMBAT"]),
    ("nuria.vidal", "Núria Vidal Costa", "monitor", "Monitora de cuerpo y mente", "Actividades dirigidas", "jordi.puig", ["YOGA", "CORE"]),
    ("ivan.torres", "Iván Torres Mora", "monitor", "Monitor de ciclo y baile", "Actividades dirigidas", "jordi.puig", ["SPIN", "ZUMBA"]),
]

# ---------------------------------------------------------------- categorías de contactos
CATEGORIAS_CONTACTO = {
    "Clientes": ["Socio cuota mensual", "Socio cuota anual", "Empresa con convenio", "Cliente de tienda"],
    "Proveedores": ["Suplementación y nutrición", "Equipamiento deportivo", "Textil y accesorios",
                    "Servicios y mantenimiento"],
}

# nombre, NIF, categoría, ciudad, email
PROVEEDORES = [
    ("NutriSport Distribuciones S.L.", "ESB65328429", "Suplementación y nutrición", "Sabadell", "pedidos@nutrisport.test"),
    ("FitEquip Iberia S.L.", "ESB65338428", "Equipamiento deportivo", "Valencia", "ventas@fitequip.test"),
    ("TexActive Textil S.L.", "ESB65348427", "Textil y accesorios", "Terrassa", "comercial@texactive.test"),
    ("Mantenimientos Clima Norte S.L.", "ESB65358426", "Servicios y mantenimiento", "Badalona", "avisos@climanorte.test"),
]

EMPRESAS_CLIENTE = [
    ("Tecnologías Diagonal S.L.", "ESB65368425", "Empresa con convenio", "Barcelona", "rrhh@tecdiagonal.test"),
    ("Club Atletisme Poblenou", "ESB65378424", "Empresa con convenio", "Barcelona", "club@atletismepoblenou.test"),
]

# María y Sara son las del ejemplo de lista de espera del enunciado del Producto 1
SOCIOS = [
    ("María García López", "Socio cuota mensual"), ("Sara Romero Gil", "Socio cuota mensual"),
    ("Oriol Bosch Ruiz", "Socio cuota anual"), ("Anna Casas Pujol", "Socio cuota mensual"),
    ("Elena Castro Ibáñez", "Socio cuota anual"), ("Àlex Moreno Pérez", "Socio cuota mensual"),
    ("Pau Herrero Soto", "Socio cuota mensual"), ("Laia Sánchez Rius", "Socio cuota anual"),
    ("Jordi Martí Coll", "Socio cuota mensual"), ("Clara Molina Ortega", "Socio cuota mensual"),
    ("Irene Moreno Díaz", "Socio cuota anual"), ("Sergi Navarro Ruiz", "Socio cuota mensual"),
    ("Núria Puig Serra", "Socio cuota mensual"), ("David Vidal Font", "Socio cuota anual"),
    ("Marta Roca Gil", "Socio cuota mensual"), ("Carla Ferrer Mas", "Socio cuota mensual"),
    ("Xavier Pons Vila", "Socio cuota anual"), ("Lucía Ortiz Sanz", "Socio cuota mensual"),
    ("Hugo Blanco Prat", "Cliente de tienda"), ("Paula Serra Camps", "Socio cuota mensual"),
]

# ---------------------------------------------------------------- productos
CATEGORIAS_PRODUCTO = {
    "Suplementación": ["Barritas de proteínas", "Bebidas energéticas e isotónicas", "Proteína en polvo"],
    "Accesorios": ["Botellas y shakers", "Guantes y muñequeras", "Toallas"],
    "Material de fitness": ["Mancuernas y pesas", "Esterillas y yoga", "Bandas elásticas"],
    "Servicios": ["Cuotas y bonos", "Entrenamiento personal"],
}

# código, nombre, subcategoría, PVP, coste, IVA (21/10), existencias iniciales, proveedor, (mín, máx) reposición
PRODUCTOS = [
    ("SUP-BAR-CHO", "Barrita de proteínas chocolate 60 g", "Barritas de proteínas", 2.50, 1.05, 10, 120, "NutriSport Distribuciones S.L.", (40, 150)),
    ("SUP-BAR-COO", "Barrita de proteínas cookies 60 g", "Barritas de proteínas", 2.50, 1.05, 10, 80, "NutriSport Distribuciones S.L.", (40, 150)),
    ("SUP-ISO-LIM", "Bebida isotónica limón 500 ml", "Bebidas energéticas e isotónicas", 1.80, 0.60, 10, 96, "NutriSport Distribuciones S.L.", (48, 144)),
    ("SUP-ENE-250", "Bebida energética sin azúcar 250 ml", "Bebidas energéticas e isotónicas", 2.20, 0.75, 10, 48, "NutriSport Distribuciones S.L.", (24, 96)),
    ("SUP-WHEY-1K", "Proteína whey vainilla 1 kg", "Proteína en polvo", 34.90, 17.50, 10, 12, "NutriSport Distribuciones S.L.", (12, 24)),
    ("ACC-SHK-700", "Shaker GenteFit 700 ml", "Botellas y shakers", 7.90, 2.40, 21, 40, "TexActive Textil S.L.", (10, 40)),
    ("ACC-BOT-750", "Botella de aluminio 750 ml", "Botellas y shakers", 12.50, 4.80, 21, 25, "TexActive Textil S.L.", None),
    ("ACC-GUA-M", "Guantes de entrenamiento talla M", "Guantes y muñequeras", 14.90, 5.90, 21, 15, "TexActive Textil S.L.", None),
    ("ACC-TOA-MIC", "Toalla de microfibra GenteFit", "Toallas", 9.90, 3.20, 21, 30, "TexActive Textil S.L.", (10, 30)),
    ("MAT-MAN-5", "Mancuerna hexagonal 5 kg", "Mancuernas y pesas", 24.90, 11.00, 21, 8, "FitEquip Iberia S.L.", None),
    ("MAT-KET-12", "Kettlebell 12 kg", "Mancuernas y pesas", 39.90, 18.50, 21, 0, "FitEquip Iberia S.L.", (2, 6)),  # sin existencias
    ("MAT-EST-6", "Esterilla de yoga 6 mm", "Esterillas y yoga", 21.90, 8.40, 21, 10, "FitEquip Iberia S.L.", (4, 12)),
    ("MAT-RUE-AB", "Rueda abdominal doble", "Mancuernas y pesas", 16.90, 6.30, 21, 0, "FitEquip Iberia S.L.", None),  # sin existencias y sin regla
    ("MAT-BAN-MED", "Banda elástica resistencia media", "Bandas elásticas", 8.90, 2.90, 21, 20, "FitEquip Iberia S.L.", None),
]

# servicios: código, nombre, subcategoría, precio (IVA 21 % servicios)
SERVICIOS = [
    ("SRV-CUO-MES", "Cuota mensual GenteFit", "Cuotas y bonos", 39.90),
    ("SRV-CUO-ANU", "Cuota anual GenteFit", "Cuotas y bonos", 399.00),
    ("SRV-BONO-10", "Bono 10 clases dirigidas", "Cuotas y bonos", 65.00),
    ("SRV-CLASE", "Clase dirigida suelta", "Cuotas y bonos", 8.00),
    ("SRV-PT-1H", "Sesión de entrenamiento personal (1 h)", "Entrenamiento personal", 35.00),
]

# ---------------------------------------------------------------- horario de ejemplo (2 semanas)
# día de la semana (0 = lunes), hora local, actividad, sala, monitor (login)
HORARIO = [
    (0, "09:00", "YOGA", "Sala Zen", "nuria.vidal"),
    (0, "19:00", "ZUMBA", "Sala Multiusos", "ivan.torres"),
    (1, "18:00", "SPIN", "Sala Ciclo", "ivan.torres"),
    (1, "19:00", "BPUMP", "Sala Multiusos", "sergio.gomez"),
    (2, "19:00", "BCOMBAT", "Sala Multiusos", "sergio.gomez"),
    (3, "18:30", "CORE", "Sala Zen", "nuria.vidal"),
    (4, "18:00", "SPIN", "Sala Ciclo", "ivan.torres"),
]
