{
    "name": "GenteFit ERP",
    "summary": "Centro deportivo GenteFit: salas, actividades, sesiones, reservas con lista de espera y roles",
    "description": """
Producto 5 (FP.452, DevsHub). Lleva a Odoo la estructura de GenteFit:

* Tablas propias: salas, actividades, sesiones y reservas (aforo de 16 y lista de espera automática).
* Formularios, listas, calendario y búsquedas para gestionarlas.
* Monitores (empleados) y paso de lista en cada sesión.
* Roles jerárquicos: Monitor < Recepción < Encargado/a < Dirección, más Administración y Almacén.
""",
    "version": "18.0.1.0.0",
    "category": "Services/GenteFit",
    "author": "DevsHub (UOC FP.452)",
    "license": "LGPL-3",
    "depends": ["contacts", "hr", "sale_management", "purchase", "stock", "account"],
    "data": [
        "security/gentefit_security.xml",
        "security/ir.model.access.csv",
        "data/gentefit_data.xml",
        "views/gentefit_sala_views.xml",
        "views/gentefit_actividad_views.xml",
        "views/gentefit_sesion_views.xml",
        "views/gentefit_reserva_views.xml",
        "views/hr_employee_views.xml",
        "views/res_partner_views.xml",
        "views/gentefit_menus.xml",
    ],
    "application": True,
    "installable": True,
}
