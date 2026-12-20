"""Contra Google Drive de verdad. Aparte: se salta si no están las tres variables BUNKER_DRIVE_*, y `probar.py` las quita.

  cd backend && BUNKER_DRIVE_LLAVE=... BUNKER_DRIVE_UNIDAD=... BUNKER_DRIVE_CARPETA=... PYTHONPATH=bunker-shared python -m unittest tests.test_drive_real -v

Antes hay que correr preparar_drive.py. Usa solo documentos inventados. No borra ni cambia nada: al repetirla, los originales ya están y se reconocen por su huella.
"""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from levantar import Backend  # noqa: E402
from mostrar_pronostico import EMPRESA, OBRA, SIN  # noqa: E402
from preparar_drive import archivos  # noqa: E402


@unittest.skipUnless(all(os.environ.get(f"BUNKER_DRIVE_{x}") for x in ("LLAVE", "UNIDAD", "CARPETA")), "Sin Google Drive configurado")
class DriveReal(unittest.TestCase):
    def test_de_la_carpeta_de_entrada_al_pronostico(self):
        with tempfile.TemporaryDirectory() as t, Backend(sin=SIN, empresas=(EMPRESA,), pronostico=Path(t) / "v.sqlite") as b:
            pedir = lambda metodo, ruta: b.pronostico(metodo, ruta, params={"obra_id": OBRA})
            inicio = time.monotonic()
            r = pedir("POST", "/entrada")
            print(f"\nEntrada y ciclo: {time.monotonic() - inicio:.1f} s")
            self.assertIsNone(r["falla"])
            self.assertEqual({a["archivo"] for a in r["archivos"]}, set(archivos()))
            c = r["ciclo"]
            self.assertEqual((c["resultado"], c["por_revisar"]["version"], c["por_revisar"]["desvio_dias"]), ("a_revisar", 1, {"min": 2, "max": 5}))
            self.assertEqual([x["nombre"] for x in c["sin_leer"]], ["plano-de-ejemplo.dwg"])
            documentos = pedir("GET", "/historial")["documentos"]
            self.assertTrue(all(d["original"]["donde"].startswith("drive:") for d in documentos))
            self.assertEqual(pedir("POST", "/entrada")["archivos"], [])  # no se procesa dos veces
            inicio = time.monotonic()
            self.assertEqual(pedir("POST", "/ciclo")["resultado"], "sin_cambios")
            print(f"Ciclo, comprobando cada original en Drive: {time.monotonic() - inicio:.1f} s")


if __name__ == "__main__":
    unittest.main()
