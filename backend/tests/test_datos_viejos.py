"""Una obra con datos vencidos, en una carpeta temporal y con todos los servicios de verdad. Las fechas se cuentan desde hoy: no envejece la prueba."""
import json
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
from levantar import DEMO, Backend  # noqa: E402

TEMAS = ("caja", "contratos", "financiamiento", "materiales", "planificacion")


class ConFechas(Backend):
    """Los ejemplos, con otra fecha de entrega. `edades`: {tema: días}."""

    def __init__(self, edades, **mas):
        super().__init__(**mas)
        self._tmp = tempfile.TemporaryDirectory()
        casos = Path(self._tmp.name) / "casos"
        shutil.copytree(BACKEND / "datos" / "ejemplos", casos)
        ahora = datetime.now(ZoneInfo("America/Santiago"))
        for tema in TEMAS:
            f = casos / DEMO / "edificio" / f"{tema}.json"
            f.write_text(json.dumps({**json.loads(f.read_text(encoding="utf-8")), "actualizado": (ahora - timedelta(days=edades.get(tema, 0))).isoformat()}), encoding="utf-8")
        self.dia = lambda tema: f"{ahora - timedelta(days=edades[tema]):%d-%m-%Y}"

    def _entorno(self, nombre):
        e = super()._entorno(nombre)
        if nombre == "asistente":
            del e["BUNKER_DATOS_VIGENTES_DIAS"]  # aquí los datos sí envejecen
        return e | ({"BUNKER_CASOS": str(Path(self._tmp.name) / "casos")} if nombre == "datos" else {})

    def __exit__(self, *a):
        super().__exit__(*a)
        self._tmp.cleanup()


class DatosViejos(unittest.TestCase):
    PREGUNTAS = ("¿Estamos perdiendo material?", "¿Hago factoring o pongo caja propia?", "¿Cuánto me retuvieron de más?")

    def test_avisa_del_tema_vencido_y_la_cifra_no_cambia(self):
        with Backend() as b:
            b.revisar()
            normales = [b.decir(p)["texto"] for p in self.PREGUNTAS]
            self.assertTrue(all("Ojo: los datos" not in t for t in normales))
        with ConFechas({"materiales": 70, "planificacion": 5, "contratos": 400}) as b:
            b.revisar()
            material, factoring, retencion = (b.decir(p)["texto"] for p in self.PREGUNTAS)
            self.assertEqual(material, f"{normales[0]} Ojo: los datos de materiales de Edificio T3 son del {b.dia('materiales')}, hace 70 días. Confírmalos antes de decidir.")
            self.assertEqual([factoring, retencion], normales[1:])  # usan otros temas, y un contrato no vence por antiguo
            self.assertNotIn("planificación", b.decir("¿Cómo va el Edificio T3?")["texto"])  # 5 días: todavía no vence
            fila = next(o for o in b.semaforo() if o["obra_id"] == "edificio")
            self.assertEqual(set(fila["datos_por_tema"]), set(TEMAS))


if __name__ == "__main__":
    unittest.main()
