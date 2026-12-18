from odoo import api, fields, models


class GentefitActividad(models.Model):
    """Tipo de clase que ofrece el centro (body pump, yoga, zumba...)."""

    _name = "gentefit.actividad"
    _description = "Actividad dirigida"
    _order = "name"

    name = fields.Char("Actividad", required=True, translate=True)
    codigo = fields.Char("Código", required=True,
                         help="Mismo código que en la app GenteFit (clave del intercambio del Producto 4).")
    tipo = fields.Selection([
        ("fuerza", "Fuerza"),
        ("cardio", "Cardio"),
        ("cuerpo_mente", "Cuerpo y mente"),
        ("baile", "Baile"),
    ], required=True, default="cardio")
    intensidad = fields.Selection([("baja", "Baja"), ("media", "Media"), ("alta", "Alta")],
                                  required=True, default="media")
    duracion = fields.Integer("Duración (min)", default=55, required=True)
    descripcion = fields.Text("Descripción")
    monitor_ids = fields.Many2many("hr.employee", string="Monitores",
                                   domain=[("es_monitor", "=", True)])
    product_id = fields.Many2one("product.product", string="Servicio de venta",
                                 domain=[("type", "=", "service")],
                                 help="Servicio que se factura por esta actividad (bono, clase suelta...).")
    color = fields.Integer()
    active = fields.Boolean(default=True)
    sesion_ids = fields.One2many("gentefit.sesion", "actividad_id", string="Sesiones")
    sesion_count = fields.Integer("Nº de sesiones", compute="_compute_sesion_count")

    _sql_constraints = [
        ("codigo_uniq", "unique(codigo)", "Ya existe una actividad con ese código."),
        ("duracion_positiva", "CHECK(duracion > 0)", "La duración tiene que ser mayor que cero."),
    ]

    @api.depends("sesion_ids")
    def _compute_sesion_count(self):
        for act in self:
            act.sesion_count = len(act.sesion_ids)

    def action_ver_sesiones(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": self.name,
            "res_model": "gentefit.sesion",
            "view_mode": "calendar,list,form",
            "domain": [("actividad_id", "=", self.id)],
            "context": {"default_actividad_id": self.id},
        }
