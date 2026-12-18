from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    gentefit_socio = fields.Boolean("Socio de GenteFit")
    gentefit_alta = fields.Date("Fecha de alta en el centro")
    gentefit_reserva_ids = fields.One2many("gentefit.reserva", "partner_id", string="Reservas")
    gentefit_reserva_count = fields.Integer("Reservas", compute="_compute_gentefit_reserva_count")

    @api.depends("gentefit_reserva_ids")
    def _compute_gentefit_reserva_count(self):
        for p in self:
            p.gentefit_reserva_count = len(p.gentefit_reserva_ids)

    def action_ver_reservas(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": f"Reservas de {self.name}",
            "res_model": "gentefit.reserva",
            "view_mode": "list,form",
            "domain": [("partner_id", "=", self.id)],
            "context": {"default_partner_id": self.id},
        }
