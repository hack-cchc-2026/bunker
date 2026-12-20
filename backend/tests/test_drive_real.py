"""Contra Google Drive de verdad. Aparte: se salta si no están las tres variables BUNKER_DRIVE_*, y `probar.py` las quita.

  cd backend && BUNKER_DRIVE_LLAVE=... BUNKER_DRIVE_UNIDAD=... BUNKER_DRIVE_CARPETA=... PYTHONPATH=bunker-shared python -m unittest tests.test_drive_real -v

Usa solo documentos inventados. `DriveReal` necesita que antes se corra preparar_drive.py; no borra ni cambia nada: al repetirla, los originales ya están y se reconocen por su huella.
`PorTema` crea su propia empresa de prueba, mueve archivos como lo haría una persona y al final manda a la papelera solo esa carpeta.
"""
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from levantar import AQUI, Backend  # noqa: E402
from mostrar_pronostico import EMPRESA, OBRA, SIN, llegadas  # noqa: E402
from preparar_drive import archivos  # noqa: E402
from app.drive import API, ESPERA, Credenciales, Drive  # noqa: E402  (preparar_drive deja `datos` a mano)

con_drive = unittest.skipUnless(all(os.environ.get(f"BUNKER_DRIVE_{x}") for x in ("LLAVE", "UNIDAD", "CARPETA")), "Sin Google Drive configurado")


@con_drive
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


@con_drive
class PorTema(unittest.TestCase):
    def setUp(self):
        self.web = self.enterContext(httpx.Client(timeout=ESPERA, trust_env=False))
        self.llaves, base = Credenciales(os.environ["BUNKER_DRIVE_LLAVE"], self.web), os.environ["BUNKER_DRIVE_CARPETA"]
        self.drive = Drive(os.environ["BUNKER_DRIVE_UNIDAD"], base, self.llaves, self.web)
        puede = self.web.get(f"{API}/{base}", params={"supportsAllDrives": "true", "fields": "capabilities/canTrashChildren"}, headers={"Authorization": f"Bearer {self.llaves('leer')}"}).json()
        self.assertTrue(puede["capabilities"]["canTrashChildren"], "No se podría limpiar después")
        self.empresa = f"prueba-carpetas-{uuid.uuid4().hex[:8]}"
        self.propia = self.drive.carpeta(self.empresa, crear=True)
        self.addCleanup(self.editar, self.propia, {"trashed": True})
        casos = Path(self.enterContext(tempfile.TemporaryDirectory()))
        shutil.copytree(AQUI / "datos" / "ejemplos" / EMPRESA, casos / self.empresa)
        entorno = Backend._entorno
        self.enterContext(patch.object(Backend, "_entorno", lambda b, n: entorno(b, n) | ({"BUNKER_CASOS": str(casos)} if n == "datos" else {})))
        self.b = self.enterContext(Backend(sin=SIN, empresas=(self.empresa,), pronostico=casos / "v.sqlite"))

    def editar(self, id, cambios, **mas):
        """Lo que haría una persona. Bunker no sabe hacerlo: por eso está aquí y no en app/drive.py. El permiso solo alcanza lo que creó Bunker."""
        r = self.web.patch(f"{API}/{id}", params={"supportsAllDrives": "true", "fields": "id,trashed", **mas}, json=cambios, headers={"Authorization": f"Bearer {self.llaves('escribir')}"})
        self.assertEqual(r.status_code, 200, "Google no aceptó el cambio")

    def poner(self, carpeta, nombre, contenido):
        return self.drive.subir(self.donde(carpeta), nombre, contenido if isinstance(contenido, bytes) else json.dumps(contenido).encode())["id"]

    def donde(self, carpeta):
        return self.drive.carpeta(self.empresa, OBRA, "entrada", *([carpeta] if carpeta else []), crear=True)

    def mover(self, id, de, a):
        self.editar(id, {}, addParents=self.donde(a), removeParents=self.donde(de))

    def mirar(self):
        inicio = time.monotonic()
        r = self.b.pronostico("POST", "/entrada", params={"obra_id": OBRA})
        print(f"\nEntrada: {len(r['archivos'])} archivos, {time.monotonic() - inicio:.1f} s")
        self.assertIsNone(r["falla"])
        return r

    def test_los_sueltos_siguen_igual_y_ordenarlos_despues_no_los_repite(self):
        ids = [self.poner(None, d["nombre"] + ".json", d) for d in llegadas(OBRA)["inicio"]]
        r = self.mirar()
        self.assertEqual((len(r["archivos"]), r["ciclo"]["resultado"], r["ciclo"]["por_revisar"]["desvio_dias"]), (7, "a_revisar", {"min": 2, "max": 5}))
        for id in ids:
            self.mover(id, None, "4-programa")
        self.assertEqual(self.mirar()["archivos"], [])

    def test_de_las_carpetas_por_tema_al_pronostico(self):
        en = {"contrato": "1-contratos", "configuracion": None, "flujo_caja": "2-pagos-y-caja", "presupuesto": "5-por-clasificar", "respaldo": "4-programa", "gantt": "3-materiales"}
        ids = {d["nombre"]: self.poner(en[d["tipo"]], d["nombre"] + ".json", d) for d in llegadas(OBRA)["inicio"]}
        self.poner("1-contratos", "plano.dwg", b"inventado, uno")
        otro = self.poner("4-programa", "plano.dwg", b"inventado, otro")
        self.poner("fotos", "x.json", b"{}")
        r = self.mirar()
        self.assertEqual((len(r["archivos"]), r["ignoradas"], r["ciclo"]["resultado"]), (9, ["fotos"], "sin_version"))
        esperan = {x["nombre"]: x["motivo"] for x in r["ciclo"]["sin_leer"]}
        self.assertEqual(set(esperan), {"1-contratos-plano.dwg", "4-programa-plano.dwg", "3-materiales-programa-de-obra.mpp.json", "5-por-clasificar-control-de-costos.xlsx.json"})
        self.assertIn("distinto contenido en 4-programa", esperan["1-contratos-plano.dwg"])
        self.assertEqual(self.mirar()["archivos"], [])

        self.mover(ids["programa-de-obra.mpp"], "3-materiales", "4-programa")
        self.mover(ids["control-de-costos.xlsx"], "5-por-clasificar", "2-pagos-y-caja")
        self.editar(otro, {"trashed": True})
        r = self.mirar()
        self.assertEqual({(a["carpeta"], a["tipo"]) for a in r["archivos"]}, {("4-programa", "gantt"), ("2-pagos-y-caja", "presupuesto"), ("1-contratos", "sin_leer")})
        self.assertEqual((r["ciclo"]["resultado"], r["ciclo"]["por_revisar"]["desvio_dias"]), ("a_revisar", {"min": 2, "max": 5}))
        documentos = self.b.pronostico("GET", "/historial", params={"obra_id": OBRA})["documentos"]
        self.assertEqual({d["tipo"]: d["original"]["carpeta"] for d in documentos if d["estado"] == "vigente"}, en | {"presupuesto": "2-pagos-y-caja", "gantt": "4-programa"})

        self.mover(ids["contrato.pdf"], "1-contratos", None)  # ya entró: moverlo no lo trae de nuevo
        self.poner("2-pagos-y-caja", "contrato.pdf.json", next(d for d in llegadas(OBRA)["inicio"] if d["tipo"] == "contrato"))  # ni copiarlo
        self.assertEqual(self.mirar()["archivos"], [])


if __name__ == "__main__":
    unittest.main()
