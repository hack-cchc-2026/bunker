"""Las 21 preguntas de docs/preguntas-gerente.md, a Alba y con todos los servicios de verdad. Las cifras esperadas salen de cuenta_aparte.py."""
import re
import sys
import unittest
from datetime import datetime, timedelta, timezone
from math import ceil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from levantar import Backend  # noqa: E402

from tests import cuenta_aparte as cuenta  # noqa: E402

DOC = (cuenta.RAIZ / "docs" / "preguntas-gerente.md").read_text(encoding="utf-8")


def num(x):
    return f"{round(x, 1):g}".replace(".", ",")


def plata(x):
    return f"${num(x)} millones"


def en_la_tabla(tarjeta):
    """Los días de la barra y los montos de la tabla de financiamiento, escritos como en la conversación."""
    yield from (f"{tarjeta['datos']['equilibrio_dias']} días", str(tarjeta["datos"]["dias_avisados"]))
    for o in tarjeta["datos"]["opciones"]:
        yield from (plata(o["costo_clp"] / 1e6), plata(-o["caja_minima_clp"] / 1e6))
        yield from (plata(int(x.replace(".", "")) / 1e6) for x in re.findall(r"\$([\d.]*\d)", o.get("por_que_no") or ""))


def esperadas():
    """(pregunta, cifras, conclusión, lo que no debe decir, cifras que van en la tabla y no en el texto). Las cifras también tienen que estar en el documento."""
    hoy, banco2, a60, norte = cuenta.Caja("edificio"), cuenta.Caja("edificio", tasa_linea=2), cuenta.Caja("edificio", dias=60), cuenta.Caja("edificio-norte")
    s, s2, s60 = hoy.salidas(), banco2.salidas(), a60.salidas()
    entero = cuenta.Caja("edificio", dias=hoy.pactados + 30 * ceil((hoy.dias - hoy.pactados) / 30))  # el mismo atraso, corrido hasta el fin del segundo mes
    assert entero.dias > hoy.dias
    sm = entero.salidas()
    falta, dias = plata(hoy.falta()), [f"{hoy.aguanta()} días", str(hoy.dias)]
    gruesa, (m2, perdido) = cuenta.atraso("obra_gruesa"), cuenta.material_sin_explicar("porcelanato")
    cita = {c["id"]: c["hoy"]["cita"] for c in cuenta.informe()["cifras"]}  # la frase textual del informe, no el valor que usa Alba
    porcentaje = lambda id: re.search(r"([\d,]+) ?%", cita[id])[1] + " %"
    total_2027 = [n.replace(".", ",") + " %" for n in re.search(r"([\d.]+) / ([\d.]+)$", cita["inversion_total"]).groups()]
    vivienda_2027 = "+" + cita["inversion_vivienda_privada"].split()[-1].replace(".", ",") + " %"
    assert min(s, key=lambda k: s[k] if k in ("linea", "factoring", "mixta") else 9e9) == "mixta" and "linea" not in s
    assert s["debe_al_final"] == s60["debe_al_final"] == 0  # el documento dice que queda pagado
    assert s60["linea"] < s60["factoring"] and norte.salidas() == {"caja_propia": 0}
    return [
        ("¿Cómo van mis obras?", [falta], ["Edificio T3 está en rojo", "Mall Poniente está en amarillo", "Edificio Norte está en verde", "partir por Edificio T3"], []),
        ("¿Cómo va el Edificio Norte?", [], ["en verde", "no hay nada abierto"], ["T3"]),
        ("¿Qué decisiones tengo que tomar hoy?", ["4 decisiones", falta, plata(cuenta.retenido_de_mas())], ["Silicona", "¿Factoring o caja propia?", "calendario de pago"], []),
        ("¿Vamos atrasados en alguna obra?", ["entre {} y {} días".format(*gruesa)], ["Obra gruesa"], ["Faltará caja"]),
        ("¿Cuánto me retuvieron de más?", [plata(cuenta.retenido_de_mas())], ["Estado de pago 10", "corrija la retención al 5 %"], []),
        ("¿Estamos perdiendo material?", [f"{num(m2)} m²", plata(perdido)], ["Porcelanato", "Antes de reponer"], ["Silicona"]),
        ("¿Cuánta plata me va a faltar?", [falta], ["la plata no alcanza"], ["cupo"]),
        ("¿Cuántos días aguanta mi caja si no me pagan?", dias, ["no alcanza"], ["cupo"]),
        ("No me pagan: ¿hago factoring o pongo caja propia?", [plata(s["mixta"]), f"{s['facturas']} estados de pago", "10 meses"],
         ["En Edificio T3, ni caja propia ni solo factoring: combina la línea del banco y factoring", "De lo que comparé", "Antes pide un calendario de pago", "tasas supuestas", "hay que devolver el adelanto"],
         ["cupo", "todavía le deberías"], [*dias, falta, plata(s["factoring"]), plata(s["pide_al_banco"]), plata(hoy.cupo)]),
        ("¿Y si el banco me cobra 2 %?", [plata(s2["mixta"]), plata(s["mixta"])], ["al 2 % mensual", "combinar la línea del banco y factoring", "tasas supuestas", "hay que devolver el adelanto"], ["Cambia la recomendación"]),
        ("¿Qué pasa si me pagan a 60 días?", [plata(s60["linea"]), plata(a60.falta())], ["lo más barato que alcanza es usar la línea del banco", "Cambia la recomendación", "tasas supuestas"], ["2 %", "todavía le deberías", "devolver el adelanto"]),
        (f"¿Y si me pagan a {entero.dias} días?", [plata(entero.falta()), plata(sm["mixta"]), f"{sm['facturas']} estados de pago"],
         ["lo más barato que alcanza es combinar la línea del banco y factoring", "Antes costaba " + plata(s["mixta"])], ["2 %"]),
        ("¿Me conviene hacer factoring en el Edificio Norte?", [f"{norte.dias} días"], ["no conviene", "tu caja aguanta"], ["T3"]),
        ("¿Qué dice la Cámara del alza de los materiales?", [porcentaje("materiales_vs_uf"), "4 %", "1 punto"], ["Nuestra lectura", "no cambia sola la caja"], []),
        ("¿Cuánto han subido los sueldos en la construcción?", [porcentaje("sueldos_reales")], ["por sobre la inflación"], []),
        ("¿Cómo viene la inversión en construcción el 2027?", [*total_2027, vivienda_2027], ["Para 2027", "proyect"], []),
    ]


SIN_DATO = [
    ("¿Cuánto se demoran en pagar las inmobiliarias, según la Cámara?", "no traen ese número"),
    ("¿Cuántas constructoras han quebrado este año, según la Cámara?", "no las traen"),
    ("¿A cuánto va a estar el dólar en marzo?", "tampoco los proyecto"),
    ("¿Qué banco me presta más barato?", "uso tasas supuestas"),
    ("¿Cuánto voy a ganar en el Edificio T3?", "solo veo la caja"),
]


class Preguntas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = Backend()
        cls.b.__enter__()
        cls.addClassCleanup(cls.b.__exit__)
        for obra in ("edificio", "edificio-norte", "mall-poniente"):  # lo mismo que hace levantar.py --pantalla
            cls.b.revisar(obra=obra)
        cls.b.escalar(datetime.now(timezone.utc) + timedelta(hours=5))
        cls.b.conversacion()
        cls.esperadas = esperadas()

    def comprobar(self, pregunta, cifras, conclusion, no_dice, tabla=()):
        m = self.b.decir(pregunta)
        texto = m["texto"]
        if tabla:
            self.assertLessEqual(set(tabla), set(en_la_tabla(m["tarjeta"])), pregunta)
        for x in (*cifras, *conclusion):
            self.assertIn(x, texto, pregunta)
        for x in no_dice:
            self.assertNotIn(x, texto, pregunta)

    def test_las_16_con_respuesta(self):
        self.assertEqual(len(self.esperadas), 16)
        for fila in self.esperadas:
            with self.subTest(fila[0]):
                self.comprobar(*fila)

    def test_las_5_sin_dato_no_dan_ninguna_cifra(self):
        self.assertEqual(len(SIN_DATO), 5)
        for pregunta, por_que in SIN_DATO:
            with self.subTest(pregunta):
                m = self.b.decir(pregunta)
                self.assertTrue(m["texto"].startswith("No tengo "), m["texto"])
                self.assertIn(por_que, m["texto"])
                self.assertNotRegex(m["texto"], r"\d")
                self.assertIsNone(m["tarjeta"])

    def test_la_demo_en_su_orden(self):
        demo = re.findall(r"^\d\. \*\*«(.+?)»\*\*", DOC, re.M)
        self.assertEqual(len(demo), 5)
        filas = {f[0]: f for f in self.esperadas}
        for pregunta in demo:
            with self.subTest(pregunta):
                if pregunta in filas:
                    self.comprobar(*filas[pregunta])
                else:
                    self.assertIn(dict(SIN_DATO)[pregunta], self.b.decir(pregunta)["texto"])

    def test_a_105_dias_avisa_que_queda_debiendo(self):
        s = cuenta.Caja("edificio", dias=105).salidas()
        self.assertGreater(s["debe_al_final"], 0)
        self.comprobar("¿Qué pasa si me pagan a 105 días?", [plata(s["mixta"]), f"{s['facturas']} estados de pago", f"le deberías {plata(s['debe_al_final'])} al banco"], [], [])

    def test_el_pago_entero_el_segundo_mes_lleva_a_la_pregunta_de_90_dias(self):
        pregunta, cifras, *_ = next(f for f in self.esperadas if f[0].startswith("¿Y si me pagan a"))
        self.assertIn(re.search(r"a \d+ días", pregunta)[0].replace("a ", "¿Lo probamos con "), self.b.decir("¿Y si el pago del Edificio T3 llega entero el segundo mes?")["texto"])
        texto = self.b.decir("sí")["texto"]
        for x in cifras:
            self.assertIn(x, texto)

    def test_el_documento_dice_las_mismas_cifras(self):
        tabla = {c[1].strip(): c[2] for linea in DOC.splitlines() if re.match(r"\| \d+ \|", linea) for c in [linea.strip("|").split("|")]}
        self.assertEqual(list(tabla), [f[0] for f in self.esperadas] + [p for p, _ in SIN_DATO])
        for pregunta, cifras, _, _, *en_tabla in self.esperadas:
            for x in (*cifras, *(en_tabla[0] if en_tabla else ())):
                self.assertIn(x, tabla[pregunta], pregunta)


class Aprobar(unittest.TestCase):
    def test_aprobar_la_salida_deja_los_borradores(self):
        """Con su propio backend: registrar una decisión cambiaría las respuestas de las otras pruebas."""
        hoy = cuenta.Caja("edificio")
        with Backend() as b:
            b.revisar()
            b.decir("No me pagan: ¿hago factoring o pongo caja propia?")
            b.decir("¿Y si me pagan a 60 días?")
            self.assertIn("calendario de pago", b.decir("apruébalo")["texto"])
            m = b.decir("sí")
            self.assertEqual((m["tarjeta"] or {}).get("tipo"), "borradores", m["texto"])
            self.assertEqual([x["para"] for x in m["tarjeta"]["datos"]], ["Inmobiliaria", "Empresa de factoring", "Banco"])
            cliente, factoring, _ = (x["texto"] for x in m["tarjeta"]["datos"])
            self.assertIn(f"a {hoy.pactados} días. Nos avisaron que los harán a {hoy.dias} días", cliente)  # lo avisado, no los 60 que probó
            self.assertEqual(factoring.count("se presentará en"), hoy.salidas()["facturas"])
            self.assertEqual([a["clave"] for a in b.avisos() if a["estado"] == "aprobado"], ["financiamiento/pago/salida"])
            self.assertEqual(b.decir("muéstrame los borradores")["tarjeta"], m["tarjeta"])
            b.revisar()  # la revisión del día siguiente no borra la decisión
            t3 = next(o for o in b.semaforo() if o["obra_id"] == "edificio")
            self.assertEqual(t3["color"], "rojo")
            self.assertIn("Ya decidiste. Falta la respuesta de la inmobiliaria", t3["razon"])


if __name__ == "__main__":
    unittest.main()
