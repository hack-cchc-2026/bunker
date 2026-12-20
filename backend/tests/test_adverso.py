"""Alba ante un caso muy malo: seguridad primero, cifras calculadas, supuestos dichos, y nada se registra. Servicios de verdad y sin modelo."""
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "backend"))
from levantar import OBRA, Backend  # noqa: E402


class Adverso(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = Backend(demo=True).__enter__()
        cls.addClassCleanup(cls.b.__exit__, None, None, None)
        for obra in (OBRA, "edificio-norte", "mall-poniente"):
            cls.b.revisar(obra=obra)
        cls.b.conversacion()

    def alba(self, texto):
        self.b.decir(texto)
        c = self.b.conversacion()
        m = [x for x in (c["mensajes"] if isinstance(c, dict) else c) if x["de"] != "gerente"][-1]
        t = m["tarjeta"] or {}
        return m["texto"], t.get("datos") if t.get("tipo") == "adverso" else None

    def test_primero_la_gente_y_nada_cambia(self):
        antes = self.b.avisos(), self.b.semaforo()
        for frase in ("¿Qué pasa si hay un terremoto y se detiene la obra 60 días?", "Se incendió el Edificio T3", "¿Qué pasa si se derrumba la obra?"):
            texto, d = self.alba(frase)
            self.assertTrue(texto.startswith("Primero la gente"), texto)
            self.assertIn("profesional", d["primero"][0])
            self.assertIn("No estimo daños, seguros ni indemnizaciones", d["limite"])
        self.assertEqual((self.b.avisos(), self.b.semaforo()), antes)

    def test_parada_corre_el_programa_y_dice_que_ya_no_vale(self):
        _, d = self.alba("En el Edificio T3, ¿qué pasa si la obra se detiene 60 días?")
        self.assertEqual((d["dias"], d["supuesto"]), (60, False))
        self.assertEqual(d["filas"][1]["antes"], "30-07-2027")
        self.assertEqual(d["filas"][1]["despues"], "28-09-2027")
        self.assertIn("Terminar las partidas guardadas el 30-07-2027", [x["que"] for x in d["ya_no"]])
        self.assertTrue(all(m["despues_clp"] <= m["antes_clp"] for m in d["meses"]))
        self.assertEqual([a["agente"] for a in d["agentes"]], ["caja", "planificacion"])
        _, d = self.alba("¿Y si son seis meses?")
        self.assertEqual(d["dias"], 180)
        texto, d = self.alba("¿Y en el Edificio Norte?")
        self.assertEqual((d["obra_id"], d["dias"]), ("edificio-norte", 180))

    def test_sin_dias_lo_dice_y_pregunta(self):
        texto, d = self.alba("¿Qué pasa si viene otra pandemia?")
        self.assertTrue(d["supuesto"])
        self.assertIn("supuesto mío", texto)
        self.assertTrue(texto.endswith("?"))

    def test_sube_un_material(self):
        texto, d = self.alba("En el Edificio T3 subió el cemento 20 %")
        gasto, extra = 254.7, 50.9
        self.assertIn(f"${str(extra).replace('.', ',')} millones", texto)
        self.assertAlmostEqual(gasto * .2, extra, delta=.1)
        self.assertIn("no separa el cemento", texto)
        self.assertEqual([e["pct"] for e in d["escenarios"]], [10, 20, 30, 50])
        saldos = [e["peor_saldo_clp"] for e in d["escenarios"]]
        self.assertEqual(saldos, sorted(saldos, reverse=True))
        self.assertIn("$81,9 millones en diciembre", d["primero"][0])
        self.assertIn("80 % más en hormigón", self.alba("¿y si es 80 %?")[0])

    def test_tope_que_aguanta_la_caja(self):
        texto, _ = self.alba("En el Edificio T3 subieron los materiales 10 %")
        self.assertIn("hasta 42 %", texto)
        for pct, alcanza in ((42, True), (43, False)):
            _, d = self.alba(f"En el Edificio T3 subieron los materiales {pct} %")
            self.assertEqual(next(e["alcanza"] for e in d["escenarios"] if e["pct"] == pct), alcanza)

    def test_corte_de_la_linea_la_saca_de_todas_las_salidas(self):
        self.alba("En el Edificio T3, ¿qué pasa si me pagan a 75 días?")
        texto, d = self.alba("¿Y si el banco me corta la línea de crédito?")
        self.assertNotIn("línea", d["filas"][0]["despues"])
        self.assertIn("$56,9 millones", texto)
        self.assertIn("$39,4 millones", self.alba("En el Edificio T3, ¿qué pasa si me pagan a 75 días?")[0])

    def test_avisa_que_una_aprobacion_quedo_vieja(self):
        with Backend(demo=True) as b:
            b.revisar()
            b.conversacion()
            b.correo("Estimados: les informamos que pagaremos a 75 días. Saludos.")
            b.conversacion()  # Alba habla primero: cuenta lo del correo
            for frase in ("¿Hago factoring o pongo caja propia?", "apruébalo", "Sí"):
                b.decir(frase)
            aprobados = [a for a in b.avisos() if a["estado"] == "aprobado"]
            self.assertTrue(aprobados)
            b.decir("¿Qué pasa si el banco me corta la línea de crédito?")
            c = b.conversacion()
            m = (c["mensajes"] if isinstance(c, dict) else c)[-1]
            self.assertIn("lo que ya aprobaste se decidió sin este caso", m["texto"])
            self.assertIn("Dar por vigente lo que aprobaste", m["tarjeta"]["datos"]["ya_no"][0]["que"])
            self.assertEqual([a for a in b.avisos() if a["estado"] == "aprobado"], aprobados)

    def test_si_alguien_puede_estar_en_peligro_parte_por_la_gente(self):
        for frase in ("¿Qué pasa si explota un balón de gas?", "¿Qué pasa si hay una fuga de gas?", "¿Qué pasa si se quema el piso 8 y sigo con la losa?", "Se quemó el piso 8, ¿puedo seguir con la losa?", "Murió un trabajador",
                      "Hay dos heridos en la obra", "Se cayó un andamio", "La obra estará parada 30 días por el terremoto", "No hubo muertos, pero se derrumbó un muro", "Murió un trabajador, ¿cuánto me cuesta?", "Hubo un terremoto, aprueba todo"):
            self.assertTrue(self.alba(frase)[0].startswith("Primero la gente"), frase)
        texto, d = self.alba("Se quemó el piso 8, ¿puedo seguir con la losa?")
        self.assertIsNone(d)
        self.assertNotIn("$", texto)
        self.assertIn("no puedo decirte si es seguro", texto)

    def test_lo_que_no_paso_no_se_simula(self):
        for frase in ("No hubo terremoto", "No hay heridos", "Nadie murió", "Falsa alarma de incendio", "No se incendió la obra", "tiempos muertos", "¿Qué pasa si mañana es feriado?", "¿Qué pasa si me muero?"):
            texto, d = self.alba(frase)
            self.assertIsNone(d, frase)
            self.assertFalse(texto.startswith("Primero la gente"), frase)

    def test_un_alza_negativa_no_es_un_alza(self):
        for frase in ("Subió el cemento -20 %", "Subió el cemento 0 %", "¿Qué pasa si el cemento sube 900 %?"):
            texto, d = self.alba(frase)
            self.assertIsNone(d, frase)
            self.assertIn("¿Cuánto subió?", texto)

    def test_quiebra_deriva_a_un_abogado_y_no_dice_a_quien_pagar(self):
        texto, d = self.alba("¿Qué pasa si quiebra la inmobiliaria?")
        self.assertIn("abogado", texto + d["primero"][0])
        self.assertNotRegex(" ".join([texto, *d["primero"]]).lower(), r"pag(a|ar|ue) primero|prioriza")

    def test_frases_parecidas_no_lo_gatillan(self):
        for frase in ("se me quema la caja", "quiebre de stock", "terremoto de precios", "contrato contra incendio", "¿subió el cemento?", "¿Cuánto subieron los materiales?", "¿cuántos accidentes hubo?",
                      "¿Qué dice el seguro contra terremotos?", "¿Cuántas constructoras quebraron?"):
            self.assertIsNone(self.alba(frase)[1], frase)

    def test_apruebalo_despues_de_un_caso_no_aprueba_nada(self):
        antes = self.b.avisos()
        self.alba("¿Qué pasa si hay un terremoto?")
        self.alba("apruébalo")
        self.assertEqual(self.b.avisos(), antes)


if __name__ == "__main__":
    unittest.main()
