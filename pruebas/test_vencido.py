"""Un cobro vence y nadie pregunta nada: la revisión diaria lo detecta, avisa una vez y sigue el caso hasta el plan B.

Corre `vigia.py`, el mismo comando que el reloj lanza a las 7:00. No prueba el reloj, que es de systemd.
Necesita lo mismo que `test_demo.py` y no toca la base ni los servicios del equipo.
"""
import subprocess
import sys
import unittest
from datetime import date, timedelta

import psycopg

from servicios import OBRA, RAIZ, ConServicios

COBRO = "Estado de pago 10"


class Vencido(ConServicios):
    def setUp(self):
        super().setUp()
        # El cobro ya estaba anotado y pasó el tiempo: 70 días, que se cuentan como 75, sin fecha anunciada.
        with psycopg.connect(self.entorno["BUNKER_DB"]) as con:
            con.execute("update bunker.cobros set presentado = %s where proyecto = %s and id = %s",
                        (date.today() - timedelta(70), OBRA, COBRO))

    def revision_diaria(self):
        subprocess.run([sys.executable, "vigia.py"], cwd=RAIZ / "agentes", env=self.entorno, check=True, capture_output=True, timeout=120)

    def consejos(self):
        return [a for a in self.pedir(f"{self.AGENTES}/avisos?proyecto={OBRA}") if a["propuesta"].get("agente") == "consejero"]

    def test_avisa_una_vez_y_si_no_aceptan_propone_el_plan_b(self):
        self.assertEqual(self.consejos(), [])
        self.revision_diaria()
        self.revision_diaria()  # al día siguiente no repite el aviso
        a, = self.consejos()
        p = a["propuesta"]
        self.assertEqual((a["estado"], p["opcion"], p["evento"]["dias_pago"], p["origen"]["cobro"]), ("pendiente", "calendario", 75, COBRO))
        self.assertIn("sigue sin pagarse", a["mensaje"])
        self.assertIsNone(p.get("pedido_por"))  # nadie lo pidió
        self.assertEqual(round(p["sin_actuar"]["saldo_peor"]), -315)
        self.saldo(self.caja(), 419)  # avisar no cambia la caja

        self.decidir(a["id"], estado="aprobado")
        self.saldo(self.caja(), 419)  # aprobar tampoco: falta que respondan
        self.revision_diaria()  # mientras se espera la respuesta, no abre otro caso
        self.assertEqual(len(self.consejos()), 1)

        self.responder(a["id"], False)
        b = self.ultimo()
        self.assertEqual((b["estado"], b["propuesta"]["opcion"], b["propuesta"]["origen"]["cobro"]), ("pendiente", "linea", COBRO))
        self.assertIn("No aceptaron", b["mensaje"])
        self.revision_diaria()
        self.assertEqual(self.ultimo()["id"], b["id"])
        self.saldo(self.caja(), 419)

    def test_rechazarlo_en_la_empresa_no_apaga_la_alerta_ni_la_repite(self):
        self.revision_diaria()
        a, = self.consejos()
        self.decidir(a["id"], estado="rechazado", motivo="Prefiero hablarlo antes")
        self.revision_diaria()
        b, = self.consejos()  # no hay plan B: ese sale solo si la contraparte dice que no
        self.assertEqual((b["id"], b["propuesta"]["seguimiento"], b["vigente"]), (a["id"], "cerrado", True))


if __name__ == "__main__":
    unittest.main()
