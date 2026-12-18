from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class GentefitReserva(models.Model):
    """Reserva de un cliente en una sesión. Si no hay plaza, entra en la lista de espera."""

    _name = "gentefit.reserva"
    _description = "Reserva"
    _inherit = ["mail.thread"]
    _order = "sesion_id, state, posicion_espera, fecha_reserva"
    _rec_name = "partner_id"

    sesion_id = fields.Many2one("gentefit.sesion", required=True, ondelete="cascade", index=True)
    actividad_id = fields.Many2one(related="sesion_id.actividad_id", store=True)
    fecha_sesion = fields.Datetime(related="sesion_id.fecha_inicio", store=True, string="Fecha")
    partner_id = fields.Many2one("res.partner", string="Cliente", required=True, index=True,
                                 domain=[("gentefit_socio", "=", True)])
    fecha_reserva = fields.Datetime(default=fields.Datetime.now, required=True, readonly=True)
    state = fields.Selection([
        ("confirmada", "Confirmada"),
        ("espera", "En lista de espera"),
        ("cancelada", "Cancelada"),
    ], readonly=True, tracking=True, string="Estado")
    posicion_espera = fields.Integer("Posición en espera", readonly=True, tracking=True)
    asistencia = fields.Selection([
        ("pendiente", "Pendiente"),
        ("asistio", "Ha venido"),
        ("no_asistio", "No ha venido"),
    ], default="pendiente", required=True, tracking=True)

    @api.constrains("sesion_id", "partner_id", "state")
    def _check_duplicada(self):
        for r in self.filtered(lambda x: x.state != "cancelada"):
            if self.search_count([("id", "!=", r.id), ("sesion_id", "=", r.sesion_id.id),
                                  ("partner_id", "=", r.partner_id.id), ("state", "!=", "cancelada")]):
                raise ValidationError(f"{r.partner_id.name} ya tiene una reserva en {r.sesion_id.name}.")

    @api.model_create_multi
    def create(self, vals_list):
        """Regla de negocio de GenteFit: plaza si queda alguna; si no, al final de la lista de espera."""
        reservas = self.browse()
        for vals in vals_list:
            sesion = self.env["gentefit.sesion"].browse(vals["sesion_id"])
            if sesion.state != "programada":
                raise UserError("Solo se puede reservar en sesiones programadas.")
            if sesion.plazas_libres > 0:
                vals.update(state="confirmada", posicion_espera=0)
            else:
                vals.update(state="espera", posicion_espera=sesion.en_espera + 1)
            # una a una, para que la ocupación se recalcule entre reservas del mismo lote
            reservas |= super().create([vals])
        return reservas

    def action_cancelar(self):
        """Anula la reserva. Si liberaba una plaza, la ocupa el primero de la lista de espera."""
        for r in self:
            if r.state == "cancelada":
                continue
            liberaba_plaza = r.state == "confirmada"
            r.write({"state": "cancelada", "posicion_espera": 0})
            r.sesion_id._reordenar_espera(promocionar=liberaba_plaza)
        return True


class GentefitSesionEspera(models.Model):
    _inherit = "gentefit.sesion"

    def _reordenar_espera(self, promocionar):
        self.ensure_one()
        cola = self.reserva_ids.filtered(lambda r: r.state == "espera").sorted("posicion_espera")
        if promocionar and cola and self.plazas_libres > 0:
            primera, cola = cola[0], cola[1:]
            primera.write({"state": "confirmada", "posicion_espera": 0})
            primera.message_post(body=f"Plaza confirmada en {self.name}: alguien ha cancelado.")
        for posicion, r in enumerate(cola, start=1):
            if r.posicion_espera != posicion:
                r.write({"posicion_espera": posicion})
                # aviso pedido por la consultora en el feedback del P1
                r.message_post(body=f"Su orden en la lista de espera para la sesión {self.name} ha cambiado: ahora es el {posicion}.")
