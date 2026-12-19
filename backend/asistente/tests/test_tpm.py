import json
import re
import unittest
from pathlib import Path

from app import entender, tpm

from . import test_frases
from .test_asistente import TPM, TPM_VENTAS

RAIZ = Path(__file__).resolve().parents[3]


def comparacion(costo, id_="mixta", nombre="Combinar la línea del banco y factoring", dias=75):
    caja = {"id": "caja_propia", "nombre": "Poner caja propia", "costo_clp": 0, "caja_minima_clp": -300_000_000}
    return {"opciones": [caja, {"id": id_, "nombre": nombre, "costo_clp": costo}] if id_ else [caja, {"id": "linea", "nombre": "Usar la línea", "costo_clp": 1}], "recomendada": id_,
            "horizonte_meses": 10, "equilibrio_dias": 56, "dias_avisados": dias}


class Entiende(unittest.TestCase):
    def test_frases_de_la_tpm(self):
        for f in ("¿Cómo me afecta el alza de la TPM?", "como me afecta el alza de la tpm", "la TPM", "subió la tasa del Banco Central", "subió la tasa del Banco Central, ¿cómo me afecta?", "¿y si sube el interés?", "si sube el interés",
                  "¿qué pasa si suben las tasas de interés?", "subieron las tasas", "¿me afecta el aumento de la tasa de política monetaria?", "¿A cuánto está la tasa del Banco Central?"):
            self.assertEqual(entender.por_reglas(f), "tpm", f)

    def test_no_se_roba_otras_preguntas(self):
        doc = (RAIZ / "docs/preguntas-gerente.md").read_text(encoding="utf-8")
        otras = re.findall(r"^\| \d+ \| (.+?) \|", doc, re.M)
        self.assertEqual(len(otras), 21)
        for archivo in ("propias.txt", "ajenas.txt"):
            otras += [x.split("|")[2].strip() for x in (RAIZ / "backend/biblioteca/preguntas" / archivo).read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")]
        otras += ["¿y si el banco me cobra 2 %?", "el banco al 1,5 %", "¿y si el banco me sube la tasa?", "¿y si sube la tasa del factoring?", "¿qué dice la Cámara del alza de los materiales?", "¿cuánto subieron los sueldos?",
                  "¿subió la tasa hipotecaria?", "¿y si me pagan a 90 días?", "cuánto le debo al banco", "¿cuánto subió la multa por atraso?", "¿qué dice el contrato sobre el interés de la línea?", "¿cómo van mis obras?", "apruébalo"]
        for f in otras:
            self.assertNotEqual(entender.por_reglas(f), "tpm", f)


class Dice(unittest.TestCase):
    def test_el_dato_trae_fecha_y_fuente(self):
        self.assertEqual((TPM["antes_pct"], TPM["ahora_pct"], TPM["desde"], TPM["cargado"]), (4.5, 4.75, "2026-12-16", "2026-12-19"))
        self.assertTrue(all(f["url"].startswith("https://") for f in TPM["fuentes"]))
        self.assertNotIn("TPM", json.dumps(json.loads((RAIZ / "datos/macro-cchc.json").read_text(encoding="utf-8"))["cifras"]))  # aparte de las de la Cámara
        self.assertEqual(tpm.resumen(TPM), "TPM: 4,50 % → 4,75 %, desde el 16-12")

    def test_cada_resultado_del_calculo(self):
        for hoy, con, dice, calla in (
                (comparacion(40_000_000), comparacion(40_100_000), ("costaría $100.000 más", "la recomendación no cambia", "El efecto es chico", "el problema es el plazo de pago, no la TPM: con el pago a 75 días, en el peor mes te faltan $300 millones", "tasa fija no cambia"), ()),
                (comparacion(40_000_000), comparacion(50_000_000), ("costaría $10 millones más", "tasa fija"), ("chico",)),
                (comparacion(40_000_000), comparacion(40_000_000), ("cuesta lo mismo", "tasa fija"), ("más en",)),
                (comparacion(40_000_000, dias=50), comparacion(40_100_000, dias=50), ("El efecto es chico.",), ("plazo",)),
                (comparacion(40_000_000), comparacion(42_000_000, "factoring", "Hacer factoring"), ("cambiaría la recomendación: de combinar", "a hacer factoring, por $42 millones"), ("no cambia;",)),
                (comparacion(40_000_000), comparacion(0, None), ("ya no alcanzaría ninguna",), ("$",)),
                (comparacion(0, None), comparacion(0, None), ("seguiría sin alcanzar",), ("más en",))):
            r = tpm.efecto(hoy, con, "Edificio T3")
            for x in dice:
                self.assertIn(x, r)
            for x in calla:
                self.assertNotIn(x, r)


class Ventas(unittest.TestCase):
    def test_frases_de_ventas(self):
        for f in ("¿cómo afecta la TPM a las ventas?", "¿se venderá menos por el alza?", "se vendera menos por el alza", "¿cómo se ven afectadas las ventas por el alza de la TPM?", "¿y si sube la tasa hipotecaria, vendo menos?",
                  "¿baja la venta de viviendas si suben las tasas?", "¿voy a vender menos departamentos por el alza del interés?"):
            self.assertEqual(entender.por_reglas(f), "tpm_ventas", f)
        for f, tema in (("¿afecta el alza del dólar a las ventas?", "sin_dato"), ("¿el alza del acero afecta la venta?", "macro"), ("¿qué dice la Cámara de las ventas?", "macro"), ("¿cuántas viviendas sin vender hay?", "macro"), ("¿cuánto he vendido en el edificio?", "sin_dato"), ("¿qué dice la Cámara del alza de los materiales?", "macro"),
                        ("¿Cómo me afecta el alza de la TPM?", "tpm")):
            self.assertEqual(entender.por_reglas(f), tema, f)

    def test_son_puntos_de_crecimiento_y_no_porcentaje_de_ventas(self):
        r, tarjeta = tpm.ventas(TPM, TPM_VENTAS)
        self.assertEqual(r, "Con el alza sola no puedo pronosticar una baja. Si la tasa hipotecaria subiera los mismos 0,25 puntos, las ventas de vivienda nueva en Chile crecerían unos 4 puntos menos al año, entre 2 y 6. "
                            "Por ejemplo, si iban a crecer 5 %, crecerían cerca de 1 %. Es un escenario con datos del país de 2019 a 2025, sin 2020 ni 2021. Si se suman, el efecto no es claro. No es una proyección de tu obra.")
        self.assertNotRegex(r, r"\d ?% (menos|menores)|\$|departamento|descuento|detect")
        self.assertIsNone(tarjeta)

    def test_las_cifras_salen_del_archivo(self):
        otra = {**TPM_VENTAS, "hipotecaria_a_ventas": {**TPM_VENTAS["hipotecaria_a_ventas"], "puntos": -40, "rango": [-80, -20]}}
        self.assertIn("unos 10 puntos menos al año, entre 5 y 20", tpm.ventas(TPM, otra)[0])
        self.assertTrue(all(f["url"].startswith("https://") for f in TPM_VENTAS["fuentes"]))
        self.assertLess(TPM_VENTAS["tpm_a_ventas"]["rango"][0], 0)  # por eso «con el alza sola no puedo»: el rango incluye cero
        self.assertGreater(TPM_VENTAS["tpm_a_ventas"]["rango"][1], 0)
        self.assertNotIn("%", tpm.ventas({**TPM, "ahora_pct": 4.0}, TPM_VENTAS)[0])


class Conversa(unittest.TestCase):
    """Con las tres obras inventadas de test_frases."""
    setUp = empezar = test_frases.Frases.empezar
    hablar, decidido = test_frases.Frases.hablar, test_frases.Frases.decidido

    def test_contesta_y_no_deja_nada_por_aprobar(self):
        r = self.hablar("¿Cómo me afecta el alza de la TPM?")
        self.assertIn("en Edificio T3", r)
        self.assertNotIn("detect", r)
        self.assertIn("¿Cuál?", self.hablar("¿Cómo van mis obras?", "¿Cómo me afecta el alza de la TPM?", "apruébalo"))
        self.hablar("sí")
        self.assertEqual(self.decidido(), [])

    def test_las_ventas_solo_si_las_preguntan_y_dice_de_donde_salen(self):
        self.assertNotIn("ventas", self.hablar("¿Cómo me afecta el alza de la TPM?"))
        self.assertEqual(self.hablar("sí"), "No hay nada esperando tu confirmación.")
        self.assertIn("unos 4 puntos menos al año", self.hablar("¿cómo afecta la TPM a las ventas?"))
        self.assertIn("con series públicas: CChC", self.hablar("¿de dónde salió ese dato?"))
        self.assertIn("¿Cuál?", self.hablar("¿Cómo van mis obras?", "¿cómo afecta la TPM a las ventas?", "apruébalo"))
        self.assertEqual(self.decidido(), [])

    def test_simular_y_preguntar_por_la_tpm_no_se_mezclan(self):
        self.assertIn("simulación con datos inventados", self.hablar("¿Cómo me afecta el alza de la TPM?", "simula un edificio de 10 pisos"))
        self.assertIn("en Edificio T3", self.hablar("simula un edificio de 10 pisos", "¿Cómo me afecta el alza de la TPM?"))

    def test_otra_tasa_o_una_baja_no_se_calculan(self):
        for f in ("¿y si la TPM baja?", "¿y si la TPM sube a 6 %?", "¿cómo me afecta la TPM si me pagan a 60 días?"):
            self.assertTrue(self.hablar(f).startswith("Solo puedo calcular el cambio que tengo cargado."), f)
        self.assertTrue(self.hablar("la TPM subió a 4,75 %").startswith("El Banco Central subió"))

    def test_sigue_la_obra_y_dice_de_donde_sale(self):
        self.assertIn("En Edificio Norte no te cambia la cuenta", self.hablar("¿Cómo me afecta el alza de la TPM?", "¿y en el Edificio Norte?"))
        self.assertIn("No tengo Bodegas Sur", self.hablar("¿Cómo me afecta la TPM en Bodegas Sur?"))


if __name__ == "__main__":
    unittest.main()
