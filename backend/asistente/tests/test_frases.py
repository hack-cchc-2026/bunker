"""Frases de gerente que hacían contestar con otra obra, otro tema u otro supuesto, o aprobar un aviso que no se nombró."""
import re
import unittest.mock

from app import entender
from app.conversar import Asistente, FallaVecino
from app.memoria import Memoria

from .test_asistente import INFORME, Vecinos, aviso

OBRAS = [{"obra_id": "edificio", "nombre": "Edificio T3", "color": "rojo", "razon": "1 aviso crítico por decidir"},
         {"obra_id": "mall", "nombre": "Mall Poniente", "color": "amarillo", "razon": "1 aviso por decidir"},
         {"obra_id": "norte", "nombre": "Edificio Norte", "color": "verde", "razon": "Se revisó completa"}]
CAJA, FACTORING = "caja/falta", "financiamiento/pago/salida"
RETENCION, SILICONA, MULTA = "contratos/ep-10/retencion", "materiales/silicona/quiebre", "contratos/multa/sin_confirmar"


class Tres(Vecinos):
    """Tres obras, y anota para cuál se pidió cada cálculo."""
    supuestos, responsable = (), True

    def semaforo(self):
        return OBRAS

    def financiamiento(self, obra, cambios):
        self.obras = [*getattr(self, "obras", []), obra]
        return {**super().financiamiento(obra, {"dias_avisados": 30, **cambios} if obra != "edificio" else cambios), "supuestos": self.supuestos, "con_responsabilidad": self.responsable}


class Frases(unittest.TestCase):
    def setUp(self):
        self.empezar()

    def empezar(self):
        self.m = Memoria()
        self.v = Tres(aviso(subio=True, texto="Acordar un calendario de pago. El segundo mes puede faltar plata"),
                      aviso(RETENCION, subio=True, titulo="Estado de pago 10: retuvieron $21.493.600 más que lo pactado", texto="Pedir que corrijan la retención"),
                      aviso(SILICONA, subio=True, titulo="Silicona: alcanza hasta el 22-12", texto="Buscar entrega urgente"),
                      aviso(FACTORING, para="Gerente general", titulo="¿Factoring o caja propia?", texto="Combinar la línea del banco y factoring"),
                      aviso(MULTA, "media", "Administrador de contrato", titulo="Multa por día de atraso: 0,05 %", obra_id="mall"))

    def hablar(self, *frases):
        """La última respuesta, con `visto` como lo manda la pantalla."""
        visto = None
        for f in frases:
            m = Asistente(self.m, "e", self.v, INFORME).responder(f, visto)
            visto = m["id"]
        return m["texto"]

    def decidido(self):
        return [(d["clave"], d["decision"]) for d in self.v.decisiones]

    def test_aprueba_el_que_se_mostro_o_el_que_se_nombro(self):
        for frases, clave in ((("¿Factoring o caja propia?", "Apruébalo"), FACTORING), (("¿Factoring o caja propia?", "Dale, apruébalo"), FACTORING), (("¿Factoring o caja propia?", "Sí, lo apruebo"), FACTORING),
                              (("¿Cómo van mis obras?", "Apruebo"), CAJA), (("¿Cuánto me retuvieron de más?", "Apruebo eso"), RETENCION), (("¿Cómo van mis obras?", "Apruebo lo de la silicona"), SILICONA),
                              (("¿Qué decisiones tengo que tomar?", "Aprueba lo de la retención"), RETENCION), (("Apruebo el factoring",), FACTORING), (("¿Cómo va el Edificio Norte?", "¿Cómo va el T3?", "Apruébalo"), CAJA),
                              (("¿Cómo van mis obras?", "¿Ya está aprobado?", "Apruébalo"), CAJA)):
            self.empezar()
            self.assertIn("¿confirmas?", self.hablar(*frases), frases)
            self.hablar("Sí")
            self.assertEqual(self.decidido(), [(clave, "aprobado")], frases)

    def test_si_no_esta_claro_cual_pregunta(self):
        for frases in (("¿Cómo va el Edificio Norte?", "Apruébalo"), ("¿Cuánto me retuvieron de más?", "¿Vamos atrasados en el Edificio Norte?", "Apruebo"), ("¿Cuánta plata me va a faltar en el norte?", "Apruebo"),
                       ("¿Cómo van mis obras?", "¿Qué dice la Cámara?", "Apruébalo"), ("¿Cómo van mis obras?", "Apruebo la segunda"), ("¿Cómo van mis obras?", "Apruebo las cuatro"), ("¿Cómo van mis obras?", "No apruebo nada"),
                       ("¿Cómo van mis obras?", "Apruebo la compra de la grúa")):
            self.empezar()
            self.assertIn("¿Cuál?", self.hablar(*frases), frases)
            self.hablar("Sí")
            self.assertEqual(self.decidido(), [], frases)

    def test_el_aviso_de_otra_obra_no_se_cambia_por_el_de_esta(self):
        self.assertIn("le toca a otra persona", self.hablar("¿Cómo van mis obras?", "Apruebo lo del Mall Poniente"))
        self.assertIn("No tengo Edificio Sur", self.hablar("¿Cómo van mis obras?", "Apruebo lo del Edificio Sur"))

    def test_hablar_de_aprobar_no_es_una_orden(self):
        for frase in ("No estoy seguro de aprobar", "¿Ya está aprobado?", "¿El directorio aprueba esto?", "El banco me aprueba el crédito si pago", "Apruebo, pero a 60 días", "No sé si lo apruebo"):
            self.empezar()
            self.assertIn("No registré nada", self.hablar("¿Cómo van mis obras?", frase), frase)
            self.hablar("Sí")
            self.assertEqual(self.decidido(), [], frase)

    def test_para_registrar_hace_falta_un_si_claro(self):
        for casi in ("dale", "ok", "ya", "claro", "¿sí?", "¿confirmo?", "¿sí, lo apruebo?"):
            self.empezar()
            self.assertIn("«sí, confirmo»", self.hablar("¿Cómo van mis obras?", "Apruébalo", casi), casi)
            self.assertEqual(self.decidido(), [], casi)
            self.hablar("Sí, confirmo")
            self.assertEqual(self.decidido(), [(CAJA, "aprobado")], casi)

    def test_el_primer_aviso_parte_por_la_cifra(self):
        for avisos, dice in ((self.v.lista[:1], ""), ([aviso()], ""), ([aviso(), aviso("materiales/x", subio=True)], "Te toca una decisión. ")):
            self.m, self.v.lista = Memoria(), avisos
            Asistente(self.m, "e", self.v, INFORME).ponerse_al_dia()
            self.assertEqual(self.m.mensajes("e")[0]["texto"], "Te van a faltar $314,9 millones en Edificio T3. Tu caja aguanta que te paguen hasta a 56 días y el pago viene a 75. " + dice + "¿Vemos las salidas?")

    def test_aprobar_antes_de_ver_las_salidas_las_muestra_primero(self):
        finanzas = aviso(titulo="Faltará caja")  # todavía no sube al gerente
        salida = self.v.lista[3]
        for caja in (finanzas, aviso(subio=True)):
            for frase in ("Apruébalo", "Sí, apruébalo", "Ok, hazlo", "Confirmo", "Sí, confirmo", "Dale", "Sí"):
                self.empezar()
                self.v.lista = [caja, salida]
                Asistente(self.m, "e", self.v, INFORME).ponerse_al_dia()
                r = self.hablar(frase)
                self.assertEqual(r.startswith("Primero mira qué aprobarías. "), frase not in ("Dale", "Sí"), (frase, r))  # esas dos contestan «¿Vemos las salidas?»
                self.assertIn("combina la línea del banco y factoring", r, frase)
                self.hablar("Sí")
                self.assertEqual(self.decidido(), [], frase)
                self.assertIn("¿confirmas?", self.hablar("Apruébalo"), frase)
                self.assertEqual(self.decidido(), [], frase)
                self.hablar("Sí")
                self.assertEqual(self.decidido(), [(FACTORING, "aprobado")], frase)
        for antes in ((), ("¿Cómo van mis obras?",)):
            for frase in ("Apruebo la falta de caja", "Aprueba el aviso de caja", "Apruebo que faltará caja"):
                self.empezar()
                self.v.lista = [finanzas, salida]
                Asistente(self.m, "e", self.v, INFORME).ponerse_al_dia()
                self.assertIn("le toca a otra persona", self.hablar(*antes, frase), (antes, frase))
        self.assertIn("Primero mira", self.hablar("¿Cómo van mis obras?", "Apruébalo"))
        self.v.lista = [finanzas]  # sin una decisión suya, se dice de quién es
        self.assertIn("le toca a otra persona", self.hablar("¿Cómo van mis obras?", "Apruébalo"))

    def test_la_confirmacion_dice_a_que_se_dice_si(self):
        salida = self.v.lista[3]
        salida |= {"texto": "Si no aceptan un calendario de pago, combinar la línea del banco y factoring, cediendo 2 estados de pago. Cuesta $39.381.782 en 10 meses. Pedir la cotización por escrito antes de decidir",
                   "respaldo": "Calza con: Correo de la inmobiliaria del 19-12-2026 (inventado)"}
        adelanto = "Si el cliente no paga, hay que devolver el adelanto. "
        contrato = adelanto + "No he visto el contrato de la línea: confirma con el banco que ceder facturas no la suspende. "
        pedir = lambda *antes: self.hablar(*(antes or ("¿Factoring o caja propia?",)), "Apruébalo")
        frases = lambda t: len(re.split(r"(?<=[.?]) ", t))
        self.assertNotIn("contrato", pedir())  # sin el supuesto en el cálculo, no se dice
        self.v.supuestos = ["Falta leer el contrato de la línea: podría limitar la cesión de facturas"]
        self.assertEqual(pedir(), "Combinar la línea del banco y factoring en Edificio T3: $39,4 millones, solo si no aceptan un calendario de pago. " + contrato +
                         "Si dices sí, también confirmas el correo del 19-12-2026, que nadie ha confirmado. Lo registro a tu nombre y te dejo los borradores, sin enviar ni pagar nada: ¿confirmas?")
        salida["texto"] += ". Al final de esos meses todavía se deben $48.300.000 al banco"
        r = pedir("¿Y si me pagan a 60 días?")
        self.assertIn("calendario de pago; al final todavía se deben $48,3 millones al banco; lo que probamos con el pago a 60 días no cambia el aviso. " + contrato, r)
        self.assertEqual(frases(r), 5)
        self.v.responsable = False  # factoring sin responsabilidad
        self.assertNotIn("devolver el adelanto", pedir())
        self.v.responsable = True
        salida["texto"] = "Si no aceptan un calendario de pago, hacer factoring, cediendo 4 estados de pago. Cuesta $56.900.000 en 10 meses. Pedir la cotización por escrito antes de decidir"
        self.assertIn("calendario de pago. " + adelanto + "Si dices sí", pedir())
        calcular, self.v.financiamiento = self.v.financiamiento, unittest.mock.Mock(side_effect=FallaVecino("el cálculo de la caja", 503))
        self.assertIn(adelanto, self.hablar("Apruebo el factoring"))  # si el cálculo no responde, el riesgo se dice igual
        self.v.financiamiento = calcular
        salida["texto"] = "Si no aceptan un calendario de pago, usar la línea del banco. Cuesta $2.000.000 en 10 meses. Pedir la cotización por escrito antes de decidir"
        self.assertNotIn("contrato", pedir())
        self.assertNotIn("adelanto", pedir())
        self.assertIn("en Edificio T3. Buscar entrega urgente. Lo registro a tu nombre, sin enviar", self.hablar("Apruebo la silicona"))

    def test_si_se_basa_en_un_correo_lo_dice_una_vez(self):
        correo = "correo de la inmobiliaria del 19-12-2026"
        for a in self.v.lista[:1] + self.v.lista[3:4]:
            a["respaldo"] = "Calza con: Correo de la inmobiliaria del 19-12-2026 (inventado), Cotización de factoring del 18-12-2026 (inventada)"
        self.assertIn("también confirmas el correo del 19-12-2026, que nadie ha confirmado.", self.hablar("¿Factoring o caja propia?", "Apruébalo"))
        self.hablar("No")
        self.assertNotIn("confirmas ese dato", self.hablar("Rechazo la silicona", "ya la compré"))
        self.hablar("No")
        self.assertIn("nadie ha confirmado", self.hablar("¿Factoring o caja propia?", "Apruébalo"))  # el «no» no lo confirmó
        self.hablar("Sí")
        self.assertEqual(self.v.decisiones[0]["motivo"], f"Confirma el dato del {correo}: pago a 75 días")
        self.assertNotIn("nadie ha confirmado", self.hablar("¿Cómo van mis obras?", "Apruebo"))  # ya lo confirmó
        self.v.lista[0]["datos_al"] = "2026-12-19T18:00:00-03:00"  # llegó otro el mismo día
        self.assertIn("nadie ha confirmado", self.hablar("¿Cómo van mis obras?", "Apruebo"))
        self.assertNotIn("correo", self.hablar("¿Cuánto me retuvieron de más?", "Apruébalo"))

    def test_lo_que_no_se_entiende_suelta_la_decision_y_lo_dice(self):
        for frase in ("mmm", "👍", "sí a todo", "quizás", "sí, pero mejor espera"):
            self.empezar()
            self.assertIn("no registré nada", self.hablar("¿Cómo van mis obras?", "Apruébalo", frase), frase)
            self.hablar("Sí")
            self.assertEqual(self.decidido(), [], frase)

    def test_una_pregunta_o_una_duda_no_es_un_motivo(self):
        for frase in ("como va el edificio norte", "y si me pagan a 60 dias", "cuanto me retuvieron de mas", "espera un poco", "mejor despues", "mmm no se todavia", "no estoy seguro"):
            self.empezar()
            self.assertNotIn("¿Confirmas?", self.hablar("¿Cómo van mis obras?", "Rechazo", frase), frase)
            self.hablar("Sí")
            self.assertEqual(self.decidido(), [], frase)
        for motivo in ("no se justifica el gasto", "ya hablé con la inmobiliaria", "como ya hablé con ellos, no hace falta", "esperamos otra cotización"):
            self.empezar()
            self.assertIn("¿Confirmas?", self.hablar("¿Cómo van mis obras?", "Rechazo", motivo), motivo)

    def test_la_obra_por_su_nombre_corto(self):
        for frases, obra, nombre in ((("¿cuántos días aguanta el mall?",), "mall", "Mall Poniente"), (("me falta plata en el norte?",), "norte", "Edificio Norte"), (("me conviene hacer factoring en el norte",), "norte", "Edificio Norte"),
                                     (("¿cómo va el mall poniente?", "¿cuánta plata me va a faltar ahí?"), "mall", "Mall Poniente"), (("¿cómo va el norte?", "¿y si me pagan a 75 días?"), "norte", "Edificio Norte"),
                                     (("¿qué pasa si me pagan a 60 días?", "¿y en el norte?"), "norte", "Edificio Norte")):
            self.empezar()
            r = self.hablar(*frases)
            self.assertIn(nombre, r, frases)
            self.assertNotIn("T3", r, frases)
            self.assertEqual(self.v.obras[-1], obra, frases)
        for frase in ("cuanto me retuvieron en el norte", "vamos atrasados en el norte", "estoy perdiendo material en el mall"):
            self.assertTrue(self.hablar(frase).startswith("No tengo avisos de"), frase)
        for frase in ("me conviene factoring en el edificio sur", "como va el edificio nrte"):
            self.assertIn("entre tus obras", self.hablar(frase), frase)

    def test_un_supuesto_dice_de_que_obra_es(self):
        self.assertIn("en Edificio T3", self.hablar("¿Y si me pagan a 60 días?"))
        self.assertIn("en Edificio Norte", self.hablar("¿Hago factoring en el Edificio Norte?", "¿Y si me pagan a 75 días?"))

    def test_un_cambio_mal_escrito_se_calcula(self):
        for frase, cambio in (("y si el banco me cobra 2 porciento", {"tasa_linea_pct": 2}), ("que pasa si me pagan a 60dias", {"dias_avisados": 60}), ("que pasa si me pagan a sesenta", {"dias_avisados": 60}),
                              ("si me pagan a 60, ¿qué pasa?", {"dias_avisados": 60}), ("si me pagan a 60 que pasa", {"dias_avisados": 60})):
            self.assertEqual(entender.supuestos(entender.normal(frase)), (cambio, None), frase)

    def test_un_cambio_que_no_se_entiende_se_pregunta(self):
        for frase in ("¿Y si el banco me cobra 1,8?", "y si el banco me cobra un 2", "y si el factoring me cobra 3", "y si me pagan a 90 d", "y si me pagan al día", "y si no me pagan hasta abril", "¿qué hago si no me pagan nunca?",
                      "y si consigo una línea de 400 millones", "y si el banco me sube el cupo a 350 millones", "si me pagan a 60 días y pongo 100 millones", "¿qué pasa si los materiales suben 10 %?", "¿qué pasa si me atraso un mes en la obra?"):
            self.empezar()
            r = self.hablar(frase)
            self.assertNotRegex(r, r"\$|75", frase)
            self.assertEqual(self.v.pedidos, [], frase)

    def test_cuanto_me_falta(self):
        for frase in ("¿Cuánto me falta?", "¿Cuánta plata falta?", "¿Cuántos días aguanto si no me pagan?"):
            r = self.hablar(frase)
            self.assertIn("$314,9 millones", r, frase)
            self.assertIn("56 días", r, frase)

    def test_si_no_tiene_el_dato_no_da_uno_parecido(self):
        for frase in ("¿Puedo pagar los sueldos este mes?", "cuántos sueldos debo", "¿Cómo van las ventas del Edificio T3?", "¿Qué dice la Cámara de las quiebras?", "¿Qué dice la Cámara del desempleo?", "¿Qué dice la Cámara de las tasas de interés?",
                      "cuanto subio el acero segun la camara", "cuánto le debo al banco", "¿Qué banco me presta más barato?"):
            r = self.hablar(frase)
            self.assertNotRegex(r, r"\d", frase)
        self.assertNotIn("las comparo", r)
        for frase in ("¿Qué dice la Cámara?", "¿Cómo está la economía?", "¿Cuánto han subido los sueldos?", "¿Cómo va la venta de viviendas?"):
            self.assertIn("%" if "venta" not in frase else "viviendas", self.hablar(frase), frase)

    def test_la_tasa_del_banco_central_lleva_a_la_de_su_banco(self):
        for frase in ("subió la tasa del Banco Central, ¿cómo me afecta?", "¿A cuánto está la tasa del Banco Central?"):
            self.assertEqual(self.hablar(frase), "No tengo la tasa del Banco Central, y no es la que te cobra tu banco. Dime cuánto te cotizaron al mes y lo recalculo, por ejemplo «el banco al 1,5 %».")
        self.assertIn("Con el banco al 1,5 % mensual", self.hablar("el banco al 1,5 %"))
        self.assertEqual(self.hablar("cuánto le debo al banco"), "No tengo tu saldo ni tu deuda en el banco.")

    def test_lo_que_nombra_tiene_su_aviso(self):
        for frase, dice in (("¿qué hago con la silicona?", "alcanza hasta"), ("cuánta silicona queda", "alcanza hasta"), ("la multa por atraso de obra, ¿cuánto es?", "0,05 %"), ("cuanto me retubieron", "$21,5 millones")):
            r = self.hablar(frase)
            self.assertIn(dice, r, frase)
            self.assertNotIn("factoring", r, frase)

    def test_dos_cosas_en_una_frase(self):
        for frase, responde, falta in (("¿cuánto subieron los materiales y cómo va el Edificio Norte?", "5 %", "cómo van las obras"), ("¿cómo va el Edificio Norte y el Edificio T3?", "en verde", "Edificio T3"),
                                       ("¿cuánto me retuvieron y hago factoring en el T3?", "combina la línea", "retenciones"), ("¿me conviene factoring en el Edificio Norte o en el T3?", "no conviene", "Edificio T3")):
            r = self.hablar(frase)
            self.assertIn(f"me falta contestarte sobre {falta}.", r, frase)
            self.assertIn(responde, r, frase)
        r = self.hablar("¿Cuánto subieron los sueldos y los materiales?")
        self.assertIn("3,3 %", r)
        self.assertIn("5 %", r)
        self.assertNotIn("me falta", self.hablar("cuánto llevo en la obra de la silicona"))
        self.assertNotIn("me falta", self.hablar("¿Cuánto se demoran en pagar las inmobiliarias, según la Cámara?"))

    def test_una_obra_que_no_existe_se_dice_aunque_no_digan_edificio(self):
        for frase in ("¿Factoring o caja propia en el T5?", "¿cómo va el T5?", "y en el t5?"):
            r = self.hablar(frase)
            self.assertIn("No tengo T5 entre tus obras", r, frase)
            self.assertNotIn("$", r, frase)
        self.assertNotIn("No tengo", self.hablar("¿Factoring o caja propia en el T3?"))

    def test_nombrar_una_obra_cambia_de_obra(self):
        for frase in ("Volvamos al Edificio T3", "vuelve al T3", "Edificio T3", "ahora hablemos del T3"):
            self.hablar("¿Cómo va el Edificio Norte?")
            self.assertTrue(self.hablar(frase).startswith("Edificio T3 está en rojo"), frase)
            self.assertIn("Edificio T3", self.hablar("¿cuánto me falta?"), frase)
        for frase in ("¿Qué pasa con la multa del Edificio T3?", "apruebo lo del Edificio T3", "¿factoring en el T3?"):
            self.assertFalse(self.hablar(frase).startswith("Edificio T3 está en rojo"), frase)

    def test_cambiar_de_obra_suelta_lo_que_esperaba_un_si(self):
        for frases in (("¿Cómo va el Edificio T3?", "apruebo el factoring"), ("rechazo el factoring",)):
            self.empezar()
            self.hablar(*frases)
            r = self.hablar("volvamos al Edificio Norte")
            self.assertTrue(r.startswith("No registré nada de lo anterior. Edificio Norte está en verde"), r)
            self.hablar("sí")
            self.assertEqual(self.decidido(), [], frases)

    def test_la_misma_pregunta_diciendo_en_que_obra(self):
        for frase in ("¿cuánto me falta en el Edificio T3?", "¿cuánto me falta en el T3?", "¿cuánta plata falta en el Edificio T3?"):
            self.assertIn("En Edificio T3 la plata no alcanza", self.hablar(frase), frase)
        self.assertIn("Edificio Norte", self.hablar("¿cuánto me falta en el Edificio Norte?"))
        self.assertIn("No tengo Edificio T5", self.hablar("¿cuánto me falta en el Edificio T5?"))


if __name__ == "__main__":
    unittest.main()
