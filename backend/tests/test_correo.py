"""De la pantalla a `notificaciones`, con los servicios de verdad. La llave no existe: ninguna prueba sale a internet."""
import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import httpx
from levantar import OBRA, Backend

NUEVAS = {"BUNKER_CORREO": "1", "BUNKER_CORREO_LLAVE_ARCHIVO": "/no/existe"}


class Correo(unittest.TestCase):
    def mandar(self, b, texto, **mas):
        return httpx.post(b.urls["puerta"] + "/v1/mensajes", json={"texto": texto, **mas}, headers={"X-Bunker-Pantalla": "1"}, timeout=60)

    def aprobar(self, b, **mas):
        for frase in ("¿Hago factoring o pongo caja propia?", "apruébalo"):
            r = self.mandar(b, frase)
        return r.json(), self.mandar(b, "Sí", **mas).json()

    def test_solo_notificaciones_recibe_la_configuracion(self):
        with patch.dict(os.environ, NUEVAS):
            b = Backend()
            con = {n for n in b.carpetas if any(k.startswith("BUNKER_CORREO") for k in b._entorno(n))}
            for s in b._puertos.values():
                s.close()
        self.assertEqual(con, {"notificaciones"})

    def test_encendido_ofrece_el_correo_y_si_falla_la_aprobacion_queda(self):
        with patch.dict(os.environ, NUEVAS), Backend() as b:
            b.revisar()
            b.escalar(datetime.now(timezone.utc) + timedelta(hours=5))
            pide, r = self.aprobar(b, enviar_a="prueba@example.com")
            self.assertTrue(pide["tarjeta"]["datos"]["correo"])
            self.assertIn("Si abajo escribes una dirección", pide["texto"])
            self.assertEqual((r["tarjeta"]["tipo"], r["tarjeta"]["correo"]["estado"], len(r["tarjeta"]["datos"])), ("borradores", "fallido", 3))
            self.assertIn("falta la llave de Resend", r["texto"])
            a = next(a for a in b.avisos() if a["obra_id"] == OBRA and a["clave"].startswith("financiamiento/") and a["estado"] == "aprobado")
            self.assertFalse(a["enviado"])
            self.assertEqual(self.mandar(b, "hola", enviar_a="a@example.com,b@example.com").status_code, 422)

    def test_apagado_todo_sigue_igual(self):
        with patch.dict(os.environ, {"BUNKER_CORREO": "0"}), Backend() as b:
            b.revisar()
            b.escalar(datetime.now(timezone.utc) + timedelta(hours=5))
            pide, r = self.aprobar(b)
            self.assertNotIn("correo", pide["tarjeta"]["datos"])
            self.assertNotIn("correo", r["tarjeta"])
            self.assertIn("No envié nada", r["texto"])


if __name__ == "__main__":
    unittest.main()
