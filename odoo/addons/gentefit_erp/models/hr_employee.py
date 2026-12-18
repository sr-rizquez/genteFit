from odoo import fields, models


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    es_monitor = fields.Boolean("Es monitor/a", help="Puede impartir sesiones y pasar lista.")
    actividad_ids = fields.Many2many("gentefit.actividad", string="Actividades que imparte")
