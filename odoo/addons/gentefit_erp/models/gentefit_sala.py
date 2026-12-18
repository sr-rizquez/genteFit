from odoo import fields, models


class GentefitSala(models.Model):
    """Sala del centro donde se imparten las sesiones."""

    _name = "gentefit.sala"
    _description = "Sala del centro"
    _order = "name"

    name = fields.Char("Sala", required=True)
    aforo = fields.Integer("Aforo máximo", default=16, required=True,
                           help="Plazas que caben en la sala. Ninguna sesión puede ofrecer más.")
    ubicacion = fields.Char("Ubicación")
    equipamiento = fields.Text("Equipamiento")
    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("name_uniq", "unique(name)", "Ya existe una sala con ese nombre."),
        ("aforo_positivo", "CHECK(aforo > 0)", "El aforo tiene que ser mayor que cero."),
    ]
