from datetime import timedelta

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "gentefit")
class TestListaEspera(TransactionCase):
    """Reglas del enunciado del P1: 16 plazas, lista de espera por orden de llegada y promoción al cancelar."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.sala = cls.env["gentefit.sala"].create({"name": "Sala test", "aforo": 16})
        cls.act = cls.env["gentefit.actividad"].create({"name": "Zumba test", "codigo": "ZT", "duracion": 55})
        cls.sesion = cls.env["gentefit.sesion"].create({
            "actividad_id": cls.act.id, "sala_id": cls.sala.id, "plazas": 16,
            "fecha_inicio": fields.Datetime.now() + timedelta(days=1)})
        cls.socios = cls.env["res.partner"].create([{"name": f"Socio {i}", "gentefit_socio": True} for i in range(19)])

    def _reservar(self, socios):
        return self.env["gentefit.reserva"].create([{"sesion_id": self.sesion.id, "partner_id": s.id} for s in socios])

    def test_aforo_y_espera(self):
        reservas = self._reservar(self.socios[:18])
        self.assertEqual(self.sesion.plazas_ocupadas, 16)
        maria, sara = reservas[16], reservas[17]
        self.assertEqual((maria.state, maria.posicion_espera), ("espera", 1))
        self.assertEqual((sara.state, sara.posicion_espera), ("espera", 2))

        reservas[0].action_cancelar()          # alguien cancela...
        self.assertEqual(maria.state, "confirmada")   # ...María ocupa la plaza
        self.assertEqual(sara.posicion_espera, 1)     # y Sara sube a la posición 1
        self.assertEqual(self.sesion.plazas_libres, 0)

    def test_cancelar_en_espera_reordena(self):
        reservas = self._reservar(self.socios[:19])
        reservas[16].action_cancelar()          # se va el primero de la cola
        self.assertEqual(reservas[17].posicion_espera, 1)
        self.assertEqual(reservas[18].posicion_espera, 2)
        self.assertEqual(self.sesion.plazas_ocupadas, 16)

    def test_no_reservar_dos_veces(self):
        self._reservar(self.socios[:1])
        with self.assertRaises(ValidationError):
            self._reservar(self.socios[:1])

    def test_sala_no_se_solapa(self):
        with self.assertRaises(ValidationError):
            self.env["gentefit.sesion"].create({
                "actividad_id": self.act.id, "sala_id": self.sala.id,
                "fecha_inicio": self.sesion.fecha_inicio + timedelta(minutes=30)})

    def test_plazas_no_superan_aforo(self):
        with self.assertRaises(ValidationError):
            self.sesion.plazas = 17
