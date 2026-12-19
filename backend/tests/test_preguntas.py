"""Las 21 preguntas de docs/preguntas-gerente.md, a Alba y con todos los servicios de verdad. Las cifras esperadas salen de cuenta_aparte.py."""
import re
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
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


def sin_numeros_de_mas(prueba, texto, frases, donde):
    """Cada frase está, con su cifra pegada a lo que mide, y fuera de ellas no queda ningún número."""
    resto = texto.replace("Edificio T3", "Edificio")
    for x in sorted((f.replace("Edificio T3", "Edificio") for f in frases), key=len, reverse=True):
        prueba.assertRegex(texto.replace("Edificio T3", "Edificio"), r"(?<![\w,])" + re.escape(x) + r"(?![\w%]|,\d)", donde)
        resto = re.sub(r"(?<![\w,])" + re.escape(x) + r"(?![\w%]|,\d)", "…", resto)
    prueba.assertNotRegex(resto, r"\d", f"{donde}: hay un número que nadie esperaba")


def esperadas():
    """{pregunta: (frases de Alba, lo que no debe decir, montos de la tabla, frases del documento)}. Todo número sale de cuenta_aparte o de los datos de ejemplo."""
    hoy, banco2, a60, norte = cuenta.Caja("edificio"), cuenta.Caja("edificio", tasa_linea=2), cuenta.Caja("edificio", dias=60), cuenta.Caja("edificio-norte")
    s, s2, s60, f = hoy.salidas(), banco2.salidas(), a60.salidas(), hoy.f
    entero = cuenta.Caja("edificio", dias=hoy.pactados + 30 * ceil((hoy.dias - hoy.pactados) / 30))  # el mismo atraso, corrido hasta el fin del segundo mes
    sm = entero.salidas()
    falta, mixta, mixta2, linea60 = plata(hoy.falta()), plata(s["mixta"]), plata(s2["mixta"]), plata(s60["linea"])
    retenido, (m2, perdido), alcanza = plata(cuenta.retenido_de_mas()), cuenta.material_sin_explicar("porcelanato"), cuenta.alcanza_hasta("silicona").strftime("%d-%m-%Y")
    (g1, g2), (e1, e2) = cuenta.atraso("obra_gruesa"), cuenta.atraso("instalacion_electrica")
    gruesa = next(x for x in cuenta.leer("edificio", "planificacion")["partidas"] if x["id"] == "obra_gruesa")
    plazo = (date.fromisoformat(gruesa["termino"]) - date.fromisoformat(gruesa["inicio"])).days + 1
    porc = next(x for x in cuenta.leer("edificio", "materiales")["materiales"] if x["id"] == "porcelanato")
    salio, toca = (f"{x:,.0f}".replace(",", ".") for x in (porc["despachado"] - porc["en_bodega"], porc["presupuesto_total"] * porc["avance"]))
    cita = {c["id"]: c["hoy"]["cita"] for c in cuenta.informe()["cifras"]}  # la frase textual del informe, no el valor que usa Alba
    pagina = {c["id"]: f"p. {c['hoy']['pagina']}" for c in cuenta.informe()["cifras"]}
    porcentaje = lambda id: re.search(r"([\d,]+) ?%", cita[id])[1] + " %"
    signo = lambda x: f"{float(x):g}".replace(".", ",").replace("-", "−") + " %"
    t25, bajo, alto, *rango = (float(x) for x in re.search(r"([-\d.]+) ([-\d.]+) / ([-\d.]+) ([\d.]+) / ([\d.]+)$", cita["inversion_total"]).groups())
    v25, v26, v27 = (signo(x) for x in cita["inversion_vivienda_privada"].split()[-3:])
    # Lo que el documento concluye, comprobado con la cuenta
    assert min(("factoring", "mixta"), key=s.get) == min(("factoring", "mixta"), key=s2.get) == "mixta" and "linea" not in s and "linea" not in s2
    assert s["debe_al_final"] == s60["debe_al_final"] == 0 and s60["linea"] < s60["factoring"] and norte.salidas() == {"caja_propia": 0}
    assert s["pide_al_banco"] > hoy.cupo and entero.dias > hoy.dias and "linea" not in sm and sm["mixta"] < sm["factoring"]
    aguanta = f"u caja aguanta que te paguen hasta a {hoy.aguanta()} días, y el pago viene a "
    peor, decisiones = f"En el peor mes faltarían {falta}", "Te tocan 4 decisiones: 3 críticas y 1 más"
    calendario = ["se paguen a 45 días", f"Si un pago llega entero en el segundo mes, podrían faltar {plata(a60.falta())}"]  # 15 días de atraso, si llegan juntos, son el mes completo
    caja = ["En Edificio T3 la plata no alcanza", f"T{aguanta}{hoy.dias}", peor]
    combinar = f"lo más barato que alcanza es combinar la línea del banco y factoring, cediendo {s['facturas']} estados de pago: cuesta "
    meses = f" en {f['horizonte_meses']} meses"
    aviso_caja = f"Faltará caja: en el peor mes faltan {falta}"
    electrica = f"Instalación eléctrica, pisos 1 al 8: entre {e1} y {e2} días de atraso"
    fac, banco = f["factoring"], f["linea"]
    return {
        "¿Cómo van mis obras?": (["Edificio T3 está en rojo: 3 avisos críticos por decidir", aviso_caja, "Mall Poniente está en amarillo", "Edificio Norte está en verde", "Te recomiendo partir por Edificio T3", *calendario, decisiones], [], [],
                                 ["Edificio T3 en rojo", f"en el peor mes faltan {falta}", "Mall Poniente en amarillo y Edificio Norte en verde", "Partir por T3"]),
        "¿Cómo va el Edificio Norte?": (["Edificio Norte está en verde", "no hay nada abierto"], ["T3"], [], ["En verde", "no hay nada abierto"]),
        "¿Qué decisiones tengo que tomar hoy?": ([decisiones, "En Edificio T3", aviso_caja, f"Estado de pago 10: retuvieron {retenido} más que lo pactado", f"Silicona: alcanza hasta el {alcanza}", f"Tu caja aguanta hasta {hoy.aguanta()} días y avisan {hoy.dias}", "¿Factoring o caja propia?", *calendario], [], [],
                                                 ["Son 4 decisiones", "todas de T3", f"la falta de {falta}", f"los {retenido} retenidos de más"]),
        "¿Vamos atrasados en alguna obra?": (["En Edificio T3: Obra gruesa", f"pisos 9 al 14: entre {g1} y {g2} días de atraso", electrica, "En Mall Poniente: Instalación eléctrica", "obra gruesa, pisos 9 al 14"], ["Faltará caja"], [],
                                             [f"En T3, la obra gruesa lleva entre {g1} y {g2} días de atraso", "también va atrasada en T3 y en el Mall, pero no es crítica", f"debía ir en {gruesa['avance_programado_pct']} % y va en {gruesa['avance_pct']} %, en {plazo} días de plazo"]),
        "¿Cuánto me retuvieron de más?": (["En Edificio T3", f"Estado de pago 10: retuvieron {retenido} más que lo pactado", "pedir al mandante que corrija la retención al 5 %", "página 2 del contrato"], [], [],
                                          [f"{retenido} en el estado de pago 10", "retuvieron 10 % y el contrato dice 5 %"]),
        "¿Estamos perdiendo material?": (["En Edificio T3", f"Porcelanato: falta explicar {num(m2)} m², {plata(perdido)}", f"salieron de bodega {salio} m² y al avance le corresponden {toca}", "Antes de reponer"], ["Silicona"], [],
                                         [f"Falta explicar {num(m2)} m² de porcelanato: {plata(perdido)}", f"salieron {salio} m² y al avance le tocan {toca}, a $12.000 cada uno"]),
        "¿Cuánta plata me va a faltar?": (caja, ["cupo"], [], [f"{falta} en el peor mes de T3", f"con los cobros a {hoy.dias} días"]),
        "¿Cuántos días aguanta mi caja si no me pagan?": (caja, ["cupo"], [], [f"Aguanta que paguen hasta a {hoy.aguanta()} días, y avisaron {hoy.dias}"]),
        "No me pagan: ¿hago factoring o pongo caja propia?": (
            ["En Edificio T3, ni caja propia ni solo factoring: combina la línea del banco y factoring, cediendo " + f"{s['facturas']} estados de pago", f"De lo que comparé, es lo que menos cuesta: {mixta}{meses}", "Antes pide un calendario de pago", "tasas supuestas", "si el cliente no paga, hay que devolver el adelanto"], ["cupo", "todavía le deberías"],
            [f"{hoy.aguanta()} días", str(hoy.dias), falta, plata(s["factoring"]), plata(s["pide_al_banco"]), plata(hoy.cupo)],
            ["Ni caja propia ni solo factoring", f"la caja aguanta que paguen hasta a {hoy.aguanta()} días y avisaron {hoy.dias}", "Antes, pedir un calendario de pago", f"lo más barato de lo que comparé es combinar banco y factoring, cediendo {s['facturas']} estados de pago. Cuesta {mixta} y en {f['horizonte_meses']} meses queda pagado",
             "si el cliente no paga, hay que devolver el adelanto", f"sin hacer nada faltan {falta}", f"solo factoring cuesta {plata(s['factoring'])}", f"solo banco no alcanza, porque se necesitan {plata(s['pide_al_banco'])} y el cupo es de {plata(hoy.cupo)}",
             f"factoring {num(fac['descuento_mensual_pct'])} % mensual más {num(fac['comision_pct'])} % de comisión y banco {num(banco['tasa_mensual_pct'])} % mensual", f"un adelanto menor al {fac['anticipo_pct']} %"]),
        "¿Y si el banco me cobra 2 %?": (
            ["Con el banco al 2 % mensual", "en Edificio T3", combinar.replace(str(s["facturas"]), str(s2["facturas"])) + mixta2 + meses, f"Antes costaba {mixta}", "tasas supuestas", "hay que devolver el adelanto"], ["Cambia la recomendación"], [],
            [f"Sube a {mixta2}, desde {mixta}", "La recomendación no cambia", "combinar sigue costando menos que solo factoring", "con el banco al 2 % mensual"]),
        "¿Qué pasa si me pagan a 60 días?": (
            ["Con el pago a 60 días", f"en Edificio T3, en el peor mes faltarían {plata(a60.falta())}", f"lo más barato que alcanza es usar la línea del banco: cuesta {linea60}{meses}", f"Cambia la recomendación: antes era combinar la línea del banco y factoring, por {mixta}", "tasas supuestas"],
            ["todavía le deberías", "devolver el adelanto"], [],
            [f"es usar la línea del banco: cuesta {linea60} y en {f['horizonte_meses']} meses queda pagada", f"Sin usarla, en el peor mes faltarían {plata(a60.falta())}", "con los cobros a 60 días"]),
        f"¿Y si me pagan a {entero.dias} días?": (
            [f"Con el pago a {entero.dias} días", f"en Edificio T3, en el peor mes faltarían {plata(entero.falta())}", combinar.replace(str(s["facturas"]), str(sm["facturas"])) + plata(sm["mixta"]) + meses, f"Antes costaba {mixta}", "tasas supuestas", "hay que devolver el adelanto"], ["Cambia la recomendación"], [],
            [f"En el peor mes faltarían {plata(entero.falta())}", f"sigue siendo combinar banco y factoring, pero cediendo {sm['facturas']} estados de pago: cuesta {plata(sm['mixta'])}", f"con los cobros a {entero.dias} días",
             f"reparte los {hoy.dias - hoy.pactados} días de atraso entre dos meses", f"son {entero.dias - hoy.pactados} días de atraso, o sea, pago a {entero.dias}"]),
        "¿Me conviene hacer factoring en el Edificio Norte?": (["En Edificio Norte, no conviene", f"Si te pagan a {norte.dias} días, tu caja aguanta"], ["T3"], [], ["No", f"Le pagan a {norte.dias} días y la caja aguanta"]),
        "¿Qué dice la Cámara del alza de los materiales?": ([f"Alza anual de los materiales de construcción: {porcentaje('materiales_vs_uf')}", "promedio julio-agosto 2026", "Nuestra lectura: la UF subió 4 %", "deja sin cubrir cerca de 1 punto", "no cambia sola la caja"], [], [],
                                                         [f"Subieron {porcentaje('materiales_vs_uf')} y la UF, 4 %", "deja sin cubrir cerca de 1 punto", f"MACh 70, {pagina['materiales_vs_uf']}"]),
        "¿Cuánto han subido los sueldos en la construcción?": ([f"Alza de los sueldos reales de la construcción: {porcentaje('sueldos_reales')}", "segundo trimestre 2026", "por sobre la inflación"], [], [],
                                                             [f"{porcentaje('sueldos_reales')} por sobre la inflación", f"MACh 70, {pagina['sueldos_reales']}"]),
        "¿Cómo viene la inversión en construcción el 2027?": (
            [f"Inversión total en construcción: {signo(num((bajo + alto) / 2).replace(',', '.'))}, 2026, proyectado", f"El año anterior fue {signo(t25)}, 2025", f"Para 2027: de {signo(rango[0])} a {signo(rango[1])}",
             f"Inversión en vivienda privada: {v26}, 2026, proyectado", f"El año anterior fue {v25}, 2025", f"Para 2027 proyecta +{v27}", "menos obra privada nueva en 2026"], [], [],
            [f"La Cámara proyecta entre {signo(rango[0])} y {signo(rango[1])} de alza en total, y +{v27} en vivienda privada", f"MACh 70, {pagina['inversion_total']}"]),
    }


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

    def comprobar(self, pregunta, frases, no_dice=(), tabla=()):
        m = self.b.decir(pregunta)
        sin_numeros_de_mas(self, m["texto"], frases, pregunta)
        for x in no_dice:
            self.assertNotIn(x, m["texto"], pregunta)
        if tabla:
            self.assertLessEqual(set(tabla), set(en_la_tabla(m["tarjeta"])), pregunta)

    def test_las_16_con_respuesta(self):
        self.assertEqual(len(self.esperadas), 16)
        for pregunta, (frases, no_dice, tabla, _) in self.esperadas.items():
            with self.subTest(pregunta):
                self.comprobar(pregunta, frases, no_dice, tabla)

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
        for pregunta in demo:
            with self.subTest(pregunta):
                if pregunta in self.esperadas:
                    self.comprobar(pregunta, *self.esperadas[pregunta][:3])
                else:
                    self.assertIn(dict(SIN_DATO)[pregunta], self.b.decir(pregunta)["texto"])

    def test_a_105_dias_avisa_que_queda_debiendo(self):
        hoy, c = cuenta.Caja("edificio"), cuenta.Caja("edificio", dias=105)
        s = c.salidas()
        self.assertGreater(s["debe_al_final"], 0)
        self.comprobar("¿Qué pasa si me pagan a 105 días?", [
            "Con el pago a 105 días", f"cediendo {s['facturas']} estados de pago: cuesta {plata(s['mixta'])} en 10 meses", f"Antes costaba {plata(hoy.salidas()['mixta'])}",
            f"en el peor mes faltarían {plata(c.falta())}", f"al cerrar esos 10 meses todavía le deberías {plata(s['debe_al_final'])} al banco"])

    def test_el_pago_entero_el_segundo_mes_lleva_a_la_pregunta_de_90_dias(self):
        pregunta = next(f for f in self.esperadas if f.startswith("¿Y si me pagan a"))
        dias = re.search(r"\d+ días", pregunta)[0]
        sin_numeros_de_mas(self, self.b.decir("¿Y si el pago del Edificio T3 llega entero el segundo mes?")["texto"],
                           [f"los pagos a {cuenta.Caja('edificio').dias} días de Edificio T3", f"es como si te pagaran a {dias}", f"¿Lo probamos con {dias}?"], "pago entero")
        sin_numeros_de_mas(self, self.b.decir("sí")["texto"], self.esperadas[pregunta][0], "pago entero, sí")

    def test_el_documento_dice_lo_mismo(self):
        filas = [linea.strip("|").split("|") for linea in DOC.splitlines() if re.match(r"\| \d+ \|", linea)]
        tabla = {c[1].strip(): c[2] + "|" + c[3] for c in filas}
        self.assertEqual([int(c[0]) for c in filas], list(range(1, 22)))
        self.assertEqual(list(tabla), [*self.esperadas, *(p for p, _ in SIN_DATO)])
        for pregunta, (*_, frases) in self.esperadas.items():
            with self.subTest(pregunta):
                sin_numeros_de_mas(self, tabla[pregunta].replace("T3", "Edificio T3").replace("Edificio Edificio", "Edificio").replace("MACh 70", "MACh"),
                                   [x.replace("T3", "Edificio T3").replace("Edificio Edificio", "Edificio").replace("MACh 70", "MACh") for x in frases], pregunta)
        for pregunta, _ in SIN_DATO:
            with self.subTest(pregunta):
                self.assertTrue(tabla[pregunta].startswith(" No lo sabe"))
                self.assertNotRegex(tabla[pregunta].replace("T3", ""), r"\d")

    def test_lo_que_se_dice_en_la_demo_calza(self):
        hoy, a60 = cuenta.Caja("edificio"), cuenta.Caja("edificio", dias=60)
        demo = "\n".join(re.sub(r"^\d\. \*\*«.+?»\*\*", "", x) for x in DOC.split("\n## ")[1].splitlines())
        sin_numeros_de_mas(self, demo, ["un rojo, un amarillo, un verde", f"negociar {hoy.dias - a60.dias} días baja el costo de {plata(hoy.salidas()['mixta']).removesuffix(' millones')} a {plata(a60.salidas()['linea'])}"], "demo")
        self.assertEqual(sorted(x["color"] for x in self.b.semaforo()), ["amarillo", "rojo", "verde"])


class Aprobar(unittest.TestCase):
    def test_aprobar_la_salida_deja_los_borradores(self):
        """Con su propio backend: registrar una decisión cambiaría las respuestas de las otras pruebas."""
        hoy = cuenta.Caja("edificio")
        with Backend() as b:
            b.revisar()
            b.decir("No me pagan: ¿hago factoring o pongo caja propia?")
            b.decir("¿Y si me pagan a 60 días?")
            # Todo lo que se aprueba, con sus cifras, en cinco frases. El riesgo y el contrato sin leer salen del cálculo
            c = b.decir("apruébalo")["texto"]
            fecha = cuenta.leer("edificio", "financiamiento")["pago"]["fecha_aviso"]
            sin_numeros_de_mas(self, c, [f"Combinar la línea del banco y factoring en Edificio T3: {plata(hoy.salidas()['mixta'])}, solo si no aceptan un calendario de pago", "lo que probamos con el pago a 60 días no cambia el aviso",
                                         "Si el cliente no paga, hay que devolver el adelanto", "No he visto el contrato de la línea: confirma con el banco que ceder facturas no la suspende", f"el correo del {date.fromisoformat(fecha):%d-%m-%Y}, que nadie ha confirmado", "sin enviar ni pagar nada: ¿confirmas"], "confirmación")
            self.assertEqual(len(re.findall(r"[.?](?= |$)", c)), 5, c)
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
