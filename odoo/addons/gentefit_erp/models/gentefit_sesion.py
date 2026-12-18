from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class GentefitSesion(models.Model):
    """Una clase concreta: actividad + día y hora + sala + monitor. Las plazas son de cada sesión."""

    _name = "gentefit.sesion"
    _description = "Sesión programada"
    _inherit = ["mail.thread"]
    _order = "fecha_inicio desc"

    name = fields.Char("Sesión", compute="_compute_name", store=True)
    actividad_id = fields.Many2one("gentefit.actividad", required=True, tracking=True)
    sala_id = fields.Many2one("gentefit.sala", required=True, tracking=True)
    monitor_id = fields.Many2one("hr.employee", string="Monitor/a", tracking=True,
                                 domain=[("es_monitor", "=", True)])
    fecha_inicio = fields.Datetime("Inicio", required=True, tracking=True)
    fecha_fin = fields.Datetime("Fin", compute="_compute_fecha_fin", store=True)
    plazas = fields.Integer("Plazas", default=16, required=True)
    reserva_ids = fields.One2many("gentefit.reserva", "sesion_id", string="Reservas")
    plazas_ocupadas = fields.Integer(compute="_compute_ocupacion", store=True)
    plazas_libres = fields.Integer(compute="_compute_ocupacion", store=True)
    en_espera = fields.Integer("En lista de espera", compute="_compute_ocupacion", store=True)
    ocupacion = fields.Float("Ocupación (%)", compute="_compute_ocupacion", store=True,
                             aggregator="avg")
    state = fields.Selection([
        ("programada", "Programada"),
        ("realizada", "Realizada"),
        ("cancelada", "Cancelada"),
    ], default="programada", required=True, tracking=True)
    color = fields.Integer(related="actividad_id.color")

    @api.depends("actividad_id", "fecha_inicio")
    def _compute_name(self):
        for s in self:
            fecha = fields.Datetime.context_timestamp(s, s.fecha_inicio).strftime("%d/%m %H:%M") if s.fecha_inicio else ""
            s.name = f"{s.actividad_id.name or ''} {fecha}".strip()

    @api.depends("fecha_inicio", "actividad_id.duracion")
    def _compute_fecha_fin(self):
        for s in self:
            s.fecha_fin = s.fecha_inicio and s.fecha_inicio + timedelta(minutes=s.actividad_id.duracion or 60)

    @api.depends("plazas", "reserva_ids.state")
    def _compute_ocupacion(self):
        for s in self:
            confirmadas = len(s.reserva_ids.filtered(lambda r: r.state == "confirmada"))
            s.plazas_ocupadas = confirmadas
            s.plazas_libres = max(s.plazas - confirmadas, 0)
            s.en_espera = len(s.reserva_ids.filtered(lambda r: r.state == "espera"))
            s.ocupacion = 100.0 * confirmadas / s.plazas if s.plazas else 0.0

    @api.onchange("sala_id")
    def _onchange_sala(self):
        if self.sala_id:
            self.plazas = min(self.plazas or 16, self.sala_id.aforo)

    @api.constrains("plazas", "sala_id")
    def _check_plazas(self):
        for s in self:
            if s.plazas <= 0 or s.plazas > s.sala_id.aforo:
                raise ValidationError(
                    f"Las plazas de la sesión ({s.plazas}) tienen que estar entre 1 y el aforo de {s.sala_id.name} ({s.sala_id.aforo}).")

    @api.constrains("fecha_inicio", "fecha_fin", "sala_id", "monitor_id", "state")
    def _check_solapes(self):
        """Ni la sala ni el monitor pueden tener dos sesiones a la vez."""
        for s in self.filtered(lambda x: x.state != "cancelada"):
            base = [("id", "!=", s.id), ("state", "!=", "cancelada"),
                    ("fecha_inicio", "<", s.fecha_fin), ("fecha_fin", ">", s.fecha_inicio)]
            if self.search_count(base + [("sala_id", "=", s.sala_id.id)]):
                raise ValidationError(f"La sala {s.sala_id.name} ya está ocupada a esa hora.")
            if s.monitor_id and self.search_count(base + [("monitor_id", "=", s.monitor_id.id)]):
                raise ValidationError(f"{s.monitor_id.name} ya imparte otra sesión a esa hora.")

    def action_pasar_lista(self):
        """Abre las reservas confirmadas para marcar quién ha venido (rol Monitor)."""
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": f"Pasar lista · {self.name}",
            "res_model": "gentefit.reserva",
            "view_mode": "list",
            "views": [(self.env.ref("gentefit_erp.gentefit_reserva_view_list_asistencia").id, "list")],
            "domain": [("sesion_id", "=", self.id), ("state", "=", "confirmada")],
            "context": {"default_sesion_id": self.id},
        }

    def action_marcar_realizada(self):
        self.write({"state": "realizada"})

    def action_cancelar(self):
        for s in self:
            s.reserva_ids.filtered(lambda r: r.state != "cancelada").write({"state": "cancelada", "posicion_espera": 0})
            s.state = "cancelada"
            s.message_post(body="Sesión cancelada: se han anulado todas sus reservas.")
