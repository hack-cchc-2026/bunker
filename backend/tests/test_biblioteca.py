"""`datos` y `biblioteca` de verdad, cada uno en su proceso."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "biblioteca"))
from bunker_shared.cliente import FallaVecino, llamar  # noqa: E402
from mostrar import OBRA, Biblioteca, donde_dice  # noqa: E402


class BibliotecaConDatos(unittest.TestCase):
    def test_el_permiso_de_datos_manda(self):
        with Biblioteca() as b:
            self.assertEqual([(c["documento"], c["pagina"], c["dice"]) for c in donde_dice(b, "caja", OBRA, 75)], [("correo-pago", 1, "avisado")])
            self.assertEqual(donde_dice(b, "caja", OBRA, 60), [])
            p = b.permiso("contratos", *OBRA)
            b.pedir("contratos", *OBRA, "GET", "/v1/secciones", permiso=p)
            for quien, permiso in (("caja", p), ("supervisor", p)):
                with self.assertRaises(FallaVecino) as e:
                    b.pedir(quien, *OBRA, "GET", "/v1/secciones", permiso=permiso)
                self.assertEqual(e.exception.codigo, 403)
            c = llamar("POST", b.urls["datos"] + "/v1/corridas", "datos", llave=b._orquestador, cuerpo={"tenant_id": OBRA[0], "obra_id": OBRA[1], "agente": "caja"})
            llamar("DELETE", f"{b.urls['datos']}/v1/corridas/{c['run_id']}", "datos", llave=b._orquestador)
            with self.assertRaises(FallaVecino) as e:
                b.pedir("caja", *OBRA, "GET", "/v1/secciones", permiso=c["permiso"])
            self.assertEqual(e.exception.codigo, 401)
