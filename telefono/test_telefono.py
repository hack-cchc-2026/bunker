import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi import HTTPException

import comun
import llamar
import puerta

OBRA = {"nombre": "Edificio de prueba", "mes_inicio": "2026-03-01", "mes_actual": 9, "supuestos": [],
        "partidas": [{"nombre": "Estados de pago", "sentido": "ingreso", "flujo": {"10": {"proyectado": 400}}}]}
CAJA = {"saldo_peor": 419.2, "meses": [{"mes": 10, "neto": -10, "saldo": 449}]}


def obra_falsa(ruta="", cuerpo=None):
    if ruta == "/caja":
        return CAJA
    if ruta == "/diagnostico":
        tarde = cuerpo["variables"]["pago_atrasado"]["actual"] > 60
        return {"hoy": {"mes_sin_caja": 11 if tarde else None, "fecha_sin_caja": "enero de 2027" if tarde else None,
                        "mes_peor": 13, "saldo_peor": -314.9 if tarde else 190.2}}
    return OBRA


class Telefono(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.conf = Path(carpeta.name)
        (self.conf / "alba-puerta.env").write_text("ALBA_PUERTA_CLAVE=secreta\n")
        for m in (mock.patch.object(comun, "CONF", self.conf), mock.patch.object(comun, "obra", obra_falsa)):
            m.start()
            self.addCleanup(m.stop)
        puerta.usos.clear()

    def test_sin_clave_no_entra(self):
        for clave in (None, "", "otra"):
            with self.assertRaises(HTTPException) as e:
                puerta.consultar(puerta.Consulta(), clave)
            self.assertEqual(e.exception.status_code, 401)

    def test_sin_clave_configurada_tampoco(self):
        (self.conf / "alba-puerta.env").unlink()
        with self.assertRaises(HTTPException):
            puerta.consultar(puerta.Consulta(), "")

    def test_tope_por_hora(self):
        with mock.patch.object(puerta, "TOPE_POR_HORA", 1):
            puerta.consultar(puerta.Consulta(), "secreta")
            with self.assertRaises(HTTPException) as e:
                puerta.consultar(puerta.Consulta(), "secreta")
        self.assertEqual(e.exception.status_code, 429)

    def test_solo_tres_funciones(self):
        self.assertEqual({r.path for r in puerta.app.routes}, {"/obra", "/simular", "/anotar"})

    def test_simular(self):
        r = puerta.simular(puerta.Simulacion(dias_pago=75), "secreta")
        self.assertEqual((r["falta_caja"], r["peor_mes"], r["saldo_en_el_peor_mes"]), (True, "marzo de 2027", -314.9))
        self.assertIn("igual que", r["comparacion"])
        acuerdo = puerta.simular(puerta.Simulacion(dias_pago=45), "secreta")
        self.assertFalse(acuerdo["falta_caja"])
        self.assertIn("MEJOR que el pago a 75 días que avisó la inmobiliaria, por 505 millones", acuerdo["comparacion"])

    def test_anotar_escapa_lo_que_dijeron(self):
        pagina = self.conf / "notas.html"
        with mock.patch.dict(os.environ, {"BUNKER_TELEFONO_PAGINA": str(pagina)}):
            puerta.anotar(puerta.Nota(texto="<script>hola</script>"), "secreta")
        self.assertNotIn("<script>", pagina.read_text())

    def test_lo_que_sabe_sale_del_motor(self):
        d = llamar.datos()
        self.assertIn("en marzo de 2027 te van a faltar 315 millones de pesos", d["aviso"])
        self.assertIn("Si acuerdan 45 días, en el peor mes quedan 190 millones", d["caja"])

    def test_no_llama_sin_autorizacion(self):
        with mock.patch.object(comun, "pedir") as red:
            for tel, ok in (("+56900000000", False), ("12345", True), ("+56900000000", True)):
                with self.assertRaises(SystemExit):
                    llamar.llamar(tel, ok)   # el último: no hay twilio.env
            red.assert_not_called()

    def test_no_quedan_datos_por_completar(self):
        """Si queda un {{dato}}, la conversación desde el navegador no parte."""
        d = llamar.datos()
        for texto in (llamar.SALUDO.format(**d), llamar.INSTRUCCIONES.format(**d)):
            self.assertNotRegex(texto, r"[{}]")

    def test_la_clave_no_viaja_escrita(self):
        texto = str(llamar.herramientas("https://ejemplo.cl", "id-secreto"))
        self.assertNotIn("secreta", texto)
        self.assertEqual(len(llamar.herramientas(None, None)), 1)


if __name__ == "__main__":
    unittest.main()
